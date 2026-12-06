from __future__ import annotations

import pandas as pd

from gronestats.analysis.clean_sheets import CLEAN_SHEET_MIN_MINUTES, involvement, summarize, team_games


def _matches(rows: list[tuple]) -> pd.DataFrame:
    """(partido, fecha, local, visitante, goles local, goles visitante, estado)"""
    frame = pd.DataFrame(rows, columns=["match_id", "date", "home_id", "away_id", "home_score", "away_score", "status"])
    frame["date"] = pd.to_datetime(frame["date"])
    frame["season"], frame["tournament"], frame["round_number"] = 2026, "Liga 1, Apertura", 1
    return frame


def _minutes(rows: list[tuple]) -> pd.DataFrame:
    """(partido, equipo, minutos) de un solo jugador"""
    return pd.DataFrame(rows, columns=["match_id", "team_id", "minutesplayed"])


def test_team_games_gives_one_row_per_team_with_goals_for_and_against() -> None:
    games = team_games(_matches([(1, "2026-02-01", 1, 2, 2, 0, None)]))

    by_team = games.set_index("team_id")
    assert by_team.loc[1, ["goals_for", "goals_against", "is_home", "rival_id"]].tolist() == [2, 0, True, 2]
    assert by_team.loc[2, ["goals_for", "goals_against", "is_home", "rival_id"]].tolist() == [0, 2, False, 1]


def test_team_games_skips_unplayed_annulled_and_awarded_matches() -> None:
    games = team_games(_matches([(1, "2026-02-01", 1, 2, None, None, "postponed"), (2, "2026-02-08", 1, 2, 0, 0, "annulled"), (3, "2026-02-15", 1, 2, 3, 0, "awarded"), (4, "2026-02-22", 1, 2, 0, 0, None)]))

    assert set(games["match_id"]) == {4}


def test_a_player_is_with_when_he_played_the_minimum_partial_when_less_and_out_when_not_at_all() -> None:
    games = team_games(_matches([(1, "2026-02-01", 1, 2, 0, 0, None), (2, "2026-02-08", 2, 1, 1, 0, None), (3, "2026-02-15", 1, 3, 0, 2, None), (4, "2026-02-22", 1, 2, 1, 1, None)]))
    mine = involvement(_minutes([(1, 1, CLEAN_SHEET_MIN_MINUTES), (2, 1, CLEAN_SHEET_MIN_MINUTES - 1), (4, 1, 90)]), games)

    assert dict(zip(mine["match_id"], mine["stint"])) == {1: "with", 2: "partial", 3: "out", 4: "with"}
    assert dict(zip(mine["match_id"], mine["clean_sheet"])) == {1: True, 2: False, 3: False, 4: False}  # en el 2 el equipo (visita) recibió un gol


def test_matches_before_his_first_and_after_his_last_game_with_the_team_are_not_without_him() -> None:
    games = team_games(_matches([(1, "2026-02-01", 1, 2, 0, 0, None), (2, "2026-02-08", 1, 2, 0, 0, None), (3, "2026-02-15", 1, 2, 0, 0, None), (4, "2026-02-22", 1, 2, 0, 0, None)]))
    mine = involvement(_minutes([(2, 1, 90), (3, 1, 90)]), games)

    assert set(mine["match_id"]) == {2, 3}  # el 1 fue antes de que llegara y el 4 después de que se fue


def test_a_player_with_two_teams_in_the_season_is_compared_with_each_teams_own_matches() -> None:
    games = team_games(
        _matches(
            [(1, "2026-02-01", 1, 2, 0, 0, None), (2, "2026-02-08", 1, 2, 1, 0, None), (3, "2026-02-15", 1, 2, 0, 0, None), (4, "2026-02-22", 3, 2, 0, 0, None), (5, "2026-03-01", 3, 2, 0, 1, None), (6, "2026-03-08", 3, 2, 2, 0, None)]
        )
    )
    mine = involvement(_minutes([(1, 1, 90), (3, 1, 90), (4, 3, 90), (6, 3, 90)]), games)

    assert dict(zip(mine["match_id"], mine["stint"])) == {1: "with", 2: "out", 3: "with", 4: "with", 5: "out", 6: "with"}  # cada equipo tiene su propia ventana


def test_a_player_without_appearances_gives_an_empty_frame() -> None:
    games = team_games(_matches([(1, "2026-02-01", 1, 2, 0, 0, None)]))

    assert involvement(_minutes([]), games).empty
    assert involvement(_minutes([(1, 1, 0)]), games).empty  # 0 minutos no es haber jugado


def test_summary_counts_clean_sheets_and_goals_with_and_without_him() -> None:
    games = team_games(_matches([(1, "2026-02-01", 1, 2, 0, 0, None), (2, "2026-02-08", 1, 2, 2, 1, None), (3, "2026-02-15", 1, 2, 0, 3, None), (4, "2026-02-22", 1, 2, 1, 0, None), (5, "2026-03-01", 1, 2, 0, 0, None)]))
    mine = involvement(_minutes([(1, 1, 90), (2, 1, 90), (4, 1, 70), (5, 1, 30)]), games)
    result = summarize(mine)

    assert result["with"] == {"matches": 3, "clean_sheets": 2, "goals_against": 1}  # 1: 0-0, 2: recibió 1, 4: valla
    assert result["without"] == {"matches": 1, "clean_sheets": 0, "goals_against": 3}  # el 3 sin él: perdió 0-3
    assert result["partial"] == 1  # 30 minutos en el 5: no cuenta ni con ni sin él


def test_summary_of_nothing_is_zeros() -> None:
    result = summarize(involvement(_minutes([]), team_games(_matches([(1, "2026-02-01", 1, 2, 0, 0, None)]))))

    assert result == {"with": {"matches": 0, "clean_sheets": 0, "goals_against": 0}, "without": {"matches": 0, "clean_sheets": 0, "goals_against": 0}, "partial": 0}
