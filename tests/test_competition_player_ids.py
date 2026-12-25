"""Ids de SofaScore de los jugadores de Liga 2 y 3 deducidos de los incidentes locales (``gronestats/analysis/competition_player_ids.py``), con datos inventados."""

from __future__ import annotations

import pandas as pd
import pytest

from gronestats.analysis.competition_player_ids import collect_evidence, liga1_agreement, map_events, name_compatible, resolve

CLUBS = {10: "alfa-fc", 20: "beta-fc"}


@pytest.mark.parametrize("short, full, expected", [
    ("B. Goluz", "Breidy Goluz", True),
    ("B. Goluz", "Julio Goluz", False),                  # mismo apellido, otra inicial
    ("B. Goluz", "Breidy Salas", False),                 # misma inicial, otro apellido
    ("J. De la Cruz", "José De La Cruz", True),          # apellido compuesto
    ("J. Pérez Ñandú", "Juan Pérez Ñandú", True),        # tildes y eñes
    ("Luis Abram", "Luis Abram", True),                  # nombre completo
    ("Abram", "Luis Abram", True),                       # una sola palabra
    ("L. Abram", "Abram Luis", True),                    # el orden de la ficha no importa
    ("", "Luis Abram", False),
    ("B. Goluz", None, False),
])
def test_an_abbreviated_name_is_compatible_only_with_the_same_initial_and_surname(short, full, expected) -> None:
    assert name_compatible(short, full) is expected


def _matches() -> pd.DataFrame:
    return pd.DataFrame([
        {"match_id": 1, "home_key": "alfa-fc", "away_key": "beta-fc", "date": "2026-03-27"},
        {"match_id": 2, "home_key": "alfa-fc", "away_key": "beta-fc", "date": "2026-06-20"},   # la vuelta de la misma pareja, meses después
        {"match_id": 3, "home_key": "beta-fc", "away_key": "alfa-fc", "date": "2026-03-28"},
    ])


def _events(*rows) -> pd.DataFrame:
    return pd.DataFrame([{"source_match_id": sid, "kickoff_utc": kick, "home_id": home, "away_id": away} for sid, kick, home, away in rows])


def test_an_event_joins_the_one_match_of_the_same_clubs_and_local_date() -> None:
    events = _events((900, "2026-03-27T18:00:00+00:00", 10, 20), (901, "2026-06-21T01:00:00+00:00", 10, 20))   # el 901: 20:00 del 20 de junio en Lima
    mapped = map_events(events, _matches(), CLUBS)
    assert mapped[900] == {"match_id": 1, "home": "alfa-fc", "away": "beta-fc"}
    assert mapped[901]["match_id"] == 2   # la hora UTC cae el día 21, pero en Lima era el 20
    assert map_events(_events((902, "2026-06-22T01:00:00+00:00", 10, 20)), _matches(), CLUBS)[902]["match_id"] == 2   # en Lima es el 21: a un día del partido; sin pasar a hora de Lima serían dos


def test_an_event_without_a_single_match_is_not_joined() -> None:
    near = _matches()
    near.loc[len(near)] = {"match_id": 4, "home_key": "alfa-fc", "away_key": "beta-fc", "date": "2026-03-28"}   # dos partidos de la pareja con un día de diferencia
    assert map_events(_events((900, "2026-03-27T18:00:00+00:00", 10, 20)), near, CLUBS) == {}
    assert map_events(_events((901, "2026-03-27T18:00:00+00:00", 10, 99)), _matches(), CLUBS) == {}   # un club sin id conocido
    assert map_events(_events((902, "2026-09-01T18:00:00+00:00", 10, 20)), _matches(), CLUBS) == {}   # ningún partido cerca de esa fecha


EVENT_MAP = {900: {"match_id": 1, "home": "alfa-fc", "away": "beta-fc"}}


def _tables():
    goals = pd.DataFrame([
        {"match_id": 1, "seq": 1, "club_key": "alfa-fc", "scorer_club_key": "alfa-fc", "player_key": "goluz breidy", "player": "Breidy Goluz", "minute": 30, "own_goal": False},
        {"match_id": 1, "seq": 2, "club_key": "beta-fc", "scorer_club_key": "alfa-fc", "player_key": "otro salas", "player": "Otro Salas", "minute": 70, "own_goal": True},
    ])
    cards = pd.DataFrame([{"match_id": 1, "seq": 1, "club_key": "beta-fc", "player_key": "luna carlos", "player": "Carlos Luna", "kind": "amarilla", "minute": 55}])
    lineups = pd.DataFrame([
        {"match_id": 1, "club_key": "alfa-fc", "player_key": key, "player": name, "played": True, "starter": starter, "minute_in": minute_in, "minute_out": minute_out}
        for key, name, starter, minute_in, minute_out in (
            ("goluz breidy", "Breidy Goluz", True, None, None), ("ramos pedro", "Pedro Ramos", True, None, 60), ("vega mario", "Mario Vega", False, 60, None),
        )
    ] + [
        {"match_id": 1, "club_key": "beta-fc", "player_key": key, "player": name, "played": True, "starter": True, "minute_in": None, "minute_out": None}
        for key, name in (("luna carlos", "Carlos Luna"), ("rey ana", "Ana Rey"))
    ])
    return goals, cards, lineups


