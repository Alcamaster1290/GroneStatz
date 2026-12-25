"""El lector local de fichas de partido de Transfermarkt (`scripts/tm_lector_partidos.py`).

Los datos de Transfermarkt no se versionan: aquí todo es HTML escrito a mano con la misma estructura que las páginas guardadas (mismas etiquetas, clases y rótulos como
«Formación inicial») pero con datos inventados: «Club Falso», «Jugador Uno», ids `111`. Lo que se prueba es la lectura de cada campo, que se conserve el orden de la página, que
un campo ausente quede en `None` o `[]`, las nacionalidades (varias, ninguna, repetida), que lo que no es una ficha o pierde datos falle en voz alta, la formación escrita y las
coordenadas (positivas y negativas) y que el módulo no pueda ir a la red.
"""

from __future__ import annotations

import ast
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "tm_lector_partidos.py"
TITULO = "Club Falso - Club Ficticio, 15/03/2031 - Liga Ficticia - Estadística | Transfermarkt"
CANONICO = "https://www.transfermarkt.es/club-falso_club-ficticio/aufstellung/spielbericht/7000123"


@pytest.fixture(scope="module")
def lector():
    spec = importlib.util.spec_from_file_location("tm_lector_partidos_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --- HTML inventado con la estructura de la página ---------------------------------------------------------------------------------------------------------------------------

def jugador(dorsal, nombre, ident, edad, posicion, valor, *, capitan=False, grupo="Mittelfeld", titulo_posicion=None, paises=("País Uno",), celda_edad=None) -> str:
    marca_capitan = '<span class="kapitaenicon-table icons_sprite" title="Capitán de equipo"> </span>' if capitan else ""
    texto_edad = celda_edad if celda_edad is not None else (f" ({edad} Años)" if edad is not None else "")
    banderas = "<br/>".join(f'<img alt="{pais}" class="flaggenrahmen" src="y.png" title="{pais}"/>' for pais in paises)
    segunda = ", ".join(parte for parte in (posicion, valor) if parte)
    titulo = posicion if titulo_posicion is None else titulo_posicion
    return (
        f'<tr><td class="zentriert rueckennummer bg_{grupo}" title="{titulo or ""}"><div class="rn_nummer">{dorsal}</div></td>'
        f'<td class=""><table class="inline-table"><tbody><tr><td rowspan="2"><a href="/jugador/profil/spieler/{ident}"><img alt="x" src="x.png"/></a></td>'
        f'<td><a class="wichtig" href="/jugador/leistungsdatendetails/spieler/{ident}/saison/2030/wettbewerb/ZZ1" title="{nombre}">{nombre}</a>{marca_capitan}{texto_edad} </td></tr>'
        f'<tr><td>{segunda}</td></tr></tbody></table></td><td class="zentriert">{banderas}</td></tr>'
    )


def entrenador(nombre, ident) -> str:
    return (
        f'<tr><td><table class="inline-table"><tbody><tr><td rowspan="2"><a href="/e/profil/trainer/{ident}"><img alt="x" src="x.png"/></a></td>'
        f'<td><a class="wichtig" href="/e/profil/trainer/{ident}" id="{ident}" title="{nombre}">{nombre}</a></td></tr><tr><td>57 Años</td></tr></tbody></table></td></tr>'
    )


def caja(rotulo: str, club: str, club_id, filas: str, dentro_de_h2: str = "", despues_del_h2: str = "") -> str:
    enlace = f'<a href="/club/startseite/verein/{club_id}/saison_id/2030" title="{club}"><img alt="{club}" src="z.png"/></a>' if club_id is not None else ""
    return (
        f'<div class="large-6 columns"><div class="box"><h2 class="content-box-headline content-box-headline--inverted">{enlace}{rotulo}{dentro_de_h2}</h2>{despues_del_h2}'
        f'<div class="responsive-table"><table class="items"><tbody>{filas}</tbody></table></div><div class="table-footer">Extranjeros: 1 Media de edad: 23,7</div></div></div>'
    )


def fila_de_cajas(*cajas: str) -> str:
    return f'<div class="row sb-formation">{"".join(cajas)}</div>'


TITULARES_LOCAL = (
    jugador(71, "Jugador Uno", 111, 31, "Portero", "123 mil €", grupo="Torwart")
    + jugador(4, "Jugador Dos", 112, 28, "Defensa central", "4,56 M€", capitan=True, grupo="Abwehr", paises=("País Uno", "País Dos"))
    + jugador(99, "Jugador Tres", 113, 19, "Delantero centro", "77 mil €", grupo="Sturm", paises=())
)
SUPLENTES_LOCAL = jugador(12, "Jugador Cuatro", 114, 22, "Mediocentro", "55 mil €") + jugador(30, "Jugador Cinco", 116, 35, "Portero", "9 mil €", grupo="Torwart", paises=("País Tres",))
TITULARES_VISITANTE = jugador(1, "Jugador Seis", 221, 24, "Portero", "88 mil €", grupo="Torwart") + jugador(8, "Jugador Siete", 222, 26, "Pivote", "1,34 M€")
SUPLENTES_VISITANTE = jugador(17, "Jugador Ocho", 223, 20, "Extremo izquierdo", "66 mil €", grupo="Sturm")


def cabecera(*, local="Club Falso", visitante="Club Ficticio", id_local=901, id_visitante=902, goles="2:1", fecha="2031-03-15", competicion="Liga Ficticia") -> str:
    return (
        '<div class="row"><div class="large-12 columns"><div class="box sb-spielbericht-head"><div class="direct-headline"><div class="direct-headline__header-box">'
        f'<h2 class="direct-headline__header"><span><a class="direct-headline__link" href="/liga/startseite/wettbewerb/ZZ1" title="{competicion}">{competicion}</a></span></h2></div></div>'
        '<div class="box-content">'
        f'<div class="sb-team sb-heim"><a class="sb-vereinslink" href="/club-falso/startseite/verein/{id_local}/saison_id/2030" title="{local}">{local}</a></div>'
        f'<div class="sb-spieldaten"><p class="sb-datum hide-for-small"><a href="/jumplist/spieltag/wettbewerb/ZZ1/saison_id/2030/spieltag/3">3. Jornada</a> | '
        f'<a href="/aktuell/waspassiertheute/aktuell/new/datum/{fecha}">dom, 15/03/31 </a> | 20:00H '
        '| Ida: <a class="ergebnis-link" href="/spielbericht/index/spielbericht/8000999" title="Informe">1:0</a></p>'
        f'<div class="ergebnis-wrap"><div class="sb-ergebnis"><div class="sb-endstand"> {goles}<div class="sb-halbzeit">(<span>1:</span>0)</div> </div></div></div></div>'
        f'<div class="sb-team sb-gast"><a class="sb-vereinslink" href="/club-ficticio/startseite/verein/{id_visitante}/saison_id/2030" title="{visitante}">{visitante}</a></div>'
        '</div></div></div></div>'
    )


def ficha(*, titulo=TITULO, canonico=CANONICO, cabecera_html=None, bloques=None, extra="", cabeza_extra="") -> str:
    if bloques is None:
        bloques = (
            fila_de_cajas(caja("Formación inicial", "Club Falso", 901, TITULARES_LOCAL), caja("Formación inicial", "Club Ficticio", 902, TITULARES_VISITANTE))
            + fila_de_cajas(caja("Banquillo", "Club Falso", 901, SUPLENTES_LOCAL), caja("Banquillo", "Club Ficticio", 902, SUPLENTES_VISITANTE))
            + fila_de_cajas(
                caja("Entrenador", "Club Falso", 901, entrenador("Entrenador Falso", 311)),
                caja("Entrenador", "Club Ficticio", 902, entrenador("Entrenadora Ficticia", 312)),
            )
        )
    enlace_canonico = f'<link rel="canonical" href="{canonico}"/>' if canonico else ""
    return (
        f'<!DOCTYPE html><html><head><title>{titulo}</title>{enlace_canonico}{cabeza_extra}<script>var a = "left: 1; top: 2";</script></head><body><main>'
        f'{cabecera_html if cabecera_html is not None else cabecera()}{bloques}{extra}</main></body></html>'
    )


# --- la ficha completa -----------------------------------------------------------------------------------------------------------------------------------------------------------

def test_ficha_completa(lector):
    ficha_leida = lector.leer_ficha(ficha())
    assert {clave: ficha_leida[clave] for clave in ficha_leida if clave != "equipos"} == {
        "partido_id": 7000123,   # el canónico, no el enlace a la ida (8000999) que sale en la cabecera
        "titulo": TITULO,
        "fecha": "2031-03-15",
        "competicion": "Liga Ficticia",
        "local": "Club Falso",
        "visitante": "Club Ficticio",
        "goles_local": 2,
        "goles_visitante": 1,
    }
    local, visitante = ficha_leida["equipos"]
    assert [local["lado"], visitante["lado"]] == ["local", "visitante"]
    assert (local["club"], local["club_id"], local["entrenador"]) == ("Club Falso", 901, "Entrenador Falso")
    assert (visitante["club"], visitante["club_id"], visitante["entrenador"]) == ("Club Ficticio", 902, "Entrenadora Ficticia")
    assert local["titulares"][1] == {
        "orden": 2, "dorsal": 4, "nombre": "Jugador Dos", "jugador_id": 112, "edad": 28, "posicion": "Defensa central", "valor_eur": 4_560_000, "capitan": True,
        "nacionalidades": ["País Uno", "País Dos"],
    }
    assert local["titulares"][0]["valor_eur"] == 123_000
    assert local["suplentes"][1] == {
        "orden": 2, "dorsal": 30, "nombre": "Jugador Cinco", "jugador_id": 116, "edad": 35, "posicion": "Portero", "valor_eur": 9_000, "capitan": False, "nacionalidades": ["País Tres"],
    }
    assert [jugador_leido["nombre"] for jugador_leido in visitante["titulares"]] == ["Jugador Seis", "Jugador Siete"]
    assert [jugador_leido["nombre"] for jugador_leido in visitante["suplentes"]] == ["Jugador Ocho"]


def test_el_orden_de_la_pagina_se_conserva(lector):
    local = lector.leer_ficha(ficha())["equipos"][0]
    assert [jugador_leido["orden"] for jugador_leido in local["titulares"]] == [1, 2, 3]
    assert [jugador_leido["dorsal"] for jugador_leido in local["titulares"]] == [71, 4, 99]   # no se reordena por dorsal ni por posición
    assert [jugador_leido["dorsal"] for jugador_leido in local["suplentes"]] == [12, 30]


def test_sin_tbody_se_lee_igual(lector):
    con_tbody = lector.leer_ficha(ficha())
    sin_tbody = lector.leer_ficha(ficha().replace("<tbody>", "").replace("</tbody>", ""))
    assert sin_tbody == con_tbody


def test_las_cajas_se_emparejan_por_el_id_del_club_aunque_cambie_el_orden(lector):
    bloques = fila_de_cajas(caja("Formación inicial", "Club Ficticio", 902, TITULARES_VISITANTE), caja("Formación inicial", "Club Falso", 901, TITULARES_LOCAL))
    equipos = lector.leer_ficha(ficha(bloques=bloques))["equipos"]
    assert [jugador_leido["nombre"] for jugador_leido in equipos[0]["titulares"]] == ["Jugador Uno", "Jugador Dos", "Jugador Tres"]
    assert [jugador_leido["nombre"] for jugador_leido in equipos[1]["titulares"]] == ["Jugador Seis", "Jugador Siete"]


def test_sin_ids_de_club_se_emparejan_por_columna(lector):
    bloques = fila_de_cajas(caja("Formación inicial", "Club Falso", None, TITULARES_LOCAL), caja("Formación inicial", "Club Ficticio", None, TITULARES_VISITANTE))
    equipos = lector.leer_ficha(ficha(bloques=bloques))["equipos"]
    assert [len(equipo["titulares"]) for equipo in equipos] == [3, 2]
    assert equipos[1]["titulares"][0]["nombre"] == "Jugador Seis"


# --- campos ausentes ------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_lo_que_la_pagina_no_trae_queda_vacio(lector):
    sin_datos = (
        '<tr><td class="zentriert rueckennummer bg_Mittelfeld" title=""><div class="rn_nummer">-</div></td><td class=""><table class="inline-table"><tbody>'
        '<tr><td><a class="wichtig" href="/x/profil/spieler/131">Jugador Nueve</a> </td></tr><tr><td></td></tr></tbody></table></td></tr>'
    )
    bloques = fila_de_cajas(caja("Formación inicial", "Club Falso", 901, sin_datos), caja("Formación inicial", "Club Ficticio", 902, TITULARES_VISITANTE))
    html = ficha(titulo="Club Falso - Club Ficticio - Liga Ficticia", canonico=None, bloques=bloques, cabecera_html=cabecera(goles="-:-"))
    html = html.replace('/datum/2031-03-15', '/otro/enlace')
    leida = lector.leer_ficha(html)
    assert (leida["partido_id"], leida["fecha"], leida["goles_local"], leida["goles_visitante"]) == (None, None, None, None)
    local = leida["equipos"][0]
    assert local["titulares"][0] == {"orden": 1, "dorsal": None, "nombre": "Jugador Nueve", "jugador_id": 131, "edad": None, "posicion": None, "valor_eur": None, "capitan": False, "nacionalidades": []}
    assert (local["suplentes"], local["entrenador"], local["formacion_escrita"], local["hay_coordenadas"]) == ([], None, None, False)


def test_posicion_sin_valor_y_valor_con_guion(lector):
    titulares = jugador(5, "Jugador Diez", 141, 20, "Lateral derecho", None) + jugador(6, "Jugador Once", 142, 21, "Lateral izquierdo", "-")
    bloques = fila_de_cajas(caja("Formación inicial", "Club Falso", 901, titulares), caja("Formación inicial", "Club Ficticio", 902, TITULARES_VISITANTE))
    uno, otro = lector.leer_ficha(ficha(bloques=bloques))["equipos"][0]["titulares"]
    assert (uno["posicion"], uno["valor_eur"]) == ("Lateral derecho", None)
    assert (otro["posicion"], otro["valor_eur"]) == ("Lateral izquierdo", None)


def test_la_posicion_cae_a_la_segunda_linea_si_el_titulo_viene_vacio(lector):
    titulares = jugador(5, "Jugador Doce", 151, 20, "Lateral derecho", "10 mil €", titulo_posicion="")
    bloques = fila_de_cajas(caja("Formación inicial", "Club Falso", 901, titulares), caja("Formación inicial", "Club Ficticio", 902, TITULARES_VISITANTE))
    assert lector.leer_ficha(ficha(bloques=bloques))["equipos"][0]["titulares"][0]["posicion"] == "Lateral derecho"


def test_la_fecha_cae_al_enlace_del_dia_si_el_titulo_no_la_trae(lector):
    assert lector.leer_ficha(ficha(titulo="Club Falso - Club Ficticio - Liga Ficticia"))["fecha"] == "2031-03-15"


# --- lo que no es una ficha, y los formatos desconocidos -----------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("html", [
    "",
    "<html><head><title>Just a moment...</title></head><body><div id='challenge'>Verificando</div></body></html>",
    "<html><head><title>404 - Página no encontrada</title></head><body><h1>No existe</h1></body></html>",
])
def test_una_pagina_que_no_es_ficha_falla(lector, html):
    with pytest.raises(ValueError, match="ficha no reconocida"):
        lector.leer_ficha(html)


