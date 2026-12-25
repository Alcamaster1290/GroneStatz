"""Estadísticas de Torneo de jugadores y clubes (`gronestats/api/player_tables.py`): el motor de las tablas, los marcos de Liga 1 y de Liga 2/3 y las dos rutas.

Las reglas se prueban con marcos escritos a mano (cada cifra esperada se lee en el propio test); las rutas, sobre el mundo sintético de `test_api_competitions_keepers.py`
(Liga 1 construida con `build_web_bundle` y el paquete de competiciones con alineaciones a mano).
"""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from gronestats.api import competitions
from gronestats.api.app import create_app
from gronestats.api.competitions_store import CompetitionRelease
from gronestats.api.player_tables import (
    COMP_SECTIONS, LIGA1_SECTIONS, LIGA1_TIEBREAK, Spec, _fold, competition_club_frame, competition_player_frame, floor_minutes, floors_for, liga1_club_frame, liga1_player_frame,
    played_match_ids, rank_table, with_tie_note,
)
from gronestats.api.store import Release
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.web_inputs import PNG, SEASONS, make_web_inputs
from tests.test_api_competitions_keepers import _rows as keeper_rows
from tests.test_api_competitions_keepers import _write_world


def _frame(rows: list[dict]) -> pd.DataFrame:
    """Un marco de `rank_table` con jugadores inventados: `name`, `club` y las cifras; el resto de columnas que pide el motor se deriva."""
    frame = pd.DataFrame(rows)
    frame["player"] = [{"key": key, "name": name, "role": None, "age": None} for key, name in zip(frame["key"], frame["name"])]
    frame["club"] = [{"key": club, "name": club} for club in frame["club_key"]]
    frame["_fold"] = frame["name"].map(_fold)
    frame["_key"] = frame["key"]
    frame["_club_key"] = frame["club_key"]
    if "role" not in frame:
        frame["role"] = None
    return frame


def _summary(table: dict) -> list[tuple]:
    return [(row["rank"], row["order"], row["player"]["name"] if row["player"] else row["club"]["name"], row["value"]) for row in table["rows"]]


GOALS = Spec("goleadores", "Goleadores", "goals", "Goles", extras=(("minutes", "Min.", 0),))
RATE = Spec("goles_90", "Goles por 90", "goals_p90", "Goles por 90", "por 90", 2, floor="rate", tiebreak=(("minutes", False),))


# ---------------------------------------------------------------- el motor


def test_ties_share_the_rank_and_the_order_is_unique_and_breaks_by_fewer_minutes_then_name() -> None:
    frame = _frame([
        {"key": "a", "name": "Ana", "club_key": "x", "goals": 5, "minutes": 900},
        {"key": "b", "name": "Beto", "club_key": "x", "goals": 7, "minutes": 1000},
        {"key": "c", "name": "Carla", "club_key": "y", "goals": 5, "minutes": 800},   # empata con Ana y Dante: menos minutos, va primero
        {"key": "d", "name": "Dante", "club_key": "y", "goals": 5, "minutes": 900},   # mismos minutos que Ana: decide el nombre
        {"key": "e", "name": "Eva", "club_key": "z", "goals": 2, "minutes": 500},
    ])

    table = rank_table(GOALS, frame, 10, {})

    assert _summary(table) == [(1, 1, "Beto", 7), (2, 2, "Carla", 5), (2, 3, "Ana", 5), (2, 4, "Dante", 5), (5, 5, "Eva", 2)]
    assert table["rows"][1]["extras"] == {"minutes": 800}


def test_the_order_does_not_depend_on_the_input_order() -> None:
    rows = [{"key": k, "name": n, "club_key": "x", "goals": 3, "minutes": 270} for k, n in (("k1", "Zoe"), ("k2", "Ana"), ("k3", "Ángel"))]

    first = _summary(rank_table(GOALS, _frame(rows), 10, {}))
    second = _summary(rank_table(GOALS, _frame(list(reversed(rows))), 10, {}))

    assert first == second and [name for _, _, name, _ in first] == ["Ana", "Ángel", "Zoe"]


