"""Posición estándar estimada con la posición media: letra del puesto, carril (`y`, 0 = derecha del que ataca) y profundidad (`x`)."""

from __future__ import annotations

import pytest

from gronestats.analysis.positions import LABELS, standard_position


def test_the_goalkeeper_needs_no_coordinates() -> None:
    assert standard_position("G", None, None) == "POR"


BACK_FOUR = [18.0, 38.0, 62.0, 80.0]  # lateral derecho, dos centrales, lateral izquierdo (el derecho es el de `y` baja)


@pytest.mark.parametrize(("y", "expected"), [(18.0, "LD"), (38.0, "DFC"), (62.0, "DFC"), (80.0, "LI")])
def test_a_starter_is_a_full_back_when_he_is_one_of_the_two_outermost_of_the_line(y: float, expected: str) -> None:
    assert standard_position("D", 38.0, y, BACK_FOUR) == expected


def test_a_wide_centre_back_is_not_a_full_back_if_the_real_full_backs_are_wider() -> None:
    line = [12.0, 28.0, 60.0, 88.0]  # el central derecho juega abierto (28), pero el lateral va por fuera (12)
    assert standard_position("D", 38.0, 28.0, line) == "DFC"
    assert standard_position("D", 38.0, 12.0, line) == "LD"


def test_a_back_three_has_only_central_defenders() -> None:
    assert standard_position("D", 38.0, 15.0, [15.0, 50.0, 85.0]) == "DFC"


def test_a_back_five_has_full_backs_on_the_outside_and_three_centre_backs() -> None:
    line = [12.0, 33.0, 50.0, 67.0, 88.0]
    assert [standard_position("D", 38.0, y, line) for y in line] == ["LD", "DFC", "DFC", "DFC", "LI"]


def test_a_substitute_has_no_line_so_only_a_very_wide_lane_makes_him_a_full_back() -> None:
    assert standard_position("D", 38.0, 20.0) == "LD"
    assert standard_position("D", 38.0, 80.0) == "LI"
    assert standard_position("D", 38.0, 30.0) == "DFC"
    assert standard_position("D", 38.0, 50.0) == "DFC"


def test_a_line_with_fewer_than_three_starters_falls_back_to_the_lane() -> None:
    assert standard_position("D", 38.0, 20.0, [20.0, 50.0]) == "LD"


@pytest.mark.parametrize(
    ("x", "y", "expected"),
    [(44.0, 50.0, "MCD"), (47.9, 50.0, "MCD"), (48.0, 50.0, "MC"), (55.0, 40.0, "MC"), (59.9, 50.0, "MC"), (60.0, 50.0, "MCO"), (66.0, 55.0, "MCO"), (55.0, 20.0, "MD"), (55.0, 80.0, "MI")],
)
def test_midfielders_split_by_lane_then_depth(x: float, y: float, expected: str) -> None:
    assert standard_position("M", x, y) == expected


@pytest.mark.parametrize(("y", "expected"), [(20.0, "ED"), (80.0, "EI"), (50.0, "DC"), (45.0, "DC")])
def test_forwards_are_wingers_on_the_flanks_and_centre_forwards_inside(y: float, expected: str) -> None:
    assert standard_position("F", 64.0, y) == expected


def test_missing_letter_or_coordinates_give_no_position() -> None:
    assert standard_position(None, 50.0, 50.0) is None
    assert standard_position("X", 50.0, 50.0) is None
    assert standard_position("M", None, 50.0) is None
    assert standard_position("D", 40.0, None) is None


def test_every_code_has_a_label() -> None:
    codes = {standard_position(letter, x, y, d) for letter in "GDMF" for x in (30.0, 50.0, 70.0) for y in (10.0, 50.0, 90.0) for d in (None, [10.0, 50.0, 90.0], [10.0, 30.0, 70.0, 90.0])}
    assert codes <= set(LABELS)
