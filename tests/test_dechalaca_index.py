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