def test_the_limit_cuts_by_order_but_the_rank_counts_everyone_before() -> None:
    frame = _frame([{"key": str(i), "name": f"J{i}", "club_key": "x", "goals": goals, "minutes": 90} for i, goals in enumerate((9, 8, 8, 8, 1))])

    assert [(r, o) for r, o, _, _ in _summary(rank_table(GOALS, frame, 3, {}))] == [(1, 1), (2, 2), (2, 3)]


def test_a_count_table_leaves_out_zeros_and_players_without_data() -> None:
    frame = _frame([
        {"key": "a", "name": "Ana", "club_key": "x", "goals": 0, "minutes": 900},
        {"key": "b", "name": "Beto", "club_key": "x", "goals": None, "minutes": 900},
        {"key": "c", "name": "Carla", "club_key": "x", "goals": 1, "minutes": 900},
    ])

    assert [name for _, _, name, _ in _summary(rank_table(GOALS, frame, 10, {}))] == ["Carla"]


def test_a_rate_table_needs_the_published_minimum_and_publishes_it() -> None:
    frame = _frame([
        {"key": "a", "name": "Ana", "club_key": "x", "goals_p90": 1.5, "minutes": 899},    # la mejor tasa, pero un minuto por debajo del mínimo
        {"key": "b", "name": "Beto", "club_key": "x", "goals_p90": 0.5, "minutes": 900},
        {"key": "c", "name": "Carla", "club_key": "x", "goals_p90": None, "minutes": 3000},   # sin dato: nunca como 0
    ])

    table = rank_table(RATE, frame, 10, {"rate": 900})

    assert _summary(table) == [(1, 1, "Beto", 0.5)]
    assert table["min_required"] == {"minutes": 900, "label": "mín. 900 minutos"}
    assert rank_table(GOALS, _frame([{"key": "a", "name": "A", "club_key": "x", "goals": 1, "minutes": 1}]), 10, {"rate": 900})["min_required"] is None


def test_the_rank_uses_the_published_rounding() -> None:
    frame = _frame([
        {"key": "a", "name": "Ana", "club_key": "x", "goals_p90": 0.7706, "minutes": 2219},
        {"key": "b", "name": "Beto", "club_key": "x", "goals_p90": 0.7722, "minutes": 1049},
    ])

    assert _summary(rank_table(RATE, frame, 10, {"rate": 900})) == [(1, 1, "Ana", 0.77), (1, 2, "Beto", 0.77)]   # se ven iguales: comparten puesto; más minutos primero


def test_an_ascending_table_and_a_role_table() -> None:
    young = Spec("jovenes", "Más jóvenes", "age", "Edad", "años", 1, descending=False, positive=False, roles=("G",), tiebreak=(("minutes", False),))
    frame = _frame([
        {"key": "a", "name": "Ana", "club_key": "x", "age": 19.04, "minutes": 900, "role": "G"},
        {"key": "b", "name": "Beto", "club_key": "x", "age": 18.0, "minutes": 900, "role": "D"},
        {"key": "c", "name": "Carla", "club_key": "x", "age": 25.0, "minutes": 900, "role": "G"},
    ])

    table = rank_table(young, frame, 10, {})

    assert _summary(table) == [(1, 1, "Ana", 19.0), (2, 2, "Carla", 25.0)]
    assert table["metric"] == {"key": "age", "label": "Edad", "unit": "años", "decimals": 1, "higher_is_better": False}


def test_floor_minutes_is_a_share_of_the_typical_club_in_whole_matches() -> None:
    assert floor_minutes(pd.Series([34] * 18), 0.30) == 900
    assert floor_minutes(pd.Series([34] * 18), 0.15) == 450
    assert floor_minutes(pd.Series([10, 18, 18, 30]), 0.30) == 450   # mediana 18 → 5,4 partidos → 5
    assert floor_minutes(pd.Series([1, 2]), 0.30) == 90 and floor_minutes(pd.Series([], dtype=float), 0.30) == 90


def test_every_table_id_is_unique_and_values_are_json_numbers() -> None:
    for sections in (LIGA1_SECTIONS, COMP_SECTIONS):
        ids = [spec.id for _, _, specs in sections for spec in specs]
        assert len(ids) == len(set(ids))
    row = rank_table(GOALS, _frame([{"key": "a", "name": "A", "club_key": "x", "goals": 3.0, "minutes": 90.0}]), 10, {})["rows"][0]
    assert type(row["value"]) is int and type(row["extras"]["minutes"]) is int