def _incident(kind, minute, home, **extra):
    return {"type": kind, "class": extra.pop("klass", "regular"), "minute": minute, "added_time": extra.pop("added", None), "is_home": home, "player_id": None, "player_name": None,
            "player_in_id": None, "player_out_id": None, **extra}


def _run(*incidents):
    goals, cards, lineups = _tables()
    return collect_evidence(EVENT_MAP, [{"match_id": 900, "incidents": list(incidents)}], goals, cards, lineups)


def test_a_goal_joins_our_goal_of_the_same_minute_and_club_when_the_name_fits() -> None:
    evidence, _ = _run(_incident("goal", 30, True, player_id=555, player_name="B. Goluz"))
    assert [(e["player_key"], e["id"], e["method"], e["name_ok"]) for e in evidence] == [("goluz breidy", 555, "gol", True)]


def test_a_goal_whose_name_does_not_fit_the_aligned_player_is_discarded_not_re_matched() -> None:
    evidence, stats = _run(_incident("goal", 30, True, player_id=555, player_name="M. Vega"))
    assert evidence == [] and stats["alineación con nombre distinto (descartada)"] == 1


def test_an_own_goal_and_a_goal_of_the_other_side_do_not_join() -> None:
    assert _run(_incident("goal", 70, True, player_id=1, player_name="O. Salas", klass="ownGoal"))[0] == []
    assert _run(_incident("goal", 41, True, player_id=555, player_name="B. Goluz", klass="ownGoal"))[0] == []   # ni por nombre, aunque el nombre esté en la lista del partido
    assert _run(_incident("goal", 30, False, player_id=1, player_name="B. Goluz"))[0] == []   # el gol de Alfa no es de Beta


def test_added_time_aligns_with_either_minute() -> None:
    evidence, _ = _run(_incident("goal", 28, True, added=2, player_id=555, player_name="B. Goluz"))   # 28+2 = 30
    assert [e["method"] for e in evidence] == ["gol"]   # alinea por minuto: no es el respaldo por nombre


def test_a_card_joins_by_minute_and_kind() -> None:
    assert [e["method"] for e in _run(_incident("card", 55, False, klass="yellow", player_id=77, player_name="C. Luna"))[0]] == ["tarjeta"]
    other_kind = _run(_incident("card", 55, False, klass="red", player_id=77, player_name="C. Luna"))[0]   # a esa hora hay una amarilla, no una roja: no alinea...
    assert [e["method"] for e in other_kind] == ["nombre"]                                                  # ...y solo queda el nombre dentro de ese partido
    assert _run(_incident("card", 55, False, klass="red", player_id=78, player_name="Z. Zapata"))[0] == []


def test_a_goal_whose_minute_does_not_align_joins_by_name_inside_that_match_only() -> None:
    evidence, _ = _run(_incident("goal", 41, True, player_id=555, player_name="B. Goluz"))   # nuestro gol es del 30
    assert [(e["player_key"], e["method"]) for e in evidence] == [("goluz breidy", "nombre")]
    assert _run(_incident("goal", 41, True, player_id=556, player_name="J. Zapata"))[0] == []   # nadie de ese partido se llama así


def test_a_substitution_joins_the_player_who_comes_in_and_the_one_who_goes_out_at_that_minute() -> None:
    evidence, _ = _run(_incident("substitution", 60, True, player_in_id=301, player_out_id=302))
    assert {(e["player_key"], e["id"]) for e in evidence} == {("vega mario", 301), ("ramos pedro", 302)}


def test_two_substitutions_at_the_same_minute_on_one_side_are_ambiguous() -> None:
    evidence, stats = _run(_incident("substitution", 60, True, player_in_id=301, player_out_id=302), _incident("substitution", 60, True, player_in_id=303, player_out_id=304))
    assert evidence == [] and stats["cambios simultáneos (ambiguos)"] >= 1


def _item(club, key, sofa_id, method="cambio", ref=None, name_ok=None):
    return {"club": club, "player_key": key, "player": key.title(), "id": sofa_id, "method": method, "ref": ref or (1, hash((key, sofa_id, method))), "name_ok": name_ok}


