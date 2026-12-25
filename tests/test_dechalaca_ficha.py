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


def _ficha_con_descripcion(descripcion: str) -> str:
    return f'<html><head><meta property="og:description" content="{descripcion}"></head><body></body></html>'


def test_los_goles_que_cuenta_el_articulo_se_atribuyen_a_cada_equipo() -> None:
    """Es una segunda fuente del marcador: el titular de la ficha de Cantolao-Santos FC decía 2-1 y el propio artículo cuenta 1-2."""
    from gronestats.scrapers.dechalaca.ficha_parser import parse_article_score

    desc = "Goles: Rodrigo Valenzuela 9' (Cantolao); Miguel Curiel 87' penal, Jonathan Farías 92'+ (Santos FC). Arbitró Renzo Arias, quien expulsó a Rodrigo Valenzuela (Cantolao)."
    assert parse_article_score(_ficha_con_descripcion(desc), local="Cantolao", visitante="Santos FC") == (1, 2)


def test_el_articulo_cuenta_varios_minutos_del_mismo_goleador_y_el_multiplicador() -> None:
    from gronestats.scrapers.dechalaca.ficha_parser import parse_article_score

    dos_minutos = "Goles: Carlos Enrique León 12' y 26', Marcio Valverde 86' (ADA Jaén); Sergio Samudio 45', Félix Espinoza 49', Nilton Ramírez 52', Alexis Rojas 82' (Alianza Universidad). Arbitró Junior Rivera."
    sin_minutos = "Goles: Derbi Sosa, Erick Arellano, Carlos Castillo, Elvis Atoche (2), Cristhian Valverde , Jordy Reyes (Juventud Cautivo); Gino Navarro penal (Stein). Arbitró Juan Farfán."

    assert parse_article_score(_ficha_con_descripcion(dos_minutos), local="ADA", visitante="Alianza Universidad") == (3, 4)   # «ADA» es el nombre corto del índice
    assert parse_article_score(_ficha_con_descripcion(sin_minutos), local="Juventud Cautivo", visitante="Stein") == (7, 1)


def test_un_solo_equipo_con_goles_deja_al_otro_en_cero() -> None:
    from gronestats.scrapers.dechalaca.ficha_parser import parse_article_score

    desc = "Gol: Mathias Muñoz 3' (Alianza Lima B). Arbitró Ricardo Villanueva, quien expulsó a Geray Motta (Alianza Lima B)."
    assert parse_article_score(_ficha_con_descripcion(desc), local="Alianza Lima B", visitante="Amazon Callao") == (1, 0)


def test_sin_goles_o_sin_poder_atribuirlos_el_articulo_no_da_marcador() -> None:
    from gronestats.scrapers.dechalaca.ficha_parser import parse_article_score

    narrativa = "El 'Vendaval del Centro' pegó en el inicio mismo. Gol: Jordan Díaz 2' (ADT)."
    de_oficio = "Partido resuelto de oficio por falta de presencia policial. Árbitro: Haridt Laurente."
    club_desconocido = "Goles: Juan Pérez 10' (Otro Club)."

    assert parse_article_score(_ficha_con_descripcion(narrativa), local="ADT", visitante="Grau") is None
    assert parse_article_score(_ficha_con_descripcion(de_oficio), local="L", visitante="V") is None
    assert parse_article_score(_ficha_con_descripcion(club_desconocido), local="Cantolao", visitante="Santos FC") is None


def test_el_articulo_tolera_comillas_curvas_minutos_con_mas_y_grupos_separados_por_dos_puntos_o_por_y() -> None:
    """Los artículos reales mezclan `’` con `'`, escriben `91+'` y separan los grupos con `:` o con « y »."""
    from gronestats.scrapers.dechalaca.ficha_parser import parse_article_score

    curvas = "Goles: Héctor Zeta 10’, Áccel Campos 33’ y 78’ penal (Pirata); Nicolás Murcia 23’ y 58’, Piero Magallanes 35’ (Coopsol). Arbitró Gean Barbagelatta."
    dos_puntos = "Goles: Diego Cabello 35' autogol, Kevin Sánchez 88' (San Martín): Eliézer Crisóstomo 45', Jiries Salem 94'+ (Cantolao). Arbitró Rudy Méndez."
    con_y = "Goles: Ignacio Nicolini 91+' (Santa Rosa) y Maximiliano Freitas 42' (Carlos Stein). Arbitró Pablo López."

    assert parse_article_score(_ficha_con_descripcion(curvas), local="Pirata", visitante="Coopsol") == (3, 3)
    assert parse_article_score(_ficha_con_descripcion(dos_puntos), local="San Martín", visitante="Cantolao") == (2, 2)
    assert parse_article_score(_ficha_con_descripcion(con_y), local="Santa Rosa", visitante="Carlos Stein") == (1, 1)