def test_cabecera_sin_alineacion_ni_pestana_de_alineaciones_falla(lector):
    with pytest.raises(ValueError, match="ficha no reconocida"):
        lector.leer_ficha(ficha(bloques="", canonico="https://www.transfermarkt.es/club-falso_club-ficticio/index/spielbericht/7000123"))


def test_la_pestana_de_alineaciones_sin_datos_da_listas_vacias(lector):
    equipos = lector.leer_ficha(ficha(bloques=""))["equipos"]
    assert [(equipo["titulares"], equipo["suplentes"], equipo["entrenador"]) for equipo in equipos] == [([], [], None), ([], [], None)]


def test_rotulos_desconocidos_en_las_filas_de_alineacion_fallan(lector):
    bloques = fila_de_cajas(caja("Aufstellung", "Club Falso", 901, TITULARES_LOCAL), caja("Aufstellung", "Club Ficticio", 902, TITULARES_VISITANTE))
    with pytest.raises(ValueError, match="ficha no reconocida.*rótulo desconocido.*Aufstellung"):
        lector.leer_ficha(ficha(bloques=bloques))


def test_un_banquillo_renombrado_falla_nombrando_el_rotulo_y_las_tres_cajas_conocidas_se_leen(lector):
    titulares = fila_de_cajas(caja("Formación inicial", "Club Falso", 901, TITULARES_LOCAL), caja("Formación inicial", "Club Ficticio", 902, TITULARES_VISITANTE))
    entrenadores = fila_de_cajas(caja("Entrenador", "Club Falso", 901, entrenador("Entrenador Falso", 311)), caja("Entrenador", "Club Ficticio", 902, entrenador("Entrenadora Ficticia", 312)))
    renombrado = fila_de_cajas(caja("Suplentes", "Club Falso", 901, SUPLENTES_LOCAL), caja("Banquillo", "Club Ficticio", 902, SUPLENTES_VISITANTE))
    with pytest.raises(ValueError, match="ficha no reconocida.*rótulo desconocido.*Suplentes"):
        lector.leer_ficha(ficha(bloques=titulares + renombrado + entrenadores))
    conocido = fila_de_cajas(caja("Banquillo", "Club Falso", 901, SUPLENTES_LOCAL), caja("Banquillo", "Club Ficticio", 902, SUPLENTES_VISITANTE))
    equipos = lector.leer_ficha(ficha(bloques=titulares + conocido + entrenadores))["equipos"]
    assert [len(equipo["suplentes"]) for equipo in equipos] == [2, 1]
    assert [equipo["entrenador"] for equipo in equipos] == ["Entrenador Falso", "Entrenadora Ficticia"]


