from __future__ import annotations

from gronestats.scrapers.dechalaca.run import safe_stem


def test_safe_stem_normaliza_acentos() -> None:
    assert safe_stem("universitario-b-pacífico-fc") == "universitario-b-pacifico-fc"


def test_safe_stem_deja_ascii_intacto() -> None:
    assert safe_stem("alianza-lima-b-boys-b") == "alianza-lima-b-boys-b"


def test_safe_stem_maneja_caracter_de_reemplazo() -> None:
    # U+FFFD (carácter de reemplazo) no debe romper el nombre de archivo
    assert safe_stem("pac￼fico-fc") == "pacfico-fc"


def test_safe_stem_nunca_vacio() -> None:
    assert safe_stem("�") == "match"
