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

import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from gronestats.scrapers.dechalaca import run  # noqa: E402
from gronestats.scrapers.dechalaca.competitions import Competition, Phase, liga3_2025  # noqa: E402
from gronestats.scrapers.dechalaca.fetch import Blocked  # noqa: E402

FIXTURES = Path(__file__).with_name("fixtures") / "dechalaca"


def _sheet_de(year: int) -> str:
    """La hoja de prueba (Liga 3 2025, Alianza Lima B - Sport Boys B) con otra temporada en el título, para las pruebas que procesan otra temporada."""
    return (FIXTURES / "sheet_alianza_boys.html").read_text(encoding="utf-8").replace("Liga3 2025 /", f"Liga3 {year} /")


def _fake_fetch(index_url: str, *, sheet_year: int = 2025):
    """Entrega el índice, la ficha o el sheet de los fixtures según la URL pedida."""

    def fetch(url, cache_path, **kwargs):  # noqa: ANN001, ANN003
        if url == index_url:
            return (FIXTURES / "index_fase_regional.html").read_text(encoding="utf-8")
        if "docs.google.com" in url:
            return _sheet_de(sheet_year)
        return (FIXTURES / "ficha_alianza_boys.html").read_text(encoding="utf-8")

    return fetch


def _regional(teams: tuple[str, ...] | None = None) -> Competition:
    """Con `teams=("boys b",)` el primer partido del índice es Alianza Lima B - Boys B, el de la hoja de prueba."""
    comp = liga3_2025()
    return Competition(comp.league, comp.season, (comp.phases[0],), teams or comp.teams)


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


def test_reparse_reinicia_el_registro_de_partidos_sin_hoja(tmp_path) -> None:
    """`fallback_needed.csv` describe el estado actual: una fila vieja no debe sobrevivir a una corrida en la que el partido ya tiene hoja."""
    import pandas as pd

    layout = season_layout(2025, league="Liga 3 Peru", repo_root=tmp_path).dechalaca
    slug = "alianza-lima-b-boys-b"
    (layout.raw_dir / "fichas").mkdir(parents=True)
    (layout.raw_dir / "sheets").mkdir(parents=True)
    (layout.raw_dir / "fichas" / f"fase-regional-{slug}.html").write_text((FIXTURES / "ficha_alianza_boys.html").read_text(encoding="utf-8"), encoding="utf-8")
    (layout.raw_dir / "sheets" / f"fase-regional-{slug}.html").write_text((FIXTURES / "sheet_alianza_boys.html").read_text(encoding="utf-8"), encoding="utf-8")
    pd.DataFrame(
        [{"match_id": slug, "fase": "fase-regional", "local": "Alianza Lima B", "visitante": "Boys B", "goles_local": 3, "goles_visitante": 0,
          "url": "https://dechalaca.com/fichas/liga3-2025-fase-regional/" + slug}]
    ).to_csv(layout.raw_dir / "matches_manifest.csv", index=False)
    (layout.raw_dir / "fallback_needed.csv").write_text(f"match_id,motivo\n{slug},sin google sheet embebido\n", encoding="utf-8")

    run.reparse("Liga 3 Peru", 2025, repo_root=tmp_path, build=False)

    assert not (layout.raw_dir / "fallback_needed.csv").exists()


def test_scrape_reinicia_el_registro_de_partidos_sin_hoja(tmp_path, monkeypatch) -> None:
    comp = _regional(("boys b",))
    layout = comp.layout(tmp_path)
    layout.raw_dir.mkdir(parents=True)
    (layout.raw_dir / "fallback_needed.csv").write_text("match_id,motivo\nviejo,sin google sheet embebido\n", encoding="utf-8")
    monkeypatch.setattr(run, "fetch_html", _fake_fetch(comp.phases[0].url))

    run.scrape(comp, repo_root=tmp_path, limit=1, build=False)

    assert not (layout.raw_dir / "fallback_needed.csv").exists()


def test_una_pagina_de_google_sin_tabla_no_se_toma_por_la_hoja_ni_se_deja_en_cache(tmp_path, monkeypatch) -> None:
    """Regresión: el visor de Drive (sin `<table>`) se guardaba como hoja y el partido salía sin datos y sin aviso."""
    comp = _regional()
    layout = comp.layout(tmp_path)
    base = _fake_fetch(comp.phases[0].url)

    def fetch(url, cache_path, **kwargs):  # noqa: ANN001, ANN003
        if "docs.google.com" in url:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text("<html><title>Ficha - Google Drive</title><body></body></html>", encoding="utf-8")
            return cache_path.read_text(encoding="utf-8")
        return base(url, cache_path, **kwargs)

    monkeypatch.setattr(run, "fetch_html", fetch)

    run.scrape(comp, repo_root=tmp_path, limit=1, build=False)

    assert "hoja sin tabla" in (layout.raw_dir / "fallback_needed.csv").read_text(encoding="utf-8")
    assert list((layout.raw_dir / "sheets").glob("*.html")) == []                 # no queda como caché...
    rechazadas = list((layout.raw_dir / "sheets_rechazadas").glob("*.html"))      # ...pero se guarda aparte para poder inspeccionarla
    assert len(rechazadas) == 1 and "Google Drive" in rechazadas[0].read_text(encoding="utf-8")