def test_una_caja_sin_rotulo_dentro_de_las_filas_de_alineacion_falla(lector):
    sin_h2 = '<div class="large-6 columns"><div class="box"><p>sin rótulo</p></div></div>'
    titulares = fila_de_cajas(caja("Formación inicial", "Club Falso", 901, TITULARES_LOCAL), caja("Formación inicial", "Club Ficticio", 902, TITULARES_VISITANTE))
    with pytest.raises(ValueError, match="rótulo desconocido"):
        lector.leer_ficha(ficha(bloques=titulares + fila_de_cajas(sin_h2)))


def test_un_bloque_repetido_falla(lector):
    bloques = fila_de_cajas(caja("Formación inicial", "Club Falso", 901, TITULARES_LOCAL)) + fila_de_cajas(caja("Formación inicial", "Club Falso", 901, TITULARES_LOCAL))
    with pytest.raises(ValueError, match="repetido"):
        lector.leer_ficha(ficha(bloques=bloques))


def test_una_fila_de_jugador_sin_nombre_falla(lector):
    sin_nombre = '<tr><td class="zentriert rueckennummer"><div class="rn_nummer">3</div></td><td><table class="inline-table"><tbody><tr><td>(20 Años)</td></tr></tbody></table></td></tr>'
    bloques = fila_de_cajas(caja("Formación inicial", "Club Falso", 901, sin_nombre), caja("Formación inicial", "Club Ficticio", 902, TITULARES_VISITANTE))
    with pytest.raises(ValueError, match="ficha no reconocida"):
        lector.leer_ficha(ficha(bloques=bloques))


