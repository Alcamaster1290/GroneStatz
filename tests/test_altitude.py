from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from gronestats.analysis import altitude


def test_the_band_follows_the_cuts_and_their_edges() -> None:
    assert altitude.band(1499) == "llano" and altitude.band(0) == "llano"
    assert altitude.band(1500) == "media" and altitude.band(1999) == "media"  # entre los cortes no es ni llano ni altura
    assert altitude.band(2000) == "altura" and altitude.band(3825) == "altura"


def test_a_venue_without_altitude_is_in_no_band() -> None:
    assert altitude.band(None) is None and altitude.band(np.nan) is None and altitude.band(pd.NA) is None


def test_the_mask_keeps_everything_for_todas_and_only_the_band_otherwise() -> None:
    meters = pd.Series([100.0, None, 1700.0, 3300.0], index=[10, 11, 12, 13])

    assert altitude.mask(meters, "todas").tolist() == [True, True, True, True]  # también el que no tiene altitud
    assert altitude.mask(meters, "llano").tolist() == [True, False, False, False]
    assert altitude.mask(meters, "altura").tolist() == [False, False, False, True]
    with pytest.raises(ValueError):
        altitude.mask(meters, "cielo")


def test_the_cuts_are_read_when_called_so_they_can_be_changed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(altitude, "LLANO_MAX_M", 250)
    monkeypatch.setattr(altitude, "ALTURA_MIN_M", 300)

    assert [altitude.band(value) for value in (100, 249, 250, 299, 300)] == ["llano", "llano", "media", "media", "altura"]


def test_the_cut_text_says_the_meters_with_a_thousands_dot() -> None:
    assert altitude.cut_text("llano") == "menos de 1.500 m"
    assert altitude.cut_text("altura") == "2.000 m o más"


def test_points_percentage_is_over_three_per_match_and_empty_without_matches() -> None:
    assert altitude.points_pct(2, 4, 2) == pytest.approx(10 / 24)
    assert altitude.points_pct(0, 0, 0) is None


def test_the_rounding_goes_half_up_not_to_the_even() -> None:
    assert altitude.round_pct(3 / 24) == 13  # 12,5 %: round() daría 12
    assert [altitude.round_pct(value) for value in (10 / 24, 6 / 24, 1 / 24, 0.0, 1.0)] == [42, 25, 4, 0, 100]
