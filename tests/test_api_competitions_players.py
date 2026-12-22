"""Pestañas «Clubes» y «Jugadores» de Liga 2 y Liga 3: ``/clubes``, ``/jugadores`` y ``/jugadores/{club}/{player_key}`` (contrato en
``docs/superpowers/plans/2026-12-22-clubes-y-jugadores-liga-2-3.md`` §2 y §4).

Usa el bundle sintético de competiciones con unos retoques (`_retouch`) para tener en una sola ficha gol, autogol, tarjeta y suplencia, notas que faltan, un dorsal empatado y la
misma pareja en otra temporada y el mismo nombre en otro club."""

from __future__ import annotations

import unicodedata
from pathlib import Path

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from gronestats.api import competitions
from gronestats.api.competition_players import clubs_view, player_view, players_view
from gronestats.api.competitions_store import CompetitionRelease, CompetitionStore, check_release, player_photo_files
from gronestats.api.player_tables import competition_frames
from gronestats.api.queries import Invalid, NotFound
from gronestats.web_bundle.build import build_players
from gronestats.web_bundle.competitions_schema import COLUMN_TYPES
from tests.fixtures.competitions_bundle import write_competitions_bundle
from tests.fixtures.web_inputs import SEASONS, make_web_inputs

BASE = "/v1/competiciones/liga-2/2025"
SOURCES = ("sofascore", "dechalaca", "transfermarkt")
# partidos con hoja de Alfa FC en Liga 2 2025, por fecha
ALFA_MATCHES = (100, 101, 102, 103, 109, 111, 112, 113)


def _retouch(release) -> None:
    """Gamma1 entra desde el banco (min. 60) en el 103 y ve amarilla en el 102 (ya tenía un gol en el 103 y un autogol en el 102); Gamma3 sin nota y Gamma2 sin nota en el 103;
    Alfa2 usa el 2 en sus cuatro primeros partidos y el 7 en los cuatro últimos (empate: gana el más reciente); Alfa3 usa el 8 en tres partidos y el 3 en cinco;
    en la final de 2024 (partido 300, sin hoja pero con marcador) juegan Alfa1 por Alfa FC y un homónimo «Jugador Alfa1» por Beta FC."""
    lineups = pd.read_parquet(release / "lineups.parquet")
    cards = pd.read_parquet(release / "cards.parquet")
    gamma1 = (lineups["player_key"] == "gamma1 jugador") & (lineups["match_id"] == 103)
    lineups.loc[gamma1, ["starter", "minute_in", "minutes"]] = [False, 60, 30]
    lineups.loc[lineups["player_key"] == "gamma3 jugador", "rating"] = None
    lineups.loc[(lineups["player_key"] == "gamma2 jugador") & (lineups["match_id"] == 103), "rating"] = None
    alfa2 = lineups["player_key"] == "alfa2 jugador"
    lineups.loc[alfa2 & lineups["match_id"].isin(ALFA_MATCHES[:4]), "shirt"] = 2
    lineups.loc[alfa2 & lineups["match_id"].isin(ALFA_MATCHES[4:]), "shirt"] = 7
    alfa3 = lineups["player_key"] == "alfa3 jugador"
    lineups.loc[alfa3 & lineups["match_id"].isin(ALFA_MATCHES[5:]), "shirt"] = 8
    extra = pd.DataFrame([
        {"match_id": 300, "club_key": "alfa-fc", "player_key": "alfa1 jugador", "player": "Jugador Alfa1", "shirt": 10, "starter": True, "played": True,
         "minute_in": None, "minute_out": None, "minutes": 90, "rating": 14.0, "seq": 0},
        {"match_id": 300, "club_key": "beta-fc", "player_key": "alfa1 jugador", "player": "Jugador Alfa1", "shirt": 5, "starter": True, "played": True,
         "minute_in": None, "minute_out": None, "minutes": 90, "rating": 10.0, "seq": 0},
    ]).astype(lineups.dtypes.to_dict())
    pd.concat([lineups, extra], ignore_index=True).to_parquet(release / "lineups.parquet", index=False)
    card = pd.DataFrame([{"match_id": 102, "seq": 9, "club_key": "gamma-fc", "player_key": "gamma1 jugador", "player": "Jugador Gamma1", "kind": "amarilla", "minute": 50}])
    pd.concat([cards, card.astype(cards.dtypes.to_dict())], ignore_index=True).to_parquet(release / "cards.parquet", index=False)


@pytest.fixture(scope="module")
def release(tmp_path_factory: pytest.TempPathFactory) -> CompetitionRelease:
    path = write_competitions_bundle(tmp_path_factory.mktemp("competition_players") / "competiciones")
    _retouch(path)
    return CompetitionRelease(path)


@pytest.fixture(scope="module")
def client(release) -> TestClient:
    app = FastAPI()
    app.include_router(competitions.router(CompetitionStore(release.path)))
    return TestClient(app)


def _fold(text: str) -> str:
    return unicodedata.normalize("NFD", text).encode("ascii", "ignore").decode("ascii").casefold()


def _all(release, **kwargs) -> list[dict]:
    return players_view(release, "liga-2", 2025, limite=100, **kwargs)["players"]


# ---------------------------------------------------------------- Clubes


def test_clubs_are_ordered_by_name_without_accents_and_match_club_view(release) -> None:
    body = clubs_view(release, "liga-2", 2025)
    names = [c["club"]["name"] for c in body["clubs"]]

    assert names == sorted(names, key=_fold) and "Épsilon FC" in names and names.index("Épsilon FC") < names.index("Eta FC")
    assert body["nota_escala"] == "nota de la ficha (0-20)" and (body["liga"], body["season"]) == ("liga-2", 2025)
    for item in body["clubs"]:
        view = competitions.club_view(release, "liga-2", 2025, item["club"]["key"])
        assert item["record"] == view["record"], item["club"]["key"]
        assert item["groups"] == view["groups"], item["club"]["key"]
        assert item["club"] == view["club"]


def test_clubs_count_players_cards_and_the_top_scorer_from_the_shared_frame(release) -> None:
    clubs = {c["club"]["key"]: c for c in clubs_view(release, "liga-2", 2025)["clubs"]}
    frame = competition_frames(release, "liga-2", 2025)["clubs"].set_index("club_key")

    for key, item in clubs.items():
        expected = frame.loc[key] if key in frame.index else None
        assert item["players_used"] == (int(expected["players_used"]) if expected is not None else 0)
        assert (item["yellow"], item["red"]) == ((int(expected["yellow"]), int(expected["red"])) if expected is not None else (0, 0))
    assert clubs["delta-fc"]["top_scorer"] is None and clubs["delta-fc"]["players_used"] == 0 and clubs["delta-fc"]["record"]["pj"] == 0   # se retiró: nadie jugó
    assert clubs["alfa-fc"]["top_scorer"] == {"player_key": "alfa1 jugador", "player": "Jugador Alfa1", "goals": 6}
    assert clubs["gamma-fc"]["top_scorer"] == {"player_key": "gamma1 jugador", "player": "Jugador Gamma1", "goals": 1}   # su autogol no cuenta
    assert clubs["epsilon-fc"]["red"] == 1 and clubs["alfa-fc"]["players_used"] == 3