def test_un_valor_desconocido_no_se_silencia(lector):
    titulares = jugador(5, "Jugador Trece", 161, 20, "Lateral derecho", "1.200.000 €")
    bloques = fila_de_cajas(caja("Formación inicial", "Club Falso", 901, titulares), caja("Formación inicial", "Club Ficticio", 902, TITULARES_VISITANTE))
    with pytest.raises(ValueError, match="valor"):
        lector.leer_ficha(ficha(bloques=bloques))


def test_una_fecha_con_anio_de_dos_cifras_no_se_silencia(lector):
    with pytest.raises(ValueError, match="fecha"):
        lector.leer_ficha(ficha(titulo="Club Falso - Club Ficticio, 15/03/31 - Liga Ficticia - Estadística | Transfermarkt"))


# --- nacionalidades -----------------------------------------------------------------------------------------------------------------------------------------------------------

def con_titulares(titulares: str) -> str:
    """Una ficha con esos titulares para el local y los de siempre para el visitante."""
    return ficha(bloques=fila_de_cajas(caja("Formación inicial", "Club Falso", 901, titulares), caja("Formación inicial", "Club Ficticio", 902, TITULARES_VISITANTE)))


def test_nacionalidades_una_varias_o_ninguna_en_el_orden_de_la_pagina(lector):
    local = lector.leer_ficha(ficha())["equipos"][0]
    assert [jugador_leido["nacionalidades"] for jugador_leido in local["titulares"]] == [["País Uno"], ["País Uno", "País Dos"], []]
    assert [jugador_leido["nacionalidades"] for jugador_leido in local["suplentes"]] == [["País Uno"], ["País Tres"]]
    invertidas = lector.leer_ficha(con_titulares(jugador(5, "Jugador Catorce", 171, 20, "Pivote", None, paises=("País Dos", "País Uno"))))
    assert invertidas["equipos"][0]["titulares"][0]["nacionalidades"] == ["País Dos", "País Uno"]   # no se ordenan alfabéticamente


