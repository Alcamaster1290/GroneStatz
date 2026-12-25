from __future__ import annotations

import pandas as pd

from gronestats.scrapers.dechalaca.alias_candidates import candidates, classify, name_relation, sofascore_veto, word_variant


def _lineups(rows: list[tuple]) -> pd.DataFrame:
    """rows: (temporada, partido, club, clave, dorsal)."""
    return pd.DataFrame(
        [{"liga": "Liga 2 Peru", "temporada": t, "match_uid": m, "equipo": c, "jugador": k, "player_key": k, "dorsal": d, "es_titular": True}
         for t, m, c, k, d in rows]
    )


def test_word_variants() -> None:
    assert word_variant("jhon", "john") == "transposicion"
    assert word_variant("jeferson", "jefferson") == "letra_repetida"
    assert word_variant("rolando", "ronaldo") is None          # mismas letras, no contiguas: dos nombres reales
    assert word_variant("gianfranco", "gianmarco") is None


def test_name_relation() -> None:
    assert name_relation("miguel vargas", "angel miguel vargas") == (True, "nombre de más")
    assert name_relation("carlo garcia gian", "garcia giancarlo") == (True, "palabras unidas")
    assert name_relation("gambetta gianfranco", "gambetta gianmarco")[0] is False
    assert name_relation("torres", "hugo torres")[0] is False          # subconjunto de una sola palabra
    assert name_relation("adrian velez", "arian de velez villa")[0] is False   # errata y nombre de más a la vez


def test_classify_needs_shared_dorsal_in_every_common_season() -> None:
    a = {"key": "jhon perez", "partidos": 2, "por_temporada": {2024: [9.0, 9.0], 2025: [7.0]}}
    b = {"key": "john perez", "partidos": 9, "por_temporada": {2024: [9.0] * 5, 2025: [8.0] * 4}}
    assert classify(a, b)[0] == "C"
    a["por_temporada"][2025] = [8.0]
    assert classify(a, b) == ("A", "transposicion")


def test_classify_stable_different_dorsals_is_b() -> None:
    a = {"key": "kelvin sanchez", "partidos": 3, "por_temporada": {2025: [35.0] * 3}}
    b = {"key": "kevin sanchez", "partidos": 4, "por_temporada": {2025: [90.0] * 4}}
    assert classify(a, b)[0] == "B"


def test_candidates_skip_pairs_that_play_together_and_flag_ambiguous_subsets() -> None:
    rows = [(2025, f"m{i}", "Club", "jose perez", 5.0) for i in range(4)]
    rows += [(2025, "m9", "Club", "jose luis perez", 5.0)]
    rows += [(2025, "m8", "Club", "jose miguel perez", 5.0)]
    rows += [(2025, "m1", "Club", "jhose perez", 10.0)]               # juega con José Pérez: no es candidata
    out, together = candidates(_lineups(rows))
    assert together == 1
    pair = out[(out.key_a == "jose luis perez") & (out.key_b == "jose perez")].iloc[0]
    assert pair.grupo == "C" and pair.razon.startswith("subconjunto ambiguo")


def test_sofascore_veto() -> None:
    ids = {"carlos gomez": {1, 2}, "carlos cassani daniel gomez": {2}, "jose romero": {3}, "antonio castro jose romero": {4}}
    assert sofascore_veto("carlos daniel gomez", "carlos gomez", ids).startswith("homónimos")
    assert sofascore_veto("antonio jose romero", "jose romero", ids).startswith("homónimos")   # «José Romero» casa con 3 y con 4
    assert sofascore_veto("kelvin sanchez", "kevin sanchez", {"kelvin sanchez": {5}, "kevin sanchez": {6}}).startswith("SofaScore tiene ids distintos")
    assert sofascore_veto("jhamir darrigo", "darrigo jahmir", {"darrigo jhamir": {7}}) is None
