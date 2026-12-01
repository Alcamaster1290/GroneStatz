from __future__ import annotations

from gronestats.data_layout import season_layout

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


# --- flujo completo sin red ---------------------------------------------------

from pathlib import Path  # noqa: E402

import pytest  # noqa: E402

from gronestats.scrapers.dechalaca import run  # noqa: E402
from gronestats.scrapers.dechalaca.competitions import Competition, Phase, liga3_2025  # noqa: E402
from gronestats.scrapers.dechalaca.fetch import Blocked  # noqa: E402

FIXTURES = Path(__file__).with_name("fixtures") / "dechalaca"


def _fake_fetch(index_url: str):
    """Entrega el índice, la ficha o el sheet de los fixtures según la URL pedida."""

    def fetch(url, cache_path, **kwargs):  # noqa: ANN001, ANN003
        if url == index_url:
            return (FIXTURES / "index_fase_regional.html").read_text(encoding="utf-8")
        if "docs.google.com" in url:
            return (FIXTURES / "sheet_alianza_boys.html").read_text(encoding="utf-8")
        return (FIXTURES / "ficha_alianza_boys.html").read_text(encoding="utf-8")

    return fetch


def _regional() -> Competition:
    comp = liga3_2025()
    return Competition(comp.league, comp.season, (comp.phases[0],), comp.teams)


def test_scrape_con_limite_procesa_solo_n_partidos_y_nombra_con_la_fase(tmp_path, monkeypatch) -> None:
    comp = _regional()
    monkeypatch.setattr(run, "fetch_html", _fake_fetch(comp.phases[0].url))

    result = run.scrape(comp, repo_root=tmp_path, limit=1)

    layout = comp.layout(tmp_path)
    assert result["matches"] == 1 and result["processed"] == 1
    assert len(list(layout.staging_dir.glob("fase-regional-*.json"))) == 1
    assert (layout.raw_dir / "matches_manifest.csv").exists()
    assert (layout.curated_dir / "matches.parquet").exists()


def test_scrape_de_una_competicion_sin_filtro_de_equipos_trae_todo_el_indice(tmp_path, monkeypatch) -> None:
    base = liga3_2025()
    comp = Competition("Liga 2 Peru", 2025, (Phase("fase-regional", base.phases[0].url),), None)
    monkeypatch.setattr(run, "fetch_html", _fake_fetch(comp.phases[0].url))

    result = run.scrape(comp, repo_root=tmp_path, layer1_only=True)

    assert result["matches"] > len(run.parse_index(
        (FIXTURES / "index_fase_regional.html").read_text(encoding="utf-8"),
        fase="x", base_url=comp.phases[0].url, teams=liga3_2025().teams))
    assert comp.layout(tmp_path).raw_dir.parts[-4:] == ("Liga 2 Peru", "2025", "dechalaca", "raw")


def test_un_403_corta_el_lote_y_se_propaga(tmp_path, monkeypatch) -> None:
    comp = _regional()

    def bloqueado(url, cache_path, **kwargs):  # noqa: ANN001, ANN003
        raise Blocked(url)

    monkeypatch.setattr(run, "fetch_html", bloqueado)

    with pytest.raises(Blocked):
        run.scrape(comp, repo_root=tmp_path)


def test_main_avisa_si_la_competicion_no_esta_en_el_catalogo(tmp_path, monkeypatch, capsys) -> None:
    monkeypatch.setattr("gronestats.scrapers.dechalaca.competitions.CATALOG_PATH", tmp_path / "no_existe.csv")

    code = run.main(["scrape", "--league", "Liga 1 Peru", "--season", "2026"])

    assert code == 1
    assert "catálogo" in capsys.readouterr().err


def test_discover_recorre_todas_las_paginas_del_indice_y_cada_una_se_pide_una_vez(tmp_path) -> None:
    comp = _regional()
    index = (FIXTURES / "index_fase_regional.html").read_text(encoding="utf-8")
    pedidas: list[str] = []

    def fetch(url, cache_path, **kwargs):  # noqa: ANN001, ANN003
        pedidas.append(url)
        return index  # cada página repite el fixture: el recorrido debe terminar y no duplicar partidos

    from unittest import mock

    with mock.patch.object(run, "fetch_html", fetch):
        todos = run.discover_matches(Competition(comp.league, comp.season, comp.phases, None), comp.layout(tmp_path))

    assert len(pedidas) == len(set(pedidas)) == 6   # la 1 + las páginas 2 a 6
    assert len(todos) == len({m.match_id for m in todos}) == 50