def test_una_bandera_repetida_se_colapsa(lector):
    leida = lector.leer_ficha(con_titulares(jugador(5, "Jugador Quince", 181, 20, "Pivote", None, paises=("País Uno", "País Dos", "País Uno", "País Dos"))))
    assert leida["equipos"][0]["titulares"][0]["nacionalidades"] == ["País Uno", "País Dos"]


def test_una_bandera_dentro_de_la_tabla_interna_no_es_una_nacionalidad(lector):
    fila = jugador(5, "Jugador Dieciseis", 191, 20, "Pivote", None).replace(
        '<img alt="x" src="x.png"/>', '<img alt="País Cuatro" class="flaggenrahmen" src="x.png" title="País Cuatro"/>', 1,
    )
    assert "País Cuatro" in fila
    assert lector.leer_ficha(con_titulares(fila))["equipos"][0]["titulares"][0]["nacionalidades"] == ["País Uno"]


def test_una_bandera_sin_nombre_falla(lector):
    fila = jugador(5, "Jugador Diecisiete", 201, 20, "Pivote", None).replace('alt="País Uno"', 'alt=""').replace('title="País Uno"', 'title=""')
    with pytest.raises(ValueError, match="bandera"):
        lector.leer_ficha(con_titulares(fila))


# --- fallar en voz alta en vez de perder datos ------------------------------------------------------------------------------------------------------------------------------