# ---------------------------------------------------------------- Liga 1


def _season_players() -> pd.DataFrame:
    base = {column: 0.0 for column in ("xa", "key_passes", "passes", "passes_accurate", "duels_won", "duels_lost", "aerials_won", "aerials_lost", "saves", "goals_conceded",
                                       "minutes_detail", "minutes_shots", "goals_timed", "assists_timed", "xg", "shots")}
    rows = [
        {**base, "player_id": 1, "name": "Arquero Uno", "short_name": None, "photo": None, "team_id": 10, "role": "G", "age": 33.0, "matches": 10, "starts": 10, "minutes": 900,
         "goals": 0, "assists": 0, "saves": 30.0, "goals_conceded": 10.0, "minutes_detail": 900.0},
        {**base, "player_id": 2, "name": "Juvenil Dos", "short_name": "J. Dos", "photo": "2.png", "team_id": 10, "role": "F", "age": 19.5, "matches": 12, "starts": 4, "minutes": 500,
         "goals": 5, "assists": 1, "goals_timed": 5.0, "xg": 3.0},
        {**base, "player_id": 3, "name": "Volante Tres", "short_name": None, "photo": None, "team_id": 20, "role": "M", "age": None, "matches": 3, "starts": 0, "minutes": 60,
         "goals": 0, "assists": 0},
    ]
    return pd.DataFrame(rows)


def test_liga1_frame_derives_bench_actions_u21_and_rates_with_the_scouting_definition() -> None:
    keepers = pd.DataFrame({"player_id": [1], "clean_sheets": [4.0], "keeper_matches": [10]})
    cards = pd.DataFrame({"player_id": [2], "yellow": [3], "red": [1]})
    pens = pd.DataFrame({"player_id": [1], "pens_saved": [1], "pens_faced": [3]})

    frame = liga1_player_frame(_season_players(), keepers, cards, pens).set_index("player_id")

    assert frame.loc[2, "bench"] == 8 and frame.loc[2, "goal_actions"] == 6 and frame.loc[2, "u21_minutes"] == 500
    assert pd.isna(frame.loc[1, "u21_minutes"]) and pd.isna(frame.loc[3, "u21_minutes"])   # sin edad no es menor de 21
    assert frame.loc[2, "goals_p90"] == pytest.approx(0.9) and frame.loc[2, "finishing"] == 2
    assert frame.loc[1, "save_pct"] == pytest.approx(75.0)
    assert frame.loc[1, "clean_sheets"] == 4 and pd.isna(frame.loc[2, "clean_sheets"])   # quien no fue arquero no tiene cifra (no un 0)
    assert pd.isna(frame.loc[1, "yellow"]) and frame.loc[2, "red"] == 1
    assert frame.loc[2, "player"] == {"key": "2", "player_id": 2, "name": "Juvenil Dos", "short_name": "J. Dos", "photo": "/assets/players/2.png", "role": "F", "age": 19.5}


def test_liga1_club_frame_weights_the_age_by_the_minutes_played_with_that_club() -> None:
    appearances = pd.DataFrame({"team_id": [10, 10, 10, 20], "player_id": [1, 2, 3, 3], "minutes": [900, 300, 0, 60], "goals": [0, 2, 1, 0]})
    ages = pd.Series({1: 30.0, 2: 20.0, 3: None})
    cards = pd.DataFrame({"team_id": [10, 20], "yellow": [5, 1], "red": [0, 1], "matches": [10, 10]})

    frame = liga1_club_frame(appearances, ages, cards).set_index("team_id")

    assert frame.loc[10, "age_weighted"] == pytest.approx(27.5)   # (30·900 + 20·300) / 1200; el de 0 minutos y el sin edad no pesan
    assert frame.loc[10, "players_used"] == 2 and frame.loc[10, "scorers"] == 2 and frame.loc[10, "goals"] == 3   # marcó sin minutos registrados: es goleador, no «usado»
    assert frame.loc[10, "u21_minutes"] == 300 and frame.loc[10, "u21_players"] == 1
    assert frame.loc[20, "age_weighted"] is None or pd.isna(frame.loc[20, "age_weighted"])


# ---------------------------------------------------------------- Liga 2 y 3


