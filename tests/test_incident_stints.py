"""Minutos de entrada y salida con los incidentes de SofaScore (`analysis/incident_stints.py`).

Todo por `player_id`: ni dorsal ni nombre. Los formatos de penal, autogol y tanda NO se han visto en datos reales: sus pruebas usan fixtures SINTÉTICAS
(marcadas así) y solo fijan que no rompen nada.
"""

from __future__ import annotations

import pandas as pd

from gronestats.analysis.incident_stints import effective_minute, from_incidents, team_incidents
from gronestats.analysis.stints import STINT_COLUMNS


def sofa(*rows) -> pd.DataFrame:
    """(player_id, dorsal, titular, minutos)"""
    return pd.DataFrame(rows, columns=["player_id", "shirt_number", "is_starter", "minutesplayed"])


def sub(minute: int, out: int | None, into: int | None, *, added: int | None = None, cls: str = "regular", home: bool = True) -> dict:
    return {"type": "substitution", "class": cls, "minute": minute, "added_time": added, "is_home": home, "player_id": None, "player_name": None, "player_in_id": into, "player_out_id": out, "assist_id": None}


def card(minute: int, player: int | None, cls: str = "yellow", *, added: int | None = None, home: bool = True) -> dict:
    return {"type": "card", "class": cls, "minute": minute, "added_time": added, "is_home": home, "player_id": player, "player_name": "X", "player_in_id": None, "player_out_id": None, "assist_id": None}


def by_player(frame: pd.DataFrame) -> dict[int, pd.Series]:
    return {int(row["player_id"]): row for _, row in frame.iterrows()}


def nan(value) -> bool:
    return value is None or value is pd.NA or (isinstance(value, float) and value != value)


def base_team() -> pd.DataFrame:
    # 1 y 2 titulares: el 1 sale al 60' por el 3, el 2 juega todo; el 4 es suplente que no juega
    return sofa((1, 1, True, 60), (2, 2, True, 90), (3, 3, False, 30))


def test_the_effective_minute_adds_the_stoppage_time() -> None:
    assert effective_minute({"minute": 45, "added_time": 8}) == 53 and effective_minute({"minute": 90, "added_time": 2}) == 92 and effective_minute({"minute": 70, "added_time": None}) == 70
    assert effective_minute({"minute": None, "added_time": None}) is None


def test_substitutions_give_the_exact_minutes_by_player_id() -> None:
    frame, notes = from_incidents(base_team(), [sub(60, 1, 3)])
    rows = by_player(frame)

    assert list(frame.columns) == STINT_COLUMNS and notes == []
    assert (rows[1]["minute_in"], rows[1]["minute_out"], rows[1]["exit_reason"], rows[1]["source"], bool(rows[1]["review"])) == (0, 60, "cambio", "sofascore", False)
    assert (rows[3]["minute_in"], rows[3]["is_starter"], rows[3]["source"], bool(rows[3]["review"])) == (60, False, "sofascore", False) and nan(rows[3]["minute_out"])
    assert (rows[2]["minute_in"], rows[2]["source"]) == (0, "sofascore") and nan(rows[2]["minute_out"]) and nan(rows[2]["exit_reason"])


def test_a_substitution_in_the_stoppage_time_uses_minute_plus_added_time() -> None:
    team = sofa((1, 1, True, 53), (3, 3, False, 37))
    rows = by_player(from_incidents(team, [sub(45, 1, 3, added=8, cls="injury")])[0])
    assert (rows[1]["minute_out"], rows[3]["minute_in"]) == (53, 53) and not rows[1]["review"] and not rows[3]["review"]


def test_a_red_card_is_the_exit_with_the_reason_expulsion() -> None:
    team = sofa((1, 1, True, 70), (2, 2, True, 90))
    rows = by_player(from_incidents(team, [card(70, 1, "red")])[0])
    assert (rows[1]["minute_out"], rows[1]["exit_reason"], bool(rows[1]["review"]), rows[1]["yellows"]) == (70, "expulsion", False, 0)


