from __future__ import annotations

import csv
from pathlib import Path

from gronestats.scrapers.dechalaca.competitions import BASE, CATALOG_PATH, classify_slug, liga3_2025, load_catalog, select


def test_classify_slug_lee_liga_temporada_y_fase() -> None:
    assert classify_slug("liga1-2026-apertura") == ("Liga 1 Peru", 2026, "apertura")
    assert classify_slug("liga-1-2026-definición") == ("Liga 1 Peru", 2026, "definición")
    assert classify_slug("liga3-2025-fase-regional") == ("Liga 3 Peru", 2025, "fase-regional")
    assert classify_slug("liga2-2025-fase-1") == ("Liga 2 Peru", 2025, "fase-1")


def test_classify_slug_cubre_los_nombres_irregulares_del_sitio() -> None:
    assert classify_slug("liga-1-2023") == ("Liga 1 Peru", 2023, "general")
    assert classify_slug("liga-1-2023-clausura") == ("Liga 1 Peru", 2023, "clausura")
    assert classify_slug("liga1-2025") == ("Liga 1 Peru", 2025, "general")
    assert classify_slug("liga1-fase-1-2021-") == ("Liga 1 Peru", 2021, "fase-1")
    assert classify_slug("liga-1-apertura-2020") == ("Liga 1 Peru", 2020, "apertura")
    assert classify_slug("liga1-2024-Apertura") == ("Liga 1 Peru", 2024, "apertura")
    assert classify_slug("liga2-2025-fase-grupos") == ("Liga 2 Peru", 2025, "fase-grupos")
    assert classify_slug("liga2-reducido-2021") == ("Liga 2 Peru", 2021, "reducido")


def test_classify_slug_sin_temporada_devuelve_none_en_la_temporada() -> None:
    assert classify_slug("liga3-definiciones") == ("Liga 3 Peru", None, "definiciones")


def test_classify_slug_ignora_otras_paginas() -> None:
    assert classify_slug("copa-libertadores-2026") is None
    assert classify_slug("liga4-2026-regional") is None


def test_liga3_conserva_su_filtro_de_dos_equipos() -> None:
    comp = liga3_2025()
    assert comp.league == "Liga 3 Peru" and comp.season == 2025
    assert comp.teams == ("alianza lima b", "universitario b")
    assert [p.key for p in comp.phases] == ["fase-regional", "fase-final", "definiciones"]


def test_load_catalog_agrupa_las_fases_por_competicion(tmp_path: Path) -> None:
    csv = tmp_path / "cat.csv"
    csv.write_text(
        "league,season,phase,url,teams\n"
        "Liga 1 Peru,2026,apertura,https://dechalaca.com/fichas/liga1-2026-apertura,\n"
        "Liga 1 Peru,2026,clausura,https://dechalaca.com/fichas/liga1-2026-clausura,\n"
        "Liga 2 Peru,2025,fase-1,https://dechalaca.com/fichas/liga2-2025-fase-1,Equipo X|Equipo Y\n",
        encoding="utf-8",
    )

    comps = load_catalog(csv)

    assert [(c.league, c.season) for c in comps] == [("Liga 1 Peru", 2026), ("Liga 2 Peru", 2025)]
    assert comps[0].teams is None
    assert [p.key for p in comps[0].phases] == ["apertura", "clausura"]
    assert comps[1].teams == ("equipo x", "equipo y")


def test_select_falla_sin_catalogo_o_si_la_competicion_no_esta_y_lee_el_que_se_le_pasa(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("gronestats.scrapers.dechalaca.competitions.CATALOG_PATH", tmp_path / "no_existe.csv")
    for league, season in (("Liga 1 Peru", 2026), ("Liga 3 Peru", 2025)):   # Liga 3 ya no viene incorporada: sale del catálogo
        try:
            select(league, season, None)
        except LookupError as err:
            assert "catálogo" in str(err)
        else:  # pragma: no cover
            raise AssertionError("debía fallar sin catálogo")

    csv_path = tmp_path / "cat.csv"
    csv_path.write_text("league,season,phase,url,teams\nLiga 1 Peru,2026,apertura,https://x/a,\n", encoding="utf-8")
    assert select("Liga 1 Peru", 2026, csv_path).phases[0].key == "apertura"


def test_el_catalogo_versionado_trae_liga_3_completa_para_2025_y_2026() -> None:
    for season in (2025, 2026):
        comp = select("Liga 3 Peru", season, None)
        assert comp.teams is None   # todos los equipos, no solo Alianza Lima B y Universitario B
        assert [p.key for p in comp.phases] == ["fase-regional", "fase-final", "definiciones"]


def test_el_catalogo_versionado_trae_las_fases_de_2026_que_faltaban() -> None:
    assert {"apertura", "clausura", "definicion"} <= {p.key for p in select("Liga 1 Peru", 2026, None).phases}
    assert {"fase-regional", "fase-final", "definiciones"} <= {p.key for p in select("Liga 2 Peru", 2026, None).phases}


def test_el_catalogo_versionado_no_repite_fases_ni_urls_y_todas_son_de_dechalaca() -> None:
    with CATALOG_PATH.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))

    keys = [(r["league"], r["season"], r["phase"]) for r in rows]
    assert len(keys) == len(set(keys)) and len({r["url"] for r in rows}) == len(rows)
    assert all(r["url"].startswith(BASE) for r in rows)


def test_el_catalogo_versionado_trae_el_apertura_de_liga_1_de_2023_y_2025() -> None:
    """Regresión: el menú del sitio no enlaza esas dos fases, pero el índice general sí enlaza sus fichas (147 y 194 enlaces)."""
    for season in (2023, 2025):
        phases = {p.key: p.url for p in select("Liga 1 Peru", season, None).phases}
        assert phases["apertura"] == f"{BASE}liga1-{season}-apertura"


def test_el_catalogo_versionado_no_baja_dos_veces_el_apertura_de_liga_1_2023() -> None:
    """Regresión: la carpeta `liga-1-2023` (general) lista 25 partidos de febrero que también están en `liga1-2023-apertura`, con el mismo contenido: bajar las dos los duplica."""
    assert "general" not in [p.key for p in select("Liga 1 Peru", 2023, None).phases]


def test_el_catalogo_versionado_trae_las_definiciones_de_liga_1_de_2021_y_2022() -> None:
    for season in (2021, 2022):
        assert "definiciones" in [p.key for p in select("Liga 1 Peru", season, None).phases]