def _comp_inputs():
    matches = pd.DataFrame([
        {"match_id": 1, "home_score": 2, "away_score": 1, "walkover": False, "field_home_score": None, "field_away_score": None},
        {"match_id": 2, "home_score": 0, "away_score": 3, "walkover": True, "field_home_score": None, "field_away_score": None},   # no se jugó (con lista)
        {"match_id": 3, "home_score": 3, "away_score": 0, "walkover": True, "field_home_score": 1, "field_away_score": 1},          # se jugó y se adjudicó en mesa
        {"match_id": 4, "home_score": None, "away_score": None, "walkover": False, "field_home_score": None, "field_away_score": None},
    ])

    def line(match_id, club, key, name, starter=True, m_in=None, m_out=None, minutes=90, played=True):
        return {"match_id": match_id, "club_key": club, "player_key": key, "player": name, "starter": starter, "played": played, "minute_in": m_in, "minute_out": m_out, "minutes": minutes}

    lineups = pd.DataFrame([
        line(1, "alfa", "ana", "Ana"), line(1, "alfa", "beto", "Beto", m_out=60, minutes=60), line(1, "alfa", "caro", "Caro", starter=False, m_in=60, minutes=30),
        line(1, "alfa", "dani", "Dani", starter=False, played=False, minutes=None),
        line(2, "alfa", "ana", "Ana"), line(2, "alfa", "beto", "Beto"),
        line(3, "alfa", "ana", "Ana"), line(3, "alfa", "beto", "Beto"),
        line(1, "beta", "ana", "Ana B"),   # homónima en otro club: otra jugadora
    ])
    goals = pd.DataFrame([
        {"match_id": 1, "club_key": "alfa", "scorer_club_key": "alfa", "player_key": "caro", "player": "Caro", "minute": 80, "own_goal": False},
        {"match_id": 1, "club_key": "alfa", "scorer_club_key": "alfa", "player_key": "ana", "player": "Ana", "minute": 10, "own_goal": False},
        {"match_id": 1, "club_key": "beta", "scorer_club_key": "alfa", "player_key": "beto", "player": "Beto", "minute": 30, "own_goal": True},   # autogol: es de Beto (alfa)
        {"match_id": 3, "club_key": "alfa", "scorer_club_key": "alfa", "player_key": "ana", "player": "Ana", "minute": 5, "own_goal": False},
        {"match_id": 3, "club_key": "alfa", "scorer_club_key": "alfa", "player_key": "ana", "player": "Ana", "minute": None, "own_goal": False},
        {"match_id": 3, "club_key": "alfa", "scorer_club_key": "alfa", "player_key": "ana", "player": "Ana", "minute": 90, "own_goal": False},
        {"match_id": 2, "club_key": "alfa", "scorer_club_key": "alfa", "player_key": "ana", "player": "Ana", "minute": 50, "own_goal": False},   # en un partido que no se jugó
    ])
    cards = pd.DataFrame([
        {"match_id": 1, "club_key": "alfa", "player_key": "beto", "player": "Beto", "kind": "amarilla"},
        {"match_id": 3, "club_key": "alfa", "player_key": "beto", "player": "Beto", "kind": "roja"},
        {"match_id": 2, "club_key": "alfa", "player_key": "beto", "player": "Beto", "kind": "amarilla"},
    ])
    return matches, lineups, goals, cards


def test_played_matches_are_those_with_a_score_and_no_walkover_or_with_a_field_score() -> None:
    matches, *_ = _comp_inputs()

    assert played_match_ids(matches) == {1, 3}


def test_competition_frame_counts_only_played_matches_and_keeps_each_player_club_pair_apart() -> None:
    matches, lineups, goals, cards = _comp_inputs()

    frame = competition_player_frame(lineups, goals, cards, played_match_ids(matches)).set_index(["player_key", "club_key"])

    ana, beto, caro = frame.loc[("ana", "alfa")], frame.loc[("beto", "alfa")], frame.loc[("caro", "alfa")]
    assert (ana["matches"], ana["starts"], ana["minutes"], ana["full"]) == (2, 2, 180, 2)   # el 2 (walkover sin jugar) no cuenta
    assert (beto["matches"], beto["minutes"], beto["full"]) == (2, 150, 0)   # en el 1 salió en el 60; en el 3 fue titular sin salida anotada pero lo expulsaron: no es completo
    assert (caro["matches"], caro["bench"], caro["minutes"], caro["sub_goals"], caro["late_goals"]) == (1, 1, 30, 1, 1)
    assert ("dani", "alfa") not in frame.index   # en el banco sin entrar: no jugó
    assert frame.loc[("ana", "beta"), "goals"] == 0 and frame.loc[("ana", "beta"), "name"] == "Ana B"
    assert (ana["goals"], ana["goal_matches"], ana["late_goals"], ana["sub_goals"]) == (4, 2, 1, 0)   # el gol sin minuto no es «del final»
    assert (beto["own_goals"], beto["goals"], beto["yellow"], beto["red"]) == (1, 0, 1, 1)
    assert ana["goals_p90"] == pytest.approx(2.0)