def test_a_second_yellow_counts_one_yellow_and_the_red() -> None:
    team = sofa((1, 1, True, 80), (2, 2, True, 90))
    rows = by_player(from_incidents(team, [card(30, 1, "yellow"), card(80, 1, "yellowRed")])[0])
    assert (rows[1]["yellows"], rows[1]["minute_out"], rows[1]["exit_reason"]) == (2, 80, "expulsion")  # la amarilla previa y la que lleva a la roja
    # una yellowRed sola (sin la primera amarilla en la lista) cuenta una amarilla
    solo = by_player(from_incidents(team, [card(80, 1, "yellowRed")])[0])
    assert solo[1]["yellows"] == 1 and solo[1]["exit_reason"] == "expulsion"
    assert rows[2]["yellows"] == 0  # con incidentes y sin tarjetas, cero (no nulo)


def test_a_card_without_player_or_with_negative_minute_is_staff_and_touches_nobody() -> None:
    team = sofa((1, 1, True, 90), (2, 2, True, 90))
    frame, notes = from_incidents(team, [card(-5, None, "yellow")])
    rows = by_player(frame)
    assert (rows[1]["yellows"], rows[2]["yellows"]) == (0, 0) and notes == [] and not rows[1]["review"]


def test_a_negative_minute_card_with_a_player_id_is_bench_and_counts_for_nobody() -> None:
    # visto en datos reales (15536574, 15714346): tarjeta con minuto -5 y player_id de alguien del banquillo
    team = sofa((1, 1, True, 90),)
    frame, notes = from_incidents(team, [card(-5, 1, "yellow"), card(-5, 1, "red")])
    row = by_player(frame)[1]
    assert row["yellows"] == 0 and nan(row["minute_out"]) and not row["review"] and notes == []


def test_a_time_on_the_pitch_that_does_not_match_the_minutes_is_marked_to_check() -> None:
    team = sofa((1, 1, True, 80), (3, 3, False, 30))  # sale al 60' pero SofaScore le da 80; entra al 60' y le da 30
    rows = by_player(from_incidents(team, [sub(60, 1, 3)])[0])
    assert rows[1]["review"] and not rows[3]["review"]  # 60 vs 80 no cuadra; 60 + 30 = 90 sí
    off = by_player(from_incidents(sofa((1, 1, True, 60), (3, 3, False, 10)), [sub(60, 1, 3)])[0])
    assert off[3]["review"]  # entra al 60' y no sale: acaba a los 70, lejos de 85-105


def test_a_player_of_the_incidents_missing_from_the_minutes_flags_his_counterpart_and_is_reported() -> None:
    team = sofa((1, 1, True, 60), (2, 2, True, 90))
    frame, notes = from_incidents(team, [sub(60, 1, 999)])
    rows = by_player(frame)
    assert rows[1]["review"] and rows[1]["minute_out"] == 60 and 999 not in rows
    assert notes == [{"player_id": 999, "motivo": "jugador de un cambio sin minutos en SofaScore"}]
    ghost_card, ghost_notes = from_incidents(team, [card(10, 777)])
    assert ghost_notes == [{"player_id": 777, "motivo": "jugador de una tarjeta sin minutos en SofaScore"}] and len(ghost_card) == 2


def test_a_non_starter_who_never_enters_in_the_incidents_is_estimated_not_invented() -> None:
    team = sofa((1, 1, True, 90), (5, 5, False, 20))  # el 5 jugó 20 minutos pero ningún cambio lo trae
    frame, notes = from_incidents(team, [card(10, 1)])
    rows = by_player(frame)
    assert (rows[5]["source"], rows[5]["minute_in"], bool(rows[5]["review"])) == ("estimado", 70, False)
    assert {"player_id": 5, "motivo": "jugó sin cambio en los incidentes"} in notes
    assert rows[1]["source"] == "sofascore" and rows[1]["yellows"] == 1


