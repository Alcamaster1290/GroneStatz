from __future__ import annotations

import pandas as pd

from gronestats.analysis.clean_sheets import CLEAN_SHEET_MIN_MINUTES, clean_sheets


def _matches(rows: list[tuple]) -> pd.DataFrame:
    """(partido, local, visitante, goles local, goles visitante, estado)"""
    return pd.DataFrame(rows, columns=["match_id", "home_id", "away_id", "home_score", "away_score", "status"])


def _appearances(rows: list[tuple]) -> pd.DataFrame:
    """(partido, jugador, equipo, posición, minutos)"""
    return pd.DataFrame(rows, columns=["match_id", "player_id", "team_id", "position", "minutesplayed"])


def test_a_clean_sheet_is_a_match_where_the_keeper_played_and_his_team_conceded_nothing() -> None:
    matches = _matches([(1, 1, 2, 1, 0, None), (2, 2, 1, 0, 0, None), (3, 1, 3, 0, 2, None), (4, 3, 1, 1, 1, None)])
    appearances = _appearances(
        [
            (1, 10, 1, "G", 90), (1, 20, 2, "G", 90),  # el 1 deja la valla en cero de local; el 2 recibió un gol
            (2, 10, 1, "G", 90), (2, 20, 2, "G", 90),  # 0-0: valla para los dos, el 1 de visita
            (3, 10, 1, "G", 90), (3, 30, 3, "G", 90),  # el 3 gana 2-0 de visita: valla del 3, no del 1
            (4, 10, 1, "G", 90), (4, 30, 3, "G", 90),  # 1-1: ninguno
        ]
    )
    result = clean_sheets(appearances, matches)

    assert result.to_dict() == {10: 2, 20: 1, 30: 1}  # el de visita se cuenta con los goles del local, y al revés


def test_only_goalkeepers_with_enough_minutes_count() -> None:
    matches = _matches([(1, 1, 2, 0, 0, None), (2, 1, 2, 0, 0, None)])
    appearances = _appearances([(1, 10, 1, "G", CLEAN_SHEET_MIN_MINUTES), (1, 11, 1, "D", 90), (2, 12, 1, "G", CLEAN_SHEET_MIN_MINUTES - 1), (2, 10, 1, "G", 20)])

    assert clean_sheets(appearances, matches).to_dict() == {10: 1}  # 60 minutos justos cuentan; 59, 20 y un defensa no
    assert clean_sheets(appearances, matches, min_minutes=1).to_dict() == {10: 2, 12: 1}


def test_unplayed_annulled_and_awarded_matches_do_not_count() -> None:
    matches = _matches([(1, 1, 2, None, None, "postponed"), (2, 1, 2, 0, 0, "annulled"), (3, 1, 2, 3, 0, "awarded"), (4, 1, 2, 2, 0, "finished")])
    appearances = _appearances([(match_id, 10, 1, "G", 90) for match_id in (1, 2, 3, 4)])

    assert clean_sheets(appearances, matches).to_dict() == {10: 1}  # solo el partido jugado


def test_nobody_with_a_clean_sheet_gives_an_empty_series() -> None:
    result = clean_sheets(_appearances([(1, 10, 1, "G", 90)]), _matches([(1, 1, 2, 0, 3, None)]))

    assert result.empty