def test_discover_con_limite_no_sigue_pidiendo_paginas(tmp_path) -> None:
    comp = _regional()
    index = (FIXTURES / "index_fase_regional.html").read_text(encoding="utf-8")
    pedidas: list[str] = []

    def fetch(url, cache_path, **kwargs):  # noqa: ANN001, ANN003
        pedidas.append(url)
        return index

    from unittest import mock

    with mock.patch.object(run, "fetch_html", fetch):
        found = run.discover_matches(Competition(comp.league, comp.season, comp.phases, None), comp.layout(tmp_path), limit=2)

    assert len(found) == 2 and len(pedidas) == 1


def test_discover_escribe_el_catalogo_candidato_desde_el_menu(tmp_path) -> None:
    menu = (FIXTURES / "index_fase_regional.html").read_text(encoding="utf-8")
    from unittest import mock

    with mock.patch.object(run, "fetch_html", lambda *a, **k: menu):
        count, review = run.discover("https://dechalaca.com/fichas", tmp_path / "cat.csv", min_season=2022)

    assert count > 10 and (tmp_path / "cat.csv").exists()
    assert {r["slug"] for r in review} == {"liga2-definiciones", "liga3-definiciones"}


def test_map_managers_escribe_los_tecnicos_y_reemplaza_solo_la_temporada(tmp_path) -> None:
    import pandas as pd

    bundle = tmp_path / "bundle"
    bundle.mkdir()
    pd.DataFrame({"team_id": [10, 20], "name": ["Club A", "Club B"], "full_name": ["Club A", "Club B"]}).to_parquet(bundle / "teams.parquet")
    pd.DataFrame(
        {
            "season": [2026, 2026],
            "match_id": [1, 2],
            "status": ["finished", "finished"],
            "date": pd.to_datetime(["2026-02-01 15:00", "2026-02-08 15:00"]),
            "home_id": [10, 20],
            "away_id": [20, 10],
        }
    ).to_parquet(bundle / "matches.parquet")
    layout = season_layout(2026, league="Liga 1 Peru", repo_root=tmp_path).dechalaca
    layout.curated_dir.mkdir(parents=True)
    pd.DataFrame(
        [{"match_id": "a-b", "fecha": "Domingo 01/02/2026", "local": "Club A", "visitante": "Club B", "dt_local": "Pérez, Juan", "dt_visitante": "Soto, Ana"}]
    ).to_parquet(layout.curated_dir / "matches.parquet")
    out = tmp_path / "tecnicos.csv"
    out.write_text(
        "season,match_id,team_id,team,manager,manager_display,source_slug\n"
        "2025,9,10,Club A,Viejo,Viejo,x\n"
        "2026,99,10,Club A,Borrar,Borrar,x\n",
        encoding="utf-8",
    )

    result = run.map_managers("Liga 1 Peru", 2026, repo_root=tmp_path, bundle_dir=bundle, aliases_path=tmp_path / "no.csv", out_path=out, work_dir=tmp_path / "work")

    table = pd.read_csv(out, encoding="utf-8-sig")
    assert result["cruzadas"] == 1 and result["partidos_con_tecnico"] == 1 and result["partidos_bundle"] == 2
    assert sorted(table["season"].tolist()) == [2025, 2026, 2026]            # la 2025 se conserva; la 2026 vieja se reemplaza
    assert set(table[table["season"] == 2026]["manager"]) == {"Pérez, Juan", "Soto, Ana"}
    assert (tmp_path / "work" / "alias_pendientes.csv").exists()


def test_reparse_reutiliza_la_cache_antigua_sin_red_y_no_deja_duplicados(tmp_path) -> None:
    import pandas as pd

    layout = season_layout(2025, league="Liga 3 Peru", repo_root=tmp_path).dechalaca
    slug = "alianza-lima-b-boys-b"
    (layout.raw_dir / "fichas").mkdir(parents=True)
    (layout.raw_dir / "sheets").mkdir(parents=True)
    layout.staging_dir.mkdir(parents=True)
    # descarga de la primera versión: archivos con el nombre del slug a secas
    (layout.raw_dir / "fichas" / f"{slug}.html").write_text((FIXTURES / "ficha_alianza_boys.html").read_text(encoding="utf-8"), encoding="utf-8")
    (layout.raw_dir / "sheets" / f"{slug}.html").write_text((FIXTURES / "sheet_alianza_boys.html").read_text(encoding="utf-8"), encoding="utf-8")
    (layout.staging_dir / f"{slug}.json").write_text("{}", encoding="utf-8")
    pd.DataFrame(
        [{"match_id": slug, "fase": "fase-regional", "local": "Alianza Lima B", "visitante": "Boys B", "goles_local": 3, "goles_visitante": 0,
          "url": "https://dechalaca.com/fichas/liga3-2025-fase-regional/" + slug}]
    ).to_csv(layout.raw_dir / "matches_manifest.csv", index=False)

    result = run.reparse("Liga 3 Peru", 2025, repo_root=tmp_path)

    assert result == {"matches": 1, "processed": 1}
    assert [p.name for p in layout.staging_dir.glob("*.json")] == [f"fase-regional-{slug}.json"]
    assert (layout.raw_dir / "fichas" / f"fase-regional-{slug}.html").exists()
    assert not (layout.raw_dir / "fichas" / f"{slug}.html").exists()
    assert len(pd.read_parquet(layout.curated_dir / "matches.parquet")) == 1