def test_an_unknown_starter_is_a_starter_if_he_played_ninety_or_leaves_in_a_substitution() -> None:
    team = sofa((1, 1, None, 90), (2, 2, None, 60), (3, 3, None, 30))
    rows = by_player(from_incidents(team, [sub(60, 2, 3)])[0])
    assert (rows[1]["is_starter"], rows[1]["minute_in"], rows[1]["source"]) == (True, 0, "sofascore")
    assert (rows[2]["is_starter"], rows[2]["minute_in"], rows[2]["minute_out"]) == (True, 0, 60)
    assert (rows[3]["is_starter"], rows[3]["minute_in"]) == (False, 60)


def test_a_starter_listed_as_entering_is_marked_to_check() -> None:
    team = sofa((1, 1, True, 60), (3, 3, True, 30))  # SofaScore dice titular al 3, los incidentes lo hacen entrar
    rows = by_player(from_incidents(team, [sub(60, 1, 3)])[0])
    assert rows[3]["review"]


def test_a_player_who_enters_and_is_taken_off_has_both_minutes() -> None:
    team = sofa((1, 1, True, 50), (3, 3, False, 30), (4, 4, False, 20))
    rows = by_player(from_incidents(team, [sub(50, 1, 3), sub(70, 3, 4)])[0])
    assert (rows[3]["minute_in"], rows[3]["minute_out"], rows[3]["minutes"]) == (50, 70, 30) and rows[3]["review"]  # 20 jugados contra 30 de SofaScore: se marca
    assert rows[3]["exit_reason"] == "cambio" and rows[4]["minute_in"] == 70


def test_players_who_did_not_play_have_no_row() -> None:
    team = sofa((1, 1, True, 90), (9, 9, False, 0))
    assert list(from_incidents(team, [])[0]["player_id"]) == [1]


def test_the_rows_come_ordered_by_entry_and_shirt() -> None:
    team = sofa((3, 3, False, 30), (2, 2, True, 90), (1, 1, True, 60))
    assert list(from_incidents(team, [sub(60, 1, 3)])[0]["player_id"]) == [1, 2, 3]


def test_team_incidents_keeps_the_side_and_drops_the_goals_and_the_unknown_side() -> None:
    items = [sub(60, 1, 3, home=True), sub(60, 7, 8, home=False), card(5, 2, home=True), {"type": "goal", "class": "regular", "minute": 10, "added_time": None, "is_home": True, "player_id": 2, "assist_id": 3}]
    assert [item["type"] for item in team_incidents(items, True)] == ["substitution", "card", "goal"]
    assert len(team_incidents(items, False)) == 1


# ---- SINTÉTICAS: formatos no vistos en datos reales ----

def test_synthetic_penalties_own_goals_and_shootout_do_not_break_or_change_the_stints() -> None:
    team = sofa((1, 1, True, 90), (2, 2, True, 90))
    goals = [
        {"type": "goal", "class": "penalty", "minute": 30, "added_time": None, "is_home": True, "player_id": 1, "player_name": "A", "player_in_id": None, "player_out_id": None, "assist_id": None},
        {"type": "goal", "class": "ownGoal", "minute": 50, "added_time": None, "is_home": True, "player_id": 2, "player_name": "B", "player_in_id": None, "player_out_id": None, "assist_id": None},
        {"type": "goal", "class": "regular", "minute": None, "added_time": None, "is_home": True, "player_id": None, "player_name": None, "player_in_id": None, "player_out_id": None, "assist_id": None},
    ]
    frame, notes = from_incidents(team, goals)
    assert notes == [] and list(frame["source"]) == ["sofascore", "sofascore"] and not frame["review"].any()


def test_synthetic_incidents_without_minute_or_with_unknown_class_are_ignored() -> None:
    team = sofa((1, 1, True, 90), (3, 3, False, 0))
    frame, _ = from_incidents(team, [sub(None, 1, 3), card(10, 1, "inventada")])  # type: ignore[arg-type]
    row = by_player(frame)[1]
    assert nan(row["minute_out"]) and row["yellows"] == 0