TABLA_VACIA = '<table class="items"><tbody></tbody></table>'


@pytest.mark.parametrize("sustituto", [TABLA_VACIA, ""], ids=["tabla sin filas", "sin tabla"])
def test_una_formacion_inicial_sin_jugadores_falla(lector, sustituto):
    vacia = caja("Formación inicial", "Club Falso", 901, "").replace(TABLA_VACIA, sustituto)
    assert ("<table" in vacia) == bool(sustituto)
    bloques = fila_de_cajas(vacia, caja("Formación inicial", "Club Ficticio", 902, TITULARES_VISITANTE))
    with pytest.raises(ValueError, match="ficha no reconocida.*titulares"):
        lector.leer_ficha(ficha(bloques=bloques))


def test_un_banquillo_vacio_es_una_lista_vacia_pero_con_jugadores_sin_filas_reconocidas_falla(lector):
    titulares = fila_de_cajas(caja("Formación inicial", "Club Falso", 901, TITULARES_LOCAL), caja("Formación inicial", "Club Ficticio", 902, TITULARES_VISITANTE))
    vacio = fila_de_cajas(caja("Banquillo", "Club Falso", 901, ""), caja("Banquillo", "Club Ficticio", 902, SUPLENTES_VISITANTE))
    assert lector.leer_ficha(ficha(bloques=titulares + vacio))["equipos"][0]["suplentes"] == []
    con_enlace = caja("Banquillo", "Club Falso", 901, "").replace(TABLA_VACIA, '<p><a href="/jugador/profil/spieler/114">Jugador Cuatro</a></p>')
    sin_filas = fila_de_cajas(con_enlace, caja("Banquillo", "Club Ficticio", 902, SUPLENTES_VISITANTE))
    with pytest.raises(ValueError, match="ficha no reconocida.*suplentes"):
        lector.leer_ficha(ficha(bloques=titulares + sin_filas))


