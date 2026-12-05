from __future__ import annotations

from pathlib import Path

from gronestats.scrapers.dechalaca.competitions import load_catalog
from gronestats.scrapers.dechalaca.discover import candidate_catalog, parse_menu, write_catalog

# Página real de un índice de fase: su menú lista todas las competiciones del sitio.
MENU = Path("tests/fixtures/dechalaca/index_fase_regional.html")


def _rows() -> list[dict]:
    return parse_menu(MENU.read_text(encoding="utf-8"))


def test_el_menu_lista_las_temporadas_de_liga_1_y_liga_2() -> None:
    by = {(r["league"], r["season"], r["phase"]) for r in _rows()}
    assert ("Liga 1 Peru", 2026, "apertura") in by
    assert ("Liga 1 Peru", 2026, "clausura") in by
    assert {p for (lg, s, p) in by if lg == "Liga 1 Peru" and s == 2025} == {"general", "clausura", "definiciones"}
    assert ("Liga 2 Peru", 2025, "fase-grupos") in by


def test_el_menu_no_incluye_fichas_ni_paginas_de_indice_ni_otras_copas() -> None:
    slugs = {r["slug"].lower() for r in _rows()}
    assert not any("/" in s for s in slugs)
    assert not any(s.startswith(("copa-", "champions", "apertura-20")) for s in slugs)


def test_catalogo_candidato_corta_por_temporada_y_aparta_las_que_no_tienen_anio() -> None:
    keep, review = candidate_catalog(_rows(), min_season=2022)
    assert keep and all(r["season"] >= 2022 for r in keep)
    assert {r["slug"] for r in review} == {"liga2-definiciones", "liga3-definiciones"}


def test_el_catalogo_candidato_incluye_liga_3() -> None:
    keep, _ = candidate_catalog(_rows(), min_season=2022)

    assert {("Liga 3 Peru", 2025, "fase-final"), ("Liga 3 Peru", 2026, "fase-regional")} <= {(r["league"], r["season"], r["phase"]) for r in keep}


def test_el_catalogo_escrito_se_puede_cargar(tmp_path: Path) -> None:
    keep, _ = candidate_catalog(_rows(), min_season=2022)
    path = tmp_path / "cat.csv"

    write_catalog(keep, path)
    comps = load_catalog(path)

    by = {(c.league, c.season): [p.key for p in c.phases] for c in comps}
    assert by[("Liga 1 Peru", 2026)] == ["apertura", "clausura"]
    assert all(c.teams is None for c in comps)
