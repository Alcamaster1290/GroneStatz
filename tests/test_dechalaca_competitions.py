from __future__ import annotations

from pathlib import Path

from gronestats.scrapers.dechalaca.competitions import classify_slug, liga3_2025, load_catalog, select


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


def test_select_usa_liga3_sin_catalogo_y_falla_si_no_existe(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("gronestats.scrapers.dechalaca.competitions.CATALOG_PATH", tmp_path / "no_existe.csv")
    assert select("Liga 3 Peru", 2025, None).teams is not None
    try:
        select("Liga 1 Peru", 2026, None)
    except LookupError as err:
        assert "catálogo" in str(err)
    else:  # pragma: no cover
        raise AssertionError("debía fallar sin catálogo")

    csv = tmp_path / "cat.csv"
    csv.write_text("league,season,phase,url,teams\nLiga 1 Peru,2026,apertura,https://x/a,\n", encoding="utf-8")
    assert select("Liga 1 Peru", 2026, csv).phases[0].key == "apertura"