def test_competition_club_frame_counts_players_scorers_and_cards() -> None:
    matches, lineups, goals, cards = _comp_inputs()
    players = competition_player_frame(lineups, goals, cards, played_match_ids(matches))

    clubs = competition_club_frame(players, pd.Series({"alfa": 2, "beta": 1})).set_index("club_key")

    assert (clubs.loc["alfa", "players_used"], clubs.loc["alfa", "scorers"], clubs.loc["alfa", "goals"], clubs.loc["alfa", "yellow"], clubs.loc["alfa", "red"]) == (3, 2, 5, 1, 1)
    assert clubs.loc["beta", "players_used"] == 1 and clubs.loc["beta", "scorers"] == 0


def _spec(table_id: str) -> Spec:
    return next(spec for _, _, specs in LIGA1_SECTIONS for spec in specs if spec.id == table_id)


def test_the_real_minimums_are_900_and_450_minutes_for_a_34_match_season() -> None:
    assert floors_for(pd.Series([34] * 18)) == {"rate": 900, "age": 450}


def test_under_21_means_strictly_younger_than_21_on_july_1st() -> None:
    players = _season_players()
    players.loc[0, "age"], players.loc[2, "age"] = 21.0, 20.9   # el arquero cumple 21 justo: ya no es menor de 21
    extra = players.iloc[[1]].assign(player_id=4, name="Juvenil Cuatro", age=21.5)
    frame = liga1_player_frame(pd.concat([players, extra], ignore_index=True), pd.DataFrame(columns=["player_id", "clean_sheets", "keeper_matches"]),
                               pd.DataFrame(columns=["player_id", "yellow", "red"]), pd.DataFrame(columns=["player_id", "pens_saved", "pens_faced"])).set_index("player_id")

    assert pd.isna(frame.loc[1, "u21_minutes"]) and pd.isna(frame.loc[4, "u21_minutes"]) and frame.loc[3, "u21_minutes"] == 60 and frame.loc[2, "u21_minutes"] == 500
    clubs = liga1_club_frame(pd.DataFrame({"team_id": [10, 10, 10], "player_id": [1, 2, 4], "minutes": [900, 500, 300], "goals": [0, 0, 0]}),
                             pd.Series({1: 21.0, 2: 19.5, 4: 21.5}), pd.DataFrame(columns=["team_id", "yellow", "red", "matches"]))
    assert (clubs.loc[0, "u21_minutes"], clubs.loc[0, "u21_players"]) == (500, 1)


def test_the_youngest_table_goes_from_low_to_high_and_the_oldest_from_high_to_low() -> None:
    frame = _frame([
        {"key": "a", "name": "Ana", "club_key": "x", "age": 30.0, "minutes": 3000, "role": "G"},
        {"key": "b", "name": "Beto", "club_key": "x", "age": 19.0, "minutes": 3000, "role": "G"},
    ])

    table = rank_table(_spec("jovenes"), frame, 10, {"age": 450})
    assert [row["player"]["name"] for row in table["rows"]] == ["Beto", "Ana"] and table["metric"]["higher_is_better"] is False
    assert [row["player"]["name"] for row in rank_table(_spec("veteranos"), frame, 10, {"age": 450})["rows"]] == ["Ana", "Beto"]


