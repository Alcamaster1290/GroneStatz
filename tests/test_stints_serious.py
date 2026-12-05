"""Filas graves (más de 30 minutos de desfase con SofaScore): el intercambio de la regla R1 solo se hace entre una pareja sin competidores (ver `repair` en analysis/stints.py)."""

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


def test_two_starters_competing_for_one_exit_get_no_swap() -> None:
    """Caso real anonimizado (2024): la ficha saca al 83' a un titular que jugó 90; dos titulares sin salida jugaron 82 cada uno. No se sabe a cuál darle la salida: no se adivina."""
    out, fixes = repair(frame(
        (1, True, 0, 83, 90, "cambio", "dechalaca", True),
        (2, True, 0, None, 82, None, "dechalaca", True),
        (3, True, 0, None, 82, None, "dechalaca", True),
    ))

    assert "intercambio" not in [fix["motivo"] for fix in fixes]
    for player in (2, 3):  # sin pareja segura, cada uno sale al cumplir sus minutos (salida omitida, estimado)
        assert (row(out, player)["minute_out"], row(out, player)["source"]) == (82, "estimado")
    donor = row(out, 1)  # la salida de la ficha se queda donde estaba, marcada: su desfase (7) no es grave
    assert (donor["minute_out"], donor["source"], bool(donor["review"])) == (83, "dechalaca", True)


def test_one_starter_with_two_possible_exits_gets_no_swap() -> None:
    """Al revés: dos salidas de la ficha a 60' y 61' (de jugadores con 90) y un solo titular sin salida con 60: tampoco se elige."""
    out, fixes = repair(frame(
        (1, True, 0, 60, 90, "cambio", "dechalaca", True),
        (2, True, 0, 61, 90, "cambio", "dechalaca", True),
        (3, True, 0, None, 60, None, "dechalaca", True),
    ))

    assert "intercambio" not in [fix["motivo"] for fix in fixes]
    assert (row(out, 3)["minute_out"], row(out, 3)["source"]) == (60, "estimado")
    for player in (1, 2):  # 30 o 29 minutos de desfase: no son graves, siguen con la ficha y marcados
        assert row(out, player)["source"] == "dechalaca" and bool(row(out, player)["review"])


def test_a_red_card_in_added_time_to_a_player_who_finished_the_match_is_kept() -> None:
    """Casos reales (2023-2026): roja al 101' a un titular con 90 minutos, o al 90' (90+11) a un suplente que entró al 74' y jugó 27. Los incidentes de SofaScore confirman la roja."""
    out, fixes = repair(frame((1, True, 0, 101, 90, "expulsion", "dechalaca", True), (2, False, 74, 90, 27, "expulsion", "dechalaca", True)))

    assert fixes == []
    assert (row(out, 1)["minute_out"], row(out, 1)["exit_reason"], row(out, 1)["source"]) == (101, "expulsion", "dechalaca")
    assert (row(out, 2)["minute_in"], row(out, 2)["minute_out"], row(out, 2)["exit_reason"]) == (74, 90, "expulsion")


def test_a_red_card_in_added_time_to_a_player_who_left_early_is_still_dropped() -> None:
    """Sporting Cristal 2025: roja al 99' a quien jugó 16 minutos; es de otro jugador."""
    out, fixes = repair(frame((1, True, 0, 99, 16, "expulsion", "dechalaca", True)))

    assert [fix["motivo"] for fix in fixes] == ["roja inconsistente"] and row(out, 1)["minute_out"] == 16


def test_a_clean_pair_next_to_an_ambiguous_one_is_still_swapped() -> None:
    """Mismo partido real: una pareja limpia (salida al 72') al lado del caso ambiguo. La limpia se corrige; la ambigua no."""
    out, fixes = repair(frame(
        (1, True, 0, 72, 90, "cambio", "dechalaca", True),
        (2, True, 0, None, 72, None, "dechalaca", True),
        (3, True, 0, 83, 90, "cambio", "dechalaca", True),
        (4, True, 0, None, 82, None, "dechalaca", True),
        (5, True, 0, None, 82, None, "dechalaca", True),
    ))

    assert [fix["motivo"] for fix in fixes].count("intercambio") == 1
    assert na(row(out, 1)["minute_out"]) and (row(out, 2)["minute_out"], row(out, 2)["source"], bool(row(out, 2)["review"])) == (72, "dechalaca", False)
    assert row(out, 3)["minute_out"] == 83 and {row(out, 4)["source"], row(out, 5)["source"]} == {"estimado"}