def test_una_ficha_antigua_se_descarga_por_la_ruta_sin_encabezados_y_da_el_mismo_registro(tmp_path, monkeypatch) -> None:
    import json

    from bs4 import BeautifulSoup

    comp = _regional(("boys b",))
    index_url = comp.phases[0].url
    ficha = (FIXTURES / "ficha_alianza_boys.html").read_text(encoding="utf-8")
    sheet = (FIXTURES / "sheet_alianza_boys.html").read_text(encoding="utf-8")

    soup = BeautifulSoup(ficha, "lxml")
    for iframe in soup.find_all("iframe"):
        if "docs.google.com" in iframe.get("src", ""):
            iframe["src"] = "https://docs.google.com/spreadsheet/pub?key=KEY123"
    ficha_antigua = str(soup)

    sheet_soup = BeautifulSoup(sheet, "lxml")                       # lo que sirve `headers=false`: sin fila de letras ni columna de números
    for tr in sheet_soup.find_all("tr"):
        cells = tr.find_all(["td", "th"])
        if cells and all(c.name == "th" for c in cells):
            tr.decompose()
        elif cells and cells[0].name == "th":
            cells[0].decompose()
    sheet_sin_encabezados = str(sheet_soup)
    pedidas: list[str] = []

    def fetch_antiguo(url, cache_path, **kwargs):  # noqa: ANN001, ANN003
        if url == index_url:
            return (FIXTURES / "index_fase_regional.html").read_text(encoding="utf-8")
        if "docs.google.com" in url:
            pedidas.append(url)
            return sheet_sin_encabezados
        return ficha_antigua

    monkeypatch.setattr(run, "fetch_html", _fake_fetch(index_url))
    run.scrape(comp, repo_root=tmp_path / "normal", limit=1, build=False)
    monkeypatch.setattr(run, "fetch_html", fetch_antiguo)
    run.scrape(comp, repo_root=tmp_path / "antigua", limit=1, build=False)

    normal = json.loads(next(comp.layout(tmp_path / "normal").staging_dir.glob("fase-regional-*.json")).read_text(encoding="utf-8"))
    antigua = json.loads(next(comp.layout(tmp_path / "antigua").staging_dir.glob("fase-regional-*.json")).read_text(encoding="utf-8"))
    assert pedidas == ["https://docs.google.com/spreadsheets/d/KEY123/pubhtml/sheet?headers=false&gid=0"]
    assert normal["lineups"] and normal["goals"]
    assert {k: antigua[k] for k in ("meta", "goals", "lineups", "cards")} == {k: normal[k] for k in ("meta", "goals", "lineups", "cards")}


def test_scrape_pasa_la_temporada_al_reporte_de_calidad(tmp_path, monkeypatch) -> None:
    base = _regional(("boys b",))
    comp = Competition(base.league, 2020, base.phases, base.teams)     # las fichas de prueba son de 2025: no caben en la temporada 2020
    monkeypatch.setattr(run, "fetch_html", _fake_fetch(comp.phases[0].url, sheet_year=2020))

    run.scrape(comp, repo_root=tmp_path, limit=1)

    import pandas as pd

    report = pd.read_csv(comp.layout(tmp_path).curated_dir / "quality_report.csv", encoding="utf-8-sig")
    assert "fecha_fuera_de_temporada" in set(report["check"])


def test_reparse_pasa_la_temporada_al_reporte_de_calidad(tmp_path) -> None:
    import pandas as pd

    layout = season_layout(2020, league="Liga 3 Peru", repo_root=tmp_path).dechalaca
    slug = "alianza-lima-b-boys-b"
    (layout.raw_dir / "fichas").mkdir(parents=True)
    (layout.raw_dir / "sheets").mkdir(parents=True)
    (layout.raw_dir / "fichas" / f"fase-regional-{slug}.html").write_text((FIXTURES / "ficha_alianza_boys.html").read_text(encoding="utf-8"), encoding="utf-8")
    (layout.raw_dir / "sheets" / f"fase-regional-{slug}.html").write_text(_sheet_de(2020), encoding="utf-8")
    pd.DataFrame(
        [{"match_id": slug, "fase": "fase-regional", "local": "Alianza Lima B", "visitante": "Boys B", "goles_local": 3, "goles_visitante": 0,
          "url": "https://dechalaca.com/fichas/liga3-2025-fase-regional/" + slug}]
    ).to_csv(layout.raw_dir / "matches_manifest.csv", index=False)

    run.reparse("Liga 3 Peru", 2020, repo_root=tmp_path)

    report = pd.read_csv(layout.curated_dir / "quality_report.csv", encoding="utf-8-sig")
    assert "fecha_fuera_de_temporada" in set(report["check"])


def test_el_manifiesto_conserva_los_partidos_de_oficio_y_uno_antiguo_sin_esa_columna_se_lee(tmp_path) -> None:
    from gronestats.scrapers.dechalaca.models import Match

    layout = season_layout(2026, league="Liga 3 Peru", repo_root=tmp_path).dechalaca
    matches = [Match("a", "fase-regional", "u1", "L", "V", 0, 3, walkover=True), Match("b", "fase-regional", "u2", "L", "V", 1, 0)]

    run.write_manifest(matches, layout)

    assert [m.walkover for m in run.load_manifest(layout)] == [True, False]
    antiguo = "match_id,fase,local,visitante,goles_local,goles_visitante,url" + chr(10) + "c,fase-regional,L,V,1,1,u3" + chr(10)
    (layout.raw_dir / "matches_manifest.csv").write_text(antiguo, encoding="utf-8")
    assert [m.walkover for m in run.load_manifest(layout)] == [False]


def test_scrape_reinicia_el_registro_de_errores_de_las_corridas_anteriores(tmp_path, monkeypatch) -> None:
    """`errors.csv` describe la última corrida: un error ya resuelto (p. ej. el 404 de una URL corregida) no debe seguir apareciendo."""
    comp = _regional()
    layout = comp.layout(tmp_path)
    layout.raw_dir.mkdir(parents=True)
    (layout.raw_dir / "errors.csv").write_text("match_id,stage,error" + chr(10) + "viejo,process,HTTPError(404)" + chr(10), encoding="utf-8")
    monkeypatch.setattr(run, "fetch_html", _fake_fetch(comp.phases[0].url))

    run.scrape(comp, repo_root=tmp_path, limit=1, build=False)

    assert not (layout.raw_dir / "errors.csv").exists()