def test_una_fila_de_jugador_sin_tabla_interna_falla(lector):
    plana = (
        '<tr><td class="zentriert rueckennummer bg_Mittelfeld" title="Pivote"><div class="rn_nummer">5</div></td>'
        '<td><a class="wichtig" href="/x/profil/spieler/211">Jugador Dieciocho</a></td></tr>'
    )
    with pytest.raises(ValueError, match="ficha no reconocida.*tabla interna"):
        lector.leer_ficha(con_titulares(plana))


@pytest.mark.parametrize("celda", [" (32 years)", " (32 Años) extra", " Edad 32", " (treinta Años)"])
def test_una_edad_con_formato_desconocido_falla(lector, celda):
    with pytest.raises(ValueError, match="edad"):
        lector.leer_ficha(con_titulares(jugador(5, "Jugador Diecinueve", 221, 0, "Pivote", None, celda_edad=celda)))


def test_la_edad_solo_es_none_si_la_celda_esta_vacia(lector):
    leida = lector.leer_ficha(con_titulares(jugador(5, "Jugador Veinte", 231, None, "Pivote", None)))
    assert leida["equipos"][0]["titulares"][0]["edad"] is None


def test_si_se_renombra_la_celda_de_dorsal_falla_en_vez_de_dar_cero_titulares(lector):
    renombrada = TITULARES_LOCAL.replace("rueckennummer", "numero-de-camiseta")
    with pytest.raises(ValueError, match="ficha no reconocida.*dorsal"):
        lector.leer_ficha(con_titulares(renombrada))
    una_sola = TITULARES_LOCAL.replace("rueckennummer", "numero-de-camiseta", 1)   # una fila sin dorsal reconocible tampoco se descarta en silencio
    with pytest.raises(ValueError, match="ficha no reconocida.*dorsal"):
        lector.leer_ficha(con_titulares(una_sola))


def test_un_jugador_repetido_en_una_lista_falla(lector):
    repetido = TITULARES_LOCAL + jugador(55, "Jugador Uno", 111, 31, "Portero", "123 mil €", grupo="Torwart")
    with pytest.raises(ValueError, match="repite"):
        lector.leer_ficha(con_titulares(repetido))


def test_un_jugador_repetido_en_el_banquillo_falla(lector):
    titulares = fila_de_cajas(caja("Formación inicial", "Club Falso", 901, TITULARES_LOCAL), caja("Formación inicial", "Club Ficticio", 902, TITULARES_VISITANTE))
    repetidos = jugador(56, "Jugador Cuatro", 114, 22, "Mediocentro", "55 mil €")
    banquillo = fila_de_cajas(caja("Banquillo", "Club Falso", 901, SUPLENTES_LOCAL + repetidos), caja("Banquillo", "Club Ficticio", 902, SUPLENTES_VISITANTE))
    with pytest.raises(ValueError, match="repite"):
        lector.leer_ficha(ficha(bloques=titulares + banquillo))


def test_el_mismo_jugador_en_equipos_distintos_no_es_un_duplicado(lector):
    mismo = jugador(9, "Jugador Uno", 111, 31, "Portero", "123 mil €", grupo="Torwart")   # un id repetido solo importa dentro de una lista
    bloques = fila_de_cajas(caja("Formación inicial", "Club Falso", 901, TITULARES_LOCAL), caja("Formación inicial", "Club Ficticio", 902, mismo))
    assert len(lector.leer_ficha(ficha(bloques=bloques))["equipos"][1]["titulares"]) == 1


def test_el_id_del_partido_cae_al_og_url_y_luego_a_los_datos_de_apuestas(lector):
    con_og = ficha(canonico=None, cabeza_extra='<meta property="og:url" content="https://www.transfermarkt.es/spielbericht/aufstellung/spielbericht/7000124"/>')
    assert lector.leer_ficha(con_og)["partido_id"] == 7000124
    con_datos = ficha(canonico=None, extra='<span class="oddsServe" data-competition="ZZ1" data-gameday="3" data-match="7000125"></span>')
    assert lector.leer_ficha(con_datos)["partido_id"] == 7000125


# --- formación escrita y coordenadas --------------------------------------------------------------------------------------------------------------------------------------

