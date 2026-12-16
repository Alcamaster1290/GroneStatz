"""Movimientos de clubes: `gronestats/analysis/club_movements.py`."""

from __future__ import annotations

import pandas as pd
import pytest

from gronestats.analysis.club_movements import normalize_calendar_status


@pytest.mark.parametrize(
    "status, home, away, walkover, expected",
    [
        ("annulled", 1, 0, False, "annulled"),
        ("Annulled", None, None, False, "annulled"),
        ("awarded", 3, 0, False, "awarded"),
        (None, 3, 0, True, "awarded"),
        ("postponed", 3, 0, False, "awarded"),
        ("canceled", 3, 0, False, "awarded"),
        ("postponed", None, None, False, "postponed"),
        ("finished", 2, 1, False, "played"),
        (None, 2, 1, False, "played"),
        (float("nan"), 0, 0, False, "played"),
        ("finished", None, None, False, "postponed"),
    ],
)
def test_calendar_status_is_the_same_word_for_every_league_and_season(status, home, away, walkover, expected) -> None:
    assert normalize_calendar_status(status, home, away, walkover) == expected


from gronestats.analysis.club_movements import build_club_seasons


def test_liga_1_clubs_get_one_row_per_season_with_their_dates() -> None:
    matches = pd.DataFrame({"season": [2025, 2025, 2026], "home_id": [1, 2, 1], "away_id": [2, 3, 3], "date": pd.to_datetime(["2025-02-01", "2025-02-08", "2026-02-01"])})
    teams = pd.DataFrame({"team_id": [1, 2, 3], "name": ["Alfa", "Beta", "Gama"]})

    frame = build_club_seasons(matches, teams)

    row = frame[(frame["season"] == 2025) & (frame["club_id"] == "2")].iloc[0]
    assert (row["liga"], row["name"], row["n_matches"], row["first_date"], row["last_date"]) == ("liga-1", "Beta", 2, "2025-02-01", "2025-02-08")
    assert set(frame[frame["season"] == 2026]["club_id"]) == {"1", "3"}


def test_a_competition_club_uses_its_team_id_when_it_has_one_and_its_key_when_not() -> None:
    group_teams = pd.DataFrame({"liga": ["liga-2"] * 3, "season": [2026] * 3, "phase": ["fase-regional"] * 3, "group_key": ["g1"] * 3, "club_key": ["cusco", "pirata", "nuevo"]})
    teams = pd.DataFrame({"club_key": ["cusco", "pirata", "nuevo"], "name": ["Cusco FC", "Pirata FC", "Club Nuevo"], "team_id": [2301, 5000, pd.NA]})
    matches = pd.DataFrame({"liga": ["liga-2"], "season": [2026], "home_key": ["cusco"], "away_key": ["pirata"], "date": ["2026-03-01"]})
    empty = pd.DataFrame(columns=["season", "home_id", "away_id", "date"])

    frame = build_club_seasons(empty, pd.DataFrame(columns=["team_id", "name"]), matches, teams, group_teams)

    by_key = frame.set_index("club_key")
    assert by_key.loc["cusco", "club_id"] == "2301" and by_key.loc["cusco", "n_matches"] == 1
    assert by_key.loc["nuevo", "club_id"] == "nuevo" and by_key.loc["nuevo", "n_matches"] == 0 and by_key.loc["nuevo", "first_date"] is None


def test_the_same_club_keeps_its_id_when_it_changes_league() -> None:
    liga1 = pd.DataFrame({"season": [2025], "home_id": [2301], "away_id": [7], "date": pd.to_datetime(["2025-03-01"])})
    teams = pd.DataFrame({"team_id": [2301, 7], "name": ["Cusco FC", "Otro"]})
    group_teams = pd.DataFrame({"liga": ["liga-2"], "season": [2022], "phase": ["apertura"], "group_key": ["g"], "club_key": ["cusco"]})
    comp_teams = pd.DataFrame({"club_key": ["cusco"], "name": ["Cusco FC"], "team_id": [2301]})

    frame = build_club_seasons(liga1, teams, None, comp_teams, group_teams)

    assert sorted(frame[frame["club_id"] == "2301"]["liga"]) == ["liga-1", "liga-2"]