def test_reparse_reinicia_el_registro_de_errores_de_las_corridas_anteriores(tmp_path) -> None:
    import pandas as pd

    layout = season_layout(2025, league="Liga 3 Peru", repo_root=tmp_path).dechalaca
    slug = "alianza-lima-b-boys-b"
    (layout.raw_dir / "fichas").mkdir(parents=True)
    (layout.raw_dir / "sheets").mkdir(parents=True)
    (layout.raw_dir / "fichas" / f"fase-regional-{slug}.html").write_text((FIXTURES / "ficha_alianza_boys.html").read_text(encoding="utf-8"), encoding="utf-8")
    (layout.raw_dir / "sheets" / f"fase-regional-{slug}.html").write_text((FIXTURES / "sheet_alianza_boys.html").read_text(encoding="utf-8"), encoding="utf-8")
    pd.DataFrame(
        [{"match_id": slug, "fase": "fase-regional", "local": "Alianza Lima B", "visitante": "Boys B", "goles_local": 3, "goles_visitante": 0,
          "url": "https://dechalaca.com/fichas/liga3-2025-fase-regional/" + slug}]
    ).to_csv(layout.raw_dir / "matches_manifest.csv", index=False)
    (layout.raw_dir / "errors.csv").write_text("match_id,stage,error" + chr(10) + "viejo,process,HTTPError(404)" + chr(10), encoding="utf-8")

    run.reparse("Liga 3 Peru", 2025, repo_root=tmp_path, build=False)

    assert not (layout.raw_dir / "errors.csv").exists()


def test_reparse_con_rediscover_reconstruye_el_manifiesto_desde_los_indices_en_cache_sin_red(tmp_path) -> None:
    """Sirve para aplicar a lo ya descargado un arreglo de cómo se leen los índices (prefijos, partidos de oficio)."""
    import pandas as pd

    layout = season_layout(2025, league="Liga 3 Peru", repo_root=tmp_path).dechalaca
    base = "https://dechalaca.com/fichas/liga3-2025-fase-regional"
    (layout.raw_dir / "index").mkdir(parents=True)
    (layout.raw_dir / "index" / "fase-regional.html").write_text(
        f'<a href="{base}/alianza-lima-b-boys-b">WALK OVER: Alianza Lima B 0 - Boys B 3</a>', encoding="utf-8")
    pd.DataFrame(   # manifiesto de una descarga anterior al arreglo: el prefijo pegado al club y sin la columna walkover
        [{"match_id": "alianza-lima-b-boys-b", "fase": "fase-regional", "local": "WALK OVER: Alianza Lima B", "visitante": "Boys B",
          "goles_local": 0, "goles_visitante": 3, "url": base + "/alianza-lima-b-boys-b"}]
    ).to_csv(layout.raw_dir / "matches_manifest.csv", index=False)
    catalogo = tmp_path / "catalogo.csv"
    catalogo.write_text("league,season,phase,url,teams" + chr(10) + f"Liga 3 Peru,2025,fase-regional,{base}," + chr(10), encoding="utf-8")

    run.reparse("Liga 3 Peru", 2025, repo_root=tmp_path, build=False, catalog=catalogo, rediscover=True)

    (m,) = run.load_manifest(layout)
    assert (m.local, m.visitante, m.walkover) == ("Alianza Lima B", "Boys B", True)


def _error_http(codigo: int):
    import requests

    respuesta = requests.Response()
    respuesta.status_code = codigo
    return requests.HTTPError(f"{codigo} Client Error", response=respuesta)


def test_una_hoja_no_publicada_no_descarta_el_partido_y_se_registra_como_no_disponible(tmp_path, monkeypatch) -> None:
    """Regresión: ayacucho-binacional (Liga 2 2024) devuelve 401 en su hoja y el partido entero quedaba fuera de los datos."""
    comp = _regional()
    layout = comp.layout(tmp_path)
    base = _fake_fetch(comp.phases[0].url)

    def fetch(url, cache_path, **kwargs):  # noqa: ANN001, ANN003
        if "docs.google.com" in url:
            raise _error_http(401)
        return base(url, cache_path, **kwargs)

    monkeypatch.setattr(run, "fetch_html", fetch)

    result = run.scrape(comp, repo_root=tmp_path, limit=1, build=False)

    assert result["processed"] == 1 and len(list(layout.staging_dir.glob("fase-regional-*.json"))) == 1
    assert "hoja no disponible (HTTP 401)" in (layout.raw_dir / "fallback_needed.csv").read_text(encoding="utf-8")
    assert not (layout.raw_dir / "errors.csv").exists()


def test_un_error_de_servidor_en_la_hoja_sigue_siendo_un_error_del_partido(tmp_path, monkeypatch) -> None:
    """Solo 401, 404 y 410 son «la hoja no existe»; un 500 puede ser pasajero y no debe esconderse como si faltara."""
    comp = _regional()
    layout = comp.layout(tmp_path)
    base = _fake_fetch(comp.phases[0].url)

    def fetch(url, cache_path, **kwargs):  # noqa: ANN001, ANN003
        if "docs.google.com" in url:
            raise _error_http(500)
        return base(url, cache_path, **kwargs)

    monkeypatch.setattr(run, "fetch_html", fetch)

    result = run.scrape(comp, repo_root=tmp_path, limit=1, build=False)

    assert result["processed"] == 0 and (layout.raw_dir / "errors.csv").exists()


def _primer_partido_del_indice(comp) -> str:
    from gronestats.scrapers.dechalaca.index_scraper import parse_index

    html = (FIXTURES / "index_fase_regional.html").read_text(encoding="utf-8")
    return parse_index(html, fase=comp.phases[0].key, base_url=comp.phases[0].url, teams=comp.teams)[0].stem


