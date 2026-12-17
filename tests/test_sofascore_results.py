"""Pruebas de ``sofascore_results``: todo con un transporte simulado (url -> dict) y ``tmp_path``; ninguna toca la red."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pandas as pd
import pytest

from gronestats.processing import sofascore_results as sr

API = sr.API
NOW = datetime(2026, 12, 6, 18, 0, tzinfo=timezone.utc)
TS_OCT = 1791000000   # 2026-10-03 ... (solo importa el orden relativo)
DAY = 86400


def event(event_id, *, status="finished", ts=TS_OCT, home=(1, "Casa"), away=(2, "Fuera"), score=(2, 1), pens=None, round_=3, rnd=None, tournament="Liga 2, Playoffs"):
    out = {
        "id": event_id, "startTimestamp": ts, "status": {"type": status},
        "homeTeam": {"id": home[0], "name": home[1]}, "awayTeam": {"id": away[0], "name": away[1]},
        "roundInfo": {"round": round_, **(rnd or {})}, "tournament": {"name": tournament}, "venue": {"name": "Estadio X"},
    }
    if score is not None:
        out["homeScore"] = {"current": score[0], **({"penalties": pens[0]} if pens else {})}
        out["awayScore"] = {"current": score[1], **({"penalties": pens[1]} if pens else {})}
    return out


INCIDENTS = {"incidents": [{"incidentType": "goal", "incidentClass": "regular", "time": 10, "isHome": True, "player": {"id": 7, "shortName": "Nueve"}}]}


def squad_payload():
    def side(team_id, formation):
        return {"formation": formation, "players": [
            {"player": {"id": team_id * 10 + 1, "name": "Titular Uno", "shortName": "T. Uno"}, "position": "G", "shirtNumber": 1, "teamId": team_id,
             "substitute": False, "statistics": {"minutesPlayed": 90}},
            {"player": {"id": team_id * 10 + 2, "name": "Suplente Dos", "shortName": "S. Dos"}, "position": "M", "shirtNumber": 14, "teamId": team_id,
             "substitute": True},
        ]}
    return {"confirmed": True, "home": side(1, "4-4-2"), "away": side(2, "4-3-3")}


class Fake:
    """Transporte simulado: ``routes`` url -> respuesta; lo no declarado es un 404. Guarda las URL pedidas."""

    def __init__(self, routes):
        self.routes, self.calls = dict(routes), []

    def __call__(self, url):
        self.calls.append(url)
        return self.routes.get(url, {"error": {"code": 404, "reason": "Not Found"}})

    def called(self, suffix):
        return [url for url in self.calls if url.endswith(suffix)]


def league_routes(events, *, pages=None):
    base = f"{API}/unique-tournament/10297"
    routes = {f"{base}/seasons": {"seasons": [{"id": 77, "year": "2026", "name": "Liga 2 2026"}]}}
    pages = pages or [events]
    for index, page in enumerate(pages):
        routes[f"{base}/season/77/events/last/{index}"] = {"events": page, "hasNextPage": index < len(pages) - 1}
    return routes


def detail_routes(*ids, lineups=True):
    routes = {}
    for match_id in ids:
        routes[f"{API}/event/{match_id}/incidents"] = INCIDENTS
        if lineups:
            routes[f"{API}/event/{match_id}/lineups"] = squad_payload()
    return routes


def run(tmp_path, fake, *extra):
    return sr.main(["--tournament", "liga-2=10297", "--year", "2026", "--data-dir", str(tmp_path), "--pause", "0", *extra], transport=fake, now=NOW)


def folder(tmp_path):
    return tmp_path / "Liga 2 Peru" / "2026" / "sofascore"


def jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


# --- marcador -------------------------------------------------------------------------------------------------------------------------

def test_event_row_resta_los_penales_sumados_en_current():
    row = sr.event_row(event(1, score=(7, 8), pens=(3, 4)), fetched_at="x")
    assert (row["home_score"], row["away_score"], row["home_pens"], row["away_pens"]) == (4, 4, 3, 4)


def test_event_row_sin_penales_deja_current_y_pens_nulos():
    row = sr.event_row(event(1, score=(2, 1)), fetched_at="x")
    assert (row["home_score"], row["away_score"]) == (2, 1)
    assert row["home_pens"] is None and row["away_pens"] is None


def test_event_row_no_empezado_no_tiene_marcador():
    row = sr.event_row(event(1, status="notstarted", score=None), fetched_at="x")
    assert row["home_score"] is None and row["away_score"] is None and row["status"] == "notstarted"


def test_event_row_campos_de_texto_y_ronda():
    row = sr.event_row(event(5, ts=1780000000, rnd={"cupRoundType": 2}), fetched_at="2026-12-06T18:00:00+00:00")
    assert row["source_match_id"] == 5 and row["round"] == 3 and row["round_name"] == "Semifinal"
    assert row["kickoff_utc"].endswith("+00:00") and row["venue"] == "Estadio X" and row["tournament_name"] == "Liga 2, Playoffs"


# --- parse_squads ---------------------------------------------------------------------------------------------------------------------

def test_parse_squads_guarda_titulares_y_suplentes_con_minutos():
    record = sr.parse_squads(squad_payload())
    assert record["confirmed"] is True
    home = record["home"]
    assert home["team_id"] == 1 and home["formation"] == "4-4-2" and len(home["players"]) == 2
    starter, sub = home["players"]
    assert starter == {"player_id": 11, "name": "Titular Uno", "short_name": "T. Uno", "position": "G", "shirt": 1, "substitute": False, "minutes_played": 90}
    assert sub["substitute"] is True and sub["minutes_played"] is None and sub["shirt"] == 14


def test_parse_squads_respuesta_invalida_es_none():
    assert sr.parse_squads({"confirmed": False}) is None
    assert sr.parse_squads("x") is None


# --- ingesta completa -----------------------------------------------------------------------------------------------------------------

def test_ingesta_pagina_escribe_events_y_pide_solo_terminados(tmp_path):
    events = [event(1), event(2, status="notstarted", score=None, ts=TS_OCT + DAY)]
    fake = Fake({**league_routes(events[:1] , pages=[events[:1], events[1:]]), **detail_routes(1, 2)})
    assert run(tmp_path, fake) == 0
    frame = pd.read_parquet(folder(tmp_path) / "events.parquet")
    assert sorted(frame["source_match_id"]) == [1, 2] and str(frame["home_score"].dtype) == "Int64"
    assert fake.called("/event/1/incidents") and fake.called("/event/1/lineups")
    assert not fake.called("/event/2/incidents")
    assert [r["match_id"] for r in jsonl(folder(tmp_path) / "incidents.jsonl")] == [1]
    lineup = jsonl(folder(tmp_path) / "lineups.jsonl")[0]
    assert lineup["match_id"] == 1 and len(lineup["home"]["players"]) == 2
    modes = {(e["mode"], e["status"]) for e in jsonl(folder(tmp_path) / "scrape_ledger.jsonl")}
    assert modes == {("incidents", "ok"), ("lineups", "ok")}


def test_404_de_incidentes_es_vacio_y_no_guarda_nada(tmp_path):
    fake = Fake({**league_routes([event(1)]), f"{API}/event/1/lineups": squad_payload()})
    assert run(tmp_path, fake) == 0
    ledger = jsonl(folder(tmp_path) / "scrape_ledger.jsonl")
    assert {(e["mode"], e["status"]) for e in ledger} == {("incidents", "vacio"), ("lineups", "ok")}
    assert not (folder(tmp_path) / "incidents.jsonl").exists()


def test_reanudable_no_repite_ok_y_vuelve_a_mirar_lo_que_no_estaba_terminado(tmp_path):
    first = Fake({**league_routes([event(1), event(2, status="inprogress", score=(0, 0))]), **detail_routes(1, 2)})
    run(tmp_path, first)
    assert not first.called("/event/2/incidents")
    second = Fake({**league_routes([event(1), event(2)]), **detail_routes(1, 2)})
    run(tmp_path, second)
    assert not second.called("/event/1/incidents") and not second.called("/event/1/lineups")
    assert second.called("/event/2/incidents") and second.called("/event/2/lineups")
    assert [r["match_id"] for r in jsonl(folder(tmp_path) / "incidents.jsonl")] == [1, 2]


def test_vacio_se_salta_salvo_retry_empty_y_la_ultima_linea_manda(tmp_path):
    base = league_routes([event(1)])
    run(tmp_path, Fake({**base, f"{API}/event/1/lineups": squad_payload()}))   # incidentes: 404 -> vacio
    again = Fake({**base, **detail_routes(1)})
    run(tmp_path, again)
    assert not again.called("/event/1/incidents")                               # vacio no se repite sin el interruptor
    retry = Fake({**base, **detail_routes(1)})
    run(tmp_path, retry, "--retry-empty")
    assert retry.called("/event/1/incidents") and not retry.called("/event/1/lineups")
    assert sr.last_incidents(folder(tmp_path) / "incidents.jsonl")[1] == jsonl(folder(tmp_path) / "incidents.jsonl")[-1]["incidents"]


def test_last_incidents_devuelve_la_ultima_linea_por_partido(tmp_path):
    path = tmp_path / "incidents.jsonl"
    path.write_text('{"match_id": 1, "incidents": ["viejo"]}\n{"match_id": 2, "incidents": ["a"]}\n{"match_id": 1, "incidents": ["nuevo"]}\n', encoding="utf-8")
    assert sr.last_incidents(path) == {1: ["nuevo"], 2: ["a"]}
    assert sr.last_incidents(tmp_path / "no_existe.jsonl") == {}


def test_since_filtra_por_fecha_utc_pero_el_listado_queda_entero(tmp_path):
    old, new = event(1, ts=1780000000), event(2, ts=1790000000)     # 2026-05-28 y 2026-09-21 (UTC)
    fake = Fake({**league_routes([old, new]), **detail_routes(1, 2)})
    run(tmp_path, fake, "--since", "2026-08-01")
    assert len(pd.read_parquet(folder(tmp_path) / "events.parquet")) == 2
    assert not fake.called("/event/1/incidents") and fake.called("/event/2/incidents")


def test_since_usa_la_fecha_utc_no_la_de_lima(tmp_path):
    # 2026-12-01 02:00 UTC = 2026-11-30 21:00 en Lima: con --since 2026-12-01 (UTC) entra.
    ts = int(datetime(2026, 12, 1, 2, 0, tzinfo=timezone.utc).timestamp())
    fake = Fake({**league_routes([event(1, ts=ts)]), **detail_routes(1)})
    run(tmp_path, fake, "--since", "2026-12-01")
    assert fake.called("/event/1/incidents")


def test_limit_corta_los_partidos_por_corrida(tmp_path):
    fake = Fake({**league_routes([event(1, ts=TS_OCT), event(2, ts=TS_OCT + DAY), event(3, ts=TS_OCT + 2 * DAY)]), **detail_routes(1, 2, 3)})
    run(tmp_path, fake, "--limit", "2")
    assert [r["match_id"] for r in jsonl(folder(tmp_path) / "incidents.jsonl")] == [1, 2]


def test_bloqueo_en_el_listado_no_escribe_events_ni_nada(tmp_path):
    base = f"{API}/unique-tournament/10297"
    fake = Fake({**league_routes([event(1)]), f"{base}/season/77/events/last/0": {"error": {"code": 403, "reason": "Forbidden"}}})
    assert run(tmp_path, fake) == 2
    assert not folder(tmp_path).exists() or not any(folder(tmp_path).iterdir())


def test_bloqueo_en_el_detalle_corta_y_deja_events_y_ledger(tmp_path):
    routes = {**league_routes([event(1), event(2, ts=TS_OCT + DAY)]), **detail_routes(1, 2)}
    routes[f"{API}/event/1/incidents"] = {"error": {"code": 429, "reason": "Too Many Requests"}}
    fake = Fake(routes)
    assert run(tmp_path, fake) == 2
    assert (folder(tmp_path) / "events.parquet").exists()
    assert not fake.called("/event/2/incidents") and not fake.called("/event/1/lineups")
    assert [e["status"] for e in jsonl(folder(tmp_path) / "scrape_ledger.jsonl")] == ["bloqueado"]
    assert not (folder(tmp_path) / "incidents.jsonl").exists()


def test_escritura_atomica_no_deja_tmp(tmp_path):
    run(tmp_path, Fake({**league_routes([event(1)]), **detail_routes(1)}))
    assert not list(folder(tmp_path).glob("*.tmp"))


def test_dry_run_no_llama_ni_escribe(tmp_path, capsys):
    fake = Fake({})
    assert sr.main(["--tournament", "liga-2=10297", "--year", "2026", "--data-dir", str(tmp_path), "--dry-run"], transport=fake, now=NOW) == 0
    assert fake.calls == [] and not any(tmp_path.iterdir())
    assert "/unique-tournament/10297/seasons" in capsys.readouterr().out


def test_resumen_por_liga(tmp_path, capsys):
    run(tmp_path, Fake({**league_routes([event(1), event(2, status="notstarted", score=None)]), **detail_routes(1)}))
    out = capsys.readouterr().out
    assert "liga-2 2026: 2 eventos, 1 terminados, 1 con incidentes, 1 con alineaciones, 0 pendientes" in out


def test_sin_temporada_del_anio_no_escribe(tmp_path, capsys):
    fake = Fake({f"{API}/unique-tournament/10297/seasons": {"seasons": [{"id": 5, "year": "2025", "name": "Liga 2 2025"}]}})
    assert run(tmp_path, fake) == 1
    assert "no tiene temporada 2026" in capsys.readouterr().out
    assert not (tmp_path / "Liga 2 Peru").exists()


def test_help_dice_que_since_es_utc(capsys):
    with pytest.raises(SystemExit):
        sr.main(["--help"])
    assert "UTC" in capsys.readouterr().out


# --- marcador: ``current`` con o sin los penales sumados -------------------------------------------------------------------------------

def _score_row(event_):
    row = sr.event_row(event_, fetched_at="x")
    return row["home_score"], row["away_score"], row["home_pens"], row["away_pens"]


def test_event_row_current_sin_penales_sumados_se_deja_tal_cual():
    # 1-1 en el juego y tanda 5-4: restar daria -4 y -3, asi que ``current`` no traia los penales sumados.
    assert _score_row(event(1, score=(1, 1), pens=(5, 4))) == (1, 1, 5, 4)


@pytest.mark.parametrize("score, pens", [((0, 0), (4, 3)), ((2, 2), (5, 4)), ((2, 2), (3, 3)), ((1, 0), (3, 1))])
def test_event_row_nunca_da_marcador_negativo(score, pens):
    home, away, home_pens, away_pens = _score_row(event(1, score=score, pens=pens))
    assert home >= 0 and away >= 0
    assert (home, away) == score and (home_pens, away_pens) == pens


def _with_display(event_, display, *, drop_penalties=False):
    """Agrega ``display`` (marcador sin penales) a los dos lados; ``drop_penalties`` quita la clave ``penalties``."""
    for side, shown in zip(("homeScore", "awayScore"), display):
        event_[side]["display"] = shown
        if drop_penalties:
            event_[side].pop("penalties", None)
    return event_


def test_event_row_display_es_el_marcador_y_los_penales_vienen_aparte():
    assert _score_row(_with_display(event(1, score=(7, 8), pens=(4, 5)), (3, 3))) == (3, 3, 4, 5)


def test_event_row_display_sin_clave_penalties_saca_los_penales_de_current_menos_display():
    assert _score_row(_with_display(event(1, score=(7, 8)), (3, 3))) == (3, 3, 4, 5)


def test_event_row_vuelta_de_eliminatoria_con_global_empatado_resta_los_penales():
    # vuelta 2-1 y tanda 4-3: current trae 6-4. Una tanda no siempre sigue a un empate del partido.
    assert _score_row(_with_display(event(1, score=(6, 4), pens=(4, 3)), (2, 1))) == (2, 1, 4, 3)
    assert _score_row(event(1, score=(6, 4), pens=(4, 3))) == (2, 1, 4, 3)


def test_event_row_display_igual_a_current_no_inventa_penales():
    assert _score_row(_with_display(event(1, score=(2, 1)), (2, 1))) == (2, 1, None, None)


def test_event_row_display_mayor_que_current_es_incoherente_y_deja_los_penales_nulos():
    # display 3-3 con current 2-2 es incoherente: restar daria -1 y -1, asi que no se saca ninguna tanda.
    assert _score_row(_with_display(event(1, score=(2, 2)), (3, 3))) == (3, 3, None, None)


def test_event_row_display_en_un_solo_lado_se_ignora():
    ev = event(1, score=(2, 1))
    ev["homeScore"]["display"] = 9
    assert _score_row(ev) == (2, 1, None, None)


def test_event_row_penales_en_un_solo_lado_no_inventan_el_otro():
    ev = event(1, score=(1, 1))
    ev["homeScore"]["penalties"] = 3
    assert _score_row(ev) == (1, 1, 3, None)
