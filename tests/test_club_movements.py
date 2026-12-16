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
