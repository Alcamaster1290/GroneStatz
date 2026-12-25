"""Los partidos de fase final (``final_matches``) llevan también su detalle: impulso, posiciones, estadísticas de equipo y minutos.

Lo agregado de la liga (``matches``, tablas de posiciones, probabilidades, cobertura) sigue contando solo los partidos de liga. Los totales de cada jugador
(``player_season``, ``goalkeeper_season``) cuentan también la fase final: un gol de semifinal es un gol del jugador en esa temporada.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from gronestats.web_bundle.build import build_web_bundle
from gronestats.web_bundle.player_rows import load_player_rows
from gronestats.web_bundle.schema import TABLES
from tests.fixtures.web_inputs import SEASONS, make_web_inputs

FINAL_ID = 2025900
DETAIL_TABLES = ("match_momentum", "average_positions", "team_cards", "team_match_stats", "team_stat_values", "player_stints")
AGGREGATE_TABLES = ("matches", "standings", "title_odds", "player_pairs", "data_coverage")
PLAYER_TABLES = ("player_season", "goalkeeper_season")
KEEPER_ID = 21  # un jugador del partido fuente que en la final hace de arquero


def _clone_for_final(folder: Path, name: str, source_match: int, column: str = "match_id") -> None:
    """Copia al partido de fase final las filas de un partido de liga en una tabla de la temporada."""
    path = folder / f"{name}.parquet"
    frame = pd.read_parquet(path)
    copy = frame[pd.to_numeric(frame[column]) == source_match].copy()
    copy[column] = FINAL_ID
    pd.concat([frame, copy], ignore_index=True).to_parquet(path, index=False)


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("finals")
    inputs = make_web_inputs(root / "inputs")
    kwargs = {"seasons": SEASONS, "images_dir": inputs.images_dir}
    base = root / "base"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, base, release_id="base", **kwargs)

    folder = inputs.data_dir / "2025" / "dashboard" / "current"
    source = inputs.played[2025][0]  # un partido con momentum, posiciones, estadísticas y jugadores
    matches = pd.read_parquet(folder / "matches.parquet")
    final = matches[matches["match_id"] == source].copy()
    final["match_id"], final["tournament"], final["round_number"], final["fecha"] = FINAL_ID, "Primera Division, Grand Final", 28, "31/12/2030 20:00"  # después de todo lo demás
    final["home_score"], final["away_score"], final["resultado_final"] = 1, 1, "1 - 1"
    pd.concat([matches, final], ignore_index=True).to_parquet(folder / "matches.parquet", index=False)
    for name in ("match_momentum", "average_positions", "team_stats", "player_match"):
        _clone_for_final(folder, name, source, "MATCH_ID" if name == "team_stats" else "match_id")
    _clone_for_final(inputs.data_dir / "2025" / "staging", "player_stats_raw", source)  # las estadísticas por jugador de la fase final también están en la fuente
    played = pd.read_parquet(folder / "player_match.parquet")
    played.loc[(played["match_id"] == FINAL_ID) & (played["player_id"] == KEEPER_ID), "position"] = "G"  # en la final, ese jugador es el arquero
    played.to_parquet(folder / "player_match.parquet", index=False)
    rows = load_player_rows(inputs.data_dir, 2025)
    rows = rows[rows["match_id"] == FINAL_ID]
    minutes = pd.to_numeric(rows["minutesPlayed"], errors="coerce").fillna(0)
    final_totals = pd.DataFrame(  # lo que la final le suma a cada jugador en la fuente: la prueba compara contra esto, no contra lo que calcula el constructor
        {"minutes": minutes.groupby(rows["id"]).sum(), "matches": (minutes > 0).groupby(rows["id"]).sum(), "goals": pd.to_numeric(rows["goals"], errors="coerce").fillna(0).groupby(rows["id"]).sum()}
    )
    shots = pd.read_parquet(inputs.analytics_dir / "xg-prototipo" / "xg_tiros.parquet")
    copy = shots[shots["match_id"] == source].copy()
    copy["match_id"] = FINAL_ID
    pd.concat([shots, copy], ignore_index=True).to_parquet(inputs.analytics_dir / "xg-prototipo" / "xg_tiros.parquet", index=False)

    with_finals = root / "with_finals"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, with_finals, release_id="finals", **kwargs)
    tables = lambda out: {name: pd.read_parquet(out / "current" / f"{name}.parquet") for name in (*DETAIL_TABLES, *AGGREGATE_TABLES, *PLAYER_TABLES, "final_matches", "release_log")}  # noqa: E731
    manifest = lambda out: json.loads((out / "current" / "manifest.json").read_text(encoding="utf-8"))  # noqa: E731
    return {"base": tables(base), "finals": tables(with_finals), "source": source, "final_totals": final_totals, "manifest": {"base": manifest(base), "finals": manifest(with_finals)}}


@pytest.mark.parametrize("name", DETAIL_TABLES)
def test_the_detail_of_a_final_match_is_in_the_bundle(world, name: str) -> None:
    assert FINAL_ID in set(world["finals"][name]["match_id"]), name
    assert FINAL_ID not in set(world["base"][name]["match_id"]), name


def test_the_final_match_is_in_final_matches_and_not_in_matches(world) -> None:
    assert world["finals"]["final_matches"]["match_id"].tolist() == [FINAL_ID]
    assert FINAL_ID not in set(world["finals"]["matches"]["match_id"])


def test_the_data_cutoff_counts_a_played_final_match_but_the_match_count_does_not(world) -> None:
    assert world["manifest"]["finals"]["data_as_of"] == "2030-12-31T20:00:00"
    assert world["manifest"]["base"]["data_as_of"] != world["manifest"]["finals"]["data_as_of"]
    assert world["finals"]["release_log"]["matches"].iloc[-1] == world["base"]["release_log"]["matches"].iloc[-1]  # los partidos del release siguen siendo los de liga


@pytest.mark.parametrize("name", AGGREGATE_TABLES)
def test_the_aggregates_do_not_change_when_a_final_exists(world, name: str) -> None:
    pd.testing.assert_frame_equal(world["finals"][name], world["base"][name])


def test_the_played_count_of_the_release_ignores_the_final(world) -> None:
    assert world["finals"]["release_log"]["matches"].iloc[-1] == world["base"]["release_log"]["matches"].iloc[-1]


@pytest.mark.parametrize("name", DETAIL_TABLES)
def test_the_league_rows_of_the_detail_tables_are_the_same(world, name: str) -> None:
    league = lambda frame: frame[frame["match_id"] != FINAL_ID].reset_index(drop=True)  # noqa: E731
    pd.testing.assert_frame_equal(league(world["finals"][name]), league(world["base"][name]))


def test_the_season_totals_of_a_player_include_the_final_match(world) -> None:
    """Un gol de semifinal es un gol del jugador en la temporada: ``player_season`` suma de la final los minutos, los partidos, los goles y los tiros (``minutes_shots``)."""
    expected = world["final_totals"]
    assert expected["goals"].sum() > 0 and (expected["minutes"] > 0).any()  # la final del fixture trae un gol y minutos: la prueba no es vacía
    index = ["season", "player_id"]
    before, after = world["base"]["player_season"].set_index(index), world["finals"]["player_season"].set_index(index)
    for player_id, final in expected.iterrows():
        key = (2025, player_id)
        for column, want in (("minutes", final["minutes"]), ("matches", final["matches"]), ("goals", final["goals"]), ("minutes_shots", final["minutes"])):
            gained = after.loc[key, column] - (before.loc[key, column] if key in before.index else 0)
            assert gained == want, (player_id, column, gained, want)


def test_a_final_match_changes_only_the_totals_of_the_players_who_played_it(world) -> None:
    index = ["season", "player_id"]
    before, after = world["base"]["player_season"].set_index(index), world["finals"]["player_season"].set_index(index)
    played = pd.MultiIndex.from_tuples([(2025, player_id) for player_id in world["final_totals"].index], names=index)
    others = before.index.difference(played)
    assert len(others) > 0
    pd.testing.assert_frame_equal(after.loc[others], before.loc[others])


def test_a_keeper_of_the_final_match_counts_it_in_goalkeeper_season(world) -> None:
    mine = lambda name: world[name]["goalkeeper_season"].query("season == 2025 and player_id == @KEEPER_ID")["matches"].sum()  # noqa: E731
    assert mine("finals") - mine("base") == 1


def test_the_detail_of_the_final_has_the_same_shape_as_the_league_match_it_was_copied_from(world) -> None:
    for name in ("match_momentum", "average_positions", "team_cards", "team_match_stats", "team_stat_values"):
        frame = world["finals"][name]
        assert (frame["match_id"] == FINAL_ID).sum() == (frame["match_id"] == world["source"]).sum(), name
    assert list(world["finals"]["player_stints"].columns) == list(TABLES["player_stints"].columns)