def test_un_marcador_verificado_corrige_el_del_indice_en_el_staging_y_en_los_parquets(tmp_path, monkeypatch) -> None:
    import json

    import pandas as pd

    comp = _regional()
    uid = _primer_partido_del_indice(comp)
    csv = tmp_path / "marcadores.csv"
    csv.write_text("league,season,match_uid,goles_local,goles_visitante,evidencia" + chr(10) + f"Liga 3 Peru,2025,{uid},1,2,Wikipedia" + chr(10), encoding="utf-8")
    monkeypatch.setattr(run, "fetch_html", _fake_fetch(comp.phases[0].url))
    layout = comp.layout(tmp_path)

    run.scrape(comp, repo_root=tmp_path, limit=1, score_overrides_path=csv)

    rec = json.loads((layout.staging_dir / f"{uid}.json").read_text(encoding="utf-8"))
    assert (rec["goles_local"], rec["goles_visitante"]) == (1, 2)
    assert any("marcador corregido" in n for n in rec["parse_notes"])
    curated = pd.read_parquet(layout.curated_dir / "matches.parquet")
    assert (int(curated.iloc[0]["goles_local"]), int(curated.iloc[0]["goles_visitante"])) == (1, 2)


def test_reparse_tambien_aplica_los_marcadores_verificados(tmp_path) -> None:
    import json

    import pandas as pd

    layout = season_layout(2025, league="Liga 3 Peru", repo_root=tmp_path).dechalaca
    slug = "alianza-lima-b-boys-b"
    (layout.raw_dir / "fichas").mkdir(parents=True)
    (layout.raw_dir / "sheets").mkdir(parents=True)
    (layout.raw_dir / "fichas" / f"fase-regional-{slug}.html").write_text((FIXTURES / "ficha_alianza_boys.html").read_text(encoding="utf-8"), encoding="utf-8")
    (layout.raw_dir / "sheets" / f"fase-regional-{slug}.html").write_text((FIXTURES / "sheet_alianza_boys.html").read_text(encoding="utf-8"), encoding="utf-8")
    pd.DataFrame(
        [{"match_id": slug, "fase": "fase-regional", "local": "Alianza Lima B", "visitante": "Boys B", "goles_local": 3, "goles_visitante": 0,
          "url": "https://dechalaca.com/fichas/liga3-2025-fase-regional/" + slug}]
    ).to_csv(layout.raw_dir / "matches_manifest.csv", index=False)
    csv = tmp_path / "marcadores.csv"
    csv.write_text("league,season,match_uid,goles_local,goles_visitante,evidencia" + chr(10) + f"Liga 3 Peru,2025,fase-regional-{slug},1,2,Wikipedia" + chr(10), encoding="utf-8")

    run.reparse("Liga 3 Peru", 2025, repo_root=tmp_path, build=False, score_overrides_path=csv)

    rec = json.loads((layout.staging_dir / f"fase-regional-{slug}.json").read_text(encoding="utf-8"))
    assert (rec["goles_local"], rec["goles_visitante"]) == (1, 2)


def test_el_staging_guarda_los_goles_que_cuenta_el_articulo(tmp_path, monkeypatch) -> None:
    import json

    comp = _regional()
    monkeypatch.setattr(run, "fetch_html", _fake_fetch(comp.phases[0].url))   # la misma ficha de prueba para todos los partidos del índice
    layout = comp.layout(tmp_path)

    run.scrape(comp, repo_root=tmp_path, build=False)

    rec = json.loads((layout.staging_dir / "fase-regional-alianza-lima-b-boys-b.json").read_text(encoding="utf-8"))
    assert rec["articulo_goles"] == [3, 0]   # «Braidy Paz, Mauricio Arrasco y Said Peralta (Alianza Lima B)»; Boys B sin goles


def test_reparse_normaliza_los_nombres_de_club_con_la_tabla_de_alias_de_su_liga(tmp_path) -> None:
    import pandas as pd

    layout = season_layout(2025, league="Liga 3 Peru", repo_root=tmp_path).dechalaca
    slug = "alianza-lima-b-boys-b"
    (layout.raw_dir / "fichas").mkdir(parents=True)
    (layout.raw_dir / "sheets").mkdir(parents=True)
    (layout.raw_dir / "fichas" / f"fase-regional-{slug}.html").write_text((FIXTURES / "ficha_alianza_boys.html").read_text(encoding="utf-8"), encoding="utf-8")
    (layout.raw_dir / "sheets" / f"fase-regional-{slug}.html").write_text((FIXTURES / "sheet_alianza_boys.html").read_text(encoding="utf-8"), encoding="utf-8")
    pd.DataFrame(
        [{"match_id": slug, "fase": "fase-regional", "local": "Alianza Lima B", "visitante": "Boys B", "goles_local": 3, "goles_visitante": 0,
          "url": "https://dechalaca.com/fichas/liga3-2025-fase-regional/" + slug}]
    ).to_csv(layout.raw_dir / "matches_manifest.csv", index=False)
    csv = tmp_path / "alias_clubes.csv"
    csv.write_text("liga,variante,club,evidencia" + chr(10) + "Liga 3 Peru,Boys B,Sport Boys B,Wikipedia" + chr(10) + "Liga 2 Peru,Alianza Lima B,No Aplica,otra liga" + chr(10), encoding="utf-8")

    run.reparse("Liga 3 Peru", 2025, repo_root=tmp_path, club_aliases_path=csv)

    matches = pd.read_parquet(layout.curated_dir / "matches.parquet")
    assert matches.loc[0, "visitante"] == "Sport Boys B" and matches.loc[0, "local"] == "Alianza Lima B"
    assert set(pd.read_parquet(layout.curated_dir / "lineups.parquet")["equipo"]) == {"Alianza Lima B", "Sport Boys B"}
    rec = __import__("json").loads((layout.staging_dir / f"fase-regional-{slug}.json").read_text(encoding="utf-8"))
    assert rec["visitante"] == "Boys B"   # el staging conserva lo que escribió el sitio


_L2 = "https://dechalaca.com/fichas/liga2-2026-"


def _indice_de_prueba(*enlaces: tuple[str, str]) -> str:
    return "<html><body>" + "".join(f'<a href="{href}">{texto}</a>' for href, texto in enlaces) + "</body></html>"


