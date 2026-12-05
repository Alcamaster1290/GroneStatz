"""``team_match`` (una fila por equipo y partido) y ``team_season`` (cada métrica con valor, puesto y z dentro de la liga de su temporada)."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from gronestats.analysis.standings import tournament_table
from gronestats.analysis.team_tables import expected_points, team_match_table, team_season_table


def _matches() -> pd.DataFrame:
    rows = [
        # (season, tournament, round, id, status, home, away, hs, as, date)
        (2025, "Apertura", 1, 1, None, 1, 2, 2, 0, "2025-02-01"),
        (2025, "Apertura", 2, 2, None, 3, 1, 1, 1, "2025-02-08"),
        (2025, "Apertura", 3, 3, "annulled", 2, 3, 4, 0, "2025-02-15"),  # anulado: no cuenta
        (2025, "Clausura", 1, 4, "postponed", 2, 3, None, None, "2025-08-01"),  # sin marcador: no se jugó
        (2025, "Clausura", 2, 5, "awarded", 1, 3, 3, 0, "2025-08-08"),  # adjudicado: suma puntos, sin tiros
        (2025, "Clausura", 3, 6, None, 2, 1, 0, 1, "2025-08-15"),
        (2024, "Apertura", 1, 7, None, 1, 2, 1, 2, "2024-02-01"),  # otra temporada: el mismo equipo 1 tiene su propio contexto
    ]
    return pd.DataFrame(rows, columns=["season", "tournament", "round_number", "match_id", "status", "home_id", "away_id", "home_score", "away_score", "date"]).assign(date=lambda f: pd.to_datetime(f["date"]))


def _shots() -> pd.DataFrame:
    rows = [
        # (season, match, team, situation, xg, goal, minute)
        (2025, 1, 1, "regular", 0.30, True, 10), (2025, 1, 1, "penalty", 0.78, True, 70), (2025, 1, 2, "regular", 0.20, False, 30),
        (2025, 2, 3, "regular", 0.50, True, 20), (2025, 2, 1, "regular", 0.40, True, 80), (2025, 2, 1, "penalty", 0.78, False, 85),
        (2025, 6, 2, "regular", 0.10, False, 40), (2025, 6, 1, "regular", 0.60, True, 50),
    ]
    return pd.DataFrame(rows, columns=["season", "match_id", "team_id", "situation", "xg", "is_goal", "minute"])


def _stats() -> pd.DataFrame:
    rows = [(2025, 1, 1, 12.0, 5.0, 8.0, 1.9), (2025, 1, 2, 4.0, 1.0, 2.0, 0.4)]
    return pd.DataFrame(rows, columns=["season", "match_id", "team_id", "shots", "shots_on_target", "shots_inside_box", "xg_provider"])


def _built() -> pd.DataFrame:
    return team_match_table(_matches(), _shots(), _stats())


def test_one_row_per_team_and_played_match_and_the_unplayed_are_left_out() -> None:
    built = _built()
    assert sorted(built["match_id"].unique()) == [1, 2, 5, 6, 7]  # anulado (3) y aplazado sin marcador (4) fuera
    assert built.groupby(["season", "match_id"]).size().eq(2).all()
    assert not built.duplicated(["season", "match_id", "team_id"]).any()


def test_points_goals_and_clean_sheets_come_from_the_score_with_the_mirror_row() -> None:
    row = _built().set_index(["match_id", "team_id"])
    assert (row.loc[(1, 1), "gf"], row.loc[(1, 1), "ga"], row.loc[(1, 1), "points"], row.loc[(1, 1), "clean_sheet"]) == (2, 0, 3, True)
    assert (row.loc[(1, 2), "gf"], row.loc[(1, 2), "points"], row.loc[(1, 2), "clean_sheet"]) == (0, 0, False)
    assert row.loc[(2, 1), "points"] == 1 and row.loc[(2, 3), "points"] == 1
    assert row.loc[(1, 1), "is_home"] and not row.loc[(1, 2), "is_home"] and row.loc[(1, 1), "opp_id"] == 2


def test_the_points_match_the_standings_when_there_are_no_sanctions() -> None:
    matches, built = _matches(), _built()
    for season in (2024, 2025):
        table = tournament_table(matches[matches["season"] == season]).set_index("team_id")["pts"]
        mine = built[built["season"] == season].groupby("team_id")["points"].sum()
        assert mine.to_dict() == table.to_dict()
    assert int(built["gf"].sum()) == int(sum(row for row in _matches().loc[[0, 1, 4, 5, 6], ["home_score", "away_score"]].to_numpy().ravel()))


def test_xg_is_the_sum_of_the_shots_and_missing_shots_are_null_not_zero() -> None:
    row = _built().set_index(["match_id", "team_id"])
    assert math.isclose(row.loc[(1, 1), "xg"], 1.08) and math.isclose(row.loc[(1, 1), "xga"], 0.20) and math.isclose(row.loc[(1, 2), "xga"], 1.08)
    assert math.isclose(row.loc[(1, 1), "npxg"], 0.30) and math.isclose(row.loc[(1, 2), "npxga"], 0.30)
    assert np.isnan(row.loc[(5, 1), "xg"]) and np.isnan(row.loc[(5, 1), "xpts"])  # adjudicado: no hay tiros
    assert np.isnan(row.loc[(7, 1), "xg"])  # partido sin ningún tiro cargado


def test_penalties_are_counted_for_and_against() -> None:
    row = _built().set_index(["match_id", "team_id"])
    assert (row.loc[(1, 1), "pens_for"], row.loc[(1, 1), "pen_goals_for"], row.loc[(1, 2), "pens_against"], row.loc[(1, 2), "pen_goals_against"]) == (1, 1, 1, 1)
    assert (row.loc[(2, 1), "pens_for"], row.loc[(2, 1), "pen_goals_for"], row.loc[(2, 3), "pens_against"]) == (1, 0, 1)


def test_provider_stats_and_the_rivals_stats_are_mirrored() -> None:
    row = _built().set_index(["match_id", "team_id"])
    assert row.loc[(1, 1), "shots"] == 12 and row.loc[(1, 1), "shots_against"] == 4 and row.loc[(1, 2), "shots_against"] == 12
    assert math.isclose(row.loc[(1, 1), "xg_provider"], 1.9) and math.isclose(row.loc[(1, 1), "xga_provider"], 0.4)
    assert np.isnan(row.loc[(2, 1), "shots"])


def test_expected_points_of_a_balanced_match_and_of_a_dominant_one() -> None:
    draw = sum(math.exp(-2) / math.factorial(k) ** 2 for k in range(30))  # empate con λ = 1 y 1
    assert math.isclose(expected_points(1.0, 1.0), 3 * (1 - draw) / 2 + draw, rel_tol=1e-6)
    assert expected_points(3.0, 0.3) > 2.6 and expected_points(0.3, 3.0) < 0.2
    tie = sum(math.exp(-1.4) * 1.4**k / math.factorial(k) * math.exp(-0.9) * 0.9**k / math.factorial(k) for k in range(30))
    assert math.isclose(expected_points(1.4, 0.9) + expected_points(0.9, 1.4), 3 * (1 - tie) + 2 * tie, rel_tol=1e-6)  # los dos lados reparten 3 por decisión y 2 por empate
    assert np.isnan(expected_points(float("nan"), 1.0))


def test_rest_days_count_from_the_previous_match_of_the_same_team_in_the_season() -> None:
    row = _built().set_index(["match_id", "team_id"])
    assert np.isnan(row.loc[(1, 1), "rest_days"])  # primero de la temporada
    assert row.loc[(2, 1), "rest_days"] == 7
    assert row.loc[(5, 1), "rest_days"] == (pd.Timestamp("2025-08-08") - pd.Timestamp("2025-02-08")).days  # el anulado de otros equipos no cuenta
    assert np.isnan(row.loc[(7, 1), "rest_days"])  # 2024: no toma el de 2025


def test_the_score_state_minutes_use_the_goals_only_when_they_add_up_to_the_score() -> None:
    row = _built().set_index(["match_id", "team_id"])
    # partido 1: 2-0 con goles al 10' y 70' del equipo 1: gana 80 de 90
    assert (row.loc[(1, 1), "lead_minutes"], row.loc[(1, 1), "level_minutes"], row.loc[(1, 1), "trail_minutes"]) == (80, 10, 0)
    assert (row.loc[(1, 2), "lead_minutes"], row.loc[(1, 2), "trail_minutes"]) == (0, 80)
    # partido 2: 1-1 con goles al 20' (3) y 80' (1): equipo 1 pierde 60, empata 30
    assert (row.loc[(2, 1), "trail_minutes"], row.loc[(2, 1), "level_minutes"], row.loc[(2, 1), "lead_minutes"]) == (60, 30, 0)
    # partido 6: 0-1 con un solo tiro de gol, al 50' del equipo 1: el gol cuadra con el marcador, así que el equipo 2 pierde 40
    assert row.loc[(6, 1), "lead_minutes"] == 40 and row.loc[(6, 2), "trail_minutes"] == 40
    assert np.isnan(row.loc[(5, 1), "lead_minutes"])  # sin goles registrados no se inventa


def _league() -> pd.DataFrame:
    """Tres equipos en una temporada: el equipo 1 es el mejor en puntos y el 3 el peor en goles en contra."""
    rows = []
    for team, pts, ga, xga in ((1, 3, 0, 0.5), (2, 1, 1, 1.0), (3, 0, 3, 2.0)):
        rows.append({"season": 2025, "tournament": "Apertura", "match_id": team, "team_id": team, "is_home": True, "gf": 1, "ga": ga, "points": pts, "clean_sheet": ga == 0, "xg": 1.0, "xga": xga})
    return pd.DataFrame(rows)


def test_each_metric_has_value_rank_and_a_z_where_positive_is_better_even_for_lower_is_better_metrics() -> None:
    table = team_season_table(_league()).set_index(["tournament", "team_id", "metric"])
    assert table.loc[("Apertura", 1, "points_per_match"), "rank"] == 1 and table.loc[("Apertura", 3, "points_per_match"), "rank"] == 3
    assert table.loc[("Apertura", 1, "ga_per_match"), "rank"] == 1  # menos goles en contra = mejor
    assert table.loc[("Apertura", 1, "ga_per_match"), "z"] > 0 > table.loc[("Apertura", 3, "ga_per_match"), "z"]
    assert table.loc[("Apertura", 1, "points_per_match"), "pool"] == 3


def test_the_accumulated_row_pools_both_tournaments_of_a_season() -> None:
    frame = pd.concat([_league(), _league().assign(tournament="Clausura", match_id=lambda f: f["match_id"] + 10)], ignore_index=True)
    table = team_season_table(frame).set_index(["tournament", "team_id", "metric"])
    assert table.loc[("Acumulada", 1, "matches"), "value"] == 2 and table.loc[("Apertura", 1, "matches"), "value"] == 1
    assert table.loc[("Acumulada", 1, "points_per_match"), "value"] == 3


def test_seasons_with_a_different_number_of_teams_are_ranked_inside_their_own_league() -> None:
    other = _league().assign(season=2024, match_id=lambda f: f["match_id"] + 100)
    other = other[other["team_id"] != 3]
    table = team_season_table(pd.concat([_league(), other], ignore_index=True)).set_index(["season", "tournament", "team_id", "metric"])
    assert table.loc[(2025, "Apertura", 2, "points_per_match"), "pool"] == 3 and table.loc[(2024, "Apertura", 2, "points_per_match"), "pool"] == 2
    assert table.loc[(2024, "Apertura", 2, "points_per_match"), "rank"] == 2


def test_a_metric_without_data_has_no_row_and_the_mean_ignores_the_missing_matches() -> None:
    frame = _league()
    frame.loc[frame["team_id"] == 3, "xga"] = np.nan
    table = team_season_table(frame).set_index(["tournament", "team_id", "metric"])
    assert ("Apertura", 3, "xga_per_match") not in table.index
    assert table.loc[("Apertura", 2, "xga_per_match"), "pool"] == 2


def test_rest_days_count_calendar_days_even_with_a_kickoff_time() -> None:
    matches = _matches().assign(date=lambda f: f["date"] + pd.to_timedelta([20, 15, 15, 15, 15, 15, 15], unit="h"))
    matches.loc[matches["match_id"] == 2, "date"] = pd.Timestamp("2025-02-08 13:00")  # 6 d 17 h después del primero: son 7 días de calendario
    row = team_match_table(matches, _shots(), _stats()).set_index(["match_id", "team_id"])
    assert row.loc[(2, 1), "rest_days"] == 7


def test_the_poisson_sum_is_exact_for_a_high_xg() -> None:
    from scipy.stats import skellam

    win, draw = 1 - skellam.cdf(0, 5.0, 1.0), skellam.pmf(0, 5.0, 1.0)
    assert math.isclose(expected_points(5.0, 1.0), 3 * win + draw, abs_tol=1e-6)


def test_the_season_totals_are_ranked_per_match_with_data_so_missing_shots_do_not_win_a_rank() -> None:
    rows = []
    for team, matches_with_data, pens in ((1, 2, 2), (2, 20, 2)):  # el 1 tiene 2 penales en 2 partidos con datos; el 2, los mismos en 20
        for index in range(20):
            has = index < matches_with_data
            rows.append({"season": 2025, "tournament": "Apertura", "match_id": team * 100 + index, "team_id": team, "is_home": True, "gf": 1, "ga": 1, "points": 1, "clean_sheet": False,
                         "pens_against": (1 if index < pens else 0) if has else np.nan})
    table = team_season_table(pd.DataFrame(rows)).set_index(["tournament", "team_id", "metric"])
    assert table.loc[("Acumulada", 1, "pens_against_total"), "rank"] > table.loc[("Acumulada", 2, "pens_against_total"), "rank"]  # peor, no empatado ni mejor
    assert table.loc[("Acumulada", 1, "pens_against_total"), "value"] == 2  # el valor sigue siendo el total


def test_goals_that_do_not_add_up_to_the_score_leave_the_minutes_null() -> None:
    shots = _shots()
    shots = shots[~((shots["match_id"] == 1) & (shots["minute"] == 70))]  # el 2-0 del partido 1 solo tiene un tiro de gol: el otro pudo ser un autogol
    row = team_match_table(_matches(), shots, _stats()).set_index(["match_id", "team_id"])
    assert np.isnan(row.loc[(1, 1), "lead_minutes"]) and np.isnan(row.loc[(1, 2), "trail_minutes"])
    assert row.loc[(2, 1), "trail_minutes"] == 60  # los demás partidos no se tocan


def test_a_postponed_result_with_a_desk_score_is_a_row_marked_administrative_without_shots() -> None:
    matches = _matches().copy()
    matches.loc[matches["match_id"] == 4, ["home_score", "away_score"]] = [3, 0]  # aplazado con 3-0 de escritorio
    row = team_match_table(matches, _shots(), _stats()).set_index(["match_id", "team_id"])
    assert row.loc[(4, 2), "administrative"] and row.loc[(4, 2), "points"] == 3 and np.isnan(row.loc[(4, 2), "xg"])
    assert not row.loc[(1, 1), "administrative"]
