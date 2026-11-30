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
    assert comp.layout(tmp_path).raw_dir.parts[-3] == "Liga 2 Peru"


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