def _descubrir(tmp_path, regional: str, final: str, **kwargs):
    from unittest import mock

    comp = Competition("Liga 2 Peru", 2026, (Phase("fase-regional", _L2 + "fase-regional"), Phase("fase-final", _L2 + "fase-final")), None)
    paginas = {_L2 + "fase-regional": regional, _L2 + "fase-final": final}
    with mock.patch.object(run, "fetch_html", lambda url, *a, **k: paginas[url]):
        return run.discover_matches(comp, comp.layout(tmp_path), **kwargs)


def test_discover_suma_las_fichas_de_otra_carpeta_solo_si_sus_dos_clubes_juegan_la_competicion(tmp_path) -> None:
    regional = _indice_de_prueba(
        (_L2 + "fase-regional/pirata-comercio", "Pirata 1 - Comercio 0"),
        (_L2 + "fase-regional/comercio-llacuabamba", "Comercio 2 - Llacuabamba 2"),
        ("https://dechalaca.com/fichas/liga3-2026-fase-regional/en-vivo-pirata-0-llacuabamba-0", "Pirata 3 - Llacuabamba 1"),   # archivada en otra competición: sus dos clubes juegan aquí
        ("https://dechalaca.com/fichas/liga1-2026-clausura/cristal-alianza-lima", "Cristal 1 - Alianza Lima 0"),                # un partido de Liga 1 de la barra lateral: no
    )
    final = _indice_de_prueba(
        (_L2 + "fase-final/llacuabamba-pirata", "Llacuabamba 0 - Pirata 0"),
        (_L2 + "fase-regional/comercio-pirata", "FINAL: Comercio 1 – Pirata 1"),   # lo lista el índice de la fase final aunque cuelgue de la carpeta de la regional
    )

    matches = _descubrir(tmp_path, regional, final)

    assert [(m.fase, m.match_id) for m in matches] == [
        ("fase-regional", "pirata-comercio"), ("fase-regional", "comercio-llacuabamba"), ("fase-regional", "en-vivo-pirata-0-llacuabamba-0"),
        ("fase-final", "llacuabamba-pirata"), ("fase-final", "comercio-pirata"),
    ]


def test_discover_no_repite_una_ficha_que_otra_fase_ya_trae_en_su_propia_carpeta(tmp_path) -> None:
    regional = _indice_de_prueba(
        (_L2 + "fase-regional/pirata-comercio", "Pirata 1 - Comercio 0"),
        (_L2 + "fase-final/llacuabamba-pirata", "Llacuabamba 0 - Pirata 0"),   # el índice de la regional lista una de la final
    )
    final = _indice_de_prueba((_L2 + "fase-final/llacuabamba-pirata", "Llacuabamba 0 - Pirata 0"))

    matches = _descubrir(tmp_path, regional, final)

    assert [(m.fase, m.match_id) for m in matches] == [("fase-regional", "pirata-comercio"), ("fase-final", "llacuabamba-pirata")]


def test_discover_distingue_una_ficha_de_otra_carpeta_con_el_mismo_slug_que_una_de_la_fase(tmp_path) -> None:
    regional = _indice_de_prueba(
        (_L2 + "fase-regional/pirata-comercio", "Pirata 1 - Comercio 0"),
        ("https://dechalaca.com/fichas/liga3-2026-fase-regional/pirata-comercio", "Pirata 0 - Comercio 3"),   # otro partido, mismo slug
    )

    matches = _descubrir(tmp_path, regional, _indice_de_prueba())

    assert len({m.match_id for m in matches}) == 2 and {(m.goles_local, m.goles_visitante) for m in matches} == {(1, 0), (0, 3)}


def test_discover_reconoce_los_clubes_con_su_alias_y_con_limite_no_suma_fichas_de_otra_carpeta(tmp_path) -> None:
    regional = _indice_de_prueba(
        (_L2 + "fase-regional/aurich-comercio", "Aurich 1 - Comercio 0"),
        ("https://dechalaca.com/fichas/liga3-2026-fase-regional/juan-aurich-comercio", "Juan Aurich 2 - Comercio 2"),   # `Juan Aurich` es el alias de `Aurich`
    )

    sin_alias = _descubrir(tmp_path, regional, _indice_de_prueba())
    con_alias = _descubrir(tmp_path, regional, _indice_de_prueba(), club_aliases={"aurich": "Juan Aurich"})
    con_limite = _descubrir(tmp_path, regional, _indice_de_prueba(), club_aliases={"aurich": "Juan Aurich"}, limit=5)

    assert len(sin_alias) == 1 and len(con_alias) == 2 and len(con_limite) == 1


def test_reparse_con_rediscover_suma_las_fichas_de_otra_carpeta_reconociendo_los_clubes_con_la_tabla_de_alias(tmp_path) -> None:
    layout = season_layout(2026, league="Liga 2 Peru", repo_root=tmp_path).dechalaca
    base = "https://dechalaca.com/fichas/liga2-2026-fase-regional"
    (layout.raw_dir / "index").mkdir(parents=True)
    (layout.raw_dir / "index" / "fase-regional.html").write_text(
        f'<a href="{base}/aurich-comercio">Aurich 1 - Comercio 0</a>'
        '<a href="https://dechalaca.com/fichas/liga3-2026-fase-regional/juan-aurich-comercio">Juan Aurich 2 – Comercio 2</a>', encoding="utf-8")
    pd_ = __import__("pandas")
    pd_.DataFrame([{"match_id": "aurich-comercio", "fase": "fase-regional", "local": "Aurich", "visitante": "Comercio", "goles_local": 1, "goles_visitante": 0, "url": base + "/aurich-comercio"}]
                  ).to_csv(layout.raw_dir / "matches_manifest.csv", index=False)
    catalogo = tmp_path / "catalogo.csv"
    catalogo.write_text("league,season,phase,url,teams" + chr(10) + f"Liga 2 Peru,2026,fase-regional,{base}," + chr(10), encoding="utf-8")
    alias = tmp_path / "alias_clubes.csv"
    alias.write_text("liga,variante,club,evidencia" + chr(10) + "Liga 2 Peru,Aurich,Juan Aurich,Wikipedia" + chr(10), encoding="utf-8")

    run.reparse("Liga 2 Peru", 2026, repo_root=tmp_path, build=False, catalog=catalogo, rediscover=True, club_aliases_path=alias)

    assert sorted(m.match_id for m in run.load_manifest(layout)) == ["aurich-comercio", "juan-aurich-comercio"]