def test_clubs_route_answers_and_an_unknown_season_is_404(client) -> None:
    assert client.get(f"{BASE}/clubes").status_code == 200
    assert client.get("/v1/competiciones/liga-2/2030/clubes").status_code == 404
    assert client.get("/v1/competiciones/liga-4/2025/clubes").status_code == 422


# ---------------------------------------------------------------- Jugadores: cifras


def test_the_list_has_the_same_figures_as_the_tournament_stats_frame(release) -> None:
    body = players_view(release, "liga-2", 2025, limite=100)
    frame = competition_frames(release, "liga-2", 2025)["players"]
    on_pitch = frame[frame["matches"] > 0].set_index(["player_key", "club_key"])

    assert body["page"]["total"] == len(on_pitch) == len(body["players"])
    for player in body["players"]:
        row = on_pitch.loc[(player["key"], player["club"]["key"])]
        for field, column in (("matches", "matches"), ("starts", "starts"), ("minutes", "minutes"), ("goals", "goals"), ("own_goals", "own_goals"), ("yellow", "yellow"), ("red", "red")):
            assert player[field] == int(row[column]), (player["key"], field)
        assert player["name"] == row["name"] and player["matches"] > 0
    assert not any(p["key"] == "alfa4 jugador" for p in body["players"])   # nunca entró


def test_the_list_row_carries_shirt_rating_and_the_full_club(release) -> None:
    players = {(p["key"], p["club"]["key"]): p for p in _all(release)}
    alfa1 = players[("alfa1 jugador", "alfa-fc")]
    gamma1 = players[("gamma1 jugador", "gamma-fc")]

    assert set(alfa1) == {"key", "name", "club", "shirt", "photo", "matches", "starts", "minutes", "goals", "own_goals", "yellow", "red", "rating_avg", "rating_n"}
    assert set(alfa1["club"]) == {"key", "name", "color", "crest"} and alfa1["club"]["name"] == "Alfa FC"
    assert (alfa1["shirt"], alfa1["matches"], alfa1["minutes"], alfa1["goals"], alfa1["rating_avg"], alfa1["rating_n"]) == (1, 8, 720, 6, 12.0, 8)
    assert (gamma1["goals"], gamma1["own_goals"], gamma1["yellow"], gamma1["starts"], gamma1["minutes"]) == (1, 1, 1, 1, 120)
    assert (players[("gamma3 jugador", "gamma-fc")]["rating_avg"], players[("gamma3 jugador", "gamma-fc")]["rating_n"]) == (None, 0)
    assert (players[("gamma2 jugador", "gamma-fc")]["rating_avg"], players[("gamma2 jugador", "gamma-fc")]["rating_n"]) == (13.0, 1)


def test_the_shirt_is_the_most_used_and_on_a_tie_the_most_recent(release) -> None:
    players = {(p["key"], p["club"]["key"]): p for p in _all(release)}

    assert players[("alfa2 jugador", "alfa-fc")]["shirt"] == 7   # 4 con el 2 y 4 con el 7: el último partido lo jugó con el 7
    assert players[("alfa3 jugador", "alfa-fc")]["shirt"] == 3   # 5 con el 3 y 3 con el 8


# ---------------------------------------------------------------- Jugadores: orden y paginación


def _expected(players: list[dict], field: str, descending: bool) -> list[tuple]:
    ties = sorted(players, key=lambda p: (_fold(p["name"]), p["club"]["key"], p["key"]))
    present = sorted((p for p in ties if p[field] is not None), key=lambda p: p[field], reverse=descending)
    return [(p["key"], p["club"]["key"]) for p in present + [p for p in ties if p[field] is None]]


@pytest.mark.parametrize("orden,field", [
    ("minutos", "minutes"), ("partidos", "matches"), ("titularidades", "starts"), ("goles", "goals"), ("amarillas", "yellow"), ("rojas", "red"), ("nota", "rating_avg"),
])
@pytest.mark.parametrize("direction", ["asc", "desc"])
def test_each_order_sorts_by_its_figure_then_name_then_club(release, orden: str, field: str, direction: str) -> None:
    players = _all(release, orden=orden, dir=direction)
    assert [(p["key"], p["club"]["key"]) for p in players] == _expected(players, field, direction == "desc")


def test_the_default_order_is_minutes_descending_and_name_ascending(release) -> None:
    body = players_view(release, "liga-2", 2025)
    assert (body["filters"]["orden"], body["filters"]["dir"]) == ("minutos", "desc")
    minutes = [p["minutes"] for p in body["players"]]
    assert minutes == sorted(minutes, reverse=True)

    by_name = players_view(release, "liga-2", 2025, orden="nombre", limite=100)
    assert by_name["filters"]["dir"] == "asc"
    folded = [_fold(p["name"]) for p in by_name["players"]]
    assert folded == sorted(folded)
    backwards = [_fold(p["name"]) for p in _all(release, orden="nombre", dir="desc")]
    assert backwards == sorted(backwards, reverse=True)


def test_rating_puts_the_missing_ones_last_in_both_directions(release) -> None:
    for direction in ("asc", "desc"):
        players = _all(release, orden="nota", dir=direction)
        ratings = [p["rating_avg"] for p in players]
        missing = [i for i, value in enumerate(ratings) if value is None]
        assert missing and missing == list(range(len(ratings) - len(missing), len(ratings))), direction
        known = [value for value in ratings if value is not None]
        assert known == sorted(known, reverse=direction == "desc")


def test_ties_break_by_name_then_club_then_key_whatever_the_input_order() -> None:
    from gronestats.api.competition_players import _sorted

    rows = [  # mismo nombre y mismos goles: decide el club (aunque la clave del jugador diga lo contrario) y, en el mismo club, la clave
        {"key": "b", "_fold": "ana", "_club": "x-fc", "goals": 2}, {"key": "a", "_fold": "ana", "_club": "y-fc", "goals": 2},
        {"key": "c", "_fold": "ana", "_club": "x-fc", "goals": 2}, {"key": "z", "_fold": "bea", "_club": "a-fc", "goals": 2}, {"key": "n", "_fold": "abel", "_club": "z-fc", "goals": None},
    ]
    for direction in (True, False):
        assert [r["key"] for r in _sorted(list(reversed(rows)), "goals", direction)] == ["b", "c", "a", "z", "n"]


