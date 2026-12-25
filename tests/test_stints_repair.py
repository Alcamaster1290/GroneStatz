"""Reparación de las filas que la ficha y SofaScore contradicen por más de 30 minutos (ver `repair` en analysis/stints.py): tres patrones y un resto que se degrada."""

from __future__ import annotations

import pandas as pd

from gronestats.analysis.stints import STINT_COLUMNS, repair


def frame(*rows) -> pd.DataFrame:
    """(player_id, titular, entra, sale, minutos, motivo, fuente, revisar)"""
    return pd.DataFrame(
        [{"player_id": p, "shirt_number": p, "is_starter": s, "minute_in": i, "minute_out": o, "minutes": m, "exit_reason": r, "source": src, "review": rev} for p, s, i, o, m, r, src, rev in rows],
        columns=STINT_COLUMNS,
    )


def row(out: pd.DataFrame, player: int) -> pd.Series:
    return out[out["player_id"] == player].iloc[0]


def na(value) -> bool:
    return value is None or pd.isna(value)


def test_a_crossed_pair_gets_the_exit_back_on_the_player_who_left() -> None:
    """Alianza Lima 2022: la ficha saca a Ballón al 39' (SofaScore le da 90) y deja a Benítez sin salida (SofaScore le da 39)."""
    out, fixes = repair(frame((1, True, 0, 39, 90, "cambio", "dechalaca", True), (2, True, 0, None, 39, None, "dechalaca", True)))

    assert na(row(out, 1)["minute_out"]) and row(out, 2)["minute_out"] == 39 and row(out, 2)["exit_reason"] == "cambio"
    assert not out["review"].any() and set(out["source"]) == {"dechalaca"}
    assert [fix["motivo"] for fix in fixes] == ["intercambio"]


def test_a_substitute_whose_exit_equals_his_entry_hands_the_exit_to_the_starter_who_left() -> None:
    """Ayacucho 2022: el suplente entra al 56' y la ficha le pone también la salida al 56'; el titular sin salida jugó 56."""
    out, _ = repair(frame((1, False, 56, 56, 34, "cambio", "dechalaca", True), (2, True, 0, None, 56, None, "dechalaca", True)))

    assert na(row(out, 1)["minute_out"]) and row(out, 2)["minute_out"] == 56


def test_a_starter_without_exit_and_with_few_minutes_is_estimated_from_them() -> None:
    out, fixes = repair(frame((1, True, 0, None, 45, None, "dechalaca", True)))

    assert (row(out, 1)["minute_out"], row(out, 1)["source"], bool(row(out, 1)["review"])) == (45, "estimado", False)
    assert [fix["motivo"] for fix in fixes] == ["salida omitida"]


def test_a_red_card_that_does_not_fit_the_minutes_is_not_used() -> None:
    out, fixes = repair(frame((1, True, 0, 99, 16, "expulsion", "dechalaca", True)))

    assert (row(out, 1)["minute_out"], row(out, 1)["source"]) == (16, "estimado") and na(row(out, 1)["exit_reason"])
    assert [fix["motivo"] for fix in fixes] == ["roja inconsistente"]


def test_what_matches_no_pattern_is_degraded_to_an_estimate_instead_of_shown_wrong() -> None:
    out, fixes = repair(frame((1, True, 0, 82, 1, "cambio", "dechalaca", True), (2, False, 22, None, 14, None, "dechalaca", True)))

    assert (row(out, 1)["minute_out"], row(out, 1)["source"], bool(row(out, 1)["review"])) == (1, "estimado", False)
    assert (row(out, 2)["minute_in"], row(out, 2)["source"]) == (76, "estimado")
    assert {fix["motivo"] for fix in fixes} == {"degradada"}


def test_a_moderate_disagreement_and_clean_rows_are_left_alone() -> None:
    rows = frame((1, True, 0, 70, 62, "cambio", "dechalaca", True), (2, True, 0, None, 90, None, "dechalaca", False), (3, False, 60, None, 30, None, "estimado", False))
    out, fixes = repair(rows)

    assert fixes == []
    for column in ("minute_in", "minute_out", "source", "review"):
        assert list(out[column].astype(object).where(out[column].notna(), None)) == list(rows[column].astype(object).where(rows[column].notna(), None))
