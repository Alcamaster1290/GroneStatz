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


def _sides(rows: list[tuple]) -> pd.DataFrame:
    """(match_id, team, rival, es local, goles a favor, en contra, altitud de la sede, día)"""
    return pd.DataFrame(rows, columns=["match_id", "team_id", "rival_id", "is_home", "gf", "ga", "altitude_m", "date"]).assign(date=lambda frame: pd.to_datetime(frame["date"]))


def test_the_usual_venue_of_a_club_is_the_median_altitude_of_its_home_matches() -> None:
    matches = pd.DataFrame({"home_id": [1, 1, 1, 2, 3], "altitude_m": [3300.0, 3300.0, 100.0, 144.0, None]})

    assert altitude.home_altitudes(matches).to_dict() == {1: 3300.0, 2: 144.0}  # el 3 no tiene altitud: no tiene sede habitual


def test_high_clubs_are_ranked_by_their_points_in_the_lowlands_and_the_effect_is_home_against_there() -> None:
    bases = pd.Series({1: 3300.0, 2: 2400.0, 3: 100.0, 4: 100.0})
    sides = _sides(
        [
            (1, 1, 3, False, 0, 1, 100, "2026-02-01"), (2, 1, 4, False, 2, 2, 100, "2026-03-01"), (3, 1, 3, True, 3, 0, 3300, "2026-03-08"),  # el 1 de visita en llano: P y E; de local: G
            (4, 2, 3, False, 1, 0, 100, "2026-02-02"), (5, 2, 4, False, 1, 0, 100, "2026-03-02"), (6, 2, 4, True, 0, 0, 2400, "2026-03-09"),  # el 2: G y G; de local: E
            (7, 1, 2, False, 0, 0, 2400, "2026-04-01"),  # sede de altura: no es llano
            (8, 3, 1, True, 0, 1, 100, "2026-02-01"),  # el 3 es de llano: no entra como club de altura
        ]
    )
    rows = altitude.club_rows(sides, bases, "altura", "llano")

    assert [row["team_id"] for row in rows] == [2, 1]  # el 2 saca 6/6 puntos; el 1, 1/6
    second, first = rows[0], rows[1]
    assert (second["played"], second["wins"], second["draws"], second["losses"], second["points"]) == (2, 2, 0, 0, 6)
    assert second["pct"] == pytest.approx(1.0) and second["home_pct"] == pytest.approx(1 / 3) and second["effect"] == pytest.approx(1 / 3 - 1.0)
    assert (first["played"], first["points"], first["pct"]) == (2, 1, pytest.approx(1 / 6)) and first["home_played"] == 1 and first["effect"] == pytest.approx(1.0 - 1 / 6)
    assert [match["match_id"] for match in first["matches"]] == [1, 2] and [match["result"] for match in first["matches"]] == ["P", "E"]
    assert first["base_altitude_m"] == 3300.0


def test_low_clubs_in_the_highlands_do_not_count_a_home_match_played_at_altitude_as_home() -> None:
    bases = pd.Series({3: 100.0, 1: 3300.0})
    sides = _sides(
        [
            (1, 3, 1, False, 0, 2, 3300, "2026-02-01"),  # visita en altura: perdió
            (2, 3, 1, True, 1, 0, 3300, "2026-03-01"),  # «local» de llano jugando en la sede del rival de altura: cuenta en altura pero no como de local
            (3, 3, 1, True, 2, 0, 100, "2026-03-08"),  # local en su sede de llano: de local
        ]
    )
    (row,) = altitude.club_rows(sides, bases, "llano", "altura")

    assert (row["played"], row["wins"], row["losses"], row["pct"]) == (2, 1, 1, pytest.approx(0.5))
    assert row["home_played"] == 1 and row["home_pct"] == pytest.approx(1.0) and row["effect"] == pytest.approx(0.5)


def test_a_club_without_matches_in_the_context_or_without_usual_venue_is_left_out() -> None:
    bases = pd.Series({1: 3300.0, 2: 3300.0})  # el 5 no tiene sede habitual
    sides = _sides([(1, 1, 3, False, 1, 0, 100, "2026-02-01"), (2, 2, 3, True, 1, 0, 3300, "2026-02-01"), (3, 5, 3, False, 1, 0, 100, "2026-02-01"), (4, 1, 3, False, 0, 0, None, "2026-02-02")])
    rows = altitude.club_rows(sides, bases, "altura", "llano")

    assert [row["team_id"] for row in rows] == [1] and rows[0]["played"] == 1  # sin altitud no cuenta; el 2 no jugó en el llano; el 5 no es club de altura
    assert altitude.club_rows(sides, pd.Series(dtype=float), "altura", "llano") == []


def test_a_club_with_no_home_match_in_its_kind_of_venue_has_no_effect() -> None:
    bases = pd.Series({1: 3300.0})
    (row,) = altitude.club_rows(_sides([(1, 1, 3, False, 1, 0, 100, "2026-02-01")]), bases, "altura", "llano")

    assert row["home_played"] == 0 and row["home_pct"] is None and row["effect"] is None


def test_points_percentage_is_over_three_per_match_and_empty_without_matches() -> None:
    assert altitude.points_pct(2, 4, 2) == pytest.approx(10 / 24)
    assert altitude.points_pct(0, 0, 0) is None


def test_the_rounding_goes_half_up_not_to_the_even() -> None:
    assert altitude.round_pct(3 / 24) == 13  # 12,5 %: round() daría 12
    assert [altitude.round_pct(value) for value in (10 / 24, 6 / 24, 1 / 24, 0.0, 1.0)] == [42, 25, 4, 0, 100]
