from __future__ import annotations

from pathlib import Path

from gronestats.scrapers.dechalaca.index_scraper import parse_index
from gronestats.scrapers.dechalaca.config import PHASES

FIXTURE = Path("tests/fixtures/dechalaca/index_fase_regional.html")


def test_parse_index_encuentra_partido_de_alianza_lima_b() -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    matches = parse_index(html, fase="fase-regional", base_url=PHASES["fase-regional"])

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
    matches = parse_index(html, fase="fase-regional", base_url=PHASES["fase-regional"])

    assert matches, "debe encontrar al menos un partido objetivo"
    for m in matches:
        texto = f"{m.local} {m.visitante}".lower()
        assert ("alianza lima b" in texto) or ("universitario b" in texto)


def test_parse_index_no_duplica_partidos() -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    matches = parse_index(html, fase="fase-regional", base_url=PHASES["fase-regional"])
    ids = [m.match_id for m in matches]
    assert len(ids) == len(set(ids))