def test_finishing_compares_goals_and_xg_of_the_same_matches() -> None:
    players = _season_players()
    players.loc[1, ["goals", "xg"]] = [9, 3.0]   # 9 goles, pero 5 en partidos sin tiros registrados (sin xG)
    shot_goals = pd.DataFrame({"player_id": [1, 2], "shot_goals": [0, 4]})   # el 3 no jugó ningún partido con tiros: sin cifra
    empty = (pd.DataFrame(columns=["player_id", "clean_sheets", "keeper_matches"]), pd.DataFrame(columns=["player_id", "yellow", "red"]),
             pd.DataFrame(columns=["player_id", "pens_saved", "pens_faced"]))

    frame = liga1_player_frame(players, *empty, shot_goals=shot_goals).set_index("player_id")

    assert frame.loc[2, "finishing"] == pytest.approx(1.0) and pd.isna(frame.loc[3, "finishing"])   # 4 − 3, no 9 − 3
    table = rank_table(_spec("finalizacion"), frame.reset_index(), 10, {})
    assert [(row["player"]["name"], row["value"], row["extras"]["shot_goals"]) for row in table["rows"]] == [("Juvenil Dos", 1.0, 4), ("Arquero Uno", 0.0, 0)]


def test_a_table_says_its_tiebreak_only_when_it_is_not_the_general_one() -> None:
    def note(table_id: str) -> str | None:
        spec = _spec(table_id)
        return with_tie_note({"note": spec.note}, spec, LIGA1_TIEBREAK)["note"]

    assert note("goleadores") is None and note("club_jugadores") is None
    assert note("partidos") == "Desempate: más minutos." and note("veteranos") == "Edad al 1 de julio de la temporada. Desempate: más minutos."


# ---------------------------------------------------------------- rutas


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("player_tables")
    inputs = make_web_inputs(root / "inputs")
    liga1 = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, liga1, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    (images / "teams" / "1.png").write_bytes(PNG)
    custom = _write_world(root / "custom", keeper_rows())
    return {"liga1": liga1, "images": images, "custom": custom}


@pytest.fixture(scope="module")
def client(world) -> TestClient:
    return TestClient(create_app(bundle_dir=world["liga1"], images_dir=world["images"], competitions_dir=world["custom"]))


def _tables(body: dict) -> dict[str, dict]:
    return {table["id"]: table for section in body["sections"] for table in section["tables"]}


def test_the_competition_route_answers_the_contract_and_says_what_is_unavailable(client: TestClient) -> None:
    body = client.get("/v1/competiciones/liga-2/2025/jugadores-estadisticas").json()

    assert set(body) == {"league", "season", "sections", "unavailable", "notes"} and (body["league"], body["season"]) == ("liga-2", 2025)
    assert "edad" in {item["id"] for item in body["unavailable"]} and all(item["reason"] for item in body["unavailable"])
    tables = _tables(body)
    assert not {"veteranos", "jovenes", "asistencias"} & set(tables)
    for table in tables.values():
        assert set(table) == {"id", "title", "kind", "metric", "extras", "min_required", "note", "rows"}
        assert [row["order"] for row in table["rows"]] == list(range(1, len(table["rows"]) + 1))
        for row in table["rows"]:
            assert set(row) == {"rank", "order", "player", "club", "value", "extras"} and set(row["extras"]) == {extra["key"] for extra in table["extras"]}
            assert (row["player"] is None) == (table["kind"] == "club") and isinstance(row["value"], (int, float))


def test_the_clean_sheets_table_is_exactly_the_podium_list(client: TestClient, world) -> None:
    release = CompetitionRelease(world["custom"] / "current", images_dir=world["images"])
    for liga, season in (("liga-2", 2025), ("liga-3", 2025)):
        podium = competitions.top_clean_sheets(release, liga, season, 50)["rows"]
        table = _tables(client.get(f"/v1/competiciones/{liga}/{season}/jugadores-estadisticas", params={"limit": 50}).json())["porterias_cero"]

        assert [(row["player"]["key"], row["club"]["key"], row["value"], row["extras"]["keeper_matches"]) for row in table["rows"]] == [
            (row["player_key"], row["club"]["key"], row["clean_sheets"], row["matches"]) for row in podium
        ]
        assert [row["player"]["name"] for row in table["rows"]] == [row["player"] for row in podium]
    liga2 = _tables(client.get("/v1/competiciones/liga-2/2025/jugadores-estadisticas").json())["porterias_cero"]["rows"]
    assert [(row["rank"], row["value"]) for row in liga2] == [(1, 3), (1, 3), (3, 1)]   # Vidal y Arce empatan en 3: mismo puesto; Vidal primero (menos partidos)


