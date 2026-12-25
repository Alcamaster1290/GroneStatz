"""La plantilla de SofaScore de cada club como evidencia de ids de jugador de Liga 2 y 3 (``gronestats/analysis/competition_player_ids.py``), con datos inventados."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

from gronestats.analysis import competition_player_ids as ids


def _ours(*names: str) -> list[dict[str, str]]:
    """Nuestros jugadores de un club: la clave es el nombre en minúsculas."""
    return [{"player_key": name.lower(), "player": name} for name in names]


def _entry(sofa_id, name, short=None) -> dict:
    return {"id": sofa_id, "name": name, "shortName": short}


def _matched(squad, ours, club="alfa-fc") -> dict[str, tuple[int, str]]:
    """``player_key`` → ``(id, nivel)`` de lo que emparejó la plantilla."""
    return {item["player_key"]: (item["id"], item["level"]) for item in ids.squad_evidence(squad, ours, club)}


# ---------------------------------------------------------------- niveles de coincidencia

def test_exact_level_is_the_same_words_in_any_order_without_accents() -> None:
    squad = [_entry(11, "Goluz Breidy"), _entry(12, "Julio Goluz")]
    assert _matched(squad, _ours("Breidy Goluz")) == {"breidy goluz": (11, "exacto")}
    assert _matched([_entry(13, "JOSÉ  De la Cruz")], _ours("Jose de la Cruz")) == {"jose de la cruz": (13, "exacto")}   # mayúsculas, tildes y espacios


@pytest.mark.parametrize("ours, theirs, expected", [
    ("José Luis Pérez", "Luis Pérez", "contiene"),               # el de la plantilla está dentro del nuestro
    ("Juan Pérez", "Juan Carlos Pérez Ruiz", "contiene"),        # el nuestro está dentro del de la plantilla
    ("Luis Pérez", "Luis Gómez", None),                          # una sola palabra en común: no basta
    ("Abram", "Luis Abram", None),                               # contenido, pero con una sola palabra en común
    ("Luis Pérez Ruiz", "Luis Gómez Pérez", None),               # dos en común, pero ninguno contiene al otro
])
def test_contains_level_needs_two_shared_words_and_one_name_inside_the_other(ours, theirs, expected) -> None:
    result = _matched([_entry(21, theirs)], _ours(ours))
    assert result == ({ours.lower(): (21, expected)} if expected else {})


def test_initial_and_surname_level_uses_the_short_name_and_needs_a_shared_word_in_the_full_name() -> None:
    ours = _ours("Jose Gonzales Quispe")   # comparte «jose» y «gonzales» con la plantilla, pero ninguno contiene al otro: no es «contiene»
    squad = [_entry(31, "Jose Luis Gonzales Paz", "J. Gonzales")]
    assert _matched(squad, ours) == {"jose gonzales quispe": (31, "inicial+apellido")}
    assert _matched([_entry(32, "Zzz Yyy", "J. Gonzales")], ours) == {}            # el nombre abreviado cuadra, pero el nombre completo no comparte ni una palabra
    assert _matched([_entry(33, "Jose Luis Gonzales Paz", "M. Gonzales")], ours) == {}   # otra inicial
    assert _matched([_entry(34, "Jose Luis Gonzales Paz", None)], ours) == {}      # sin nombre abreviado
    assert _matched([_entry(35, "Luis Abram", "Abram")], _ours("Abram")) == {}      # nuestro nombre de una sola palabra no usa este nivel


def test_the_best_level_decides_even_when_a_worse_level_also_fits() -> None:
    squad = [_entry(41, "Luis Pérez Ruiz"), _entry(42, "Luis Pérez")]
    assert _matched(squad, _ours("Luis Pérez")) == {"luis pérez": (42, "exacto")}   # el 41 solo «contiene»: no cuenta mientras haya un exacto


def test_a_player_whose_best_level_gives_two_entries_has_no_evidence_and_never_falls_to_a_worse_level() -> None:
    twins = [_entry(51, "Luis Pérez"), _entry(52, "Pérez Luis")]
    assert _matched(twins, _ours("Luis Pérez")) == {}                                # dos exactos
    contains = [_entry(53, "Luis Pérez Ruiz"), _entry(54, "Luis Pérez Gómez"), _entry(55, "Lucho Pérez", "L. Pérez")]
    assert _matched(contains, _ours("Luis Pérez")) == {}                             # dos «contiene» y un tercero por inicial: no se baja de nivel


def test_an_entry_claimed_by_two_of_our_players_gives_evidence_to_neither() -> None:
    squad = [_entry(61, "Luis Pérez")]
    assert _matched(squad, [{"player_key": "perez luis", "player": "Pérez Luis"}, {"player_key": "luis perez", "player": "Luis Pérez"}]) == {}


def test_an_entry_is_only_blocked_by_the_players_that_fit_it_at_that_level() -> None:
    squad = [_entry(71, "Juan Pérez")]
    # «Juan Pérez» lo emparejan solo él a nivel exacto; «Juan Pérez Ruiz» también «contiene» esa entrada, pero ya la reclama el exacto
    assert _matched(squad, _ours("Juan Pérez", "Juan Pérez Ruiz")) == {"juan pérez": (71, "exacto")}
    # sin el exacto, «Juan Pérez Ruiz» sí la recibe
    assert _matched(squad, _ours("Juan Pérez Ruiz", "Otro Nombre")) == {"juan pérez ruiz": (71, "contiene")}


def test_the_evidence_is_one_vote_per_squad_entry_with_the_level_saved() -> None:
    evidence = ids.squad_evidence([_entry(81, "Breidy Goluz")], _ours("Breidy Goluz"), "alfa-fc")
    assert evidence == [{"club": "alfa-fc", "player_key": "breidy goluz", "player": "Breidy Goluz", "id": 81, "method": "plantilla", "ref": ("plantilla", "alfa-fc", 81), "name_ok": True, "level": "exacto"}]


def test_repeated_ids_and_unusable_entries_do_not_create_ambiguity() -> None:
    squad = [_entry(91, "Breidy Goluz"), _entry(91, "Breidy Goluz", "B. Goluz"), {"name": "Sin Id"}, _entry(True, "Breidy Goluz"), _entry(-5, "Breidy Goluz"), _entry(92, None), _entry(93, "  ")]
    assert _matched(squad, _ours("Breidy Goluz")) == {"breidy goluz": (91, "exacto")}
    assert ids.squad_evidence([], _ours("Breidy Goluz"), "alfa-fc") == [] and ids.squad_evidence([_entry(1, "Breidy Goluz")], [], "alfa-fc") == []
    assert ids.squad_evidence([_entry(1, "Breidy Goluz")], [{"player_key": "x", "player": None}], "alfa-fc") == []


def test_ambiguous_players_are_counted_when_a_stats_dict_is_given() -> None:
    stats: dict[str, int] = {}
    ids.squad_evidence([_entry(51, "Luis Pérez"), _entry(52, "Pérez Luis")], _ours("Luis Pérez", "Breidy Goluz"), "alfa-fc", stats)
    assert stats == {"plantilla ambigua": 1}


# ---------------------------------------------------------------- entre clubes

def _by_club(**clubs) -> dict[str, list[dict[str, str]]]:
    return {club.replace("_", "-"): _ours(*names) for club, names in clubs.items()}


def _squads(**clubs) -> dict[str, list[dict]]:
    return {club.replace("_", "-"): entries for club, entries in clubs.items()}


def _collect(squads, ours):
    evidence, stats = ids.collect_squad_evidence(squads, ours)
    return {(item["club"], item["player_key"]): (item["id"], item["level"], item["ref"]) for item in evidence}, stats


def test_a_player_missing_from_his_squad_matches_one_exact_entry_of_another_club() -> None:
    ours = _by_club(alfa_fc=["Aarón Vílchez", "Luis Ramos"], beta_fc=["Pedro Soto"])
    squads = _squads(alfa_fc=[_entry(1, "Luis Ramos")], beta_fc=[_entry(2, "Pedro Soto"), _entry(3, "Vílchez Aarón")])
    found, stats = _collect(squads, ours)
    assert found == {
        ("alfa-fc", "luis ramos"): (1, "exacto", ("plantilla", "alfa-fc", 1)),
        ("beta-fc", "pedro soto"): (2, "exacto", ("plantilla", "beta-fc", 2)),
        ("alfa-fc", "aarón vílchez"): (3, "otro club", ("plantilla", "beta-fc", 3)),   # ya figura en otro club de SofaScore
    }
    assert stats == {"plantilla (exacto)": 2, "plantilla (otro club)": 1}


def test_another_club_only_counts_with_an_exact_name() -> None:
    ours = _by_club(alfa_fc=["Aarón Vílchez Soto"])
    assert _collect(_squads(beta_fc=[_entry(3, "Aarón Vílchez")]), ours)[0] == {}                 # «contiene» entre clubes no vale
    assert _collect(_squads(beta_fc=[_entry(3, "Otro Nombre", "A. Vílchez")]), ours)[0] == {}     # tampoco el nombre abreviado


def test_another_club_needs_a_name_that_is_unique_among_all_our_players_of_the_league() -> None:
    squads = _squads(gamma_fc=[_entry(3, "Aarón Vílchez")])
    assert _collect(squads, _by_club(alfa_fc=["Aarón Vílchez"], beta_fc=["Pedro Soto"]))[0] == {("alfa-fc", "aarón vílchez"): (3, "otro club", ("plantilla", "gamma-fc", 3))}
    assert _collect(squads, _by_club(alfa_fc=["Aarón Vílchez"], beta_fc=["Vílchez Aarón"]))[0] == {}               # el mismo nombre en otro club nuestro
    assert _collect(squads, {"alfa-fc": [{"player_key": "vilchez aaron", "player": "Aarón Vílchez"}, {"player_key": "aaron vilchez", "player": "Aaron Vilchez"}]})[0] == {}   # y en el mismo club con otra clave


def test_another_club_needs_one_single_id() -> None:
    ours = _by_club(alfa_fc=["Aarón Vílchez"])
    two_ids = _squads(beta_fc=[_entry(3, "Aarón Vílchez")], gamma_fc=[_entry(4, "Aarón Vílchez")])
    assert _collect(two_ids, ours)[0] == {}
    same_id = _squads(beta_fc=[_entry(3, "Aarón Vílchez")], gamma_fc=[_entry(3, "Aarón Vílchez")])   # el mismo id en dos plantillas: sigue siendo un único id
    assert _collect(same_id, ours)[0] == {("alfa-fc", "aarón vílchez"): (3, "otro club", ("plantilla", "beta-fc", 3))}


def test_a_player_matched_in_his_own_squad_does_not_look_at_other_clubs() -> None:
    ours = _by_club(alfa_fc=["Luis Ramos"])
    squads = _squads(alfa_fc=[_entry(1, "Luis Ramos")], beta_fc=[_entry(9, "Luis Ramos")])
    assert _collect(squads, ours)[0] == {("alfa-fc", "luis ramos"): (1, "exacto", ("plantilla", "alfa-fc", 1))}
    fuzzy = _squads(alfa_fc=[_entry(1, "Luis Ramos Soto")], beta_fc=[_entry(9, "Luis Ramos")])   # en su club solo «contiene»: tampoco se mira a otro club
    assert _collect(fuzzy, ours)[0] == {("alfa-fc", "luis ramos"): (1, "contiene", ("plantilla", "alfa-fc", 1))}


def test_a_player_whose_own_squad_has_his_exact_name_never_looks_at_other_clubs() -> None:
    ours = _by_club(alfa_fc=["Luis Pérez"])
    squads = _squads(alfa_fc=[_entry(1, "Luis Pérez"), _entry(2, "Pérez Luis")], beta_fc=[_entry(5, "Luis Pérez")])
    assert _collect(squads, ours)[0] == {}   # ambiguo en su club: es uno de esos dos, no el de otro club
    only_fuzzy = _squads(alfa_fc=[_entry(1, "Luis Pérez Ruiz"), _entry(2, "Luis Pérez Gómez")], beta_fc=[_entry(5, "Luis Pérez")])   # dos «contiene» en su club, ninguno exacto
    assert _collect(only_fuzzy, ours)[0] == {("alfa-fc", "luis pérez"): (5, "otro club", ("plantilla", "beta-fc", 5))}


def test_his_own_squad_never_counts_as_another_club_and_a_missing_squad_is_not_an_error() -> None:
    ours = _by_club(alfa_fc=["Luis Pérez"])
    ambiguous_at_home = _squads(alfa_fc=[_entry(1, "Luis Pérez"), _entry(2, "Pérez Luis")])
    assert _collect(ambiguous_at_home, ours)[0] == {}                                         # ambiguo en su club y sin otro club: nada
    assert _collect({}, ours)[0] == {}                                                        # ninguna plantilla descargada
    assert _collect(_squads(beta_fc=[_entry(5, "Luis Pérez")]), ours)[0] == {("alfa-fc", "luis pérez"): (5, "otro club", ("plantilla", "beta-fc", 5))}   # alfa sin plantilla: solo queda otro club
    assert _collect(_squads(zeta_fc=[]), ours) == ({}, {})


# ---------------------------------------------------------------- nuestros jugadores

def test_our_players_are_those_who_played_one_per_club_and_key() -> None:
    lineups = pd.DataFrame([
        {"club_key": "beta-fc", "player_key": "soto pedro", "player": "Pedro Soto", "played": True},
        {"club_key": "alfa-fc", "player_key": "ramos luis", "player": "Ramos Luis", "played": True},     # otra grafía del mismo jugador: queda la primera en orden alfabético
        {"club_key": "alfa-fc", "player_key": "ramos luis", "player": "Luis Ramos", "played": True},
        {"club_key": "alfa-fc", "player_key": "banca pepe", "player": "Pepe Banca", "played": False},  # no jugó: no es evidencia ni cuenta
        {"club_key": "alfa-fc", "player_key": "nulo juan", "player": "Juan Nulo", "played": None},
    ]).astype({"played": "boolean"})   # como en el paquete: con valores faltantes
    assert ids.our_players_by_club(lineups) == {
        "alfa-fc": [{"player_key": "ramos luis", "player": "Luis Ramos"}],
        "beta-fc": [{"player_key": "soto pedro", "player": "Pedro Soto"}],
    }


# ---------------------------------------------------------------- lector de plantillas

def _write(folder: Path, name: str, content) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")


def _player(sofa_id, name, short=None, **extra) -> dict:
    return {"player": {"id": sofa_id, "name": name, "shortName": short, "slug": "x", "team": {"name": "no se usa"}, **extra}}


def test_the_reader_returns_the_usable_players_of_each_club_file(tmp_path: Path) -> None:
    _write(tmp_path, "alfa-fc.json", {"players": [_player(1, "Breidy Goluz", "B. Goluz"), _player(2, "Luis Ramos"), _player(3, "Nombre Corto", 12345)], "supportStaff": []})
    squads, warnings = ids.read_squads(tmp_path)
    assert squads == {"alfa-fc": [{"id": 1, "name": "Breidy Goluz", "shortName": "B. Goluz"}, {"id": 2, "name": "Luis Ramos", "shortName": None}, {"id": 3, "name": "Nombre Corto", "shortName": None}]}
    assert warnings == {}


def test_the_reader_skips_entries_without_a_positive_integer_id_or_a_name_and_counts_them(tmp_path: Path) -> None:
    players = [
        _player(1, "Con Todo"), _player(None, "Sin Id"), _player("7", "Id Texto"), _player(7.0, "Id Decimal"), _player(True, "Id Booleano"), _player(0, "Id Cero"), _player(-3, "Id Negativo"),
        _player(2, None), _player(3, ""), _player(4, "   "), _player(5, 123), {"sinjugador": 1}, "no es un diccionario", {"player": "tampoco"}, _player(6, "Otro Bueno"),
    ]
    _write(tmp_path, "alfa-fc.json", {"players": players})
    squads, warnings = ids.read_squads(tmp_path)
    assert [entry["id"] for entry in squads["alfa-fc"]] == [1, 6]
    assert warnings == {"jugadores sin id o sin nombre": 13}


def test_the_reader_ignores_error_empty_missing_and_broken_files_without_raising(tmp_path: Path) -> None:
    _write(tmp_path, "asa-fc.json", {"error": {"code": 404, "message": "Not found"}})   # SofaScore no tiene esa plantilla
    _write(tmp_path, "vacio-fc.json", {"players": []})
    _write(tmp_path, "sin-jugadores-fc.json", {"supportStaff": []})
    _write(tmp_path, "nulo-fc.json", {"players": None})
    _write(tmp_path, "roto-fc.json", '{"players": [{"player": ')
    _write(tmp_path, "lista-fc.json", [1, 2, 3])
    _write(tmp_path, "solo-sin-id-fc.json", {"players": [_player(None, "Sin Id")]})
    _write(tmp_path, "notas.txt", "no es una plantilla")
    _write(tmp_path, "bueno-fc.json", {"players": [_player(9, "Luis Ramos")]})
    squads, warnings = ids.read_squads(tmp_path)
    assert squads == {"bueno-fc": [{"id": 9, "name": "Luis Ramos", "shortName": None}]}
    assert warnings == {"plantilla no disponible (error de SofaScore)": 1, "plantilla sin jugadores": 4, "JSON roto o ilegible": 2, "jugadores sin id o sin nombre": 1}


def test_the_reader_gives_nothing_for_a_missing_or_empty_folder(tmp_path: Path) -> None:
    assert ids.read_squads(tmp_path / "no-existe") == ({}, {})
    (tmp_path / "vacia").mkdir()
    assert ids.read_squads(tmp_path / "vacia") == ({}, {})


# ---------------------------------------------------------------- votos y confianza

def _squad_item(club, key, sofa_id, level="exacto", ref=None) -> dict:
    return {"club": club, "player_key": key, "player": key.title(), "id": sofa_id, "method": "plantilla", "ref": ref or ("plantilla", club, sofa_id), "name_ok": True, "level": level}


def _other_item(club, key, sofa_id, method, ref, name_ok=None) -> dict:
    return {"club": club, "player_key": key, "player": key.title(), "id": sofa_id, "method": method, "ref": ref, "name_ok": name_ok}


def _by_key(evidence) -> dict[str, dict]:
    return {row["player_key"]: row for row in ids.resolve(evidence)[0]}


def test_a_squad_gives_high_confidence_only_for_exact_or_contains_in_his_own_club() -> None:
    rows = _by_key([_squad_item("a", "uno", 1, "exacto"), _squad_item("a", "dos", 2, "contiene"), _squad_item("a", "tres", 3, "inicial+apellido"), _squad_item("a", "cuatro", 4, "otro club")])
    assert {key: row["confidence"] for key, row in rows.items()} == {"uno": "alta", "dos": "alta", "tres": "media", "cuatro": "media"}
    assert rows["uno"]["evidence"] == "plantilla" and rows["uno"]["incidents"] == 1   # la entrada de plantilla es un voto


def test_other_club_and_initial_surname_stay_medium_even_with_many_substitutions() -> None:
    subs = [_other_item("a", "uno", 1, "cambio", (9, i)) for i in range(5)]
    rows = _by_key(subs + [_squad_item("a", "uno", 1, "otro club")])
    assert rows["uno"]["confidence"] == "media" and rows["uno"]["evidence"] == "cambio|plantilla"
    rows = _by_key([_other_item("b", "dos", 2, "cambio", (9, 9)), _squad_item("b", "dos", 2, "inicial+apellido")])
    assert rows["dos"]["confidence"] == "media"


def test_a_high_squad_level_lifts_substitutions_and_a_goal_still_lifts_a_weak_squad_level() -> None:
    rows = _by_key([_other_item("a", "uno", 1, "cambio", (9, 1)), _squad_item("a", "uno", 1, "exacto")])
    assert rows["uno"]["confidence"] == "alta" and rows["uno"]["incidents"] == 2
    rows = _by_key([_other_item("a", "dos", 2, "gol", (1, 1), name_ok=True), _squad_item("a", "dos", 2, "inicial+apellido")])
    assert rows["dos"]["confidence"] == "alta" and rows["dos"]["evidence"] == "gol|plantilla"


def test_the_high_level_must_belong_to_the_id_that_wins_not_to_a_lost_one() -> None:
    evidence = [_squad_item("a", "uno", 2, "exacto")] + [_other_item("a", "uno", 1, "cambio", (9, i)) for i in range(3)]   # la plantilla dice 2, tres cambios dicen 1
    row = _by_key(evidence)["uno"]
    assert (row["sofascore_player_id"], row["confidence"], row["evidence"]) == (1, "media", "cambio")


def test_a_squad_id_against_the_incidents_follows_the_existing_vote_rules() -> None:
    squad = _squad_item("a", "uno", 2)
    two_votes = [_other_item("a", "uno", 1, "cambio", (9, i)) for i in range(2)]
    accepted, discarded = ids.resolve([squad] + two_votes)   # 2 contra 1: justo el doble, ganan los incidentes
    assert [(row["sofascore_player_id"], row["evidence"]) for row in accepted] == [(1, "cambio")] and not discarded["jugador con dos ids"]
    accepted, discarded = ids.resolve([squad, _other_item("a", "uno", 1, "gol", (1, 1), name_ok=True)])   # 1 contra 1: sin mayoría, no se publica y se cuenta
    assert accepted == [] and discarded["jugador con dos ids"] == [(("a", "uno"), [2, 1])]
    close = [_squad_item("a", "uno", 2)] + [_squad_item("a", "uno", 3, ref=("plantilla", "b", 3))]   # dos ids de plantilla para el mismo jugador: empate
    assert ids.resolve(close)[0] == []


def test_a_squad_id_taken_by_an_incident_of_another_player_is_a_disputed_id() -> None:
    accepted, discarded = ids.resolve([_squad_item("a", "uno", 5), _other_item("a", "dos", 5, "cambio", (9, 1))])   # un voto cada uno
    assert accepted == [] and discarded["id disputado"] == [(("a", 5), ["uno", "dos"])]
    accepted, discarded = ids.resolve([_squad_item("a", "uno", 5)] + [_other_item("a", "dos", 5, "cambio", (9, i)) for i in range(2)])   # dos votos contra uno: gana el de los incidentes
    assert [(row["player_key"], row["sofascore_player_id"]) for row in accepted] == [("dos", 5)] and discarded["votos sueltos descartados"] == 1


def test_squad_evidence_flows_through_resolve_end_to_end() -> None:
    ours = _by_club(alfa_fc=["Breidy Goluz", "Aarón Vílchez"], beta_fc=["Pedro Soto"])
    squads = _squads(alfa_fc=[_entry(555, "Goluz Breidy")], beta_fc=[_entry(2, "Pedro Soto"), _entry(3, "Aarón Vílchez")])
    evidence, _ = ids.collect_squad_evidence(squads, ours)
    evidence.append(_other_item("alfa-fc", "breidy goluz", 555, "gol", (1, 1), name_ok=True))   # y un gol alineado que coincide
    rows = {(row["club_key"], row["player_key"]): row for row in ids.resolve(evidence)[0]}
    assert {key: (row["sofascore_player_id"], row["evidence"], row["incidents"], row["confidence"]) for key, row in rows.items()} == {
        ("alfa-fc", "breidy goluz"): (555, "gol|plantilla", 2, "alta"),
        ("alfa-fc", "aarón vílchez"): (3, "plantilla", 1, "media"),       # otro club
        ("beta-fc", "pedro soto"): (2, "plantilla", 1, "alta"),
    }


# ---------------------------------------------------------------- acuerdo de la plantilla con los incidentes

def _accepted(club, key, sofa_id, confidence="alta") -> dict:
    return {"club_key": club, "player_key": key, "player": key.title(), "sofascore_player_id": sofa_id, "evidence": "gol", "incidents": 1, "confidence": confidence}


def test_the_agreement_compares_squad_ids_with_incident_ids_only_for_players_who_have_both() -> None:
    squad = [_squad_item("a", "uno", 1, "exacto"), _squad_item("a", "dos", 2, "contiene"), _squad_item("a", "tres", 3, "exacto"), _squad_item("b", "uno", 7, "otro club")]
    incidents = [_accepted("a", "uno", 1), _accepted("a", "dos", 9, "media"), _accepted("a", "cuatro", 4), _accepted("b", "uno", 7)]   # «tres» solo tiene plantilla; «cuatro» solo incidentes
    result = ids.squad_agreement(squad, incidents)
    assert result == {
        "comparables": 3, "coinciden": 2, "no coinciden": 1,
        "por nivel": {"exacto": {"comparables": 1, "coinciden": 1}, "contiene": {"comparables": 1, "coinciden": 0}, "otro club": {"comparables": 1, "coinciden": 1}},
        "desacuerdos": [{"club_key": "a", "player_key": "dos", "player": "Dos", "level": "contiene", "squad_id": 2, "incident_id": 9, "incident_confidence": "media"}],
    }


def test_the_agreement_of_nothing_is_empty() -> None:
    assert ids.squad_agreement([], [_accepted("a", "uno", 1)]) == {"comparables": 0, "coinciden": 0, "no coinciden": 0, "por nivel": {}, "desacuerdos": []}


# ---------------------------------------------------------------- el script (--liga todas, --plantillas)

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "ids_jugadores_competiciones.py"


def _load():
    spec = importlib.util.spec_from_file_location("ids_jugadores_competiciones", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


script = _load()
COLUMNS = ["liga", "season", "club_key", "player_key", "player", "sofascore_player_id", "evidence", "incidents", "confidence"]


def _lineup(match_id, club, name, minutes=500) -> dict:
    return {"match_id": match_id, "club_key": club, "player_key": " ".join(sorted(ids.fold_tokens(name))), "player": name, "shirt": 1, "starter": True, "played": True,
            "minute_in": None, "minute_out": None, "minutes": minutes, "rating": None, "seq": 1}


@pytest.fixture()
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Dos ligas inventadas: Liga 2 (alfa y beta, con un gol que SofaScore alinea) y Liga 3 (gamma y delta, SofaScore sin incidentes). Nada toca los datos reales."""
    data = tmp_path / "data"
    competitions, liga1 = data / "competiciones" / "web" / "current", data / "Liga 1 Peru" / "web" / "current"
    for folder in (competitions, liga1):
        folder.mkdir(parents=True)
    pd.DataFrame({"club_key": ["alfa-fc", "beta-fc", "gamma-fc", "delta-fc"], "team_id": [10, 20, 30, 40]}).astype({"team_id": "Int64"}).to_parquet(competitions / "teams.parquet")
    pd.DataFrame([
        {"match_id": 1, "liga": "liga-2", "season": 2026, "date": "2026-03-27", "home_key": "alfa-fc", "away_key": "beta-fc"},
        {"match_id": 2, "liga": "liga-3", "season": 2026, "date": "2026-03-27", "home_key": "gamma-fc", "away_key": "delta-fc"},
    ]).to_parquet(competitions / "matches.parquet")
    pd.DataFrame([{"match_id": 1, "seq": 1, "club_key": "alfa-fc", "scorer_club_key": "alfa-fc", "player_key": "breidy goluz", "player": "Breidy Goluz", "minute": 30, "own_goal": False}]).astype(
        {"own_goal": "boolean"}).to_parquet(competitions / "goals.parquet")
    pd.DataFrame([{"match_id": 1, "seq": 1, "club_key": "beta-fc", "player_key": "luna carlos", "player": "Carlos Luna", "kind": "amarilla", "minute": 55}]).to_parquet(competitions / "cards.parquet")
    pd.DataFrame([
        _lineup(1, "alfa-fc", "Breidy Goluz"), _lineup(1, "alfa-fc", "Luis Ramos"), _lineup(1, "beta-fc", "Pedro Soto", minutes=200), _lineup(1, "beta-fc", "Carlos Luna"),
        _lineup(2, "gamma-fc", "Mario Vega"), _lineup(2, "gamma-fc", "Aarón Vílchez"), _lineup(2, "delta-fc", "Ana Rey"),
    ]).astype({"starter": "boolean", "played": "boolean", "minutes": "Int64"}).to_parquet(competitions / "lineups.parquet")
    pd.DataFrame([{"player_id": 555, "name": "GOLUZ BREIDY"}]).to_parquet(liga1 / "players.parquet")
    for folder, rows in (("Liga 2 Peru", [(900, 10, 20)]), ("Liga 3 Peru", [(901, 30, 40)])):
        sofascore = data / folder / "2026" / "sofascore"
        sofascore.mkdir(parents=True)
        pd.DataFrame([{"source_match_id": sid, "kickoff_utc": "2026-03-27T18:00:00+00:00", "home_id": home, "away_id": away} for sid, home, away in rows]).to_parquet(sofascore / "events.parquet")
    goal = {"type": "goal", "class": "regular", "minute": 30, "added_time": None, "is_home": True, "player_id": 555, "player_name": "B. Goluz", "player_in_id": None, "player_out_id": None}
    (data / "Liga 2 Peru" / "2026" / "sofascore" / "incidents.jsonl").write_text(json.dumps({"match_id": 900, "incidents": [goal]}) + "\n", encoding="utf-8")
    (data / "Liga 3 Peru" / "2026" / "sofascore" / "incidents.jsonl").write_text("", encoding="utf-8")   # SofaScore respondió vacío en todos
    monkeypatch.setattr(script, "DATA", data)
    monkeypatch.setattr(script, "COMPETITIONS", competitions)
    monkeypatch.setattr(script, "LIGA1", liga1)
    monkeypatch.setattr(script, "DEFAULT_OUT", tmp_path / "no-tocar.csv")
    monkeypatch.setattr(script, "DEFAULT_SQUADS", tmp_path / "plantillas")
    return tmp_path


