"""Las utilidades comunes de los lectores de la muestra privada de Transfermarkt (`scripts/tm_comun.py`).

Todo el material es inventado: son solo formatos de texto.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def comun():
    spec = importlib.util.spec_from_file_location("tm_comun_under_test", ROOT / "scripts" / "tm_comun.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("texto, esperado", [
    ("12,34 M€", 12_340_000), ("41 mil €", 41_000), ("900 €", 900), ("1 M€", 1_000_000), ("  9   mil €  ", 9_000),
    ("-", None), ("", None), (None, None), ("?", None),
])
def test_valor_en_euros(comun, texto, esperado) -> None:
    assert comun.valor_en_euros(texto) == esperado


@pytest.mark.parametrize("texto", ["12,34 mill. €", "mucho", "1.200.000 €", "12 USD", "1,2,3 M€"])
def test_un_valor_desconocido_falla_en_vez_de_adivinar(comun, texto) -> None:
    with pytest.raises(ValueError):
        comun.valor_en_euros(texto)


@pytest.mark.parametrize("texto, esperado", [("14/05/1999", "1999-05-14"), ("3/1/1999", "1999-01-03"), ("-", None), ("", None), (None, None)])
def test_fecha_a_iso(comun, texto, esperado) -> None:
    assert comun.fecha_a_iso(texto) == esperado


@pytest.mark.parametrize("texto", ["14/05/99", "31/02/2000", "1999-05-14", "ayer"])
def test_una_fecha_ambigua_o_imposible_falla(comun, texto) -> None:
    with pytest.raises(ValueError):
        comun.fecha_a_iso(texto)


@pytest.mark.parametrize("texto, esperado", [("1,66m", 166), ("1,61 m", 161), ("-", None), (None, None)])
def test_altura_en_cm(comun, texto, esperado) -> None:
    assert comun.altura_en_cm(texto) == esperado


def test_una_altura_desconocida_falla(comun) -> None:
    with pytest.raises(ValueError):
        comun.altura_en_cm("186 cm")


@pytest.mark.parametrize("href, clave, esperado", [
    ("/nombre-falso/profil/spieler/111", "spieler", 111),
    ("/club-falso/startseite/verein/222/saison_id/2025", "verein", 222),
    ("/spielbericht/index/spielbericht/333", "spielbericht", 333),
    ("/club-falso/kader/verein/222/saison_id/2025/plus/1", "spieler", None),
    ("", "spieler", None), (None, "verein", None),
])
def test_id_de_enlace(comun, href, clave, esperado) -> None:
    assert comun.id_de_enlace(href, clave) == esperado


def test_una_clave_de_enlace_no_admitida_falla(comun) -> None:
    with pytest.raises(ValueError):
        comun.id_de_enlace("/x/y/wettbewerb/ZZ01", "wettbewerb")


@pytest.mark.parametrize("texto, esperado", [("  a \u00a0 b\n c ", "a b c"), ("", ""), (None, "")])
def test_limpio_colapsa_los_espacios_incluidos_los_de_no_separacion(comun, texto, esperado) -> None:
    assert comun.limpio(texto) == esperado


@pytest.mark.parametrize("cabecera, esperado", [
    ('<link rel="canonical" href="https://ejemplo.test/uno/1"><meta property="og:url" content="https://ejemplo.test/dos/2">', "https://ejemplo.test/uno/1"),
    ('<meta property="og:url" content="https://ejemplo.test/dos/2">', "https://ejemplo.test/dos/2"),
    ('<link rel="canonical"><meta property="og:url" content="https://ejemplo.test/dos/2">', "https://ejemplo.test/dos/2"),
    ("", None),
])
def test_enlace_canonico_prefiere_el_canonico_y_cae_en_og_url(comun, cabecera, esperado) -> None:
    from bs4 import BeautifulSoup

    assert comun.enlace_canonico(BeautifulSoup(f"<html><head>{cabecera}</head></html>", "html.parser")) == esperado
