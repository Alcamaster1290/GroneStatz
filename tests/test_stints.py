"""Minutos de entrada y salida de cada jugador en un partido: exactos (DeChalaca) o estimados con los minutos de SofaScore.

Todo se prueba sobre un equipo y un partido: `sofa` son los jugadores de SofaScore con minutos y `dech` las filas de la alineación de DeChalaca.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from gronestats.analysis.stints import STINT_COLUMNS, estimate_from_minutes, from_dechalaca, reconcile, repair


def sofa(*rows) -> pd.DataFrame:
    """(player_id, nombre, dorsal, titular, minutos)"""
    return pd.DataFrame(rows, columns=["player_id", "name", "shirt_number", "is_starter", "minutesplayed"])


def dech(*rows) -> pd.DataFrame:
    """(jugador, dorsal, titular, min_entra, min_sale)"""
    frame = pd.DataFrame(rows, columns=["jugador", "dorsal", "es_titular", "min_entra", "min_sale"])
    frame["player_key"] = frame["jugador"].map(lambda name: " ".join(sorted(name.replace(",", " ").lower().split())))
    return frame


def reds(*rows) -> pd.DataFrame:
    """(jugador, minuto)"""
    frame = pd.DataFrame(rows, columns=["jugador", "minuto"])
    frame["player_key"] = frame["jugador"].map(lambda name: " ".join(sorted(name.replace(",", " ").lower().split())))
    return frame


def by_player(frame: pd.DataFrame) -> dict[int, pd.Series]:
    return {int(row["player_id"]): row for _, row in frame.iterrows()}


def nan(value) -> bool:
    return value is None or (isinstance(value, float) and np.isnan(value)) or value is pd.NA


# ---- estimar solo con los minutos de SofaScore ----

def test_a_starter_who_plays_the_whole_match_has_no_exit_and_a_substitute_enters_with_the_minutes_left() -> None:
    rows = by_player(estimate_from_minutes(sofa((1, "A. Uno", 1, True, 90), (2, "B. Dos", 2, True, 67), (3, "C. Tres", 3, False, 23), (4, "D. Cuatro", 4, False, 0))))

    assert set(rows) == {1, 2, 3}  # quien no jugó no está
    assert rows[1]["minute_in"] == 0 and nan(rows[1]["minute_out"])
    assert (rows[2]["minute_in"], rows[2]["minute_out"]) == (0, 67)  # el titular que sale: se fue cuando cumplió sus minutos
    assert rows[3]["minute_in"] == 67 and nan(rows[3]["minute_out"])  # 90 − 23
    assert all(rows[p]["source"] == "estimado" and nan(rows[p]["exit_reason"]) for p in rows)


def test_an_unknown_starter_with_less_than_ninety_minutes_gets_no_minutes_instead_of_a_guess() -> None:
    rows = by_player(estimate_from_minutes(sofa((1, "A. Uno", 1, None, 90), (2, "B. Dos", 2, None, 45))))

    assert bool(rows[1]["is_starter"]) and rows[1]["minute_in"] == 0  # 90 minutos solo los juega un titular
    assert nan(rows[2]["is_starter"]) and nan(rows[2]["minute_in"]) and nan(rows[2]["minute_out"])


def test_the_minutes_of_sofascore_are_kept() -> None:
    frame = estimate_from_minutes(sofa((1, "A. Uno", 1, True, 90), (2, "B. Dos", 2, False, 30)))
    assert list(frame.columns) == STINT_COLUMNS
    assert dict(zip(frame["player_id"], frame["minutes"])) == {1: 90, 2: 30}


# ---- exactos, con DeChalaca ----

def test_exact_minutes_are_paired_by_shirt_number() -> None:
    frame, unmatched = from_dechalaca(
        sofa((1, "Diego Prieto", 1, True, 90), (2, "Álex Valera", 9, True, 67), (3, "Luis Gómez", 13, False, 23), (4, "Jhon Soto", 20, False, 10)),
        dech(("Prieto, Diego", 1, True, np.nan, np.nan), ("Valera, Álex", 9, True, np.nan, 67.0), ("Gómez, Luis", 13, False, 67.0, np.nan), ("Soto, Jhon", 20, False, 80.0, np.nan), ("Banca, Uno", 33, False, np.nan, np.nan)),
        reds(),
    )
    rows = by_player(frame)

    assert unmatched == []  # el de la banca que no jugó no cuenta
    assert (rows[2]["minute_in"], rows[2]["minute_out"], rows[2]["exit_reason"]) == (0, 67, "cambio")
    assert rows[3]["minute_in"] == 67 and nan(rows[3]["minute_out"]) and nan(rows[3]["exit_reason"])
    assert rows[4]["minute_in"] == 80  # el minuto de la ficha, no el que saldría de restar a 90
    assert all(rows[p]["source"] == "dechalaca" and not rows[p]["review"] for p in rows)


def test_a_substitute_who_also_leaves_has_both_minutes() -> None:
    frame, _ = from_dechalaca(sofa((1, "Pedro Ruiz", 7, False, 30)), dech(("Ruiz, Pedro", 7, False, 45.0, 75.0)), reds())
    row = by_player(frame)[1]
    assert (row["minute_in"], row["minute_out"], row["exit_reason"]) == (45, 75, "cambio")


def test_a_red_card_is_the_exit_of_a_player_the_sheet_does_not_substitute() -> None:
    frame, _ = from_dechalaca(sofa((1, "Pedro Ruiz", 7, True, 65)), dech(("Ruiz, Pedro", 7, True, np.nan, np.nan)), reds(("Ruiz, Pedro", 65)))
    row = by_player(frame)[1]
    assert (row["minute_in"], row["minute_out"], row["exit_reason"]) == (0, 65, "expulsion")


def test_a_pairing_that_contradicts_the_minutes_is_marked_to_check_but_not_hidden() -> None:
    frame, _ = from_dechalaca(sofa((1, "Pedro Ruiz", 7, True, 90), (2, "Juan Soto", 8, True, 60)), dech(("Ruiz, Pedro", 7, True, np.nan, 50.0), ("Soto, Juan", 8, True, np.nan, 60.0)), reds())
    rows = by_player(frame)

    assert rows[1]["review"] and rows[1]["minute_out"] == 50  # la ficha dice 50' y SofaScore 90': se muestra lo de la ficha, marcado
    assert not rows[2]["review"]  # 60 minutos en cancha según las dos fuentes


def test_who_was_a_starter_for_each_source_is_checked() -> None:
    frame, _ = from_dechalaca(sofa((1, "Pedro Ruiz", 7, False, 90)), dech(("Ruiz, Pedro", 7, True, np.nan, np.nan)), reds())
    assert by_player(frame)[1]["review"]  # DeChalaca lo da de titular y SofaScore de suplente


def test_when_the_sheet_and_sofascore_disagree_on_who_started_sofascore_decides_and_the_row_stays_marked() -> None:
    # SofaScore: titular con 87'; la ficha lo da de suplente que entra al 40' (127 minutos: la degradaría a estimada con el titular equivocado)
    frame, _ = reconcile(sofa((1, "Pedro Ruiz", 7, True, 87)), dech(("Ruiz, Pedro", 7, False, 40.0, np.nan)), reds())
    repaired, _ = repair(frame)
    row = by_player(repaired)[1]

    assert row["is_starter"] == True and row["minute_in"] == 0 and row["review"]  # noqa: E712

    # SofaScore: suplente con 15'; la ficha lo da de titular que sale al 15': ya no sale como titular
    frame, _ = reconcile(sofa((2, "Juan Soto", 8, False, 15)), dech(("Soto, Juan", 8, True, np.nan, 15.0)), reds())
    repaired, _ = repair(frame)
    row = by_player(repaired)[2]

    assert row["is_starter"] == False and row["review"]  # noqa: E712


def test_when_sofascore_does_not_say_who_started_the_sheet_decides_without_a_warning() -> None:
    for unknown in (None, np.nan, pd.NA):
        frame, _ = from_dechalaca(sofa((1, "Pedro Ruiz", 7, unknown, 60), (2, "Juan Soto", 8, unknown, 20)), dech(("Ruiz, Pedro", 7, True, np.nan, 60.0), ("Soto, Juan", 8, False, 70.0, np.nan)), reds())
        rows = by_player(frame)

        assert rows[1]["is_starter"] == True and rows[1]["minute_in"] == 0 and not rows[1]["review"]  # noqa: E712
        assert rows[2]["is_starter"] == False and rows[2]["minute_in"] == 70 and not rows[2]["review"]  # noqa: E712


def test_a_unique_shirt_number_whose_names_share_no_word_is_kept_but_marked_to_check() -> None:
    # el dorsal 6 es único en SofaScore, pero la ficha lo da a otra persona: pasa a la tabla marcada, no como exacta limpia
    frame, unmatched = from_dechalaca(sofa((1, "Emilio Saba", 6, True, 90), (2, "Pedro Ruiz", 7, True, 90)), dech(("Viera, Gustavo", 6, True, np.nan, np.nan), ("Ruiz, Pedro", 7, True, np.nan, np.nan)), reds())
    rows = by_player(frame)

    assert rows[1]["review"] and rows[1]["source"] == "dechalaca" and not unmatched  # se conserva (no se inventa un descarte) pero se marca
    assert not rows[2]["review"]  # el mismo dorsal y el mismo nombre no se tocan


def test_a_repeated_shirt_number_is_resolved_by_name_and_otherwise_left_unmatched() -> None:
    both = sofa((1, "Carlos Ramos", 9, True, 90), (2, "Mario Vega", 9, False, 20))
    frame, unmatched = from_dechalaca(both, dech(("Ramos, Carlos", 9, True, np.nan, np.nan), ("Vega, Mario", 9, False, 70.0, np.nan)), reds())
    rows = by_player(frame)
    assert unmatched == [] and rows[2]["minute_in"] == 70 and rows[1]["minute_in"] == 0

    frame, unmatched = from_dechalaca(both, dech(("Zapata, Otro", 9, True, np.nan, np.nan)), reds())  # el nombre no se parece a ninguno: no se adivina
    assert frame.empty and [item["motivo"] for item in unmatched] == ["dorsal repetido y nombre sin pareja"]


def test_a_player_of_the_sheet_without_a_pair_in_sofascore_is_reported_not_dropped_silently() -> None:
    frame, unmatched = from_dechalaca(sofa((1, "Pedro Ruiz", 7, True, 90)), dech(("Ruiz, Pedro", 7, True, np.nan, np.nan), ("Fantasma, Uno", 55, True, np.nan, np.nan)), reds())
    assert list(frame["player_id"]) == [1]
    assert [(item["jugador"], item["motivo"]) for item in unmatched] == [("Fantasma, Uno", "dorsal sin jugador en SofaScore")]


# ---- el conjunto ----

def test_reconcile_uses_the_exact_minutes_where_they_pair_and_estimates_the_rest() -> None:
    frame, unmatched = reconcile(
        sofa((1, "Diego Prieto", 1, True, 90), (2, "Álex Valera", 9, True, 67), (3, "Luis Gómez", 13, False, 23), (5, "Sin Ficha", 44, False, 12)),
        dech(("Prieto, Diego", 1, True, np.nan, np.nan), ("Valera, Álex", 9, True, np.nan, 67.0), ("Gómez, Luis", 13, False, 67.0, np.nan)),
        reds(),
    )
    rows = by_player(frame)

    assert unmatched == []
    assert {p: rows[p]["source"] for p in rows} == {1: "dechalaca", 2: "dechalaca", 3: "dechalaca", 5: "estimado"}  # el de dorsal 44 no está en la ficha: se estima
    assert rows[5]["minute_in"] == 78  # 90 − 12


def test_without_a_sheet_everything_is_an_estimate() -> None:
    frame, unmatched = reconcile(sofa((1, "A. Uno", 1, True, 90), (2, "B. Dos", 2, False, 30)), None, None)
    assert unmatched == [] and set(frame["source"]) == {"estimado"} and len(frame) == 2


# ---- segunda pasada: rescatar por nombre al que el dorsal no empareja ----

def test_a_player_whose_shirt_number_differs_between_sources_is_paired_by_a_name_of_two_words() -> None:
    frame, unmatched = from_dechalaca(sofa((1, "Adrián Fernández", 37, True, 90)), dech(("Fernández, Adrián", 36, True, np.nan, np.nan)), reds())  # la ficha dice 36 y SofaScore 37

    assert unmatched == [] and list(frame["player_id"]) == [1] and frame.iloc[0]["source"] == "dechalaca"


def test_a_single_shared_word_is_not_enough_to_pair_by_name() -> None:
    """«Oliva, Yamir» y «Edhu Oliva» comparten el apellido y los minutos cuadran, pero son dos personas: no se adivina."""
    frame, unmatched = from_dechalaca(sofa((1, "Edhu Oliva", 40, True, 90)), dech(("Oliva, Yamir", 22, True, np.nan, np.nan)), reds())

    assert frame.empty and [item["motivo"] for item in unmatched] == ["dorsal sin jugador en SofaScore"]


def test_a_name_that_matches_but_whose_minutes_do_not_add_up_is_not_paired() -> None:
    frame, unmatched = from_dechalaca(sofa((1, "Adrián Fernández", 37, True, 90)), dech(("Fernández, Adrián", 36, True, np.nan, 50.0)), reds())  # la ficha lo saca al 50' y SofaScore le da 90

    assert frame.empty and len(unmatched) == 1


def test_two_equally_good_names_leave_the_player_unpaired() -> None:
    both = sofa((1, "Carlos Ruiz Vega", 5, True, 90), (2, "Carlos Ruiz Soto", 6, True, 90))
    frame, unmatched = from_dechalaca(both, dech(("Ruiz, Carlos", 33, True, np.nan, np.nan)), reds())

    assert frame.empty and len(unmatched) == 1


def test_a_player_already_paired_by_shirt_number_cannot_be_taken_again_by_name() -> None:
    frame, unmatched = from_dechalaca(
        sofa((1, "Adrián Fernández", 9, True, 90)), dech(("Fernández, Adrián", 9, True, np.nan, np.nan), ("Fernández, Adrián", 55, False, 70.0, np.nan)), reds()
    )
    assert list(frame["player_id"]) == [1] and len(unmatched) == 1


# ---- amarillas por jugador (solo de la ficha, solo con pareja segura) ----

def test_a_paired_player_carries_the_yellow_cards_of_the_sheet_and_a_clean_one_has_zero() -> None:
    frame, _ = reconcile(
        sofa((1, "Pedro Ruiz", 7, True, 90), (2, "Juan Soto", 8, True, 90)),
        dech(("Ruiz, Pedro", 7, True, np.nan, np.nan), ("Soto, Juan", 8, True, np.nan, np.nan)),
        reds(),
        reds(("Ruiz, Pedro", 30), ("Pedro Ruiz", 77)),  # dos amarillas: `reds()` solo arma la tabla jugador, minuto
    )
    rows = by_player(frame)

    assert rows[1]["yellows"] == 2 and rows[2]["yellows"] == 0


def test_the_yellow_cards_are_unknown_not_zero_when_there_is_no_sheet_or_the_pairing_is_doubtful() -> None:
    estimated, _ = reconcile(sofa((1, "Pedro Ruiz", 7, True, 90)), None, None, None)
    assert nan(by_player(estimated)[1]["yellows"])

    doubtful, _ = reconcile(sofa((1, "Pedro Ruiz", 7, True, 90)), dech(("Otro Nombre", 7, True, np.nan, np.nan)), reds(), reds(("Otro Nombre", 20)))
    assert nan(by_player(doubtful)[1]["yellows"])  # el dorsal los junta pero los nombres no comparten una palabra: la tarjeta puede ser de otro


def test_a_row_degraded_to_estimated_loses_its_cards_because_its_pairing_is_not_trusted() -> None:
    frame, _ = reconcile(sofa((1, "Pedro Ruiz", 7, True, 40)), dech(("Ruiz, Pedro", 7, True, np.nan, 85.0)), reds(), reds(("Ruiz, Pedro", 10)))
    assert by_player(frame)[1]["yellows"] == 1  # la ficha lo hace jugar 85 y SofaScore 40: aún sin reparar

    repaired, _ = repair(frame)
    row = by_player(repaired)[1]

    assert row["source"] == "estimado" and nan(row["yellows"])