def _squads_folder(world: Path, into: str = "otras-plantillas", **files) -> Path:
    """Escribe las plantillas en una carpeta que NO es la de por omisión (``world/plantillas``), para que ``--plantillas`` se note."""
    folder = world / into
    for club, players in files.items():
        _write(folder, f"{club.replace('_', '-')}.json", players if isinstance(players, dict) else {"players": [_player(*args) for args in players]})
    return folder


def _csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")


def _run(world: Path, *args: str) -> Path:
    out = world / "ids.csv"
    assert script.main(["--out", str(out), *args]) == 0
    return out


def _rows(path: Path) -> list[tuple]:
    return [tuple(row) for row in _csv(path)[["liga", "club_key", "player_key", "sofascore_player_id", "evidence", "incidents", "confidence"]].itertuples(index=False)]


def test_without_squads_it_behaves_as_before_and_the_default_is_both_ligas(world: Path, capsys) -> None:
    out = _run(world)   # sin --liga y sin carpeta de plantillas
    assert list(_csv(out).columns) == COLUMNS
    assert _rows(out) == [("liga-2", "alfa-fc", "breidy goluz", "555", "gol", "1", "alta")]   # Liga 3 no tiene incidentes: ninguna fila, y no falla
    printed = capsys.readouterr().out
    assert "liga-2 2026" in printed and "liga-3 2026" in printed and "no hay plantillas" in printed
    (world / "plantillas").mkdir()   # una carpeta vacía da lo mismo
    assert _rows(_run(world)) == _rows(out)
    assert _rows(_run(world, "--plantillas", str(world / "no-existe"))) == _rows(out)