def test_formacion_escrita_en_el_rotulo_o_junto_a_el(lector):
    en_el_rotulo = fila_de_cajas(
        caja("Formación inicial", "Club Falso", 901, TITULARES_LOCAL, dentro_de_h2=": 4-3-3"),
        caja("Formación inicial", "Club Ficticio", 902, TITULARES_VISITANTE, despues_del_h2='<div class="subtitulo">Formación: 4-2-3-1</div>'),
    )
    local, visitante = lector.leer_ficha(ficha(bloques=en_el_rotulo))["equipos"]
    assert (local["formacion_escrita"], visitante["formacion_escrita"]) == ("4-3-3", "4-2-3-1")
    assert len(local["titulares"]) == 3   # el rótulo con la formación sigue siendo «Formación inicial»


def test_sin_formacion_escrita_no_se_deduce(lector):
    equipos = lector.leer_ficha(ficha())["equipos"]   # 3 y 2 titulares con posiciones finas: no hay nada que escribir
    assert [equipo["formacion_escrita"] for equipo in equipos] == [None, None]


@pytest.mark.parametrize("texto", ["Fecha 2031-03-15", "Media de edad 4-3-3-3", "Marcador 1-0-1", "Puesto 2-8-9"])
def test_cifras_con_guiones_que_no_son_una_formacion_se_ignoran(lector, texto):
    bloques = fila_de_cajas(caja("Formación inicial", "Club Falso", 901, TITULARES_LOCAL, despues_del_h2=f"<p>{texto}</p>"), caja("Formación inicial", "Club Ficticio", 902, TITULARES_VISITANTE))
    assert lector.leer_ficha(ficha(bloques=bloques))["equipos"][0]["formacion_escrita"] is None


def estilo_por_jugador(ident: int, nombre: str, atributos: str) -> str:
    return f'<div class="marca" {atributos}><a href="/jugador/profil/spieler/{ident}">{nombre}</a></div>'


@pytest.mark.parametrize("atributos", ['style="position: absolute; left: 45%; top: 20%"', 'data-x="45" data-y="20"'])
def test_hay_coordenadas_cuando_cada_jugador_lleva_las_suyas(lector, atributos):
    campo = '<div class="campo">' + estilo_por_jugador(111, "Jugador Uno", atributos) + estilo_por_jugador(112, "Jugador Dos", atributos) + "</div>"
    local, visitante = lector.leer_ficha(ficha(extra=campo))["equipos"]
    assert (local["hay_coordenadas"], visitante["hay_coordenadas"]) == (True, False)   # solo el equipo cuyos titulares aparecen colocados


def test_no_hay_coordenadas_en_la_pagina_normal(lector):
    equipos = lector.leer_ficha(ficha())["equipos"]
    assert [equipo["hay_coordenadas"] for equipo in equipos] == [False, False]


def test_el_ruido_con_left_y_top_no_cuenta_como_coordenadas(lector):
    ruido = (
        '<iframe style="display: none; position: fixed; left: -999px; top: -999px"></iframe>'   # publicidad: sin ningún jugador dentro
        '<div style="margin-left: 5px; border-top: 1px solid"><a href="/jugador/profil/spieler/111">Jugador Uno</a></div>'   # margin-left y border-top no son coordenadas
        '<div class="campo" style="position: relative; left: 0; top: 0"><a href="/jugador/profil/spieler/111">Jugador Uno</a><a href="/jugador/profil/spieler/112">Jugador Dos</a></div>'
    )   # un contenedor con coordenadas pero con varios jugadores: no coloca a ninguno
    equipos = lector.leer_ficha(ficha(extra=ruido))["equipos"]
    assert [equipo["hay_coordenadas"] for equipo in equipos] == [False, False]


# --- red -------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_el_modulo_no_importa_nada_de_red():
    prohibidos = {"requests", "httpx", "urllib", "urllib3", "socket", "http", "aiohttp", "ssl", "ftplib", "selenium", "playwright"}
    arbol = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    importados = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            importados.update(alias.name.split(".")[0] for alias in nodo.names)
        elif isinstance(nodo, ast.ImportFrom) and nodo.module:
            importados.add(nodo.module.split(".")[0])
    assert importados, "el análisis no encontró ningún import: la prueba no estaría mirando nada"
    assert not importados & prohibidos
