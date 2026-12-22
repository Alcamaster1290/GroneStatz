"""Las guardas de `scripts/check_links.py` contra nombrar una fuente de datos en la web pública.

El rastreador necesita la web y la API en marcha, así que aquí solo se prueban las dos expresiones que deciden qué cuenta como «nombrar una fuente»: una sobre todo el HTML de cualquier página
y otra sobre el texto visible de las páginas de Liga 2 y 3. Transfermarkt entra en las dos desde que se decidió usarlo solo como referencia privada (nada suyo se publica ni se nombra).
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def check_links():
    spec = importlib.util.spec_from_file_location("check_links_under_test", ROOT / "scripts" / "check_links.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("html", [
    "<p>Datos de SofaScore</p>",
    "<p>Valor de mercado según Transfermarkt</p>",
    '<a href="https://www.transfermarkt.es/wettbewerbe/national/wettbewerbe/133">ver</a>',   # el enlace también nombra la fuente, aunque el texto no
    "<p>TRANSFERMARKT</p>",
])
def test_any_public_page_must_not_name_sofascore_or_transfermarkt(check_links, html: str) -> None:
    assert check_links.SOURCE_ANY_PAGE.search(html)


@pytest.mark.parametrize("html", [
    "<p>Alineación estimada</p>",
    "<p>Posiciones aproximadas de los titulares, deducidas del orden de la ficha del partido</p>",
    "<p>Fuente: Wikipedia</p>",
])
def test_an_ordinary_page_passes_the_any_page_guard(check_links, html: str) -> None:
    assert not check_links.SOURCE_ANY_PAGE.search(html)


@pytest.mark.parametrize("text", ["Ficha de DeChalaca", "según SofaScore", "valor de Transfermarkt", "transfermarkt.es"])
def test_a_competitions_page_must_not_name_dechalaca_sofascore_or_transfermarkt(check_links, text: str) -> None:
    assert check_links.SOURCE_COMPETITIONS.search(text)


def test_the_competitions_guard_reads_only_the_visible_text_not_attributes(check_links) -> None:
    page = '<a href="/x" title="dechalaca">Ver partido</a><script>var s = "sofascore"</script><style>.transfermarkt{}</style>'

    assert not check_links.SOURCE_COMPETITIONS.search(check_links.visible_text(page))   # los atributos, los scripts y los estilos no los ve nadie
    assert check_links.SOURCE_ANY_PAGE.search("<script>var s = 'sofascore'</script>")    # pero la guarda de todo el HTML sí los mira


def test_the_competitions_guard_is_a_superset_of_the_any_page_guard(check_links) -> None:
    for name in ("sofascore", "transfermarkt"):
        assert check_links.SOURCE_ANY_PAGE.search(name) and check_links.SOURCE_COMPETITIONS.search(name)