def test_squads_add_ids_for_both_ligas_and_the_csv_has_all_the_rows_sorted(world: Path, capsys) -> None:
    folder = _squads_folder(
        world,
        alfa_fc=[(555, "Goluz Breidy", "B. Goluz"), (556, "Luis Ramos"), (557, "Jugador Sin Partido")],
        gamma_fc=[(7001, "Mario Vega", "M. Vega")],
        delta_fc=[(7002, "Vílchez Aarón")],                   # el de Gamma, ahora en Delta: «otro club»
        beta_fc={"error": {"code": 404, "message": "Not found"}},
    )
    out = _run(world, "--plantillas", str(folder))
    assert _rows(out) == [
        ("liga-2", "alfa-fc", "breidy goluz", "555", "gol|plantilla", "2", "alta"),
        ("liga-2", "alfa-fc", "luis ramos", "556", "plantilla", "1", "alta"),
        ("liga-3", "gamma-fc", "aaron vilchez", "7002", "plantilla", "1", "media"),
        ("liga-3", "gamma-fc", "mario vega", "7001", "plantilla", "1", "alta"),
    ]
    printed = capsys.readouterr().out
    assert "plantillas leídas: 3" in printed and "plantilla no disponible (error de SofaScore)" in printed
    assert "'plantilla (exacto)': 2" in printed and "'plantilla (otro club)': 1" in printed


