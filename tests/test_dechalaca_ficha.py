from __future__ import annotations

from pathlib import Path

from gronestats.scrapers.dechalaca.ficha_parser import parse_goals, parse_score

FIXTURE = Path(__file__).with_name("fixtures") / "dechalaca" / "ficha_alianza_boys.html"


def test_parse_score_lee_el_marcador_del_og_title() -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    gl, gv = parse_score(html)
    assert gl == 3
    assert gv == 0


def test_parse_goals_extrae_nombre_y_minuto() -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    goals = parse_goals(html, match_id="alianza-lima-b-boys-b")

    nombres = {(g.jugador, g.minuto) for g in goals}
    assert ("Braidy Paz", 75) in nombres
    assert ("Mauricio Arrasco", 78) in nombres
    assert all(g.match_id == "alianza-lima-b-boys-b" for g in goals)
    assert all(g.equipo is None for g in goals)
    assert ("Said Peralta", 92) in nombres
    assert len(goals) == 3


def test_parse_score_ignora_sufijos_de_playoff() -> None:
    html = '<meta property="og:title" content="FINAL: Equipo A 2 - Equipo B 1 (AET)" />'
    assert parse_score(html) == (2, 1)