def test_an_id_with_clear_majority_wins_and_a_stray_vote_does_not_move_it() -> None:
    evidence = [_item("a", "uno", 1, ref=(1, i)) for i in range(3)] + [_item("a", "dos", 2, ref=(2, i)) for i in range(3)]
    evidence.append(_item("a", "uno", 2, ref=(9, 9)))   # un cambio suelto de «uno» apuntando al id de «dos»
    accepted, discarded = resolve(evidence)
    assert {(row["player_key"], row["sofascore_player_id"]) for row in accepted} == {("uno", 1), ("dos", 2)}
    assert discarded["votos sueltos descartados"] == 1 and not discarded["id disputado"]


def test_winning_a_vote_needs_twice_the_votes_of_the_runner_up() -> None:
    close = [_item("a", "uno", 1, ref=(1, i)) for i in range(3)] + [_item("a", "dos", 1, ref=(2, i)) for i in range(2)]   # 3 contra 2: no basta
    assert resolve(close)[0] == [] and resolve(close)[1]["id disputado"]
    clear = [_item("a", "uno", 1, ref=(1, i)) for i in range(4)] + [_item("a", "dos", 1, ref=(2, i)) for i in range(2)]   # 4 contra 2: justo el doble
    assert [row["player_key"] for row in resolve(clear)[0]] == ["uno"]


def test_an_id_disputed_by_two_players_of_the_same_club_is_not_published() -> None:
    evidence = [_item("a", "uno", 1, ref=(1, 1)), _item("a", "dos", 1, ref=(2, 1))]
    accepted, discarded = resolve(evidence)
    assert accepted == [] and discarded["id disputado"] == [(("a", 1), ["uno", "dos"])]


def test_the_same_id_in_two_clubs_is_fine_a_transfer() -> None:
    accepted, _ = resolve([_item("a", "uno", 1, ref=(1, 1)), _item("b", "uno", 1, ref=(2, 1))])
    assert {(row["club_key"], row["sofascore_player_id"]) for row in accepted} == {("a", 1), ("b", 1)}


def test_a_player_with_two_equally_supported_ids_is_not_published() -> None:
    evidence = [_item("a", "uno", 1, ref=(1, 1)), _item("a", "uno", 2, ref=(2, 1))]
    accepted, discarded = resolve(evidence)
    assert accepted == [] and discarded["jugador con dos ids"] == [(("a", "uno"), [2, 1])]


def test_a_player_keeps_the_better_supported_id_only_with_twice_the_votes() -> None:
    close = [_item("a", "uno", 1, ref=(1, i)) for i in range(3)] + [_item("a", "uno", 2, ref=(2, i)) for i in range(2)]   # 3 contra 2
    assert resolve(close)[0] == [] and resolve(close)[1]["jugador con dos ids"]
    clear = [_item("a", "uno", 1, ref=(1, i)) for i in range(4)] + [_item("a", "uno", 2, ref=(2, i)) for i in range(2)]   # 4 contra 2
    assert [(row["player_key"], row["sofascore_player_id"]) for row in resolve(clear)[0]] == [("uno", 1)]


def test_confidence_is_high_only_with_an_aligned_goal_or_card_and_a_fitting_name() -> None:
    many_subs = [_item("a", "uno", 1, ref=(1, i)) for i in range(5)]
    goal = [_item("a", "dos", 2, method="gol", ref=(2, 1), name_ok=True)]
    name = [_item("a", "tres", 3, method="nombre", ref=(3, 1), name_ok=True)]
    confidence = {row["player_key"]: row["confidence"] for row in resolve(many_subs + goal + name)[0]}
    assert confidence == {"uno": "media", "dos": "alta", "tres": "media"}


def test_the_same_incident_does_not_count_twice() -> None:
    accepted, _ = resolve([_item("a", "uno", 1, method="gol", ref=(1, 1), name_ok=True), _item("a", "uno", 1, method="nombre", ref=(1, 1), name_ok=True)])
    assert accepted[0]["incidents"] == 1


def test_the_liga_1_contrast_counts_only_unique_names_and_whether_the_id_matches() -> None:
    accepted = pd.DataFrame([
        {"player_key": "goluz breidy", "sofascore_player_id": 555}, {"player_key": "vega mario", "sofascore_player_id": 301},
        {"player_key": "comun nombre", "sofascore_player_id": 1}, {"player_key": "sin liga uno", "sofascore_player_id": 2},
    ])
    liga1 = pd.DataFrame([
        {"player_id": 555, "name": "GOLUZ BREIDY"}, {"player_id": 999, "name": "VEGA MARIO"},                    # uno coincide y otro no
        {"player_id": 7, "name": "COMUN NOMBRE"}, {"player_id": 8, "name": "COMUN NOMBRE"},                       # nombre repetido en Liga 1: no es comparable
    ])
    assert liga1_agreement(accepted, liga1, str.lower) == {"comparables": 2, "coinciden": 1, "no coinciden": 1}