def test_the_default_squads_folder_is_used_when_the_flag_is_missing(world: Path) -> None:
    _squads_folder(world, into="plantillas", gamma_fc=[(7001, "Mario Vega")])
    assert ("liga-3", "gamma-fc", "mario vega", "7001", "plantilla", "1", "alta") in _rows(_run(world))
    assert ("liga-3", "gamma-fc", "mario vega", "7001", "plantilla", "1", "alta") not in _rows(_run(world, "--plantillas", str(world / "vacia")))   # otra carpeta: no se usa la de por omisión


def test_the_coverage_of_regular_players_counts_high_and_medium_ids(world: Path, capsys) -> None:
    folder = _squads_folder(world, gamma_fc=[(7001, "Mario Vega", "M. Vega")], delta_fc=[(7002, "Vílchez Aarón")])
    _run(world, "--liga", "liga-3", "--plantillas", str(folder))
    printed = capsys.readouterr().out
    assert "jugadores con ≥450 min: 3 | con id: 2 (67 %) | con id de confianza alta: 1 | media: 1" in printed   # Vega alta, Vílchez media, Rey sin id


def test_the_agreement_with_the_incidents_is_printed_with_every_disagreement(world: Path, capsys) -> None:
    folder = _squads_folder(world, alfa_fc=[(555, "Goluz Breidy"), (556, "Luis Ramos")])
    _run(world, "--liga", "liga-2", "--plantillas", str(folder))
    assert "plantilla contra incidentes: comparables 1 | coinciden 1 | no coinciden 0" in capsys.readouterr().out
    _squads_folder(world, alfa_fc=[(999, "Goluz Breidy")])   # ahora la plantilla discrepa del gol alineado (misma carpeta)
    out = _run(world, "--liga", "liga-2", "--plantillas", str(folder))
    printed = capsys.readouterr().out
    assert "plantilla contra incidentes: comparables 1 | coinciden 0 | no coinciden 1" in printed
    assert "desacuerdo: alfa-fc breidy goluz: plantilla 999 contra incidentes 555 (exacto; incidentes alta)" in printed
    assert _rows(out) == []   # 1 voto contra 1: ni uno ni otro se publica