def _reparse_con_hoja(tmp_path, *, league: str, season: int, local: str, visitante: str, sheet: str, carpeta: str):
    """Reprocesa sin red un partido cuya hoja en caché es `sheet`; devuelve el layout."""
    import pandas as pd

    layout = season_layout(season, league=league, repo_root=tmp_path).dechalaca
    slug = "alianza-lima-b-boys-b"
    (layout.raw_dir / "fichas").mkdir(parents=True)
    (layout.raw_dir / "sheets").mkdir(parents=True)
    (layout.raw_dir / "fichas" / f"fase-regional-{slug}.html").write_text((FIXTURES / "ficha_alianza_boys.html").read_text(encoding="utf-8"), encoding="utf-8")
    (layout.raw_dir / "sheets" / f"fase-regional-{slug}.html").write_text(sheet, encoding="utf-8")
    pd.DataFrame(
        [{"match_id": slug, "fase": "fase-regional", "local": local, "visitante": visitante, "goles_local": 3, "goles_visitante": 0,
          "url": f"https://dechalaca.com/fichas/{carpeta}/{slug}"}]
    ).to_csv(layout.raw_dir / "matches_manifest.csv", index=False)
    run.reparse(league, season, repo_root=tmp_path, build=False)
    return layout


def test_un_partido_con_la_hoja_de_otra_competicion_no_entra_en_la_liga(tmp_path) -> None:
    """Liga 2 2026 enlazada desde el índice de Liga 1: el partido no es de Liga 1 y no se guarda (queda anotado)."""
    layout = _reparse_con_hoja(tmp_path, league="Liga 1 Peru", season=2025, local="Alianza Lima B", visitante="Boys B",
                               sheet=_sheet_de(2025).replace("Liga3 2025 /", "Liga2 2025 /"), carpeta="liga1-2025-clausura")

    assert list(layout.staging_dir.glob("*.json")) == []
    ajenas = (layout.raw_dir / "fichas_ajenas.csv").read_text(encoding="utf-8")
    assert "alianza-lima-b-boys-b" in ajenas and "Liga 2 2025" in ajenas


def test_un_partido_con_la_hoja_de_otro_partido_se_conserva_sin_alineaciones(tmp_path) -> None:
    """Cristal B - Coopsol enlazaba la hoja de Cantolao - Pirata: el marcador del índice se queda y las alineaciones ajenas no."""
    import json

    layout = _reparse_con_hoja(tmp_path, league="Liga 3 Peru", season=2025, local="Sporting Cristal B", visitante="Coopsol",
                               sheet=_sheet_de(2025), carpeta="liga3-2025-fase-regional")

    rec = json.loads(next(layout.staging_dir.glob("fase-regional-*.json")).read_text(encoding="utf-8"))
    assert rec["lineups"] == []
    assert (rec["goles_local"], rec["goles_visitante"]) == (3, 0)
    assert "hoja de otro partido" in (layout.raw_dir / "fallback_needed.csv").read_text(encoding="utf-8")


def test_un_club_que_juega_toda_la_temporada_no_se_descarta_por_el_titulo_de_la_hoja(tmp_path, monkeypatch) -> None:
    """Cristal - Huancayo es de Liga 1 aunque su hoja diga `Liga2` (el título lo escribe una persona): solo se descarta si un club casi no juega en la temporada."""
    monkeypatch.setattr(run, "_FOREIGN_CLUB_MAX_MATCHES", 0)    # en la prueba cada club juega un solo partido: cuenta como club habitual
    layout = _reparse_con_hoja(tmp_path, league="Liga 1 Peru", season=2025, local="Alianza Lima B", visitante="Boys B",
                               sheet=_sheet_de(2025).replace("Liga3 2025 /", "Liga2 2025 /"), carpeta="liga1-2025-clausura")

    assert len(list(layout.staging_dir.glob("*.json"))) == 1
    assert not (layout.raw_dir / "fichas_ajenas.csv").exists()


# --- fichas reubicadas: el sitio archivó un partido en la competición equivocada ------------------------------------------------------------

def _preparar_origen_reubicado(tmp_path):
    """Un partido archivado en Liga 1 2025 (`definiciones`) que en realidad es de Liga 3 2025 (`fase-regional`); devuelve la ruta del CSV de reubicación."""
    import pandas as pd

    origen = season_layout(2025, league="Liga 1 Peru", repo_root=tmp_path).dechalaca
    slug = "alianza-lima-b-boys-b"
    (origen.raw_dir / "fichas").mkdir(parents=True)
    (origen.raw_dir / "sheets").mkdir(parents=True)
    (origen.raw_dir / "fichas" / f"definiciones-{slug}.html").write_text((FIXTURES / "ficha_alianza_boys.html").read_text(encoding="utf-8"), encoding="utf-8")
    (origen.raw_dir / "sheets" / f"definiciones-{slug}.html").write_text(_sheet_de(2025), encoding="utf-8")
    pd.DataFrame(
        [{"match_id": slug, "fase": "definiciones", "local": "Alianza Lima B", "visitante": "Boys B", "goles_local": 3, "goles_visitante": 0,
          "url": "https://dechalaca.com/fichas/liga1-2025-definiciones/" + slug}]
    ).to_csv(origen.raw_dir / "matches_manifest.csv", index=False)
    destino = season_layout(2025, league="Liga 3 Peru", repo_root=tmp_path).dechalaca
    destino.raw_dir.mkdir(parents=True)
    pd.DataFrame([], columns=["match_id", "fase", "local", "visitante", "goles_local", "goles_visitante", "url", "walkover"]).to_csv(destino.raw_dir / "matches_manifest.csv", index=False)
    reubicadas = tmp_path / "reubicadas.csv"
    pd.DataFrame(
        [{"liga_origen": "Liga 1 Peru", "temporada_origen": 2025, "fase_origen": "definiciones", "match_id": slug,
          "liga_destino": "Liga 3 Peru", "temporada_destino": 2025, "fase_destino": "fase-regional", "evidencia": "prueba"}]
    ).to_csv(reubicadas, index=False)
    return origen, destino, reubicadas


