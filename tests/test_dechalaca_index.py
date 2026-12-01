from __future__ import annotations

from pathlib import Path

from gronestats.scrapers.dechalaca.index_scraper import parse_index
from gronestats.scrapers.dechalaca.competitions import liga3_2025

FIXTURE = Path("tests/fixtures/dechalaca/index_fase_regional.html")
COMP = liga3_2025()
BASE_URL = {p.key: p.url for p in COMP.phases}["fase-regional"]


def test_parse_index_encuentra_partido_de_alianza_lima_b() -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    matches = parse_index(html, fase="fase-regional", base_url=BASE_URL, teams=COMP.teams)

    by_id = {m.match_id: m for m in matches}
    assert "alianza-lima-b-boys-b" in by_id
    m = by_id["alianza-lima-b-boys-b"]
    assert m.local == "Alianza Lima B"
    assert m.visitante == "Boys B"
    assert m.goles_local == 3
    assert m.goles_visitante == 0
    assert m.fase == "fase-regional"
    assert m.url.endswith("/liga3-2025-fase-regional/alianza-lima-b-boys-b")


def test_parse_index_solo_devuelve_equipos_objetivo() -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    matches = parse_index(html, fase="fase-regional", base_url=BASE_URL, teams=COMP.teams)

    assert matches, "debe encontrar al menos un partido objetivo"
    for m in matches:
        texto = f"{m.local} {m.visitante}".lower()
        assert ("alianza lima b" in texto) or ("universitario b" in texto)


def test_parse_index_no_duplica_partidos() -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    matches = parse_index(html, fase="fase-regional", base_url=BASE_URL, teams=COMP.teams)
    ids = [m.match_id for m in matches]
    assert len(ids) == len(set(ids))


def test_parse_index_sin_filtro_devuelve_todos_los_partidos() -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    todos = parse_index(html, fase="fase-regional", base_url=BASE_URL)
    objetivo = parse_index(html, fase="fase-regional", base_url=BASE_URL, teams=COMP.teams)
    assert len(todos) > len(objetivo) > 0
    assert {m.match_id for m in objetivo} <= {m.match_id for m in todos}


def test_page_links_devuelve_las_paginas_siguientes_en_orden() -> None:
    from gronestats.scrapers.dechalaca.index_scraper import page_links

    pages = page_links(FIXTURE.read_text(encoding="utf-8"), BASE_URL)

    assert [p.rsplit("/", 1)[-1] for p in pages] == [f"pagina-{n}-50" for n in range(2, 7)]


def test_page_links_ignora_las_mayusculas_del_slug() -> None:
    """Regresión: Liga 1 2024 enlaza `liga1-2024-Apertura/pagina-2-50` y el catálogo dice `liga1-2024-apertura`; se perdían las páginas 2 a 4."""
    from gronestats.scrapers.dechalaca.index_scraper import page_links

    html = "".join(f'<a href="https://dechalaca.com/fichas/liga1-2024-Apertura/pagina-{n}-50">{n}</a>' for n in (2, 3, 4))

    pages = page_links(html, "https://dechalaca.com/fichas/liga1-2024-apertura")

    assert pages == [f"https://dechalaca.com/fichas/liga1-2024-Apertura/pagina-{n}-50" for n in (2, 3, 4)]


def test_page_links_sigue_un_paginador_sin_sufijo_de_tamano() -> None:
    """Regresión: el índice de Liga 1 2023 Apertura enlaza `pagina-2` ... `pagina-18` (de a 10 partidos), no `pagina-2-50`; solo se leía la primera página."""
    from gronestats.scrapers.dechalaca.index_scraper import page_links

    html = "".join(f'<a href="https://dechalaca.com/fichas/liga1-2023-Apertura/pagina-{n}">{n}</a>' for n in (18, 2, 10))

    pages = page_links(html, "https://dechalaca.com/fichas/liga1-2023-apertura")

    assert [p.rsplit("/", 1)[-1] for p in pages] == ["pagina-2", "pagina-10", "pagina-18"]


def test_page_links_sigue_el_paginador_de_la_carpeta_general_de_la_competicion() -> None:
    """Regresión: el índice de Liga 1 2025 Apertura pagina con `liga1-2025/pagina-2-50` (la carpeta general), y ahí están el resto de sus fichas."""
    from gronestats.scrapers.dechalaca.index_scraper import page_links

    html = "".join(f'<a href="https://dechalaca.com/fichas/liga1-2025/pagina-{n}-50">{n}</a>' for n in (2, 3, 4))

    pages = page_links(html, "https://dechalaca.com/fichas/liga1-2025-apertura")

    assert [p.rsplit("/", 1)[-1] for p in pages] == ["pagina-2-50", "pagina-3-50", "pagina-4-50"]


def test_page_links_no_sigue_paginadores_de_otras_competiciones() -> None:
    from gronestats.scrapers.dechalaca.index_scraper import page_links

    otros = ("liga2-2025-fase-grupos", "liga1-2026", "liga1-20250", "liga1-2025-clausura")
    html = "".join(f'<a href="https://dechalaca.com/fichas/{folder}/pagina-2-50">2</a>' for folder in otros)

    assert page_links(html, "https://dechalaca.com/fichas/liga1-2025-apertura") == []


def test_parse_index_quita_el_prefijo_walk_over_del_club_y_marca_el_partido() -> None:
    """Regresión: «WALK OVER: Corazón de León» quedaba como un club distinto de Corazón de León."""
    base = "https://dechalaca.com/fichas/liga3-2026-fase-regional"
    html = (
        f'<a href="{base}/corazon-de-leon-sporting-company">WALK OVER: Corazón de León 0 - Sporting Company 3</a>'
        f'<a href="{base}/alianza-lima-b-boys-b">FINAL: Alianza Lima B 3 - Boys B 0</a>'
    )

    matches = {m.match_id: m for m in parse_index(html, fase="fase-regional", base_url=base)}

    wo, normal = matches["corazon-de-leon-sporting-company"], matches["alianza-lima-b-boys-b"]
    assert (wo.local, wo.visitante, wo.goles_local, wo.goles_visitante, wo.walkover) == ("Corazón de León", "Sporting Company", 0, 3, True)
    assert normal.walkover is False


def test_parse_index_quita_tambien_el_prefijo_finalizado() -> None:
    """Regresión: «FINALIZADO: Patriotas FC» quedaba como un club distinto de Patriotas FC."""
    base = "https://dechalaca.com/fichas/liga3-2025-fase-regional"
    html = f'<a href="{base}/patriotas-fc-huaral">FINALIZADO: Patriotas FC 1 - Huaral 1</a>'

    (m,) = parse_index(html, fase="fase-regional", base_url=base)

    assert (m.local, m.visitante, m.walkover) == ("Patriotas FC", "Huaral", False)