def test_one_liga_keeps_the_rows_of_the_others_and_of_other_seasons_already_in_the_csv(world: Path) -> None:
    folder = _squads_folder(world, gamma_fc=[(7001, "Mario Vega")])
    out = _run(world, "--plantillas", str(folder))
    old = pd.DataFrame([{"liga": "liga-2", "season": "2025", "club_key": "zeta-fc", "player_key": "nan", "player": "Nan", "sofascore_player_id": "5", "evidence": "gol", "incidents": "3", "confidence": "alta"}])
    pd.concat([_csv(out), old]).to_csv(out, index=False, encoding="utf-8-sig")
    _squads_folder(world, gamma_fc=[(7005, "Mario Vega")])   # Liga 3 cambia
    _run(world, "--liga", "liga-3", "--plantillas", str(folder))
    again = _csv(out)
    assert [(row.liga, row.season, row.club_key, row.player_key, row.sofascore_player_id) for row in again.itertuples()] == [
        ("liga-2", "2025", "zeta-fc", "nan", "5"),                # otra temporada: intacta, y «nan» no se vuelve NaN
        ("liga-2", "2026", "alfa-fc", "breidy goluz", "555"),     # otra liga: intacta
        ("liga-3", "2026", "gamma-fc", "mario vega", "7005"),     # la liga de esta corrida: reemplazada
    ]