def test_una_ficha_reubicada_sale_del_origen_y_entra_en_el_destino_con_su_hoja(tmp_path) -> None:
    origen, destino, reubicadas = _preparar_origen_reubicado(tmp_path)

    run.reparse("Liga 1 Peru", 2025, repo_root=tmp_path, build=False, fichas_reubicadas_path=reubicadas)
    run.reparse("Liga 3 Peru", 2025, repo_root=tmp_path, build=False, fichas_reubicadas_path=reubicadas)

    assert list(origen.staging_dir.glob("*.json")) == []
    entradas = list(destino.staging_dir.glob("fase-regional-*.json"))
    assert len(entradas) == 1
    import json

    rec = json.loads(entradas[0].read_text(encoding="utf-8"))
    assert rec["lineups"] and rec["goals"]                     # la hoja se copió a la caché del destino y se leyó
    assert (destino.raw_dir / "sheets" / entradas[0].name.replace(".json", ".html")).exists()


def test_reparse_sin_reubicaciones_deja_el_partido_donde_estaba(tmp_path) -> None:
    origen, destino, _ = _preparar_origen_reubicado(tmp_path)

    run.reparse("Liga 1 Peru", 2025, repo_root=tmp_path, build=False, fichas_reubicadas_path=None)

    assert len(list(origen.staging_dir.glob("*.json"))) <= 1   # sin tabla de reubicación no se mueve nada (puede descartarse como ajeno, nunca llegar al destino)
    assert not destino.staging_dir.exists() or list(destino.staging_dir.glob("*.json")) == []


def test_una_ficha_sin_destino_se_descarta_del_origen(tmp_path) -> None:
    """Una ficha de una competición que no es ninguna de las tres ligas (Copa Libertadores, Copa Perú) sale de la liga donde el sitio la archivó y no entra en ninguna otra."""
    import pandas as pd

    origen, destino, _ = _preparar_origen_reubicado(tmp_path)
    descartes = tmp_path / "descartes.csv"
    pd.DataFrame([{"liga_origen": "Liga 1 Peru", "temporada_origen": 2025, "fase_origen": "definiciones", "match_id": "alianza-lima-b-boys-b", "liga_destino": "", "temporada_destino": "",
                   "fase_destino": "", "evidencia": "Copa Libertadores 2026"}]).to_csv(descartes, index=False)

    run.reparse("Liga 1 Peru", 2025, repo_root=tmp_path, build=False, fichas_reubicadas_path=descartes)
    run.reparse("Liga 3 Peru", 2025, repo_root=tmp_path, build=False, fichas_reubicadas_path=descartes)

    assert list(origen.staging_dir.glob("*.json")) == []
    assert not destino.staging_dir.exists() or list(destino.staging_dir.glob("*.json")) == []


# --- penales -----------------------------------------------------------------------------------------------------------------------------

def test_el_manifiesto_conserva_los_penales_y_uno_antiguo_o_con_celdas_vacias_se_lee(tmp_path) -> None:
    from gronestats.scrapers.dechalaca.models import Match

    layout = season_layout(2026, league="Liga 2 Peru", repo_root=tmp_path).dechalaca
    matches = [Match("a", "definiciones", "u1", "L", "V", 2, 2, penales_local=3, penales_visitante=1), Match("b", "definiciones", "u2", "L", "V", 1, 0),
               Match("c", "definiciones", "u3", "L", "V", 1, 1, penales_local=4)]   # un titular con un solo lado: se conserva tal cual, la validación lo avisa

    manifest = run.write_manifest(matches, layout)

    assert manifest.read_text(encoding="utf-8").splitlines()[0].endswith(",walkover,penales_local,penales_visitante")
    leidos = run.load_manifest(layout)
    assert [(m.penales_local, m.penales_visitante) for m in leidos] == [(3, 1), (None, None), (4, None)]   # las celdas vacías llegan como NaN y no se convierten a entero
    assert all(type(n) is int for m in leidos for n in (m.penales_local, m.penales_visitante) if n is not None)   # JSON no serializa los enteros de numpy
    assert [m.walkover for m in leidos] == [False, False, False]

    todos_vacios = [Match("d", "definiciones", "u4", "L", "V", 0, 0)]   # la columna entera vacía llega como float NaN
    run.write_manifest(todos_vacios, layout)
    assert [(m.penales_local, m.penales_visitante) for m in run.load_manifest(layout)] == [(None, None)]

    antiguo = "match_id,fase,local,visitante,goles_local,goles_visitante,url,walkover" + chr(10) + "e,definiciones,L,V,1,1,u5,False" + chr(10)
    (layout.raw_dir / "matches_manifest.csv").write_text(antiguo, encoding="utf-8")
    assert [(m.penales_local, m.penales_visitante) for m in run.load_manifest(layout)] == [(None, None)]


def _reparse_con_tanda(tmp_path, *, league: str, season: int, fase: str, slug: str, local: str, visitante: str, goles: tuple[int, int], sheet: str, penales: tuple | None):
    """Reprocesa sin red un partido cuya hoja en caché es `sheet` y cuyo manifiesto trae `penales` (los del índice); devuelve el layout, con los parquets construidos."""
    layout = season_layout(season, league=league, repo_root=tmp_path).dechalaca
    (layout.raw_dir / "fichas").mkdir(parents=True)
    (layout.raw_dir / "sheets").mkdir(parents=True)
    stem = f"{fase}-{slug}"
    (layout.raw_dir / "fichas" / f"{stem}.html").write_text((FIXTURES / "ficha_alianza_boys.html").read_text(encoding="utf-8"), encoding="utf-8")
    (layout.raw_dir / "sheets" / f"{stem}.html").write_text(sheet, encoding="utf-8")
    fila = {"match_id": slug, "fase": fase, "local": local, "visitante": visitante, "goles_local": goles[0], "goles_visitante": goles[1], "url": f"https://dechalaca.com/fichas/x/{slug}"}
    if penales is not None:
        fila |= {"penales_local": penales[0], "penales_visitante": penales[1]}
    pd.DataFrame([fila]).to_csv(layout.raw_dir / "matches_manifest.csv", index=False)
    run.reparse(league, season, repo_root=tmp_path)
    return layout


