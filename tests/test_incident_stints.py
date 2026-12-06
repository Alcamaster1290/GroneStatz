"""Minutos de entrada y salida con los incidentes de SofaScore (`analysis/incident_stints.py`).

Todo por `player_id`: ni dorsal ni nombre. Los formatos de penal, autogol y tanda NO se han visto en datos reales: sus pruebas usan fixtures SINTÉTICAS
(marcadas así) y solo fijan que no rompen nada.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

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
    assert effective_minute({"minute": -5, "added_time": None}) is None  # −5 es «minuto desconocido»: no es un minuto


def test_substitutions_give_the_exact_minutes_by_player_id() -> None:
    frame, notes = from_incidents(base_team(), [sub(60, 1, 3)])
    rows = by_player(frame)

    assert list(frame.columns) == STINT_COLUMNS + ["reds"] and notes == []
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


def test_a_card_without_player_id_is_staff_and_touches_nobody() -> None:
    team = sofa((1, 1, True, 90), (2, 2, True, 90))
    frame, notes = from_incidents(team, [card(-5, None, "yellow")])
    rows = by_player(frame)
    assert (rows[1]["yellows"], rows[2]["yellows"]) == (0, 0) and notes == [] and not rows[1]["review"]


def test_a_negative_minute_yellow_still_counts_for_the_player() -> None:
    # −5 es «minuto desconocido» (74 tarjetas reales de 2026): la tarjeta cuenta, así cuadra con team_cards
    rows = by_player(from_incidents(sofa((1, 1, True, 90),), [card(-5, 1, "yellow")])[0])
    assert rows[1]["yellows"] == 1 and nan(rows[1]["minute_out"]) and not rows[1]["review"]


def test_a_red_with_unknown_minute_never_becomes_the_exit_minute_and_is_marked_to_check() -> None:
    team = sofa((1, 1, True, 60), (2, 2, True, 90), (3, 3, False, 30))
    frame, _ = from_incidents(team, [sub(60, 1, 3), card(-5, 3, "red")])
    rows = by_player(frame)
    assert (rows[3]["minute_in"], rows[3]["exit_reason"], bool(rows[3]["review"])) == (60, "expulsion", True) and nan(rows[3]["minute_out"])  # 60 + 30 = 90: llegó al final, salida desconocida
    starter = by_player(from_incidents(sofa((1, 1, True, 70)), [card(-5, 1, "red")])[0])[1]  # sin cambio que lo saque
    assert (starter["minute_out"], starter["exit_reason"], bool(starter["review"])) == (70, "expulsion", True)  # estimada con sus minutos
    assert all(int(v) >= 0 for v in frame["minute_out"].dropna())


def test_a_red_with_unknown_minute_of_a_player_who_did_not_play_has_no_row() -> None:
    frame, notes = from_incidents(sofa((1, 1, True, 90), (9, 9, False, 0)), [card(-5, 9, "red")])
    assert list(frame["player_id"]) == [1] and notes == [{"player_id": 9, "motivo": "jugador de una tarjeta sin minutos en SofaScore"}]


def test_reds_count_every_red_of_the_player_whatever_the_minute_and_the_exit() -> None:
    team = sofa((1, 1, True, 60), (2, 2, True, 90), (3, 3, False, 30), (4, 4, True, 70))
    frame, _ = from_incidents(team, [sub(60, 1, 3), card(-5, 1, "red"), card(80, 2, "yellowRed"), card(30, 2, "yellow"), card(70, 4, "red")])
    rows = by_player(frame)
    assert rows[1]["reds"] == 1 and (rows[1]["minute_out"], rows[1]["exit_reason"]) == (60, "cambio")  # roja −5 de quien ya salió en cambio: cuenta, no cambia su salida
    assert (rows[2]["reds"], rows[2]["yellows"]) == (1, 2)  # yellowRed: una roja y una amarilla (más la amarilla previa)
    assert (rows[4]["reds"], rows[4]["exit_reason"]) == (1, "expulsion") and rows[3]["reds"] == 0


def test_reds_of_a_player_estimated_for_lack_of_a_substitution_are_kept_too() -> None:
    team = sofa((1, 1, True, 90), (5, 5, False, 20))
    rows = by_player(from_incidents(team, [card(-5, 5, "red")])[0])
    assert rows[5]["source"] == "estimado" and rows[5]["reds"] == 1


def test_a_time_on_the_pitch_that_does_not_match_the_minutes_is_marked_to_check() -> None:
    team = sofa((1, 1, True, 80), (3, 3, False, 30))  # sale al 60' pero SofaScore le da 80; entra al 60' y le da 30
    rows = by_player(from_incidents(team, [sub(60, 1, 3)])[0])
    assert rows[1]["review"] and not rows[3]["review"]  # 60 vs 80 no cuadra; 60 + 30 = 90 sí
    off = by_player(from_incidents(sofa((1, 1, True, 60), (3, 3, False, 10)), [sub(60, 1, 3)])[0])
    assert (off[3]["source"], off[3]["minute_in"], off[3]["minute_out"]) == ("estimado", 60, 70)  # entra al 60' y no sale: acaba a los 70, su salida no es de los incidentes
    assert off[1]["source"] == "sofascore"


def test_sofascore_minutes_capped_at_ninety_or_counted_in_the_stoppage_time_both_fit() -> None:
    capped = by_player(from_incidents(sofa((1, 1, True, 90),), [card(97, 1, "red")])[0])[1]  # roja al 90'+7 y SofaScore le da 90
    assert capped["minute_out"] == 97 and not capped["review"]
    long_match = sofa((1, 1, True, 90), (3, 3, False, 21))  # entró al 87' y jugó hasta el 108' en un partido con 17' de descuento
    rows = by_player(from_incidents(long_match, [sub(87, 1, 3), {"type": "goal", "class": "penalty", "minute": 90, "added_time": 17, "is_home": True, "player_id": 3}])[0])
    assert not rows[3]["review"]
    assert by_player(from_incidents(long_match, [sub(87, 1, 3)])[0])[3]["review"]  # sin ese descuento en los incidentes, 108 no se sostiene


def test_a_player_of_the_incidents_missing_from_the_minutes_flags_his_counterpart_and_is_reported() -> None:
    team = sofa((1, 1, True, 60), (2, 2, True, 90))
    frame, notes = from_incidents(team, [sub(60, 1, 999)])
    rows = by_player(frame)
    assert rows[1]["review"] and rows[1]["minute_out"] == 60 and 999 not in rows
    assert notes == [{"player_id": 999, "motivo": "jugador de un cambio sin minutos en SofaScore"}]
    ghost_card, ghost_notes = from_incidents(sofa((1, 1, True, 90), (2, 2, True, 90)), [card(10, 777)])
    assert ghost_notes == [{"player_id": 777, "motivo": "jugador de una tarjeta sin minutos en SofaScore"}] and len(ghost_card) == 2


def test_a_starter_whose_substitution_names_an_unknown_player_gets_an_estimated_exit_not_twelve_on_the_pitch() -> None:
    # visto en 2025 (13352938): el cambio sale por el id 1089812, que no tiene minutos, y el titular que sí salió (82 minutos) queda sin salida
    team = sofa(*[(n, n, True, 90) for n in range(1, 11)], (11, 11, True, 82), (12, 12, False, 8))
    frame, notes = from_incidents(team, [sub(82, 999, 12)])
    rows = by_player(frame)
    assert (rows[11]["minute_out"], rows[11]["source"], bool(rows[11]["review"])) == (82, "sofascore", True) and rows[12]["minute_in"] == 82  # único que cuadra: se empareja por minutos y se revisa
    assert max(on_pitch(frame, minute) for minute in range(0, 121)) == 11
    alone = sofa(*[(n, n, True, 90) for n in range(1, 11)], (11, 11, True, 80))  # sin ningún cambio que lo explique: salida estimada con sus minutos
    row = by_player(from_incidents(alone, [card(10, 1)])[0])[11]
    assert (row["minute_out"], row["source"]) == (80, "estimado")
    assert {"player_id": 999, "motivo": "jugador de un cambio sin minutos en SofaScore"} in notes


def test_a_substitution_with_an_unknown_id_is_paired_by_minutes_only_when_exactly_one_player_fits() -> None:
    # 2025 (14088133): sale el id 1597502 sin minutos, y el titular 1476736 (85 minutos) no tiene salida; entra otro al 85'
    team = sofa((1, 1, True, 90), (2, 2, True, 85), (3, 3, False, 5))
    rows = by_player(from_incidents(team, [sub(85, 999, 3)])[0])
    assert (rows[2]["minute_out"], rows[2]["exit_reason"], rows[2]["source"], bool(rows[2]["review"])) == (85, "cambio", "sofascore", True)
    assert rows[3]["minute_in"] == 85 and not rows[1]["review"]
    two = sofa((1, 1, True, 85), (2, 2, True, 85), (3, 3, False, 5))  # dos candidatos: no se adivina
    rows = by_player(from_incidents(two, [sub(85, 999, 3)])[0])
    assert nan(rows[1]["minute_out"]) and nan(rows[2]["minute_out"])
    # entra un id sin minutos y un único suplente sin explicar cuadra (45 + 45 = 90)
    late = sofa((1, 1, True, 45), (4, 4, False, 45))
    rows = by_player(from_incidents(late, [sub(45, 1, 999)])[0])
    assert (rows[4]["minute_in"], rows[4]["source"], bool(rows[4]["review"])) == (45, "sofascore", True) and rows[1]["minute_out"] == 45


# ---- el emparejamiento por minutos de los cambios con id sin minutos: cada condición tiene su prueba ----

def test_an_unknown_entry_with_two_candidates_is_not_paired() -> None:
    team = sofa((1, 1, True, 45), (4, 4, False, 45), (5, 5, False, 45))  # 45 + 45 = 90 cuadra con los dos
    rows = by_player(from_incidents(team, [sub(45, 1, 999)])[0])
    assert rows[4]["source"] == "estimado" and rows[5]["source"] == "estimado"


def test_an_unknown_entry_whose_only_candidate_does_not_reach_the_end_is_not_paired() -> None:
    team = sofa((1, 1, True, 45), (4, 4, False, 20))  # 45 + 20 = 65: fuera de la ventana 85..final
    rows = by_player(from_incidents(team, [sub(45, 1, 999)])[0])
    assert rows[4]["source"] == "estimado" and rows[4]["minute_in"] == 70


def test_the_adverse_case_a_wrong_identity_with_the_same_minute_is_paired_but_marked_to_check() -> None:
    """LÍMITE conocido: entra un id desconocido al 60'; quien de verdad entró jugó 20 min (no cuadra con la ventana) y otro suplente sin explicar, de 30 min, recibe la entrada al 60'.
    La identidad es errónea pero el minuto es el mismo que daría el estimado, y la fila queda en review (no se publica como limpia)."""
    team = sofa((1, 1, True, 60), (6, 6, False, 20), (7, 7, False, 30), (2, 2, True, 90))
    rows = by_player(from_incidents(team, [sub(60, 1, 999)])[0])
    assert (rows[7]["source"], rows[7]["minute_in"], bool(rows[7]["review"])) == ("sofascore", 60, True)
    assert (rows[6]["source"], rows[6]["minute_in"]) == ("estimado", 70)


def test_an_unknown_entry_whose_only_candidate_would_end_after_the_match_is_not_paired() -> None:
    team = sofa((1, 1, True, 60), (4, 4, False, 60))  # 60 + 60 = 120: pasa del final posible del partido (105)
    frame, notes = from_incidents(team, [sub(60, 1, 999)])
    assert by_player(frame)[4]["source"] == "estimado" and not any("emparejada por minutos" in note["motivo"] for note in notes)


def test_an_unknown_exit_two_minutes_off_is_not_paired() -> None:
    team = sofa((1, 1, True, 90), (2, 2, True, 83))  # sale al 85' (id desconocido) y el 2 jugó 83: 2 minutos de diferencia
    rows = by_player(from_incidents(team, [sub(85, 999, None)])[0])
    assert rows[2]["source"] == "estimado"  # 83 minutos sin salida explicada: se estima, no se empareja


def test_an_unknown_exit_is_never_paired_with_a_non_starter_who_did_not_enter() -> None:
    team = sofa((1, 1, True, 90), (4, 4, False, 30))  # 0 + 30 = 30 coincidiría, pero el 4 no entró en ningún cambio
    frame, notes = from_incidents(team, [sub(30, 999, None)])
    rows = by_player(frame)
    assert rows[4]["source"] == "estimado" and rows[1]["source"] == "sofascore" and nan(rows[1]["minute_out"])
    assert not any("emparejada por minutos" in note["motivo"] for note in notes)  # ningún emparejamiento: ni siquiera como nota


def test_an_unknown_exit_can_be_paired_with_a_substitute_who_entered() -> None:
    team = sofa((1, 1, True, 50), (3, 3, False, 40))  # el 3 entra al 50' y juega 40: sale al 90'
    rows = by_player(from_incidents(team, [sub(50, 1, 3), sub(90, 999, None)])[0])
    assert (rows[3]["minute_out"], rows[3]["exit_reason"], bool(rows[3]["review"])) == (90, "cambio", True)


def test_an_unknown_exit_is_not_paired_with_someone_who_already_left() -> None:
    team = sofa((1, 1, True, 70), (2, 2, True, 90))
    rows = by_player(from_incidents(team, [sub(70, 1, None), sub(70, 999, None)])[0])
    assert rows[1]["minute_out"] == 70 and nan(rows[2]["minute_out"])  # el 1 ya salió: el desconocido no se le suma, y el 2 (90') no cuadra


def test_incidents_without_side_belong_to_neither_team() -> None:
    items = [{**sub(60, 1, 3), "is_home": None}, {**card(10, 2), "is_home": None}, sub(70, 4, 5, home=True), sub(71, 6, 7, home=False)]
    assert [item["minute"] for item in team_incidents(items, True)] == [70]
    assert [item["minute"] for item in team_incidents(items, False)] == [71]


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
    team = sofa((1, 1, True, 60), (3, 3, True, 90))  # SofaScore dice titular al 3, los incidentes lo hacen entrar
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


# ---- fixtures REALES recortadas de raw/incidents.jsonl de 2026 (con los minutos de player_match) ----

REAL = json.loads((Path(__file__).parent / "fixtures" / "incident_stints_real.json").read_text(encoding="utf-8"))


def real(match_id: int, side: str):
    match = next(item for item in REAL if item["match_id"] == match_id)
    frame = sofa(*[(p["player_id"], p["shirt_number"], p["is_starter"], p["minutesplayed"]) for p in match["sofa"][side]])
    return frame, team_incidents(match["incidents"], side == "home"), match["incidents"]


def on_pitch(frame: pd.DataFrame, minute: int) -> int:
    started = frame[frame["minute_in"].notna()]
    return int(((started["minute_in"] <= minute) & (started["minute_out"].isna() | (started["minute_out"] > minute))).sum())


@pytest.mark.parametrize("match_id", [15362080, 15445908, 15590587, 15714346])
@pytest.mark.parametrize("side", ["home", "away"])
def test_real_matches_never_put_more_than_eleven_on_the_pitch_and_never_use_a_negative_minute(match_id: int, side: str) -> None:
    team, items, _ = real(match_id, side)
    frame, _ = from_incidents(team, items)
    assert max(on_pitch(frame, minute) for minute in range(0, 121)) <= 11
    assert not (frame["minute_out"].dropna() < 0).any() and not (frame["minute_in"].dropna() < 0).any()


def test_real_penalties_and_goals_do_not_change_the_stints_and_a_yellow_red_is_one_yellow_and_a_red() -> None:
    team, items, _ = real(15362080, "away")  # tiene penales (clase penalty) y la doble amarilla de 249305 (45'+2 amarilla y 90'+2 yellowRed)
    rows = by_player(from_incidents(team, items)[0])
    assert (rows[249305]["yellows"], rows[249305]["minute_out"], rows[249305]["exit_reason"]) == (2, 92, "expulsion")
    assert rows[832001]["yellows"] == 1  # su amarilla al 90'+6 (la sustitución no toca a quien ve tarjeta)


def test_real_own_goal_match_and_a_red_without_minute_of_a_substitute_who_did_not_play() -> None:
    team, items, _ = real(15445908, "home")  # autogol de clase ownGoal; la roja −5 de 875664 es de alguien que no jugó: sin fila y sin tocar a nadie
    frame, notes = from_incidents(team, items)
    rows = by_player(frame)
    assert 875664 not in rows and {"player_id": 875664, "motivo": "jugador de una tarjeta sin minutos en SofaScore"} in notes
    assert (rows[925176]["minute_out"], rows[925176]["exit_reason"]) == (61, "expulsion")  # la otra roja trae minuto


def test_real_red_without_minute_of_a_player_who_played_is_estimated_and_checked() -> None:
    team, items, _ = real(15714346, "away")  # 2445432: titular que sale en un cambio al 61' y tiene una roja −5 (del banquillo); 883396 ve la roja al 90'+7
    rows = by_player(from_incidents(team, items)[0])
    assert rows[2445432]["reds"] == 1 and rows[883396]["reds"] == 1  # la roja de una persona es suya aunque su minuto sea desconocido o ya hubiera salido
    assert (rows[2445432]["minute_out"], rows[2445432]["exit_reason"], bool(rows[2445432]["review"])) == (61, "cambio", False)  # ya había salido en un cambio: la roja −5 fue en el banquillo y su amarilla/roja cuenta aparte
    assert (rows[883396]["minute_out"], rows[883396]["exit_reason"], rows[883396]["yellows"]) == (97, "expulsion", 1)  # minuto efectivo: 90 + 7


def test_real_yellow_red_counts_one_yellow_and_one_red_like_team_cards() -> None:
    """Las dos reglas contra el total del equipo (SofaScore ``team_cards``): con yellowRed = 1 amarilla + 1 roja el visitante de 15590587 cierra (4 amarillas y 2 rojas por jugador)."""
    team, items, all_items = real(15590587, "away")
    frame, _ = from_incidents(team, items)
    cards = [i for i in items if i["type"] == "card"]
    yellows = sum(1 for i in cards if i["class"] in ("yellow", "yellowRed") and i["player_id"] is not None)
    reds = sum(1 for i in cards if i["class"] in ("red", "yellowRed") and i["player_id"] is not None)
    assert int(frame["yellows"].sum()) == yellows == 6 and int((frame["exit_reason"] == "expulsion").sum()) == 2 and reds == 2
    assert sum(1 for i in all_items if i["type"] == "card" and i["player_id"] is None) == 1  # la roja −5 sin jugador es del cuerpo técnico