def test_the_scorers_table_is_exactly_the_podium_list(client: TestClient, world) -> None:
    release = CompetitionRelease(world["custom"] / "current", images_dir=world["images"])
    podium = competitions.top_scorers(release, "liga-2", 2025, 50)["rows"]
    table = _tables(client.get("/v1/competiciones/liga-2/2025/jugadores-estadisticas", params={"limit": 50}).json())["goleadores"]

    assert podium and [(row["player"]["key"], row["club"]["key"], row["value"]) for row in table["rows"]] == [(row["player_key"], row["club"]["key"], row["goals"]) for row in podium]


def test_scorers_list_and_played_matches_agree(world) -> None:
    """``top_scorers`` no filtra por partido jugado y las demás tablas sí: vale porque un walkover que no se jugó no tiene goles en la ficha."""
    release = CompetitionRelease(world["custom"] / "current", images_dir=world["images"])
    for liga, season in (("liga-2", 2025), ("liga-3", 2025)):
        played = played_match_ids(release.q("SELECT match_id, home_score, away_score, walkover, field_home_score, field_away_score FROM matches WHERE liga = ? AND season = ?", [liga, season]))
        scored = release.q("SELECT DISTINCT g.match_id FROM goals g JOIN matches m USING (match_id) WHERE m.liga = ? AND m.season = ?", [liga, season])["match_id"]
        assert set(int(value) for value in scored) <= played


def test_the_club_yellow_cards_are_the_team_cards_with_the_final_stage(client: TestClient, world) -> None:
    season = max(SEASONS)
    release = Release(world["liga1"] / "current" if (world["liga1"] / "current").exists() else world["liga1"])
    expected = release.q("SELECT team_id, SUM(yellow) AS y FROM team_cards WHERE season = ? GROUP BY 1", [season]).set_index("team_id")["y"]
    rows = _tables(client.get(f"/v1/seasons/{season}/player-tables", params={"limit": 50}).json())["club_amarillas"]["rows"]

    assert rows and {row["club"]["team_id"]: row["value"] for row in rows} == {int(team): int(total) for team, total in expected.items() if total > 0}


def test_the_competition_route_rejects_bad_limits_and_unknown_seasons(client: TestClient) -> None:
    assert client.get("/v1/competiciones/liga-2/2025/jugadores-estadisticas", params={"limit": 51}).status_code == 422
    assert client.get("/v1/competiciones/liga-2/1990/jugadores-estadisticas").status_code == 404
    assert len(_tables(client.get("/v1/competiciones/liga-2/2025/jugadores-estadisticas", params={"limit": 1}).json())["minutos"]["rows"]) == 1


def test_the_liga1_route_matches_the_leaders_lists(client: TestClient) -> None:
    season = max(SEASONS)
    body = client.get(f"/v1/seasons/{season}/player-tables", params={"limit": 20}).json()
    leaders = {category["key"]: category for category in client.get(f"/v1/seasons/{season}/player-leaders", params={"limit": 20}).json()["categories"]}
    tables = _tables(body)

    assert (body["league"], body["season"]) == ("liga-1", season) and body["notes"]
    assert tables["goleadores"]["rows"]   # la comparación no es vacía (el mundo sintético no tiene asistencias)
    assert "porterias_cero" in {item["id"] for item in body["unavailable"]} and not leaders["clean_sheets"]["rows"]   # el mundo sintético no tiene arqueros: ni tabla ni líderes
    for table_id, leader in (("goleadores", "goals"), ("asistencias", "assists")):
        mine = sorted((row["player"]["player_id"], row["value"]) for row in tables[table_id]["rows"])
        theirs = sorted((row["player_id"], row["value"]) for row in leaders[leader]["rows"])
        assert mine == theirs, table_id
    assert tables["goles_90"]["min_required"]["minutes"] % 90 == 0 and tables["veteranos"]["min_required"]["minutes"] % 90 == 0


def test_the_liga1_route_rejects_bad_limits_and_unknown_seasons(client: TestClient) -> None:
    assert client.get(f"/v1/seasons/{max(SEASONS)}/player-tables", params={"limit": 0}).status_code == 422
    assert client.get("/v1/seasons/1990/player-tables").status_code == 404
