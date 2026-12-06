from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
import pytest

from gronestats.processing import sofascore_upcoming as up
from gronestats.processing.sofascore_batches import BlockGuard

API = "https://api.sofascore.com/api/v1"
NOW = datetime(2026, 12, 4, 15, 0, tzinfo=timezone.utc)
TS_HOY_20 = int(datetime(2026, 12, 4, 20, 0, tzinfo=timezone.utc).timestamp())   # 15:00 en Lima
TS_IDA = int(datetime(2026, 12, 7, 1, 30, tzinfo=timezone.utc).timestamp())      # domingo 6 a las 20:30 en Lima
TS_VUELTA = int(datetime(2026, 12, 10, 0, 0, tzinfo=timezone.utc).timestamp())
TS_FINAL = int(datetime(2026, 12, 14, 0, 0, tzinfo=timezone.utc).timestamp())
TS_EN_JUEGO = int(datetime(2026, 12, 4, 14, 0, tzinfo=timezone.utc).timestamp())
TS_AYER = int(datetime(2026, 12, 3, 22, 0, tzinfo=timezone.utc).timestamp())
TS_VIEJO = int(datetime(2026, 11, 1, 22, 0, tzinfo=timezone.utc).timestamp())


def _event(event_id, ts, status="notstarted", *, home=(1, "Alianza Lima"), away=(2, "Universitario"), round_info=None, venue="Estadio Nacional", tournament="Liga 1, Clausura"):
    event = {
        "id": event_id,
        "startTimestamp": ts,
        "status": {"type": status, "description": status},
        "homeTeam": {"id": home[0], "name": home[1]},
        "awayTeam": {"id": away[0], "name": away[1]},
        "tournament": {"name": tournament},
    }
    if round_info is not None:
        event["roundInfo"] = round_info
    if venue is not None:
        event["venue"] = {"name": venue, "city": {"name": "Lima"}}
    return event


class FakeTransport:
    """Responde según la URL pedida y guarda cada llamada; lo no previsto es un 404."""

    def __init__(self, routes: dict[str, dict]):
        self.routes, self.calls = routes, []

    def __call__(self, url: str) -> dict:
        self.calls.append(url)
        return self.routes.get(url, {"error": {"code": 404, "reason": "not_found"}})


def _liga1_routes(*, next_pages=None, last=None):
    routes = {f"{API}/unique-tournament/406/seasons": {"seasons": [{"id": 777, "name": "Liga 1 2026", "year": "2026"}, {"id": 600, "name": "Liga 1 2025", "year": "2025"}]}}
    for page, payload in enumerate(next_pages or []):
        routes[f"{API}/unique-tournament/406/season/777/events/next/{page}"] = payload
    if last is not None:
        routes[f"{API}/unique-tournament/406/season/777/events/last/0"] = last
    return routes


# --- conversión de un partido a fila ---------------------------------------------------------

def test_kickoff_es_iso_utc_con_zona():
    assert up.kickoff_iso(TS_HOY_20) == "2026-12-04T20:00:00+00:00"
    assert up.kickoff_iso(None) is None


def test_hora_de_lima_es_utc_menos_5():
    assert up.lima_text("2026-12-07T01:30:00+00:00") == "2026-12-06 20:30"


@pytest.mark.parametrize(
    ("round_info", "esperado"),
    [
        ({"round": 1, "name": "Final", "cupRoundType": 1}, "Final"),
        ({"round": 2, "name": "Semifinals", "cupRoundType": 2}, "Semifinal"),
        ({"round": 3, "name": "Quarterfinals", "cupRoundType": 4}, "Cuartos de final"),
        ({"round": 4, "cupRoundType": 8}, "Octavos de final"),
        ({"round": 5, "name": "Playoff ida"}, "Playoff ida"),
        ({"round": 12}, None),
        (None, None),
    ],
)
def test_round_name_traduce_cup_round_type_o_usa_el_nombre(round_info, esperado):
    assert up.round_name(round_info) == esperado


def test_event_row_saca_todas_las_columnas():
    event = _event(10, TS_IDA, round_info={"round": 1, "name": "Final", "cupRoundType": 1})

    row = up.event_row(event, liga="liga-1", season=2026, fetched_at="2026-12-04T15:00:00+00:00")

    assert row == {
        "liga": "liga-1", "season": 2026, "source_match_id": 10, "kickoff_utc": "2026-12-07T01:30:00+00:00", "status": "notstarted",
        "home_id": 1, "home_name": "Alianza Lima", "away_id": 2, "away_name": "Universitario", "round": 1, "round_name": "Final",
        "tournament_name": "Liga 1, Clausura", "venue": "Estadio Nacional", "fetched_at": "2026-12-04T15:00:00+00:00",
    }


def test_event_row_sin_ronda_ni_sede_deja_nulos():
    row = up.event_row(_event(11, TS_IDA, venue=None), liga="liga-1", season=2026, fetched_at="x")

    assert row["round"] is None and row["round_name"] is None and row["venue"] is None


