"""Compañeros de equipo: minutos juntos estimados, con y sin, puntos sobre lo esperado por el Elo, sinergia encogida y zona compartida."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from gronestats.analysis.teammates import (
    CAREER,
    GRID,
    INTERVAL_LEVEL,
    cosine,
    heat_grids,
    interval,
    match_length,
    overlap_minutes,
    pair_pieces,
    pair_table,
    shrunk_difference,
    summarize,
    team_results,
    xg_difference,
)
from gronestats.analysis.title_race import EloParams


# --- minutos juntos ---------------------------------------------------------------------------------------------------------


def test_a_starter_is_in_the_pitch_from_the_start_and_a_substitute_until_the_end() -> None:
    assert interval(90, True, 90) == (0.0, 90.0)
    assert interval(60, True, 90) == (0.0, 60.0)
    assert interval(30, False, 90) == (60.0, 90.0)


def test_the_overlap_is_what_the_two_intervals_share() -> None:
    assert overlap_minutes(interval(90, True, 90), interval(30, False, 90)) == 30
    assert overlap_minutes(interval(60, True, 90), interval(30, False, 90)) == 0  # uno sale cuando el otro entra
    assert overlap_minutes((0, 45), (60, 90)) == 0


def test_the_match_lasts_ninety_minutes_or_what_someone_played_with_the_stoppage() -> None:
    assert match_length([90, 60, 30]) == 90
    assert match_length([96, 60]) == 96


# --- sinergia ---------------------------------------------------------------------------------------------------------------


def test_equal_groups_have_no_synergy_and_a_group_of_one_has_none_to_measure() -> None:
    assert shrunk_difference(np.array([1.0, 2.0, 3.0]), np.array([3.0, 2.0, 1.0]))[0] == pytest.approx(0.0)
    assert shrunk_difference(np.array([1.0, 2.0, 3.0]), np.array([1.0])) is None
    assert shrunk_difference(np.array([]), np.array([1.0, 2.0])) is None


def test_the_difference_is_shrunk_toward_zero_when_there_are_few_matches() -> None:
    few = shrunk_difference(np.array([3.0, 3.0]), np.array([0.0, 0.0]))
    many = shrunk_difference(np.array([3.0] * 40), np.array([0.0] * 40))

    assert 0 < few[0] < many[0] < 3.0
    assert many[0] == pytest.approx(3.0 * 40 / (40 + 6))  # la media armónica de dos grupos de 40 es 40


def test_the_interval_is_wide_when_the_matches_are_noisy_and_crosses_zero() -> None:
    noisy = shrunk_difference(np.array([3.0, 0.0, 3.0, 0.0, 3.0, 0.0]), np.array([0.0, 3.0, 0.0, 3.0, 0.0, 1.0]))

    assert noisy[1] < 0 < noisy[2]


def test_the_interval_uses_welch_t_at_the_calibrated_level_not_a_normal_z() -> None:
    from scipy import stats

    together, apart = np.array([3.0, 0.0, 3.0, 0.0, 3.0, 0.0]), np.array([0.0, 3.0, 0.0, 3.0, 0.0, 1.0])
    _, low, high = shrunk_difference(together, apart)
    vt, va = np.var(together, ddof=1) / 6, np.var(apart, ddof=1) / 6
    df = (vt + va) ** 2 / (vt**2 / 5 + va**2 / 5)
    quantile = stats.t.ppf(0.5 + INTERVAL_LEVEL / 2, df)
    factor = 6.0 / (6.0 + 6.0)  # media armónica de 6 y 6 = 6, con SHRINK 6

    assert INTERVAL_LEVEL == 0.90
    assert quantile > 1.645  # con pocos partidos la t es más ancha que la normal
    assert (high - low) / 2 == pytest.approx(quantile * math.sqrt(vt + va) * factor)


def test_a_group_without_variance_does_not_break_the_interval() -> None:
    difference, low, high = shrunk_difference(np.array([3.0, 3.0, 3.0]), np.array([0.0, 0.0, 0.0]))

    assert low == pytest.approx(high) == pytest.approx(difference)


# --- resultados sobre lo esperado -------------------------------------------------------------------------------------------


def _frame(rows: list[tuple]) -> pd.DataFrame:
    return pd.DataFrame(
        [{"season": s, "match_id": m, "home_id": h, "away_id": a, "home_score": hs, "away_score": as_, "date": pd.Timestamp(d), "altitude_edge": 0.0, "awarded": aw} for s, m, h, a, hs, as_, d, aw in rows]
    )


def test_team_results_give_each_team_its_points_and_what_the_elo_expected() -> None:
    params = EloParams(k=20, home=100, altitude=0, draw_max=0.3)
    frame = _frame([(2026, 1, 1, 2, 2, 0, "2026-02-01", False), (2026, 2, 2, 1, 1, 1, "2026-02-08", False), (2026, 3, 1, 3, None, None, "2026-02-15", False), (2026, 4, 2, 3, 3, 0, "2026-02-22", True)])

    table = team_results(frame, params)

    assert sorted(table["match_id"].unique()) == [1, 2]  # el que no se jugó y el adjudicado no cuentan
    first = table[table["match_id"] == 1].set_index("team_id")
    assert first.loc[1, "points"] == 3 and first.loc[2, "points"] == 0 and first.loc[1, "goal_diff"] == 2 and first.loc[2, "goal_diff"] == -2
    assert first.loc[1, "expected"] > first.loc[2, "expected"]  # el local con ventaja esperaba más


def test_the_expected_points_of_the_two_teams_add_up_to_three_minus_the_draw_probability() -> None:
    params = EloParams(k=20, home=0, altitude=0, draw_max=0.4)
    table = team_results(_frame([(2026, 1, 1, 2, 1, 0, "2026-02-01", False)]), params)

    # con ratings iguales y sin ventaja: gana, empata o pierde con 0,3 / 0,4 / 0,3 → 3·0,3 + 0,4 = 1,3 para cada uno
    assert table["expected"].tolist() == pytest.approx([1.3, 1.3])


# --- parejas ----------------------------------------------------------------------------------------------------------------


def _results(points: list[int], expected: float = 1.5, team: int = 1) -> pd.DataFrame:
    return pd.DataFrame(
        {"season": 2026, "match_id": range(1, len(points) + 1), "team_id": team, "date": pd.date_range("2026-02-01", periods=len(points), freq="7D"), "points": points, "expected": expected, "goal_diff": [1 if p == 3 else -1 for p in points]}
    )


def _app(player: int, matches: dict[int, tuple[float, bool]], team: int = 1) -> list[dict]:
    return [{"season": 2026, "match_id": match, "team_id": team, "player_id": player, "minutes": minutes, "started": started} for match, (minutes, started) in matches.items()]


def _pieces(app: list[dict], results: pd.DataFrame, positions: pd.DataFrame | None = None):
    return pair_pieces(pd.DataFrame(app), results, positions)


def test_the_team_does_better_with_the_pair_than_with_one_of_them_alone() -> None:
    results = _results([3, 3, 3, 0, 3, 0, 0, 3])  # B juega en 1, 2, 3, 5 y 8; ausente (con A en la cancha) en 4, 6 y 7
    app = _app(10, {m: (90, True) for m in range(1, 9)}) + _app(11, {m: (90, True) for m in (1, 2, 3, 5, 8)})

    (piece,) = _pieces(app, results)
    row = summarize([piece], {})

    assert (row["n_with"], row["n_one"]) == (5, 3)
    assert row["pts_with"] == pytest.approx(3.0) and row["pts_one"] == pytest.approx(0.0)
    assert row["pae_with"] == pytest.approx(1.5) and row["pae_one"] == pytest.approx(-1.5)
    assert row["synergy"] == pytest.approx(3.0 * 3.75 / (3.75 + 6))  # media armónica de 5 y 3 = 3,75


def test_matches_before_the_second_player_arrived_do_not_count_as_without_him() -> None:
    results = _results([0, 0, 0, 3, 3, 3])
    app = _app(10, {m: (90, True) for m in range(1, 7)}) + _app(11, {m: (90, True) for m in (4, 5, 6)})

    (piece,) = _pieces(app, results)

    assert len(piece.with_points) == 3 and len(piece.one_points) == 0  # llegó en el cuarto partido: nada antes de eso es «sin él»
    assert summarize([piece], {})["synergy"] is None


def test_a_substitute_who_comes_on_late_shares_only_the_last_minutes() -> None:
    results = _results([3, 3, 3])
    app = _app(10, {m: (90, True) for m in (1, 2, 3)}) + _app(11, {m: (30, False) for m in (1, 2, 3)})

    (piece,) = _pieces(app, results)
    row = summarize([piece], {})
    reverse = summarize([piece], {}, reverse=True)

    assert row["minutes_together"] == 90 and row["share_of_player"] == pytest.approx(90 / 270, abs=1e-4) and row["share_of_mate"] == pytest.approx(1.0)
    assert reverse["player_id"] == 11 and reverse["share_of_player"] == pytest.approx(1.0) and reverse["share_of_mate"] == pytest.approx(90 / 270, abs=1e-4)
    assert piece.starts_together == 0


def test_the_player_who_leaves_when_the_other_enters_does_not_share_the_pitch() -> None:
    results = _results([1, 1])
    app = _app(10, {m: (60, True) for m in (1, 2)}) + _app(11, {m: (30, False) for m in (1, 2)})

    pieces = _pieces(app, results)

    assert pieces == [] or summarize([pieces[0]], {})["minutes_together"] == 0


def test_players_of_different_teams_are_never_a_pair() -> None:
    results = pd.concat([_results([3, 3, 3], team=1), _results([0, 0, 0], team=2)], ignore_index=True)
    results["match_id"] = list(range(1, 4)) + list(range(11, 14))
    app = _app(10, {m: (90, True) for m in (1, 2, 3)}, team=1) + _app(20, {m: (90, True) for m in (11, 12, 13)}, team=2)

    assert _pieces(app, results) == []


def test_the_position_and_lane_gaps_are_measured_in_metres_in_the_shared_matches() -> None:
    results = _results([3, 3])
    app = _app(10, {1: (90, True), 2: (90, True)}) + _app(11, {1: (90, True), 2: (90, True)})
    positions = pd.DataFrame(
        [{"season": 2026, "match_id": m, "player_id": p, "x": 50.0, "y": y} for m in (1, 2) for p, y in ((10, 20.0), (11, 80.0))]
    )

    (piece,) = _pieces(app, results, positions)
    row = summarize([piece], {})

    assert row["distance_m"] == pytest.approx(60 * 0.68) and row["lane_gap_m"] == pytest.approx(60 * 0.68)


def test_the_table_has_both_directions_and_a_career_row_per_pair() -> None:
    results = _results([3, 3, 3, 0])
    app = _app(10, {m: (90, True) for m in (1, 2, 3, 4)}) + _app(11, {m: (90, True) for m in (1, 2, 3)})

    table = pair_table(_pieces(app, results), {})

    assert sorted(zip(table["season"], table["player_id"], table["mate_id"])) == [(CAREER, 10, 11), (CAREER, 11, 10), (2026, 10, 11), (2026, 11, 10)]
    assert table[table["season"] == CAREER]["n_with"].tolist() == [3, 3]


def test_the_career_row_adds_up_the_seasons_the_two_shared() -> None:
    first = _results([3, 3, 0, 0])
    second = _results([3, 0, 0, 0]).assign(season=2027)
    second["date"] = second["date"] + pd.Timedelta(days=365)
    app = _app(10, {m: (90, True) for m in (1, 2, 3, 4)}) + _app(11, {m: (90, True) for m in (1, 2)})
    app += [{**row, "season": 2027} for row in _app(10, {m: (90, True) for m in (1, 2, 3, 4)}) + _app(11, {m: (90, True) for m in (1,)})]

    table = pair_table(_pieces(app, pd.concat([first, second], ignore_index=True)), {})
    career = table[(table["season"] == CAREER) & (table["player_id"] == 10)].iloc[0]

    assert career["n_with"] == 3  # 2 en 2026 y 1 en 2027
    assert career["n_one"] == 0  # B nunca faltó mientras estuvo en el club


# --- zona -------------------------------------------------------------------------------------------------------------------


def test_the_heatmap_of_a_player_is_a_vector_of_counts_by_cell() -> None:
    heat = pd.DataFrame({"season": [2026] * 3, "player_id": [10, 10, 11], "x": [2.0, 2.0, 99.0], "y": [2.0, 2.0, 99.0]})

    grids = heat_grids(heat)

    assert grids[(2026, 10)].shape == (GRID * GRID,) and grids[(2026, 10)][0] == 2 and grids[(2026, 11)][-1] == 1


def test_identical_heatmaps_overlap_completely_and_disjoint_ones_not_at_all() -> None:
    a, b, c = np.zeros(GRID * GRID), np.zeros(GRID * GRID), np.zeros(GRID * GRID)
    a[0], b[0], c[-1] = 5, 9, 4

    assert cosine(a, b) == pytest.approx(1.0) and cosine(a, c) == pytest.approx(0.0) and cosine(a, np.zeros(GRID * GRID)) is None


def test_the_overlap_of_the_pair_uses_their_heatmaps() -> None:
    results = _results([3, 3])
    app = _app(10, {1: (90, True), 2: (90, True)}) + _app(11, {1: (90, True), 2: (90, True)})
    a, b = np.zeros(GRID * GRID), np.zeros(GRID * GRID)
    a[0], b[0] = 3, 3

    (piece,) = _pieces(app, results)

    assert summarize([piece], {(2026, 10): a, (2026, 11): b})["heat_overlap"] == pytest.approx(1.0)


# --- xG ---------------------------------------------------------------------------------------------------------------------


def test_the_xg_difference_of_a_team_is_its_xg_minus_the_rivals() -> None:
    shots = pd.DataFrame({"season": 2026, "match_id": [1, 1, 1], "team_id": [1, 1, 2], "xg": [0.5, 0.3, 0.2]})

    table = xg_difference(shots).set_index("team_id")

    assert table.loc[1, "xg_diff"] == pytest.approx(0.6) and table.loc[2, "xg_diff"] == pytest.approx(-0.6)
    assert not math.isnan(table.loc[1, "xg_diff"])


def test_two_spells_of_the_pair_in_the_same_season_become_one_row() -> None:
    results = pd.concat([_results([3, 3, 3], team=1), _results([0, 0, 0], team=2).assign(match_id=[11, 12, 13])], ignore_index=True)
    app = _app(10, {m: (90, True) for m in (1, 2, 3)}, team=1) + _app(11, {m: (90, True) for m in (1, 2, 3)}, team=1)
    app += _app(10, {m: (90, True) for m in (11, 12, 13)}, team=2) + _app(11, {m: (90, True) for m in (11, 12, 13)}, team=2)

    table = pair_table(_pieces(app, results), {})

    assert not table.duplicated(["season", "player_id", "mate_id"]).any()
    assert table[(table["season"] == 2026) & (table["player_id"] == 10)]["n_with"].tolist() == [6]