def test_reparse_sin_cache_no_sale_a_la_red_y_lo_registra(tmp_path) -> None:
    import pandas as pd

    layout = season_layout(2025, league="Liga 3 Peru", repo_root=tmp_path).dechalaca
    layout.raw_dir.mkdir(parents=True)
    pd.DataFrame(
        [{"match_id": "x-y", "fase": "f", "local": "X", "visitante": "Y", "goles_local": 1, "goles_visitante": 0, "url": "https://dechalaca.com/fichas/f/x-y"}]
    ).to_csv(layout.raw_dir / "matches_manifest.csv", index=False)

    result = run.reparse("Liga 3 Peru", 2025, repo_root=tmp_path, build=False)

    assert result["processed"] == 0
    assert "CacheMiss" in (layout.raw_dir / "errors.csv").read_text(encoding="utf-8")


def test_reparse_borra_el_json_heredado_aunque_su_nombre_llevara_tildes(tmp_path) -> None:
    import pandas as pd

    layout = season_layout(2025, league="Liga 3 Peru", repo_root=tmp_path).dechalaca
    slug = "alianza-lima-b-boys-b"
    (layout.raw_dir / "fichas").mkdir(parents=True)
    (layout.raw_dir / "sheets").mkdir(parents=True)
    layout.staging_dir.mkdir(parents=True)
    (layout.raw_dir / "fichas" / f"fase-regional-{slug}.html").write_text((FIXTURES / "ficha_alianza_boys.html").read_text(encoding="utf-8"), encoding="utf-8")
    (layout.raw_dir / "sheets" / f"fase-regional-{slug}.html").write_text((FIXTURES / "sheet_alianza_boys.html").read_text(encoding="utf-8"), encoding="utf-8")
    (layout.staging_dir / "alianza-lima-b-bóys-b.json").write_text("{}", encoding="utf-8")   # versión antigua, nombre con tilde
    pd.DataFrame(
        [{"match_id": slug, "fase": "fase-regional", "local": "Alianza Lima B", "visitante": "Boys B", "goles_local": 3, "goles_visitante": 0, "url": "https://dechalaca.com/fichas/x/" + slug}]
    ).to_csv(layout.raw_dir / "matches_manifest.csv", index=False)

    run.reparse("Liga 3 Peru", 2025, repo_root=tmp_path)

    assert [p.name for p in layout.staging_dir.glob("*.json")] == [f"fase-regional-{slug}.json"]
    assert len(pd.read_parquet(layout.curated_dir / "matches.parquet")) == 1


def test_scrape_no_toca_los_archivos_del_pipeline_de_sofascore_de_la_misma_temporada(tmp_path, monkeypatch) -> None:
    """Regresión: `curated/matches.parquet` y `players.parquet` son del pipeline de SofaScore y dechalaca los pisaba."""
    comp = _regional()
    sofascore = season_layout(comp.season, league=comp.league, repo_root=tmp_path)
    sofascore.curated_dir.mkdir(parents=True)
    (sofascore.curated_dir / "matches.parquet").write_bytes(b"sofascore")
    monkeypatch.setattr(run, "fetch_html", _fake_fetch(comp.phases[0].url))

    run.scrape(comp, repo_root=tmp_path, limit=1)

    assert (sofascore.curated_dir / "matches.parquet").read_bytes() == b"sofascore"
    assert [p.name for p in sofascore.curated_dir.iterdir()] == ["matches.parquet"]
    assert not sofascore.raw_dir.exists() and not sofascore.staging_dir.exists()
    assert (sofascore.dechalaca.curated_dir / "matches.parquet").exists()