def test_rewriting_the_csv_is_deterministic_and_sorted(world: Path) -> None:
    folder = _squads_folder(world, alfa_fc=[(555, "Goluz Breidy"), (556, "Luis Ramos")], gamma_fc=[(7001, "Mario Vega")])
    out = _run(world, "--plantillas", str(folder))
    first = out.read_bytes()
    assert _run(world, "--plantillas", str(folder)).read_bytes() == first
    table = _csv(out)
    assert len(table) == 3 and table.equals(table.sort_values(COLUMNS[:4], kind="stable").reset_index(drop=True))


def test_ids_out_lists_the_ids_of_the_rows_of_this_run(world: Path) -> None:
    folder = _squads_folder(world, gamma_fc=[(7001, "Mario Vega"), (7003, "Arón Vílchez Soto", "A. Vílchez")])   # Vílchez solo por inicial+apellido: media
    ids_out = world / "ids.txt"
    _run(world, "--plantillas", str(folder), "--ids-out", str(ids_out), "--min-confidence", "alta")
    assert ids_out.read_text(encoding="utf-8").split() == ["555", "7001"]
    _run(world, "--plantillas", str(folder), "--ids-out", str(ids_out))
    assert ids_out.read_text(encoding="utf-8").split() == ["555", "7001", "7003"]