# --- recolección --------------------------------------------------------------------------------

def test_collect_ida_vuelta_y_final_futuras_mas_lo_de_hoy():
    routes = _liga1_routes(
        next_pages=[
            {"events": [_event(10, TS_IDA, round_info={"round": 1, "name": "Final", "cupRoundType": 1}),
                        _event(11, TS_VUELTA, home=(2, "Universitario"), away=(1, "Alianza Lima"), round_info={"round": 2, "name": "Final", "cupRoundType": 1})],
             "hasNextPage": True},
            {"events": [_event(12, TS_FINAL, round_info={"round": 3, "name": "Final", "cupRoundType": 1})], "hasNextPage": False},
        ],
        last={"events": [_event(20, TS_VIEJO, "finished"), _event(21, TS_AYER, "finished"), _event(22, TS_EN_JUEGO, "inprogress"), _event(10, TS_IDA)], "hasNextPage": True},
    )
    transport = FakeTransport(routes)

    frame, season = up.collect_league(BlockGuard(transport), "liga-1", 406, year=2026, now=NOW)

    assert season == 2026
    assert sorted(frame["source_match_id"]) == [10, 11, 12, 21, 22]                 # el de noviembre queda fuera; el 10 no se repite
    assert frame.set_index("source_match_id").loc[22, "status"] == "inprogress"
    assert frame.set_index("source_match_id").loc[12, "round_name"] == "Final"
    assert f"{API}/unique-tournament/406/season/777/events/next/2" not in transport.calls  # hasNextPage False cierra la paginación


def test_collect_un_404_en_next_es_que_no_hay_mas():
    transport = FakeTransport(_liga1_routes(next_pages=[{"events": [_event(10, TS_IDA)], "hasNextPage": True}], last={"events": []}))

    frame, _ = up.collect_league(BlockGuard(transport), "liga-1", 406, year=2026, now=NOW)

    assert frame["source_match_id"].tolist() == [10]
    assert f"{API}/unique-tournament/406/season/777/events/next/1" in transport.calls


def test_collect_temporada_terminada_sin_futuros_ni_last_es_valido_y_vacio():
    frame, season = up.collect_league(BlockGuard(FakeTransport(_liga1_routes())), "liga-1", 406, year=2026, now=NOW)

    assert season == 2026 and frame.empty
    assert list(frame.columns) == up.COLUMNS


def test_collect_sin_temporada_del_anio_devuelve_none():
    transport = FakeTransport({f"{API}/unique-tournament/406/seasons": {"seasons": [{"id": 600, "name": "Liga 1 2025", "year": "2025"}]}})

    frame, season = up.collect_league(BlockGuard(transport), "liga-1", 406, year=2026, now=NOW)

    assert season is None and frame.empty


def test_collect_bloqueo_en_next_levanta_scrape_blocked():
    routes = _liga1_routes(next_pages=[{"events": [_event(10, TS_IDA)], "hasNextPage": True}, {"error": {"code": 403, "reason": "challenge"}}])

    with pytest.raises(up.ScrapeBlocked):
        up.collect_league(BlockGuard(FakeTransport(routes)), "liga-1", 406, year=2026, now=NOW)


# --- fusión y tipos -----------------------------------------------------------------------------

def test_typed_tiene_columnas_y_dtypes_exactos():
    frame = up.typed(pd.DataFrame([up.event_row(_event(10, TS_IDA), liga="liga-1", season=2026, fetched_at="f")]))

    assert list(frame.columns) == up.COLUMNS
    assert {col: str(dtype) for col, dtype in frame.dtypes.items()} == {
        "liga": "string", "season": "Int64", "source_match_id": "Int64", "kickoff_utc": "string", "status": "string",
        "home_id": "Int64", "home_name": "string", "away_id": "Int64", "away_name": "string", "round": "Int64",
        "round_name": "string", "tournament_name": "string", "venue": "string", "fetched_at": "string",
    }
    assert frame["round"].isna().all()


def test_merge_reemplaza_la_liga_y_temporada_recogidas_y_conserva_las_demas():
    old = up.typed(pd.DataFrame([
        up.event_row(_event(1, TS_IDA), liga="liga-1", season=2026, fetched_at="viejo"),
        up.event_row(_event(2, TS_IDA), liga="liga-2", season=2026, fetched_at="viejo"),
        up.event_row(_event(3, TS_IDA), liga="liga-1", season=2025, fetched_at="viejo"),
    ]))
    new = up.typed(pd.DataFrame([up.event_row(_event(9, TS_VUELTA), liga="liga-1", season=2026, fetched_at="nuevo")]))

    merged = up.merge_fixtures(old, new, replaced={("liga-1", 2026)})

    assert sorted(merged["source_match_id"]) == [2, 3, 9]
    assert list(merged.columns) == up.COLUMNS