def test_pages_are_stable_and_add_up_to_the_whole_list(release) -> None:
    whole = [(p["key"], p["club"]["key"]) for p in _all(release, orden="goles")]
    pages, page = [], 1
    while True:
        body = players_view(release, "liga-2", 2025, orden="goles", pagina=page, limite=4)
        assert body["page"] == {"page": page, "limit": 4, "total": len(whole), "pages": -(-len(whole) // 4)}
        if not body["players"]:
            break
        pages += [(p["key"], p["club"]["key"]) for p in body["players"]]
        page += 1
    assert pages == whole and page == body["page"]["pages"] + 1   # la página siguiente a la última viene vacía, no es un error
    again = players_view(release, "liga-2", 2025, orden="goles", pagina=2, limite=4)["players"]
    assert [(p["key"], p["club"]["key"]) for p in again] == whole[4:8]


# ---------------------------------------------------------------- Jugadores: filtros


def test_q_searches_inside_the_name_without_accents_or_case(release) -> None:
    body = players_view(release, "liga-2", 2025, q="  ÉPSILON1 ")
    assert [p["key"] for p in body["players"]] == ["epsilon1 jugador"] and body["page"]["total"] == 1 and body["filters"]["q"] == "ÉPSILON1"
    assert {p["club"]["key"] for p in _all(release, q="epsilon")} == {"epsilon-fc"}
    assert players_view(release, "liga-2", 2025, q="nadie")["page"] == {"page": 1, "limit": 50, "total": 0, "pages": 1}


def test_club_and_minimum_minutes_filter_and_total_counts_after_filtering(release) -> None:
    alfa = players_view(release, "liga-2", 2025, club="alfa-fc", limite=100)
    assert {p["club"]["key"] for p in alfa["players"]} == {"alfa-fc"} and alfa["page"]["total"] == 3 and alfa["filters"]["club"] == "alfa-fc"

    everyone = _all(release)
    floor = players_view(release, "liga-2", 2025, min_minutos=450, limite=100)
    assert floor["page"]["total"] == sum(1 for p in everyone if (p["minutes"] or 0) >= 450) == len(floor["players"])
    assert all(p["minutes"] >= 450 for p in floor["players"]) and floor["page"]["total"] < len(everyone)

    combined = players_view(release, "liga-2", 2025, club="alfa-fc", min_minutos=200, q="jugador", limite=1)
    assert combined["page"]["total"] == 2 and combined["page"]["pages"] == 2 and len(combined["players"]) == 1


def test_the_selector_lists_the_season_clubs_by_name_and_notes_name_no_source(release) -> None:
    body = players_view(release, "liga-2", 2025)
    names = [c["name"] for c in body["clubs"]]
    assert names == sorted(names, key=_fold) and set(body["clubs"][0]) == {"key", "name"} and "Delta FC" in names
    text = " ".join(body["notes"]).lower()
    assert "minutos estimados" in text and "pareja jugador-club" in text and not any(source in text for source in SOURCES)


@pytest.mark.parametrize("kwargs", [
    {"q": "x" * 41}, {"orden": "edad"}, {"orden": "MINUTOS"}, {"dir": "abajo"}, {"min_minutos": -1}, {"min_minutos": 5001}, {"pagina": 0}, {"limite": 0}, {"limite": 101},
])
def test_out_of_range_or_unknown_values_are_invalid_never_fixed(release, kwargs: dict) -> None:
    with pytest.raises(Invalid):
        players_view(release, "liga-2", 2025, **kwargs)


def test_the_extremes_of_each_range_are_accepted(release) -> None:
    body = players_view(release, "liga-2", 2025, q="x" * 40, min_minutos=5000, pagina=1, limite=1)
    assert body["page"]["total"] == 0
    assert players_view(release, "liga-2", 2025, min_minutos=0, limite=100)["page"]["limit"] == 100


def test_an_unknown_club_or_season_is_404(release) -> None:
    with pytest.raises(NotFound):
        players_view(release, "liga-2", 2025, club="pegaso-fc")   # juega Liga 3
    with pytest.raises(NotFound):
        players_view(release, "liga-2", 2030)


@pytest.mark.parametrize("query,status", [
    ("", 200), ("?orden=nota&dir=asc", 200), ("?dir=arriba", 422), ("?orden=x", 422), ("?min_minutos=5001", 422), ("?pagina=0", 422), ("?limite=101", 422),
    ("?pagina=abc", 422), ("?q=" + "y" * 41, 422), ("?club=no-existe", 404),
])
def test_the_list_route_maps_each_error(client, query: str, status: int) -> None:
    assert client.get(f"{BASE}/jugadores{query}").status_code == status


def test_the_list_route_reads_dir_and_every_filter(client) -> None:
    body = client.get(f"{BASE}/jugadores", params={"orden": "nombre", "dir": "desc", "club": "alfa-fc", "min_minutos": 90, "q": "jug", "pagina": 1, "limite": 2}).json()
    assert body["filters"] == {"q": "jug", "club": "alfa-fc", "orden": "nombre", "dir": "desc", "min_minutos": 90}
    assert body["page"] == {"page": 1, "limit": 2, "total": 3, "pages": 2}
    assert [p["name"] for p in body["players"]] == ["Jugador Alfa3", "Jugador Alfa2"]


# ---------------------------------------------------------------- Ficha


def test_the_card_has_goal_own_goal_card_and_bench_entry(release) -> None:
    body = player_view(release, "liga-2", 2025, "gamma-fc", "gamma1 jugador")
    summary = body["summary"]

    assert body["player"] == {"key": "gamma1 jugador", "name": "Jugador Gamma1"} and body["club"]["key"] == "gamma-fc" and body["shirt"] == 1
    assert {k: summary[k] for k in ("matches", "starts", "minutes", "goals", "own_goals", "yellow", "red")} == {
        "matches": 2, "starts": 1, "minutes": 120, "goals": 1, "own_goals": 1, "yellow": 1, "red": 0}
    assert (summary["points_on"], summary["ppm"]) == (0, 0.0)   # perdió los dos
    first, second = body["matches"]
    assert [m["date"] for m in body["matches"]] == sorted(m["date"] for m in body["matches"])
    assert (first["condition"], first["rival"]["key"], first["gf"], first["gc"], first["result"], first["starter"], first["minutes"]) == ("visita", "alfa-fc", 0, 1, "P", True, 90)
    assert first["goals"] == [{"minute": 15, "own_goal": True}] and first["cards"] == [{"kind": "amarilla", "minute": 50}]
    assert (second["starter"], second["minute_in"], second["minute_out"], second["minutes"], second["result"]) == (False, 60, None, 30, "P")
    assert second["goals"] == [{"minute": 15, "own_goal": False}] and second["cards"] == []
    assert sum(1 for m in body["matches"] for g in m["goals"] if not g["own_goal"]) == summary["goals"]
    assert set(first) == {"slug", "date", "phase", "group", "condition", "rival", "gf", "gc", "result", "walkover", "starter", "minutes", "minute_in", "minute_out", "rating", "goals", "cards"}


def test_the_card_rows_show_the_played_score_like_club_view(release) -> None:
    body = player_view(release, "liga-2", 2025, "alfa-fc", "alfa1 jugador")
    club = {row["slug"]: row for row in competitions.club_view(release, "liga-2", 2025, "alfa-fc")["matches"]}

    assert len(body["matches"]) == body["summary"]["matches"] == 8
    for row in body["matches"]:
        assert {k: row[k] for k in ("date", "phase", "group", "condition", "rival", "gf", "gc", "result", "walkover")} == {
            k: club[row["slug"]][k] for k in ("date", "phase", "group", "condition", "rival", "gf", "gc", "result", "walkover")}


def test_other_seasons_and_the_same_name_in_another_club(release) -> None:
    body = player_view(release, "liga-2", 2025, "alfa-fc", "alfa1 jugador")

    assert [(s["season"], s["current"], s["matches"], s["minutes"]) for s in body["seasons"]] == [(2024, False, 1, 90), (2025, True, 8, 720)]
    assert body["seasons"][0]["rating_avg"] == 14.0 and set(body["seasons"][0]) == {"season", "current", "matches", "starts", "minutes", "goals", "yellow", "red", "rating_avg", "rating_n"}
    assert [(s["club"]["key"], s["season"], s["matches"], s["minutes"]) for s in body["same_name"]] == [("beta-fc", 2024, 1, 90)]
    assert any("homónimos" in note for note in body["notes"])

    older = player_view(release, "liga-2", 2024, "alfa-fc", "alfa1 jugador")
    assert [(s["season"], s["current"]) for s in older["seasons"]] == [(2024, True), (2025, False)] and older["matches"][0]["slug"].startswith("2024-06-01")

    alone = player_view(release, "liga-2", 2025, "alfa-fc", "alfa2 jugador")
    assert alone["same_name"] == [] and not any("homónimos" in note for note in alone["notes"])


@pytest.mark.parametrize("club,key", [("alfa-fc", "alfa4 jugador"), ("alfa-fc", "gamma1 jugador"), ("no-existe", "alfa1 jugador"), ("beta-fc", "alfa1 jugador")])
def test_a_pair_that_did_not_play_that_season_is_404(release, club: str, key: str) -> None:
    with pytest.raises(NotFound):
        player_view(release, "liga-2", 2025, club, key)


def test_the_card_route_decodes_the_key_with_spaces_and_says_no_source(client) -> None:
    response = client.get(f"{BASE}/jugadores/gamma-fc/gamma1%20jugador")
    assert response.status_code == 200 and response.json()["player"]["key"] == "gamma1 jugador"
    texts = " ".join(response.json()["notes"]).lower()
    assert not any(source in texts for source in SOURCES)
    assert client.get(f"{BASE}/jugadores/gamma-fc/nadie%20jugador").status_code == 404
    assert client.get("/v1/competiciones/liga-2/2030/jugadores/gamma-fc/gamma1%20jugador").status_code == 404


def test_no_text_of_the_three_routes_names_a_source(client) -> None:
    for url in (f"{BASE}/clubes", f"{BASE}/jugadores?limite=100", f"{BASE}/jugadores/gamma-fc/gamma1%20jugador", f"{BASE}/jugadores/alfa-fc/alfa1%20jugador",
                f"{BASE}/jugadores?club=no-existe", f"{BASE}/jugadores?orden=x", f"{BASE}/jugadores/alfa-fc/nadie"):
        response = client.get(url)
        text = response.text.lower()
        assert not any(source in text for source in SOURCES), url
        if response.status_code == 200:
            assert response.json()["nota_escala"] == "nota de la ficha (0-20)"


def test_the_club_squad_does_not_count_a_walkover_that_was_not_played(tmp_path) -> None:
    """Un walkover con lista pero sin marcador de cancha no se jugó: ni la plantilla del club ni la lista de jugadores le suman partidos, titularidades ni minutos."""
    path = write_competitions_bundle(tmp_path / "competiciones")
    before = {row["player_key"]: row["matches"] for row in competitions.club_view(CompetitionRelease(path), "liga-2", 2025, "alfa-fc")["squad"]}
    matches = pd.read_parquet(path / "matches.parquet")
    matches.loc[matches["match_id"] == ALFA_MATCHES[0], "walkover"] = True
    matches.loc[matches["match_id"] == ALFA_MATCHES[0], ["field_home_score", "field_away_score"]] = float("nan")
    matches.to_parquet(path / "matches.parquet", index=False)
    release = CompetitionRelease(path)

    squad = {row["player_key"]: row for row in competitions.club_view(release, "liga-2", 2025, "alfa-fc")["squad"]}
    listed = {row["key"]: row for row in players_view(release, "liga-2", 2025, club="alfa-fc", limite=100)["players"]}

    assert squad["alfa1 jugador"]["matches"] == before["alfa1 jugador"] - 1   # jugó los ocho partidos con hoja y uno ya no se jugó
    for key, row in squad.items():
        assert {field: row[field] for field in ("matches", "starts", "minutes", "goals", "yellow", "red")} == {field: listed[key][field] for field in ("matches", "starts", "minutes", "goals", "yellow", "red")}, key


def test_the_card_says_when_the_summary_counts_a_goal_that_is_not_in_the_match_list(tmp_path) -> None:
    """Un gol de alguien que en ese partido no figura en la alineación suma al resumen pero no sale en «Partido a partido»: la ficha lo dice en vez de dejar cifras que no cuadran."""
    path = write_competitions_bundle(tmp_path / "competiciones")
    before = player_view(CompetitionRelease(path), "liga-2", 2025, "alfa-fc", "alfa3 jugador")
    assert not any("no aparecen" in note for note in before["notes"])
    matches, lineups = pd.read_parquet(path / "matches.parquet"), pd.read_parquet(path / "lineups.parquet")
    played_by_him = set(lineups.loc[(lineups["player_key"] == "alfa3 jugador") & lineups["played"].fillna(False), "match_id"])
    other = matches[(matches["liga"] == "liga-2") & (matches["season"] == 2025) & matches["home_score"].notna() & ~matches["walkover"].fillna(False).astype(bool) & ~matches["match_id"].isin(played_by_him)].iloc[0]
    goals = pd.read_parquet(path / "goals.parquet")
    row = pd.DataFrame([{"match_id": int(other["match_id"]), "seq": 99, "club_key": other["home_key"], "scorer_club_key": "alfa-fc", "player_key": "alfa3 jugador", "player": "Jugador Alfa3", "minute": 10, "own_goal": False}])
    pd.concat([goals, row.astype(goals.dtypes.to_dict())], ignore_index=True).to_parquet(path / "goals.parquet", index=False)

    after = player_view(CompetitionRelease(path), "liga-2", 2025, "alfa-fc", "alfa3 jugador")

    assert after["summary"]["goals"] == before["summary"]["goals"] + 1
    assert sum(1 for m in after["matches"] for g in m["goals"] if not g["own_goal"]) == before["summary"]["goals"]   # el detalle sigue igual
    assert any("1 gol " in note and "no aparece " in note for note in after["notes"]), after["notes"]   # uno solo: «que no aparece»


def _bundle_with(tmp_path, **frames):
    """Un paquete sintético nuevo con las tablas indicadas reemplazadas (cada función recibe la tabla y devuelve la nueva)."""
    path = write_competitions_bundle(tmp_path / "competiciones")
    for name, change in frames.items():
        table = pd.read_parquet(path / f"{name}.parquet")
        change(table).to_parquet(path / f"{name}.parquet", index=False)
    return path


def _card(match_id, club, key, name, kind, minute=70, seq=98):
    return {"match_id": match_id, "seq": seq, "club_key": club, "player_key": key, "player": name, "kind": kind, "minute": minute}


def _unplayed_by(path, key):
    """Un partido jugado de Liga 2 2025 en que ``key`` no figura en la alineación."""
    matches, lineups = pd.read_parquet(path / "matches.parquet"), pd.read_parquet(path / "lineups.parquet")
    mine = set(lineups.loc[(lineups["player_key"] == key) & lineups["played"].fillna(False), "match_id"])
    return int(matches[(matches["liga"] == "liga-2") & (matches["season"] == 2025) & matches["home_score"].notna() & ~matches["walkover"].fillna(False).astype(bool) & ~matches["match_id"].isin(mine)].iloc[0]["match_id"])


def test_the_unlisted_note_counts_cards_too_and_agrees_in_number(tmp_path) -> None:
    path = write_competitions_bundle(tmp_path / "competiciones")
    other = _unplayed_by(path, "alfa3 jugador")
    cards = pd.read_parquet(path / "cards.parquet")
    extra = pd.DataFrame([_card(other, "alfa-fc", "alfa3 jugador", "Jugador Alfa3", "amarilla"), _card(other, "alfa-fc", "alfa3 jugador", "Jugador Alfa3", "roja", 80, 99)])
    pd.concat([cards, extra.astype(cards.dtypes.to_dict())], ignore_index=True).to_parquet(path / "cards.parquet", index=False)

    both = player_view(CompetitionRelease(path), "liga-2", 2025, "alfa-fc", "alfa3 jugador")["notes"]
    assert any("1 amarilla y 1 roja" in note and "no aparecen" in note for note in both), both   # dos cifras distintas: plural

    only = pd.concat([cards, extra.iloc[[0]].astype(cards.dtypes.to_dict())], ignore_index=True)
    only.to_parquet(path / "cards.parquet", index=False)
    one = player_view(CompetitionRelease(path), "liga-2", 2025, "alfa-fc", "alfa3 jugador")["notes"]
    assert any("1 amarilla " in note and "no aparece " in note and "roja" not in note for note in one), one   # una sola: singular, y las tarjetas cuentan


def test_a_search_made_only_of_symbols_matches_nobody_and_the_page_number_has_a_ceiling(release) -> None:
    for query in ("😀", "¿", "´", "--"):
        view = players_view(release, "liga-2", 2025, q=query)
        assert view["page"]["total"] == 0 and view["players"] == [] and view["filters"]["q"] == query, query
    assert players_view(release, "liga-2", 2025, pagina=100000)["players"] == []
    with pytest.raises(Invalid):
        players_view(release, "liga-2", 2025, pagina=100001)


def test_the_card_matches_come_by_date_whatever_the_order_in_the_table(tmp_path) -> None:
    path = _bundle_with(tmp_path, lineups=lambda table: table.iloc[::-1].reset_index(drop=True), matches=lambda table: table.iloc[::-1].reset_index(drop=True))
    dates = [m["date"] for m in player_view(CompetitionRelease(path), "liga-2", 2025, "alfa-fc", "alfa1 jugador")["matches"]]
    assert len(dates) == len(ALFA_MATCHES) and dates == sorted(dates)


def test_the_card_shows_the_played_score_even_when_a_resolution_changed_the_table_score(tmp_path) -> None:
    """El walkover del paquete se jugó 1-1 y la resolución lo dejó 0-3: la ficha de quien jugó muestra lo jugado (1-1, empate), no el 0-3 oficial."""
    path = write_competitions_bundle(tmp_path / "competiciones")
    walkover = pd.read_parquet(path / "matches.parquet").query("slug == '2025-05-10-gamma-fc-beta-fc'").iloc[0]
    lineups = pd.read_parquet(path / "lineups.parquet")
    row = pd.DataFrame([{"match_id": int(walkover["match_id"]), "club_key": "gamma-fc", "player_key": "gamma1 jugador", "player": "Jugador Gamma1", "shirt": 1, "starter": True, "played": True,
                         "minute_in": None, "minute_out": None, "minutes": 90, "rating": 12.0, "seq": 0}]).astype(lineups.dtypes.to_dict())
    pd.concat([lineups, row], ignore_index=True).to_parquet(path / "lineups.parquet", index=False)

    played = {m["slug"]: m for m in player_view(CompetitionRelease(path), "liga-2", 2025, "gamma-fc", "gamma1 jugador")["matches"]}[walkover["slug"]]

    assert (played["gf"], played["gc"], played["result"], played["walkover"]) == (1, 1, "E", True)


def test_the_same_name_list_is_capped(monkeypatch, release) -> None:
    from gronestats.api import competition_players as module

    assert len(player_view(release, "liga-2", 2025, "alfa-fc", "alfa1 jugador")["same_name"]) == 1
    monkeypatch.setattr(module, "SAME_NAME_MAX", 0)
    assert player_view(release, "liga-2", 2025, "alfa-fc", "alfa1 jugador")["same_name"] == []


def test_a_club_whose_only_goals_are_own_goals_has_no_top_scorer(tmp_path) -> None:
    base = write_competitions_bundle(tmp_path / "base")
    assert {c["club"]["key"]: c["top_scorer"] for c in clubs_view(CompetitionRelease(base), "liga-2", 2025)["clubs"]}["beta-fc"] is not None   # antes sí tenía goleador
    flip = lambda goals: goals.assign(own_goal=goals["own_goal"].astype(bool) | (goals["scorer_club_key"] == "beta-fc"))   # noqa: E731 - todos sus goles pasan a ser autogoles
    path = _bundle_with(tmp_path / "flip", goals=flip)
    assert {c["club"]["key"]: c["top_scorer"] for c in clubs_view(CompetitionRelease(path), "liga-2", 2025)["clubs"]}["beta-fc"] is None


def test_the_top_scorer_tie_goes_to_whoever_scored_in_fewer_matches(tmp_path) -> None:
    """Con los mismos goles gana quien los marcó en menos partidos (dos goles en uno que uno y uno), como en la tabla de goleadores."""
    path = write_competitions_bundle(tmp_path / "competiciones")
    matches, goals, lineups = (pd.read_parquet(path / f"{name}.parquet") for name in ("matches", "goals", "lineups"))
    beta = matches[(matches["liga"] == "liga-2") & (matches["season"] == 2025) & ((matches["home_key"] == "beta-fc") | (matches["away_key"] == "beta-fc")) & matches["home_score"].notna()]
    first, second = (int(value) for value in beta["match_id"].iloc[:2])
    one, two = (str(value) for value in lineups.loc[lineups["club_key"] == "beta-fc", "player_key"].drop_duplicates().iloc[:2])   # «one» marca dos en un partido; «two», uno en cada uno
    rows = pd.DataFrame([
        {"match_id": first, "seq": 90, "club_key": "beta-fc", "scorer_club_key": "beta-fc", "player_key": one, "player": one, "minute": 10, "own_goal": False},
        {"match_id": first, "seq": 91, "club_key": "beta-fc", "scorer_club_key": "beta-fc", "player_key": one, "player": one, "minute": 20, "own_goal": False},
        {"match_id": first, "seq": 92, "club_key": "beta-fc", "scorer_club_key": "beta-fc", "player_key": two, "player": two, "minute": 30, "own_goal": False},
        {"match_id": second, "seq": 93, "club_key": "beta-fc", "scorer_club_key": "beta-fc", "player_key": two, "player": two, "minute": 40, "own_goal": False},
    ]).astype(goals.dtypes.to_dict())
    pd.concat([goals[goals["scorer_club_key"] != "beta-fc"], rows], ignore_index=True).to_parquet(path / "goals.parquet", index=False)

    top = {c["club"]["key"]: c["top_scorer"] for c in clubs_view(CompetitionRelease(path), "liga-2", 2025)["clubs"]}["beta-fc"]

    assert top["goals"] == 2 and top["player_key"] == one


def test_a_match_without_a_score_does_not_count_in_the_club_record(tmp_path) -> None:
    path = write_competitions_bundle(tmp_path / "competiciones")
    before = {c["club"]["key"]: c["record"]["pj"] for c in clubs_view(CompetitionRelease(path), "liga-2", 2025)["clubs"]}
    matches = pd.read_parquet(path / "matches.parquet")
    pending = matches["match_id"] == ALFA_MATCHES[0]
    home, away = (matches.loc[pending, column].iloc[0] for column in ("home_key", "away_key"))
    matches.loc[pending, ["home_score", "away_score", "field_home_score", "field_away_score"]] = float("nan")
    matches.to_parquet(path / "matches.parquet", index=False)
    release = CompetitionRelease(path)

    clubs = {c["club"]["key"]: c for c in clubs_view(release, "liga-2", 2025)["clubs"]}

    assert clubs[home]["record"]["pj"] == before[home] - 1 and clubs[away]["record"]["pj"] == before[away] - 1
    for key, club in clubs.items():
        assert club["record"] == competitions.club_view(release, "liga-2", 2025, key)["record"], key


# ---------------------------------------------------------------- Fotos (esquema 1.7.0: tabla player_ids)

PLAYERS = "/assets/players/"


def _ids_rows(*items: tuple[str, int, str, str, int, str]) -> pd.DataFrame:
    """(liga, temporada, club, jugador, id, confianza) como la tabla `player_ids`, con sus tipos."""
    columns = list(COLUMN_TYPES["player_ids"])
    return pd.DataFrame(list(items), columns=columns).astype(COLUMN_TYPES["player_ids"])


def _photo_world(tmp_path: Path, ids: pd.DataFrame | None, files: tuple[str, ...] = ()) -> tuple[CompetitionRelease, Path]:
    """Un release con la tabla de ids dada (o sin la tabla, como un 1.6.0) y una carpeta de imágenes con esos archivos de jugador."""
    path = write_competitions_bundle(tmp_path / "competiciones", schema_version="1.7.0" if ids is not None else "1.6.0")
    images = tmp_path / "images"
    (images / "players").mkdir(parents=True)
    for name in files:
        (images / "players" / name).write_bytes(b"x")
    for folder in (path, path.parent.parent / "current"):
        if ids is not None:
            ids.to_parquet(folder / "player_ids.parquet", index=False)
        else:
            (folder / "player_ids.parquet").unlink()
    return CompetitionRelease(path, images_dir=images), images


def _players(release, season: int = 2025, liga: str = "liga-2") -> dict[tuple[str, str], dict]:
    return {(p["key"], p["club"]["key"]): p for p in players_view(release, liga, season, limite=100)["players"]}


def test_a_high_confidence_id_with_its_file_gives_the_photo_url_in_the_list_and_the_card(tmp_path) -> None:
    ids = _ids_rows(
        ("liga-2", 2025, "alfa-fc", "alfa1 jugador", 501, "alta"), ("liga-2", 2025, "beta-fc", "beta1 jugador", 502, "alta"),
        ("liga-2", 2025, "gamma-fc", "gamma1 jugador", 503, "alta"), ("liga-2", 2025, "alfa-fc", "alfa2 jugador", 504, "alta"),
    )
    release, _ = _photo_world(tmp_path, ids, ("501.jpg", "502.png", "503.webp", "504.jpeg"))
    players = _players(release)

    expected = {("alfa-fc", "alfa1 jugador"): "501.jpg", ("beta-fc", "beta1 jugador"): "502.png", ("gamma-fc", "gamma1 jugador"): "503.webp", ("alfa-fc", "alfa2 jugador"): "504.jpeg"}
    for (club, key), name in expected.items():
        assert players[(key, club)]["photo"] == PLAYERS + name
        assert player_view(release, "liga-2", 2025, club, key)["photo"] == PLAYERS + name
    assert players[("alfa3 jugador", "alfa-fc")]["photo"] is None   # sin fila de id: sin foto


def test_a_medium_confidence_id_never_shows_even_with_its_file(tmp_path) -> None:
    release, _ = _photo_world(tmp_path, _ids_rows(("liga-2", 2025, "alfa-fc", "alfa1 jugador", 501, "media")), ("501.jpg",))
    assert _players(release)[("alfa1 jugador", "alfa-fc")]["photo"] is None
    assert player_view(release, "liga-2", 2025, "alfa-fc", "alfa1 jugador")["photo"] is None


def test_a_high_confidence_id_without_its_file_is_null_never_a_url_to_a_missing_file(tmp_path) -> None:
    release, _ = _photo_world(tmp_path, _ids_rows(("liga-2", 2025, "alfa-fc", "alfa1 jugador", 501, "alta"), ("liga-2", 2025, "beta-fc", "beta1 jugador", 502, "alta")), ("502.png", "9999.png"))
    players = _players(release)
    assert players[("alfa1 jugador", "alfa-fc")]["photo"] is None and players[("beta1 jugador", "beta-fc")]["photo"] == PLAYERS + "502.png"
    assert player_view(release, "liga-2", 2025, "alfa-fc", "alfa1 jugador")["photo"] is None


def test_every_photo_the_api_gives_points_to_a_file_that_exists(tmp_path) -> None:
    ids = _ids_rows(*(("liga-2", 2025, club, f"{club.split('-')[0]}{n} jugador", 600 + 10 * i + n, "alta") for i, club in enumerate(("alfa-fc", "beta-fc", "gamma-fc")) for n in (1, 2, 3)))
    release, images = _photo_world(tmp_path, ids, ("601.png", "611.jpg", "612.webp", "621.png"))   # solo cuatro de los nueve ids tienen archivo
    shown = [p["photo"] for p in players_view(release, "liga-2", 2025, limite=100)["players"] if p["photo"]]
    assert len(shown) == 4 and all((images / "players" / url.removeprefix(PLAYERS)).is_file() for url in shown)


def test_the_list_and_the_card_give_the_same_photo_for_every_player(tmp_path) -> None:
    ids = _ids_rows(*(("liga-2", 2025, club, f"{club.split('-')[0]}{n} jugador", 700 + 10 * i + n, "alta") for i, club in enumerate(("alfa-fc", "beta-fc", "gamma-fc")) for n in (1, 2)))
    release, _ = _photo_world(tmp_path, ids, tuple(f"{700 + 10 * i + n}.png" for i in range(3) for n in (1, 2)))
    players = players_view(release, "liga-2", 2025, limite=100)["players"]
    assert sum(1 for p in players if p["photo"]) == 6
    for p in players:
        assert player_view(release, "liga-2", 2025, p["club"]["key"], p["key"])["photo"] == p["photo"], p["key"]


def test_the_photo_field_is_always_there_and_null_when_there_is_none(tmp_path) -> None:
    release, _ = _photo_world(tmp_path, _ids_rows())
    players = players_view(release, "liga-2", 2025, limite=100)["players"]
    card = player_view(release, "liga-2", 2025, "alfa-fc", "alfa1 jugador")
    assert players and all("photo" in p and p["photo"] is None for p in players)
    assert "photo" in card and card["photo"] is None


def test_a_release_without_the_ids_table_still_opens_and_serves_everything_with_null_photos(tmp_path) -> None:
    """Un release 1.6.0 (como el borrador publicado antes de las fotos) no trae `player_ids.parquet`: se abre igual y todas las fotos van en null."""
    release, images = _photo_world(tmp_path, None, ("501.png",))
    assert not (release.path / "player_ids.parquet").exists() and "player_ids" not in release.optional
    assert check_release(release.path) == []
    assert all(p["photo"] is None for p in _players(release).values()) and player_view(release, "liga-2", 2025, "alfa-fc", "alfa1 jugador")["photo"] is None
    store = CompetitionStore(release.path.parent.parent, images_dir=images)
    assert store.release is not None and store.error is None and store.release.photo_of("liga-2", 2025, "alfa-fc", "alfa1 jugador") is None
    app = FastAPI()
    app.include_router(competitions.router(store))
    client = TestClient(app)
    assert client.get(f"{BASE}/jugadores").status_code == 200 and client.get(f"{BASE}/jugadores/alfa-fc/alfa1%20jugador").json()["photo"] is None


def test_a_release_with_the_table_but_a_broken_one_is_still_rejected(tmp_path) -> None:
    """Optativa no es «no se mira»: si el archivo está, debe traer sus columnas y su clave única."""
    release, _ = _photo_world(tmp_path, _ids_rows(("liga-2", 2025, "alfa-fc", "alfa1 jugador", 501, "alta")))
    folder = release.path
    pd.read_parquet(folder / "player_ids.parquet").drop(columns=["confidence"]).to_parquet(folder / "player_ids.parquet", index=False)
    assert check_release(folder) == ["player_ids: faltan columnas ['confidence']"]
    row = _ids_rows(("liga-2", 2025, "alfa-fc", "alfa1 jugador", 501, "alta"))
    pd.concat([row, row]).to_parquet(folder / "player_ids.parquet", index=False)
    assert check_release(folder) == ["player_ids: hay filas que repiten la clave ['liga', 'season', 'club_key', 'player_key']"]


def test_liga_3_has_no_photos_until_it_has_ids_and_then_shows_them_like_liga_2(tmp_path) -> None:
    only_liga_2 = _ids_rows(("liga-2", 2025, "alfa-fc", "alfa1 jugador", 501, "alta"))
    release, _ = _photo_world(tmp_path / "a", only_liga_2, ("501.png",))
    liga_3 = _players(release, liga="liga-3")
    assert liga_3 and all(p["photo"] is None for p in liga_3.values())
    with_liga_3 = _ids_rows(("liga-2", 2025, "alfa-fc", "alfa1 jugador", 501, "alta"), ("liga-3", 2025, "pegaso-fc", "jugador pegaso1", 801, "alta"))
    release, _ = _photo_world(tmp_path / "b", with_liga_3, ("501.png", "801.png"))
    shown = {k: p["photo"] for k, p in _players(release, liga="liga-3").items() if p["photo"]}
    assert shown == {("jugador pegaso1", "pegaso-fc"): PLAYERS + "801.png"}


def test_the_photo_belongs_to_the_season_club_and_player_of_the_row(tmp_path) -> None:
    ids = _ids_rows(("liga-2", 2024, "alfa-fc", "alfa1 jugador", 501, "alta"), ("liga-2", 2025, "beta-fc", "alfa1 jugador", 502, "alta"), ("liga-2", 2025, "alfa-fc", "alfa2 jugador", 503, "alta"))
    release, _ = _photo_world(tmp_path, ids, ("501.png", "502.png", "503.png"))
    players = _players(release)
    assert players[("alfa1 jugador", "alfa-fc")]["photo"] is None            # el id es de la temporada 2024
    assert players[("alfa2 jugador", "alfa-fc")]["photo"] == PLAYERS + "503.png"
    assert release.photo_of("liga-2", 2024, "alfa-fc", "alfa1 jugador") == PLAYERS + "501.png"   # la vista sí sabe de 2024
    assert release.photo_of("liga-2", 2025, "beta-fc", "alfa1 jugador") == PLAYERS + "502.png" and release.photo_of("liga-2", 2025, "alfa-fc", "alfa1 jugador") is None
    assert release.photo_of("liga-3", 2025, "alfa-fc", "alfa2 jugador") is None and release.photo_of("liga-2", 2025, "alfa-fc", None) is None


def test_without_an_images_folder_or_without_players_in_it_every_photo_is_null(tmp_path) -> None:
    ids = _ids_rows(("liga-2", 2025, "alfa-fc", "alfa1 jugador", 501, "alta"))
    release, _ = _photo_world(tmp_path, ids, ())
    assert release.photo_of("liga-2", 2025, "alfa-fc", "alfa1 jugador") is None
    no_folder = CompetitionRelease(release.path)   # sin images_dir (la API de las pruebas viejas)
    assert no_folder.photo_of("liga-2", 2025, "alfa-fc", "alfa1 jugador") is None and all(p["photo"] is None for p in _players(no_folder).values())
    missing = CompetitionRelease(release.path, images_dir=tmp_path / "no-existe")
    assert missing.photo_of("liga-2", 2025, "alfa-fc", "alfa1 jugador") is None


def test_with_several_files_for_one_id_the_last_name_wins_like_liga_1(tmp_path) -> None:
    """Liga 1 (`web_bundle.build.build_players`) se queda con el ÚLTIMO archivo de la carpeta de cada id, que en Windows sale por orden de nombre: `.webp` sobre `.png` sobre `.jpg`. Aquí el orden es explícito
    (no depende del sistema) para que el mismo jugador muestre la misma foto en las dos ligas."""
    folder = tmp_path / "images" / "players"
    folder.mkdir(parents=True)
    for name in ("1.jpg", "1.png", "1.webp", "2.jpg", "2.png", "3.jpg", "3.jpeg", "4.png", "4.webp", "5.PNG", "5.jpg", "6.gif", "7.txt", "abc.png", "8.1.png", "².png", "٣.png"):   # «²» y «٣» pasan `isdigit()` y `int()` las rechaza: se ignoran
        (folder / name).write_bytes(b"x")
    (folder / "9.png").mkdir()   # una carpeta con nombre de archivo no es una foto

    assert player_photo_files(tmp_path / "images") == {1: "1.webp", 2: "2.png", 3: "3.jpg", 4: "4.webp", 5: "5.PNG"}   # 5: el orden no distingue mayúsculas (como NTFS)
    assert player_photo_files(None) == {} and player_photo_files(tmp_path / "no-existe") == {}


def test_the_selection_matches_what_liga_1_picks_in_this_folder(tmp_path) -> None:
    """Llama a `build_players` de verdad (con el Liga 1 sintético de las pruebas, cuyo jugador 11 ya trae `11.png`) y compara su `photo` con la elegida aquí: si Liga 1 cambia su regla, esto falla."""
    inputs = make_web_inputs(tmp_path)
    for name in ("11.jpg", "11.webp"):
        (inputs.images_dir / name).write_bytes(b"x")
    names = [path.name for path in inputs.images_dir.iterdir()]
    if names != sorted(names):
        pytest.skip("`iterdir()` no sale ordenado en este sistema: la regla de Liga 1 (el último de `iterdir()`) no es estable aquí")
    players = build_players(inputs.data_dir, SEASONS, inputs.images_dir)
    liga_1 = {int(row.player_id): row.photo for row in players.itertuples() if row.photo is not None}
    assert liga_1 == {11: "11.webp"}   # tres archivos para un id: el caso que importa
    assert player_photo_files(inputs.images_dir.parent) == liga_1


def test_photo_of_answers_from_memory_with_no_query_per_call(tmp_path) -> None:
    """La lista de Liga 3 tiene unas 1.100 filas: la foto de cada una sale de un diccionario armado al abrir el release, no de una consulta por fila."""
    release, _ = _photo_world(tmp_path, _ids_rows(("liga-2", 2025, "alfa-fc", "alfa1 jugador", 501, "alta")), ("501.png",))
    calls = []
    original = release.q
    release.q = lambda sql, params=(): calls.append(sql) or original(sql, params)
    try:
        for _ in range(1000):
            assert release.photo_of("liga-2", 2025, "alfa-fc", "alfa1 jugador") == PLAYERS + "501.png"
            assert release.photo_of("liga-2", 2025, "beta-fc", "nadie") is None
    finally:
        del release.q
    assert calls == []


def test_the_routes_carry_the_photo_and_name_no_source(tmp_path) -> None:
    release, images = _photo_world(tmp_path, _ids_rows(("liga-2", 2025, "alfa-fc", "alfa1 jugador", 501, "alta")), ("501.png",))
    app = FastAPI()
    app.include_router(competitions.router(CompetitionStore(release.path, images_dir=images)))
    client = TestClient(app)

    listed = client.get(f"{BASE}/jugadores?q=alfa1").json()["players"]
    assert [p["photo"] for p in listed] == [PLAYERS + "501.png"]
    card = client.get(f"{BASE}/jugadores/alfa-fc/alfa1%20jugador")
    assert card.json()["photo"] == PLAYERS + "501.png" and set(card.json()) >= {"shirt", "photo"}
    for url in (f"{BASE}/jugadores?limite=100", f"{BASE}/jugadores/alfa-fc/alfa1%20jugador"):
        assert not any(source in client.get(url).text.lower() for source in SOURCES), url