def _staging(layout) -> dict:
    import json

    (archivo,) = layout.staging_dir.glob("*.json")
    return json.loads(archivo.read_text(encoding="utf-8"))


def test_reparse_de_un_partido_por_penales_guarda_la_tanda_de_la_hoja_en_el_staging_y_los_totales_en_el_parquet(tmp_path) -> None:
    sheet = (FIXTURES / "sheet_definiciones_mannucci_comercio_penales.html").read_text(encoding="utf-8")

    layout = _reparse_con_tanda(tmp_path, league="Liga 2 Peru", season=2026, fase="definiciones", slug="mannucci-comercio", local="Mannucci", visitante="Comercio",
                                goles=(2, 2), sheet=sheet, penales=(3, 1))

    rec = _staging(layout)
    assert (rec["penales_local"], rec["penales_visitante"]) == (3, 1)
    assert [(c["orden"], c["equipo"]) for c in rec["tanda"]] == [(1, "Mannucci"), (2, "Comercio"), (3, "Mannucci"), (4, "Comercio"), (5, "Mannucci"), (6, "Comercio"), (7, "Mannucci"), (8, "Comercio")]
    assert rec["tanda"][0]["jugador"] == "Aparicio, Koichi" and rec["tanda"][3]["resultado"] == "Estrellado"
    matches = pd.read_parquet(layout.curated_dir / "matches.parquet")
    assert (matches.loc[0, "goles_local"], matches.loc[0, "goles_visitante"], matches.loc[0, "penales_local"], matches.loc[0, "penales_visitante"]) == (2, 2, 3, 1)
    assert not (layout.staging_dir / "review_manual.csv").exists() or "penales" not in (layout.staging_dir / "review_manual.csv").read_text(encoding="utf-8")


def test_reparse_toma_los_penales_de_la_hoja_aunque_el_indice_traiga_otros_y_deja_el_aviso(tmp_path) -> None:
    sheet = (FIXTURES / "sheet_definiciones_mannucci_comercio_penales.html").read_text(encoding="utf-8")

    layout = _reparse_con_tanda(tmp_path, league="Liga 2 Peru", season=2026, fase="definiciones", slug="mannucci-comercio", local="Mannucci", visitante="Comercio",
                                goles=(2, 2), sheet=sheet, penales=(3, 2))

    assert (_staging(layout)["penales_local"], _staging(layout)["penales_visitante"]) == (3, 1)
    assert "la hoja da 3-1 y el índice 3-2" in (layout.staging_dir / "review_manual.csv").read_text(encoding="utf-8")
    assert pd.read_parquet(layout.curated_dir / "matches.parquet").loc[0, "penales_visitante"] == 1


def test_reparse_sin_tanda_en_la_hoja_usa_los_penales_del_indice_y_sin_ninguno_deja_nulo(tmp_path) -> None:
    sheet = (FIXTURES / "sheet_alianza_boys.html").read_text(encoding="utf-8")
    nombres = dict(league="Liga 3 Peru", season=2025, fase="fase-regional", slug="alianza-lima-b-boys-b", local="Alianza Lima B", visitante="Boys B", goles=(3, 0), sheet=sheet)

    con_indice = _reparse_con_tanda(tmp_path / "con", penales=(4, 5), **nombres)
    sin_nada = _reparse_con_tanda(tmp_path / "sin", penales=None, **nombres)   # un manifiesto de antes de esta función: ni siquiera trae las columnas

    rec = _staging(con_indice)
    assert (rec["penales_local"], rec["penales_visitante"], rec["tanda"]) == (4, 5, [])
    assert pd.read_parquet(con_indice.curated_dir / "matches.parquet").loc[0, ["penales_local", "penales_visitante"]].tolist() == [4, 5]
    rec = _staging(sin_nada)
    assert (rec["penales_local"], rec["penales_visitante"], rec["tanda"]) == (None, None, [])
    nulos = pd.read_parquet(sin_nada.curated_dir / "matches.parquet")
    assert nulos["penales_local"].isna().all() and nulos["penales_visitante"].isna().all()


def test_reparse_de_una_hoja_con_los_bloques_invertidos_cuadra_con_el_indice_y_deja_la_tanda_en_cada_club(tmp_path) -> None:
    """Comercio-Stein 2021: la hoja lista a Stein a la izquierda; el índice dice «0(6) - 0(7)» (Comercio, local). Sin la asignación por nombre salía 7-6 y un aviso que elegía la hoja equivocada."""
    sheet = (FIXTURES / "sheet_reducido_comercio_stein_penales.html").read_text(encoding="utf-8")

    layout = _reparse_con_tanda(tmp_path, league="Liga 2 Peru", season=2021, fase="reducido", slug="comercio-stein", local="Comercio", visitante="Stein",
                                goles=(0, 0), sheet=sheet, penales=(6, 7))

    rec = _staging(layout)
    assert (rec["penales_local"], rec["penales_visitante"]) == (6, 7)
    assert {c["jugador"] for c in rec["tanda"] if c["equipo"] == "Stein"} >= {"Salas, Víctor", "Brundo, Stefano"}
    assert not [p for p in rec["parse_notes"] if "la hoja da" in p]
    assert pd.read_parquet(layout.curated_dir / "matches.parquet").loc[0, ["penales_local", "penales_visitante"]].tolist() == [6, 7]