def test_merge_con_temporada_vacia_borra_lo_viejo_de_esa_liga():
    old = up.typed(pd.DataFrame([up.event_row(_event(1, TS_IDA), liga="liga-1", season=2026, fetched_at="viejo")]))

    merged = up.merge_fixtures(old, up.typed(pd.DataFrame(columns=up.COLUMNS)), replaced={("liga-1", 2026)})

    assert merged.empty


# --- main ---------------------------------------------------------------------------------------

def test_dry_run_no_llama_ni_escribe(tmp_path, capsys):
    calls = []
    out = tmp_path / "upcoming" / "fixtures.parquet"

    code = up.main(["--dry-run", "--year", "2026", "--out", str(out)], transport=lambda url: calls.append(url) or {})

    printed = capsys.readouterr().out
    assert code == 0 and calls == []
    for tournament_id in (406, 10297, 29030):
        assert f"{API}/unique-tournament/{tournament_id}/seasons" in printed
        assert f"unique-tournament/{tournament_id}/season/" in printed
    assert "events/next/" in printed and "events/last/0" in printed
    assert not (tmp_path / "upcoming").exists()


def test_main_escribe_parquet_atomico_y_resume_en_hora_de_lima(tmp_path, capsys):
    routes = _liga1_routes(
        next_pages=[{"events": [_event(10, TS_IDA, round_info={"round": 1, "name": "Final", "cupRoundType": 1})], "hasNextPage": False}],
        last={"events": [_event(22, TS_EN_JUEGO, "inprogress"), _event(21, TS_AYER, "finished")]},
    )
    out = tmp_path / "upcoming" / "fixtures.parquet"

    code = up.main(["--tournament", "liga-1=406", "--year", "2026", "--out", str(out)], transport=FakeTransport(routes), now=NOW)

    assert code == 0 and out.exists()
    assert not list(out.parent.glob("*.tmp"))
    frame = pd.read_parquet(out)
    assert list(frame.columns) == up.COLUMNS
    assert str(frame["season"].dtype) == "Int64" and str(frame["liga"].dtype) == "string"
    assert frame.set_index("source_match_id").loc[10, "kickoff_utc"] == "2026-12-07T01:30:00+00:00"
    assert (frame["fetched_at"] == "2026-12-04T15:00:00+00:00").all()
    printed = capsys.readouterr().out
    assert "liga-1" in printed and "1 futuros" in printed and "1 en juego" in printed and "1 terminados" in printed
    assert "2026-12-06 20:30" in printed                                            # hora de Lima del partido 10


def test_main_un_bloqueo_no_escribe_nada_ni_toca_lo_anterior(tmp_path):
    out = tmp_path / "fixtures.parquet"
    previo = up.typed(pd.DataFrame([up.event_row(_event(1, TS_IDA), liga="liga-1", season=2026, fetched_at="viejo")]))
    previo.to_parquet(out, index=False)
    routes = _liga1_routes(next_pages=[{"events": [_event(10, TS_IDA)], "hasNextPage": False}], last={"events": []})
    routes[f"{API}/unique-tournament/10297/seasons"] = {"error": {"code": 403, "reason": "challenge"}}

    code = up.main(["--tournament", "liga-1=406", "--tournament", "liga-2=10297", "--year", "2026", "--out", str(out)], transport=FakeTransport(routes), now=NOW)

    assert code == 2
    assert pd.read_parquet(out)["source_match_id"].tolist() == [1]                  # liga-1 ya recogida no se guardó a medias
    assert not list(tmp_path.glob("*.tmp"))


def test_main_una_sola_liga_conserva_las_otras_ya_guardadas(tmp_path):
    out = tmp_path / "fixtures.parquet"
    up.typed(pd.DataFrame([
        up.event_row(_event(1, TS_IDA), liga="liga-1", season=2026, fetched_at="viejo"),
        up.event_row(_event(2, TS_IDA, tournament="Liga 2"), liga="liga-2", season=2026, fetched_at="viejo"),
    ])).to_parquet(out, index=False)
    routes = _liga1_routes(next_pages=[{"events": [_event(10, TS_IDA)], "hasNextPage": False}], last={"events": []})

    code = up.main(["--tournament", "liga-1=406", "--year", "2026", "--out", str(out)], transport=FakeTransport(routes), now=NOW)

    frame = pd.read_parquet(out)
    assert code == 0
    assert sorted(zip(frame["liga"], frame["source_match_id"])) == [("liga-1", 10), ("liga-2", 2)]


def test_main_por_defecto_pide_los_tres_torneos(tmp_path):
    transport = FakeTransport({})

    up.main(["--year", "2026", "--out", str(tmp_path / "f.parquet")], transport=transport, now=NOW)

    assert {f"{API}/unique-tournament/{t}/seasons" for t in (406, 10297, 29030)} <= set(transport.calls)
