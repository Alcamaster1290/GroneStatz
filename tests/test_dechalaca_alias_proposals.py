from __future__ import annotations

import pandas as pd

from gronestats.scrapers.dechalaca.alias_proposals import diff_kind, propose_aliases


def test_diff_kind_clasifica_el_tipo_de_errata() -> None:
    assert diff_kind("whilder torres", "torres wildher") == "transposicion"      # Whilder / Wildher
    assert diff_kind("airthon espino", "airlthon espino") == "letra_interna"
    assert diff_kind("alesandro quinonez", "alessandro quinonez") == "letra_repetida"
    assert diff_kind("neil torres", "neill torres") == "letra_repetida"
    assert diff_kind("brian rios", "bryan rios") == "fonetica"
    assert diff_kind("jhon perez", "john perez") == "transposicion"
    assert diff_kind("jhon perez", "jon perez") == "fonetica"
    assert diff_kind("fabricio vargas", "fabrizio vargas") == "fonetica"
    assert diff_kind("marco rojas", "marcos rojas") == "letra_extremo"             # podría ser otro nombre real
    assert diff_kind("angel valiente", "angelo valiente") == "letra_extremo"
    assert diff_kind("ricardo rojas", "ricardo rosas") == "sustitucion"           # dos apellidos reales
    assert diff_kind("carlos gomez", "carlos daniel gomez") == "varias_palabras"
    assert diff_kind("aaa", "aaa") == "igual"


def _lineups(rows: list[tuple[str, str, str]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["match_uid", "equipo", "player_key"])


def _review(club: str, a: str, b: str, ratio: float, dors_a: str, dors_b: str, pa: int, pb: int) -> dict:
    return {"club": club, "variante_a": a, "variante_b": b, "parecido": ratio, "dorsales_a": dors_a, "dorsales_b": dors_b,
            "partidos_a": pa, "partidos_b": pb, "mismo_dorsal": bool(set(dors_a.split()) & set(dors_b.split()))}


def test_propone_la_errata_tipografica_y_deja_el_resto_para_revision() -> None:
    review = pd.DataFrame([
        _review("Club", "Torres, Whilder", "Torres, Wildher", 0.93, "1", "1", 8, 1),       # transposición: se une
        _review("Club", "Rojas, Ricardo", "Rosas, Ricardo", 0.92, "1", "1", 2, 9),          # sustitución: manual
        _review("Club", "Marco, Luis", "Marcos, Luis", 0.95, "5", "5", 3, 3),               # última letra: manual
    ])
    lineups = _lineups([("m1", "Club", "torres whilder"), ("m2", "Club", "torres wildher")])
    proposals, pending = propose_aliases(review, lineups)
    assert list(proposals["variante"]) == ["Torres, Wildher"] and list(proposals["canonico"]) == ["Torres, Whilder"]
    assert "parecido 0,93" in proposals.iloc[0]["evidencia"] and "nunca coinciden" in proposals.iloc[0]["evidencia"]
    assert set(pending["razon"]) == {"sustitucion", "letra_extremo"}
    assert list(pending["impacto"]) == sorted(pending["impacto"], reverse=True)


def test_no_se_une_a_quienes_coinciden_en_un_partido_ni_a_un_grupo_cuyos_miembros_coinciden() -> None:
    review = pd.DataFrame([
        _review("Club", "Niño, Ale", "Niño, Alle", 0.9, "3", "3", 4, 1),
        _review("Club", "Niño, Alle", "Niño, Aale", 0.9, "3", "3", 1, 1),
    ])
    # «Ale» y «Aale» juegan juntos: aunque cada uno se parezca a «Alle», no pueden acabar en el mismo grupo
    lineups = _lineups([("m1", "Club", "ale nino"), ("m1", "Club", "aale nino"), ("m2", "Club", "alle nino")])
    proposals, pending = propose_aliases(review, lineups)
    assert len(proposals) == 1
    assert len(pending) == 1 and pending.iloc[0]["razon"] == "coinciden_en_el_grupo"


def test_la_letra_interna_pide_un_dorsal_en_comun_y_la_fonetica_no() -> None:
    review = pd.DataFrame([
        _review("Club", "Espino, Airthon", "Espino, Airlthon", 0.97, "5", "9", 5, 1),        # sin dorsal común
        _review("Club", "Rios, Brian", "Rios, Bryan", 0.9, "4", "9", 2, 19),                  # fonética
    ])
    lineups = _lineups([("m1", "Club", "airthon espino"), ("m2", "Club", "airlthon espino"), ("m3", "Club", "brian rios"), ("m4", "Club", "bryan rios")])
    proposals, pending = propose_aliases(review, lineups)
    assert list(proposals["variante"]) == ["Rios, Brian"] and list(proposals["canonico"]) == ["Rios, Bryan"]   # gana la grafía con más partidos
    assert list(pending["razon"]) == ["letra_interna_sin_dorsal_comun"]
