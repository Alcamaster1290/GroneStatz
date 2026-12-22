"""El lector de inicios de liga, plantillas, perfiles y traspasos de Transfermarkt (`scripts/tm_lector_jugadores.py`).

Los datos de Transfermarkt no se versionan: todo el HTML de aquí está escrito a mano con la misma estructura que las páginas (etiquetas, clases y rótulos) y con datos inventados
(«Jugador Uno», «Club Falso», ids de tres cifras, fechas de 2031). Se prueba cada lector con un caso completo, con campos ausentes, con doble nacionalidad, con valores vacíos y con
páginas de otro tipo, y que el módulo no puede ir a la red.
"""

from __future__ import annotations

import ast
import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "tm_lector_jugadores.py"


@pytest.fixture(scope="module")
def lector():
    spec = importlib.util.spec_from_file_location("tm_lector_jugadores_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def bandera(pais: str) -> str:
    return f'<img alt="{pais}" class="flaggenrahmen" src="bandera.png" title="{pais}"/>'


def pagina(titulo: str, cuerpo: str, *, canonico: str | None = None, temporada: str | None = None, h1: str | None = "Club Falso") -> str:
    selector = ""
    if temporada:
        selector = f'<select class="chzn-select chzn-done" name="saison_id"><option value="x">otra</option><option selected="selected" value="y">{temporada}</option></select>'
    enlace = f'<link href="{canonico}" rel="canonical"/>' if canonico else ""
    cabecera = f'<header class="data-header"><h1 class="data-header__headline-wrapper">\n  {h1}  </h1></header>' if h1 else ""
    return f"<html><head><title>{titulo}</title>{enlace}</head><body>{cabecera}{selector}{cuerpo}</body></html>"


# --- inicio de liga ---------------------------------------------------------------------------------------------------------------------------------------------------------------

CABECERA_CLUBES = (
    '<thead><tr><th colspan="2" id="yw1_c0">Club</th><th class="hide" id="yw1_c1"><a class="sort-link" href="/x/sort/name">name</a></th>'
    '<th class="zentriert" id="yw1_c2"><a class="sort-link" href="/x">Equipo</a></th>'
    '<th class="zentriert grid-col-extended"><a class="sort-link" href="/x">Edad</a></th>'
    '<th class="zentriert grid-col-extended"><a class="sort-link" href="/x">Extranjeros</a></th>'
    '<th class="rechts"><a class="sort-link" href="/x">Valor de mercado medio</a></th>'
    '<th class="rechts"><a class="sort-link" href="/x">Valor de mercado total</a></th></tr></thead>'
)
CABECERA_CLUBES_SIN_VALORES = (
    '<thead><tr><th colspan="2" id="yw1_c0">Club</th><th class="hide" id="yw1_c1">name</th><th class="zentriert"><a>Equipo</a></th>'
    '<th class="zentriert grid-col-extended"><a>Edad</a></th><th class="zentriert grid-col-extended"><a>Extranjeros</a></th></tr></thead>'
)
CLASIFICACION = (
    '<table class="items"><thead><tr><th class="rechts">#</th><th colspan="2">Club</th><th class="zentriert"></th><th class="zentriert">+/-</th><th class="zentriert">Ptos.</th></tr></thead>'
    '<tbody><tr><td class="rechts hauptlink">1</td><td class="zentriert no-border-rechts"></td><td class="no-border-links hauptlink"><a href="/club-decoy/startseite/verein/888">Club Decoy</a></td>'
    '<td>5</td><td>3</td><td>9</td></tr></tbody></table>'
)


def fila_club(club_id: int, nombre: str, *celdas: str, con_valores: bool = True) -> str:
    resto = "".join(f'<td class="zentriert">{celda}</td>' for celda in celdas[:3])
    if con_valores:
        resto += f'<td class="rechts">{celdas[3]}</td><td class="rechts"><a href="/x/kader/verein/{club_id}">{celdas[4]}</a></td>'
    return (
        f'<tr class="odd"><td class="zentriert no-border-rechts"><a href="/club-falso/startseite/verein/{club_id}/saison_id/2030" title="{nombre}"><img alt="{nombre}" src="escudo.png"/></a></td>'
        f'<td class="hauptlink no-border-links"><a href="/club-falso/startseite/verein/{club_id}/saison_id/2030" title="{nombre}">{nombre}</a> </td>{resto}</tr>'
    )


def tabla_clubes(*filas: str, cabecera: str = CABECERA_CLUBES) -> str:
    pie = '<tfoot><tr><td colspan="2"> </td><td class="hide"> </td><td class="zentriert">60</td><td class="zentriert grid-col-extended">25,0 Años</td><td>14</td><td class="rechts">165 mil €</td><td class="rechts">9,00 M€</td></tr></tfoot>'
    return f'<div class="box"><h2 class="content-box-headline">Clubes de Liga Falsa 2031</h2><table class="items">{cabecera}<tbody>{"".join(filas)}</tbody>{pie}</table></div>'


def fila_partido(
    partido_id: int | None, fecha: str | None, local: tuple[str, str], resultado: tuple[str, str] | None, visitante: tuple[str, str], *, id_en_la_fila: bool = True, con_enlace: bool = True,
) -> str:
    """`fecha` «dd/mm/aaaa» o None (celda vacía); `local` y `visitante` son (texto visible abreviado, título completo); `resultado` es (texto, clase)."""
    if fecha:
        dia, mes, anio = fecha.split("/")
        celda_fecha = f'<td class="hide-for-small zeit al"> lun <span class="spielzeitpunkt"><a href="/aktuell/waspassiertheute/aktuell/new/datum/{anio}-{mes}-{dia}">\n  {fecha}  </a></span> </td>'
    else:
        celda_fecha = '<td class="hide-for-small zeit al">\n</td>'
    if resultado and partido_id and con_enlace:
        celda_resultado = f'<a class="ergebnis-link" href="/spielbericht/index/spielbericht/{partido_id}" title="Informe"><span class="matchresult {resultado[1]}">{resultado[0]}</span></a>'
    else:
        celda_resultado = f'<span class="matchresult">{resultado[0] if resultado else ""}</span>'
    atributos = f'data-id="{partido_id}" id="{partido_id}"' if id_en_la_fila and partido_id else 'id=""'
    return (
        f'<tr class="begegnungZeile" {atributos}>{celda_fecha}<td class="spieltagsthread home-sst hide-for-small"></td>'
        f'<td class="verein-heim"><span class="vereinsname"><span class="tabellenplatz">(3.)</span> <a href="/x/spielplan/verein/111" title="{local[1]} ">{local[0]} </a></span>'
        f'<span class="vereinswappen"><a href="#" title="name_mittel"></a></span></td>'
        f'<td class="ergebnis"><span class="ergebnis">{celda_resultado}</span></td>'
        f'<td class="verein-gast"><span class="vereinswappen"><a title="name_mittel"></a></span><span class="vereinsname"><a href="/y/spielplan/verein/222" title="{visitante[1]}">{visitante[0]}</a> '
        f'<span class="tabellenplatz">(4.)</span></span></td><td class="spieltagsthread hide-for-small"></td>'
        f'<td class="zentriert quotenzelle hide-for-small"><span class="oddsServe oddsServe-competition" data-competition="ZZ01" data-gameday="3" data-match="{partido_id or 9100}"></span></td></tr>'
    )


def tabla_partidos(jornada: int, *filas: str) -> str:
    return (
        f'<table class="livescore" data-competition="ZZ01" data-gameday="{jornada}"><thead><tr><th class="hide-for-small">Fecha</th><th class="text-right hide-for-small" colspan="2">Local</th>'
        f'<th></th><th class="hide-for-small" colspan="2">Visitante</th></tr></thead><tbody>{"".join(filas)}'
        f'<tr><td class="text-rechts footer" colspan="7"><a href="/x">Calendario completo</a></td></tr></tbody></table>'
    )


def inicio(*, cabecera: str = CABECERA_CLUBES, clubes: tuple[str, ...] | None = None, partidos: str | None = None, temporada: str | None = "2031") -> str:
    if clubes is None:
        clubes = (
            fila_club(111, "Club Falso", "30", "23,8", "7", "210 mil €", "6,30 M€"),
            fila_club(222, "Deportivo Imaginario", "28", "29,4", "3", "93 mil €", "862 mil €"),
        )
    if partidos is None:
        partidos = (
            tabla_partidos(
                3,
                fila_partido(9001, "04/03/2031", ("Falso", "Club Falso"), ("2:1", "finished"), ("Imaginario", "Deportivo Imaginario")),
                fila_partido(9002, None, ("Tercero", "Club Tercero"), ("0:0", "finished"), ("Cuarto", "Club Cuarto")),
                fila_partido(9003, "05/03/2031", ("Quinto", "Club Quinto"), ("3:0", "finished"), ("Sexto", "Club Sexto")),
                fila_partido(9004, None, ("Séptimo", "Club Séptimo"), ("-:-", ""), ("Octavo", "Club Octavo")),
            )
            + tabla_partidos(
                4,
                fila_partido(9005, None, ("Noveno", "Club Noveno"), ("20:00", ""), ("Décimo", "Club Décimo")),
                fila_partido(9006, "12/03/2031", ("Undécimo", "Club Undécimo"), ("1:1", "finished"), ("Duodécimo", "Club Duodécimo")),
                fila_partido(9007, None, ("Treceavo", "Club Treceavo"), ("4:2", "finished"), ("Catorceavo", "Club Catorceavo")),
            )
        )
    return pagina(
        "Liga Falsa 2031 | Transfermarkt", CLASIFICACION + tabla_clubes(*clubes, cabecera=cabecera) + partidos,
        canonico="https://www.transfermarkt.es/liga-falsa/startseite/wettbewerb/ZZ01", temporada=temporada, h1="Liga Falsa",
    )


def test_inicio_completo(lector) -> None:
    resultado = lector.leer_inicio_liga(inicio())
    assert resultado["competicion"] == "Liga Falsa"
    assert resultado["temporada"] == "2031"
    assert resultado["clubes"] == [
        {"club_id": 111, "nombre": "Club Falso", "jugadores": 30, "edad_media": 23.8, "extranjeros": 7, "valor_medio_eur": 210_000, "valor_total_eur": 6_300_000},
        {"club_id": 222, "nombre": "Deportivo Imaginario", "jugadores": 28, "edad_media": 29.4, "extranjeros": 3, "valor_medio_eur": 93_000, "valor_total_eur": 862_000},
    ]
    primero = resultado["partidos"][0]
    assert primero == {"partido_id": 9001, "fecha": "2031-03-04", "local": "Club Falso", "visitante": "Deportivo Imaginario", "goles_local": 2, "goles_visitante": 1}


def test_inicio_no_lee_la_clasificacion_ni_la_fila_de_totales(lector) -> None:
    nombres = [club["nombre"] for club in lector.leer_inicio_liga(inicio())["clubes"]]
    assert nombres == ["Club Falso", "Deportivo Imaginario"]


def test_inicio_la_fecha_vacia_hereda_la_anterior_solo_dentro_de_su_tabla(lector) -> None:
    partidos = lector.leer_inicio_liga(inicio())["partidos"]
    assert [partido["fecha"] for partido in partidos] == ["2031-03-04", "2031-03-04", "2031-03-05", "2031-03-05", None, "2031-03-12", "2031-03-12"]


def test_inicio_un_partido_sin_jugar_no_tiene_goles(lector) -> None:
    partidos = lector.leer_inicio_liga(inicio())["partidos"]
    sin_jugar = [partido for partido in partidos if partido["partido_id"] in (9004, 9005)]
    assert len(sin_jugar) == 2
    assert all(partido["goles_local"] is None and partido["goles_visitante"] is None for partido in sin_jugar)   # «-:-» y una hora «20:00» no son marcadores


def test_inicio_un_partido_en_juego_no_trae_marcador_final(lector) -> None:
    en_juego = fila_partido(9200, "08/03/2031", ("Falso", "Club Falso"), ("1:0", "live"), ("Imaginario", "Deportivo Imaginario"))
    jugado = fila_partido(9201, "08/03/2031", ("Tercero", "Club Tercero"), ("2:2", "finished"), ("Cuarto", "Club Cuarto"))
    partidos = lector.leer_inicio_liga(inicio(partidos=tabla_partidos(6, en_juego, jugado)))["partidos"]
    assert [(p["partido_id"], p["goles_local"], p["goles_visitante"]) for p in partidos] == [(9200, None, None), (9201, 2, 2)]


def test_inicio_partido_aplazado_toma_el_id_de_la_casilla_de_apuestas(lector) -> None:
    aplazado = fila_partido(9100, "07/03/2031", ("Falso", "Club Falso"), ("aplazado", ""), ("Imaginario", "Deportivo Imaginario"), id_en_la_fila=False, con_enlace=False)
    partidos = lector.leer_inicio_liga(inicio(partidos=tabla_partidos(5, aplazado)))["partidos"]
    assert partidos == [{"partido_id": 9100, "fecha": "2031-03-07", "local": "Club Falso", "visitante": "Deportivo Imaginario", "goles_local": None, "goles_visitante": None}]


def test_inicio_un_partido_sin_ningun_id_queda_con_partido_id_none(lector) -> None:
    sin_id = fila_partido(9100, "07/03/2031", ("Falso", "Club Falso"), ("aplazado", ""), ("Imaginario", "Deportivo Imaginario"), id_en_la_fila=False, con_enlace=False)
    partidos = lector.leer_inicio_liga(inicio(partidos=tabla_partidos(5, sin_id.replace(' data-match="9100"', ""))))["partidos"]
    assert [partido["partido_id"] for partido in partidos] == [None]


def test_inicio_nombres_de_partido_usan_el_titulo_completo_sin_espacios_sobrantes(lector) -> None:
    partido = lector.leer_inicio_liga(inicio())["partidos"][0]
    assert partido["local"] == "Club Falso" and partido["local"] != "Falso"


def test_inicio_sin_columnas_de_valor_deja_none(lector) -> None:
    clubes = (fila_club(111, "Club Falso", "24", "21,4", "2", con_valores=False),)
    resultado = lector.leer_inicio_liga(inicio(cabecera=CABECERA_CLUBES_SIN_VALORES, clubes=clubes))
    assert resultado["clubes"] == [
        {"club_id": 111, "nombre": "Club Falso", "jugadores": 24, "edad_media": 21.4, "extranjeros": 2, "valor_medio_eur": None, "valor_total_eur": None},
    ]


def test_inicio_celdas_vacias_o_con_guion_son_none(lector) -> None:
    clubes = (fila_club(111, "Club Falso", "0", "", "0", "-", "-"),)
    club = lector.leer_inicio_liga(inicio(clubes=clubes))["clubes"][0]
    assert club["jugadores"] == 0 and club["extranjeros"] == 0
    assert club["edad_media"] is None and club["valor_medio_eur"] is None and club["valor_total_eur"] is None


def test_inicio_sin_partidos_ni_temporada(lector) -> None:
    html = inicio(partidos="", temporada=None).replace("Liga Falsa 2031 | Transfermarkt", "Liga Falsa | Transfermarkt")
    resultado = lector.leer_inicio_liga(html)
    assert resultado["partidos"] == [] and resultado["temporada"] is None


def test_inicio_la_temporada_cae_al_titulo_si_no_hay_selector(lector) -> None:
    assert lector.leer_inicio_liga(inicio(temporada=None))["temporada"] == "2031"


@pytest.mark.parametrize("valor", ["12 USD", "mucho"])
def test_inicio_un_valor_desconocido_falla(lector, valor) -> None:
    clubes = (fila_club(111, "Club Falso", "30", "23,8", "7", valor, "6,30 M€"),)
    with pytest.raises(ValueError, match="valor"):
        lector.leer_inicio_liga(inicio(clubes=clubes))


def test_inicio_un_marcador_desconocido_falla(lector) -> None:
    partidos = tabla_partidos(3, fila_partido(9001, "04/03/2031", ("Falso", "Club Falso"), ("2-1", "finished"), ("Imaginario", "Deportivo Imaginario")))
    with pytest.raises(ValueError, match="resultado"):
        lector.leer_inicio_liga(inicio(partidos=partidos))


@pytest.mark.parametrize("etiqueta", ["Equipo", "Edad", "Extranjeros", "Valor de mercado medio", "Valor de mercado total"])
def test_inicio_una_columna_renombrada_falla_y_dice_cual(lector, etiqueta) -> None:
    html = inicio().replace(f">{etiqueta}</a>", ">Renombrada</a>")
    with pytest.raises(ValueError, match=f"^inicio de liga no reconocido.*«{re.escape(etiqueta)}»"):
        lector.leer_inicio_liga(html)


def test_inicio_las_dos_columnas_de_valor_van_juntas(lector) -> None:
    solo_una = CABECERA_CLUBES_SIN_VALORES.replace("</tr></thead>", '<th class="rechts"><a>Valor de mercado medio</a></th></tr></thead>')
    with pytest.raises(ValueError, match="inicio de liga no reconocido.*«Valor de mercado total»"):
        lector.leer_inicio_liga(inicio(cabecera=solo_una))


def test_inicio_un_marcador_sin_la_clase_finished_falla_en_vez_de_quedar_sin_goles(lector) -> None:
    with pytest.raises(ValueError, match="finished"):
        lector.leer_inicio_liga(inicio().replace("matchresult finished", "matchresult"))


def test_inicio_un_partido_sin_celda_de_resultado_falla(lector) -> None:
    with pytest.raises(ValueError, match="inicio de liga no reconocido.*resultado"):
        lector.leer_inicio_liga(inicio().replace('<span class="matchresult finished">2:1</span>', ""))


def test_inicio_una_fila_con_otro_numero_de_celdas_falla(lector) -> None:
    clubes = (fila_club(111, "Club Falso", "30", "23,8", "7", "210 mil €", "6,30 M€").replace('<td class="rechts">210 mil €</td>', ""),)
    with pytest.raises(ValueError, match="celdas"):
        lector.leer_inicio_liga(inicio(clubes=clubes))


# --- plantilla --------------------------------------------------------------------------------------------------------------------------------------------------------------------

CABECERA_PLANTILLA = (
    '<thead><tr><th class="zentriert">#</th><th>Jugadores</th><th class="zentriert">F. Nacim./Edad</th><th class="zentriert">Nac.</th><th class="zentriert">Altura</th>'
    '<th class="zentriert">Pie</th><th class="zentriert">Fichado</th><th class="zentriert">antes</th><th class="zentriert">Contrato</th><th class="rechts">Valor de mercado</th></tr></thead>'
)
GOLEADORES = (
    '<table class="items"><thead><tr><th class="zentriert">#</th><th>Jugadores</th><th class="zentriert">Edad</th><th class="zentriert">Club</th><th class="zentriert">Goles</th></tr></thead>'
    '<tbody><tr><td>1</td><td><a href="/decoy/profil/spieler/888">Jugador Decoy</a></td><td>30</td><td></td><td>5</td></tr></tbody></table>'
)


def jugador(
    jugador_id: int = 111, nombre: str = "Jugador Uno", dorsal: str = "9", posicion: str = "Delantero Falso", nacimiento: str = "17/08/1993 (38)", banderas: tuple[str, ...] = ("País Uno",),
    altura: str = "1,99m", pie: str = "Derecho", fichado: str = "01/07/2030", antes: str | None = "Club Previo", contrato: str = "31/12/2032", valor: str = "383 mil €",
    importe: str = "Libre", titulo_anterior: str | None = None, titulo_escudo: str | None = None, alt_escudo: str | None = None,
) -> str:
    titulo = titulo_anterior if titulo_anterior is not None else f"{antes}: Ablöse {importe}"   # así lo escribe la página: «<club>: Ablöse <importe>»
    titulo_img = titulo_escudo if titulo_escudo is not None else antes
    alt_img = alt_escudo if alt_escudo is not None else antes
    celda_antes = f'<a href="/club-previo/startseite/verein/333/saison_id/2029" title="{titulo}"><img alt="{alt_img}" class="" src="escudo.png" title="{titulo_img}"/></a>' if antes else ""
    return (
        f'<tr class="odd"><td class="zentriert rueckennummer bg_Sturm" title="Delantero"><div class="rn_nummer">{dorsal}</div></td><td class="posrela"><table class="inline-table"><tbody><tr>'
        f'<td rowspan="2"><img alt="{nombre}" class="bilderrahmen-fixed" src="foto.jpg" title="{nombre}"/> </td><td class="hauptlink"><a href="/jugador-uno/profil/spieler/{jugador_id}">\n  {nombre}  </a></td>'
        f'</tr><tr><td>\n  {posicion}  </td></tr></tbody></table></td><td class="zentriert">{nacimiento}</td><td class="zentriert">{"<br/>".join(bandera(pais) for pais in banderas)}</td>'
        f'<td class="zentriert">{altura}</td><td class="zentriert">{pie}</td><td class="zentriert">{fichado}</td><td class="zentriert">{celda_antes}</td>'
        f'<td class="zentriert">{contrato}</td><td class="rechts hauptlink"><a href="/jugador-uno/marktwertverlauf/spieler/{jugador_id}">{valor}</a></td></tr>'
    )


def plantilla(*filas: str, temporada: str | None = "2031", canonico: str | None = "https://www.transfermarkt.es/club-falso/kader/verein/444") -> str:
    tabla = f'<div class="box"><h2 class="content-box-headline">Equipo Club Falso</h2><table class="items">{CABECERA_PLANTILLA}<tbody>{"".join(filas)}</tbody></table></div>'
    return pagina("Club Falso - Plantilla detallada 2031 (Vista en detalle) | Transfermarkt", GOLEADORES + tabla, canonico=canonico, temporada=temporada)


def test_plantilla_completa_con_doble_nacionalidad(lector) -> None:
    filas = (jugador(), jugador(222, "Jugador Dos", "12", "Portero Falso", "03/02/1998 (33)", ("País Dos", "País Tres"), "1,96m", "Izquierdo", "15/01/2031", "Club Otro", "30/06/2031", "1,37 M€", importe="1,42 M€"))
    resultado = lector.leer_plantilla(plantilla(*filas))
    assert (resultado["club"], resultado["club_id"], resultado["temporada"]) == ("Club Falso", 444, "2031")
    assert resultado["jugadores"] == [
        {
            "jugador_id": 111, "nombre": "Jugador Uno", "dorsal": 9, "posicion": "Delantero Falso", "fecha_nacimiento": "1993-08-17", "edad": 38, "nacionalidades": ["País Uno"],
            "altura_cm": 199, "pie": "Derecho", "fichado": "2030-07-01", "club_anterior": "Club Previo", "importe_anterior_texto": "Libre", "importe_anterior_eur": None,
            "contrato_hasta": "2032-12-31", "valor_eur": 383_000,
        },
        {
            "jugador_id": 222, "nombre": "Jugador Dos", "dorsal": 12, "posicion": "Portero Falso", "fecha_nacimiento": "1998-02-03", "edad": 33, "nacionalidades": ["País Dos", "País Tres"],
            "altura_cm": 196, "pie": "Izquierdo", "fichado": "2031-01-15", "club_anterior": "Club Otro", "importe_anterior_texto": "1,42 M€", "importe_anterior_eur": 1_420_000,
            "contrato_hasta": "2031-06-30", "valor_eur": 1_370_000,
        },
    ]


def test_plantilla_campos_ausentes_son_none(lector) -> None:
    ausente = jugador(333, "Jugador Tres", dorsal="-", altura="-", pie="", fichado="", antes=None, contrato="-", valor="-")
    jugador_leido = lector.leer_plantilla(plantilla(ausente))["jugadores"][0]
    for campo in ("dorsal", "altura_cm", "pie", "fichado", "club_anterior", "importe_anterior_texto", "importe_anterior_eur", "contrato_hasta", "valor_eur"):
        assert jugador_leido[campo] is None, campo
    assert jugador_leido["nacionalidades"] == ["País Uno"] and jugador_leido["fecha_nacimiento"] == "1993-08-17"


def test_plantilla_sin_fecha_de_nacimiento_ni_posicion(lector) -> None:
    sin_dato = jugador(nacimiento="-").replace("<tr><td>\n  Delantero Falso  </td></tr>", "")
    jugador_leido = lector.leer_plantilla(plantilla(sin_dato))["jugadores"][0]
    assert jugador_leido["fecha_nacimiento"] is None and jugador_leido["edad"] is None and jugador_leido["posicion"] is None


def test_plantilla_sin_bandera_da_lista_vacia(lector) -> None:
    assert lector.leer_plantilla(plantilla(jugador(banderas=())))["jugadores"][0]["nacionalidades"] == []


def test_plantilla_no_confunde_la_tabla_de_goleadores(lector) -> None:
    nombres = [fila["nombre"] for fila in lector.leer_plantilla(plantilla(jugador()))["jugadores"]]
    assert nombres == ["Jugador Uno"]


def test_plantilla_sin_filas_es_una_lista_vacia_y_sin_club_id_ni_temporada(lector) -> None:
    html = plantilla(temporada=None, canonico=None).replace("Plantilla detallada 2031", "Plantilla detallada")
    resultado = lector.leer_plantilla(html)
    assert resultado == {"club": "Club Falso", "club_id": None, "temporada": None, "jugadores": []}


@pytest.mark.parametrize("etiqueta", ["#", "Jugadores", "F. Nacim./Edad", "Nac.", "Altura", "Pie", "Fichado", "antes", "Contrato", "Valor de mercado"])
def test_plantilla_una_columna_renombrada_falla_y_dice_cual(lector, etiqueta) -> None:
    html = plantilla(jugador()).replace(f">{etiqueta}</th>", ">Renombrada</th>")
    with pytest.raises(ValueError, match=f"^plantilla no reconocida.*«{re.escape(etiqueta)}»"):
        lector.leer_plantilla(html)


@pytest.mark.parametrize(("importe", "texto", "euros"), [
    ("Libre", "Libre", None), ("?", "?", None), ("-", "-", None), ("261 mil €", "261 mil €", 261_000), ("1,42 M€", "1,42 M€", 1_420_000), ("53 mil €", "53 mil €", 53_000),
])
def test_plantilla_el_importe_del_fichaje_sale_del_titulo_del_club_anterior(lector, importe, texto, euros) -> None:
    leido = lector.leer_plantilla(plantilla(jugador(importe=importe)))["jugadores"][0]
    assert leido["club_anterior"] == "Club Previo"
    assert leido["importe_anterior_texto"] == texto and leido["importe_anterior_eur"] == euros


def test_plantilla_un_titulo_sin_importe_deja_el_club_y_no_inventa_el_importe(lector) -> None:
    leido = lector.leer_plantilla(plantilla(jugador(titulo_anterior="Club Previo")))["jugadores"][0]
    assert leido["club_anterior"] == "Club Previo" and leido["importe_anterior_texto"] is None and leido["importe_anterior_eur"] is None
    vacio = lector.leer_plantilla(plantilla(jugador(importe="")))["jugadores"][0]   # «<club>: Ablöse » sin nada detrás
    assert vacio["importe_anterior_texto"] is None and vacio["importe_anterior_eur"] is None


def test_plantilla_el_title_del_escudo_sin_club_no_se_toma_por_el_nombre(lector) -> None:
    # caso real: el `title` del escudo es solo «: Ablöse <importe>»; el club está en el título del enlace y en el `alt` del escudo
    html = plantilla(jugador(importe="77 mil €", titulo_escudo=": Ablöse 77 mil €"))
    leido = lector.leer_plantilla(html)["jugadores"][0]
    assert leido["club_anterior"] == "Club Previo"
    assert leido["importe_anterior_texto"] == "77 mil €" and leido["importe_anterior_eur"] == 77_000


def test_plantilla_si_el_enlace_tampoco_trae_club_lo_da_el_alt_del_escudo(lector) -> None:
    html = plantilla(jugador(titulo_anterior=": Ablöse 88 mil €", titulo_escudo=": Ablöse 88 mil €"))
    leido = lector.leer_plantilla(html)["jugadores"][0]
    assert leido["club_anterior"] == "Club Previo" and leido["importe_anterior_eur"] == 88_000


def test_plantilla_sin_ningun_nombre_utilizable_el_club_es_none_pero_el_importe_se_conserva(lector) -> None:
    html = plantilla(jugador(titulo_anterior=": Ablöse Libre", titulo_escudo=": Ablöse Libre", alt_escudo=""))
    leido = lector.leer_plantilla(html)["jugadores"][0]
    assert leido["club_anterior"] is None and leido["importe_anterior_texto"] == "Libre"


def test_plantilla_un_espacio_antes_de_los_dos_puntos_no_ensucia_el_nombre(lector) -> None:
    leido = lector.leer_plantilla(plantilla(jugador(titulo_anterior="Club Previo : Ablöse Libre")))["jugadores"][0]
    assert leido["club_anterior"] == "Club Previo" and leido["importe_anterior_texto"] == "Libre"


def test_plantilla_sin_escudo_el_club_anterior_sale_del_titulo(lector) -> None:
    html = plantilla(jugador(importe="261 mil €")).replace('<img alt="Club Previo" class="" src="escudo.png" title="Club Previo"/>', "")
    leido = lector.leer_plantilla(html)["jugadores"][0]
    assert leido["club_anterior"] == "Club Previo" and leido["importe_anterior_eur"] == 261_000


@pytest.mark.parametrize("importe", ["1.200.000 €", "12 345 €", "mucho €"])
def test_plantilla_un_importe_con_otro_formato_falla_en_vez_de_leerse_distinto(lector, importe) -> None:
    with pytest.raises(ValueError, match="importe no reconocido"):
        lector.leer_plantilla(plantilla(jugador(importe=importe)))


def test_plantilla_un_titulo_del_club_anterior_sin_marca_de_importe_falla(lector) -> None:
    with pytest.raises(ValueError, match="plantilla no reconocida.*Ablöse"):
        lector.leer_plantilla(plantilla(jugador(titulo_anterior="Club Previo: Fee 261 mil €")))


def test_plantilla_un_jugador_repetido_falla(lector) -> None:
    with pytest.raises(ValueError, match="plantilla no reconocida.*111.*dos veces"):
        lector.leer_plantilla(plantilla(jugador(), jugador(222, "Jugador Dos"), jugador()))


def test_plantilla_la_misma_bandera_repetida_cuenta_una_vez(lector) -> None:
    leido = lector.leer_plantilla(plantilla(jugador(banderas=("País Uno", "País Dos", "País Uno"))))["jugadores"][0]
    assert leido["nacionalidades"] == ["País Uno", "País Dos"]


@pytest.mark.parametrize(("campo", "malo", "mensaje"), [
    ("valor", "12 USD", "valor"), ("altura", "186 cm", "altura"), ("fichado", "2030-07-01", "fecha"), ("contrato", "31/12/32", "fecha"), ("nacimiento", "17/08/93 (38)", "nacimiento"),
    ("dorsal", "9a", "dorsal"),
])
def test_plantilla_un_formato_desconocido_falla(lector, campo, malo, mensaje) -> None:
    with pytest.raises(ValueError, match=mensaje):
        lector.leer_plantilla(plantilla(jugador(**{campo: malo})))


def test_plantilla_fila_sin_enlace_al_jugador_falla(lector) -> None:
    html = plantilla(jugador()).replace('<a href="/jugador-uno/profil/spieler/111">', "<a>")
    with pytest.raises(ValueError, match="enlace"):
        lector.leer_plantilla(html)


def test_plantilla_la_temporada_cae_al_titulo_si_no_hay_selector(lector) -> None:
    assert lector.leer_plantilla(plantilla(jugador(), temporada=None))["temporada"] == "2031"


# --- perfil -----------------------------------------------------------------------------------------------------------------------------------------------------------------------

def cabecera_perfil(*, valor: str = '318 <span class="waehrung">mil €</span> <p class="data-header__last-update">Última revisión: 03/11/2031</p>', con_microdatos: bool = True,
    con_nacionalidad: bool = True,
) -> str:
    def microdato(nombre: str) -> str:
        return f' itemprop="{nombre}"' if con_microdatos else ""

    cabecera = (
        '<header class="data-header" itemscope="" itemtype="https://schema.org/Person"><div class="data-header__headline-container">'
        '<h1 class="data-header__headline-wrapper"><span class="data-header__shirt-number"> #9 </span> Jugador <strong>Uno</strong> </h1><tm-watchlist player-id="111"></tm-watchlist></div>'
        '<div class="data-header__box--big"><div class="data-header__club-info"><span class="data-header__club" itemprop="affiliation"><a href="/club-falso/startseite/verein/444" title="Club Falso">Club Falso</a> </span>'
        '<span class="data-header__label">Fichado: <span class="data-header__content">01/07/2030</span></span>'
        '<span class="data-header__label">Contrato hasta <span class="data-header__content">31/12/2032</span></span></div></div>'
        '<div class="data-header__info-box"><div class="data-header__details"><ul class="data-header__items">'
        f'<li class="data-header__label">F. Nacim./Edad:\n <span class="data-header__content"{microdato("birthDate")}>\n 17/08/1993 (38) </span></li>'
        f'<li class="data-header__label">Lugar de nac.:\n {bandera("País Uno")} <span class="data-header__content"{microdato("birthPlace")}>\n Ciudad Falsa </span></li>'
        f'<li class="data-header__label">Nacionalidad:\n <span class="data-header__content"{microdato("nationality")}>{bandera("País Uno")} País Uno </span></li></ul>'
        f'<ul class="data-header__items"><li class="data-header__label">Altura:\n <span class="data-header__content"{microdato("height")}>\n 1,99 m </span></li>'
        '<li class="data-header__label">Posición:\n <span class="data-header__content">\n Delantero Falso </span></li>'
        '<li class="data-header__label">Agente:\n <span class="data-header__content data-header__content--vertical-aligned"><a href="/agencia/beraterfirma/berater/1">Agencia Falsa</a></span></li></ul></div></div>'
        f'<div class="data-header__box--small"><a class="data-header__market-value-wrapper" href="/jugador-uno/marktwertverlauf/spieler/111">{valor}</a></div></header>'
    )
    return cabecera if con_nacionalidad else re.sub(r'<li class="data-header__label">Nacionalidad:.*?</li>', "", cabecera, flags=re.DOTALL)


def dato(etiqueta: str, valor: str) -> str:
    return f'<span class="info-table__content info-table__content--regular">{etiqueta}</span><span class="info-table__content info-table__content--bold">{valor}</span>'


DATOS_PERFIL = (
    '<div class="info-table info-table--right-space">'
    + dato("Nombre completo:", "Jugador Primero Uno Falso")
    + dato("F. Nacim./Edad:", '<a href="/aktuell/waspassiertheute/aktuell/new/datum/1993-08-17">17/08/1993 (38)</a>')
    + dato("Lugar de nac.:", f"<span>Ciudad Falsa  {bandera('País Uno')}</span>")
    + dato("Altura:", "1,99 m")
    + dato("Nacionalidad:", f"{bandera('País Uno')}  País Uno<br/>{bandera('País Dos')}  País Dos ")
    + dato("Posición:", "\n Ataque - Delantero Falso ")
    + dato("Pie:", "Izquierdo")
    + dato("Agente:", '<a href="/agencia/beraterfirma/berater/1">Agencia Falsa</a> <img alt="Verificado" src="v.png" title="Verificado"/>')
    + dato("Club actual:", '<a href="/club-falso/startseite/verein/444"><img alt="Club Falso" src="e.png"/></a><a href="/club-falso/startseite/verein/444" title="Club Falso">Club Falso</a> ')
    + dato("Fichado:", "\n 01/07/2030 ")
    + dato("Contrato hasta:", "31/12/2032")
    + dato("Proveedor:", "Marca Falsa")
    + "</div>"
)
POSICIONES_PERFIL = (
    '<div class="detail-position"><div class="detail-position__box"><div class="detail-position__inner-box"><dl><dt class="detail-position__title">Posición principal :</dt>'
    '<dd class="detail-position__position">Delantero Falso</dd></dl></div><div class="detail-position__position"><dl><dt class="detail-position__title">Posición secundaria:</dt>'
    '<dd class="detail-position__position">Extremo Falso</dd><dd class="detail-position__position">Mediapunta Falsa</dd></dl></div></div>'
    '<div class="matchfield__campo"><div class="position position--primary position--9"></div></div></div>'
)


def perfil(*, cabecera: str | None = None, datos: str = DATOS_PERFIL, posiciones: str = POSICIONES_PERFIL, canonico: str | None = "https://www.transfermarkt.es/jugador-uno/profil/spieler/111") -> str:
    enlace = f'<link href="{canonico}" rel="canonical"/>' if canonico else ""
    return f"<html><head><title>Jugador Uno - Perfil del jugador 2031 | Transfermarkt</title>{enlace}</head><body>{cabecera or cabecera_perfil()}{datos}{posiciones}</body></html>"


def test_perfil_completo_con_doble_nacionalidad(lector) -> None:
    assert lector.leer_perfil(perfil()) == {
        "jugador_id": 111, "nombre": "Jugador Uno", "fecha_nacimiento": "1993-08-17", "lugar_nacimiento": "Ciudad Falsa", "nacionalidades": ["País Uno", "País Dos"], "altura_cm": 199,
        "pie": "Izquierdo", "posicion_principal": "Delantero Falso", "posiciones_secundarias": ["Extremo Falso", "Mediapunta Falsa"], "valor_eur": 318_000, "valor_fecha": "2031-11-03",
        "club_actual": "Club Falso", "contrato_hasta": "2032-12-31", "fichado": "2030-07-01", "agente": "Agencia Falsa",
        "rotulos_sin_leer": [],
    }


def test_perfil_el_bloque_de_datos_trae_todas_las_nacionalidades_y_la_cabecera_solo_la_primera(lector) -> None:
    assert lector.leer_perfil(perfil())["nacionalidades"] == ["País Uno", "País Dos"]


def test_perfil_solo_con_la_cabecera_usa_los_microdatos(lector) -> None:
    resultado = lector.leer_perfil(perfil(cabecera=cabecera_perfil(con_nacionalidad=False), datos="", posiciones=""))
    assert resultado["fecha_nacimiento"] == "1993-08-17" and resultado["lugar_nacimiento"] == "Ciudad Falsa" and resultado["altura_cm"] == 199
    assert resultado["posicion_principal"] == "Delantero Falso" and resultado["posiciones_secundarias"] == []
    assert resultado["fichado"] == "2030-07-01" and resultado["contrato_hasta"] == "2032-12-31" and resultado["club_actual"] == "Club Falso" and resultado["agente"] == "Agencia Falsa"
    assert resultado["pie"] is None and resultado["nacionalidades"] == []


def test_perfil_sin_el_rotulo_de_nacionalidad_en_el_bloque_falla_porque_la_cabecera_solo_trae_la_primera(lector) -> None:
    renombrado = perfil().replace(">Nacionalidad:</span>", ">Nacionalidad actual:</span>")
    with pytest.raises(ValueError, match="perfil no reconocido.*Nacionalidad"):
        lector.leer_perfil(renombrado)


def test_perfil_sin_nacionalidad_en_ninguna_parte_es_lista_vacia(lector) -> None:
    sin_rotulo = perfil(cabecera=cabecera_perfil(con_nacionalidad=False), datos=DATOS_PERFIL.replace(">Nacionalidad:</span>", ">Otra cosa:</span>"))
    assert lector.leer_perfil(sin_rotulo)["nacionalidades"] == []


def test_perfil_solo_con_nacionalidad_en_la_cabecera_falla(lector) -> None:
    with pytest.raises(ValueError, match="perfil no reconocido.*primera nacionalidad"):
        lector.leer_perfil(perfil(datos="", posiciones=""))


def test_perfil_la_misma_bandera_repetida_cuenta_una_vez(lector) -> None:
    repetida = DATOS_PERFIL.replace(f"{bandera('País Uno')}  País Uno<br/>", f"{bandera('País Uno')}{bandera('País Uno')}  País Uno<br/>")
    assert repetida != DATOS_PERFIL
    assert lector.leer_perfil(perfil(datos=repetida))["nacionalidades"] == ["País Uno", "País Dos"]


def test_perfil_campos_ausentes_son_none_o_lista_vacia(lector) -> None:
    minimo = (
        '<header class="data-header"><h1 class="data-header__headline-wrapper"><span class="data-header__shirt-number">#1</span> Jugador <strong>Cuatro</strong></h1></header>'
        '<div class="info-table">' + dato("Nombre completo:", "Jugador Cuatro Falso") + "</div>"
    )
    assert lector.leer_perfil(perfil(cabecera=minimo, datos="", posiciones="", canonico=None)) == {
        "jugador_id": None, "nombre": "Jugador Cuatro", "fecha_nacimiento": None, "lugar_nacimiento": None, "nacionalidades": [], "altura_cm": None, "pie": None, "posicion_principal": None,
        "posiciones_secundarias": [], "valor_eur": None, "valor_fecha": None, "club_actual": None, "contrato_hasta": None, "fichado": None, "agente": None,
        "rotulos_sin_leer": [],
    }


def test_perfil_una_cabecera_sin_datos_del_jugador_no_es_un_perfil(lector) -> None:
    with pytest.raises(ValueError, match="perfil no reconocido"):
        lector.leer_perfil(perfil(cabecera=cabecera_perfil(con_microdatos=False), datos="", posiciones=""))


def test_perfil_un_rotulo_desconocido_del_bloque_de_datos_queda_a_la_vista(lector) -> None:
    con_extra = DATOS_PERFIL[: -len("</div>")] + dato("Cedido por:", "Club Falso") + "</div>"
    assert lector.leer_perfil(perfil(datos=con_extra))["rotulos_sin_leer"] == ["Cedido por"]
    assert lector.leer_perfil(perfil())["rotulos_sin_leer"] == []   # los rótulos que se leen o se sabe que no hacen falta no aparecen


def test_perfil_un_rotulo_renombrado_deja_el_campo_en_none_y_lo_avisa(lector) -> None:
    renombrado = DATOS_PERFIL.replace(">Pie:</span>", ">Pie preferido:</span>")
    leido = lector.leer_perfil(perfil(datos=renombrado))
    assert leido["pie"] is None and leido["rotulos_sin_leer"] == ["Pie preferido"]


def test_perfil_un_rotulo_desconocido_de_las_posiciones_queda_a_la_vista(lector) -> None:
    con_tercera = POSICIONES_PERFIL.replace(
        '<dd class="detail-position__position">Mediapunta Falsa</dd></dl>',
        '<dd class="detail-position__position">Mediapunta Falsa</dd><dt class="detail-position__title">Posición terciaria:</dt><dd class="detail-position__position">Portero Falso</dd></dl>',
    )
    assert con_tercera != POSICIONES_PERFIL
    leido = lector.leer_perfil(perfil(posiciones=con_tercera))
    assert leido["posicion_principal"] == "Delantero Falso" and leido["posiciones_secundarias"] == ["Extremo Falso", "Mediapunta Falsa"]
    assert leido["rotulos_sin_leer"] == ["Posición terciaria"]


def test_perfil_sin_valor_de_mercado_o_con_guion(lector) -> None:
    sin_caja = cabecera_perfil().replace('<a class="data-header__market-value-wrapper" href="/jugador-uno/marktwertverlauf/spieler/111">', "<a>")
    assert lector.leer_perfil(perfil(cabecera=sin_caja))["valor_eur"] is None
    con_guion = lector.leer_perfil(perfil(cabecera=cabecera_perfil(valor="-")))
    assert con_guion["valor_eur"] is None and con_guion["valor_fecha"] is None


def test_perfil_valor_en_millones(lector) -> None:
    cabecera = cabecera_perfil(valor='1,37 <span class="waehrung">M€</span> <p class="data-header__last-update">Última revisión: 01/02/2031</p>')
    resultado = lector.leer_perfil(perfil(cabecera=cabecera))
    assert resultado["valor_eur"] == 1_370_000 and resultado["valor_fecha"] == "2031-02-01"


def test_perfil_sin_enlace_canonico_toma_el_id_de_la_marca_de_seguimiento(lector) -> None:
    assert lector.leer_perfil(perfil(canonico=None))["jugador_id"] == 111


def test_perfil_el_nombre_no_lleva_el_dorsal(lector) -> None:
    assert lector.leer_perfil(perfil())["nombre"] == "Jugador Uno"


def test_perfil_una_sola_posicion_secundaria_o_ninguna(lector) -> None:
    una = POSICIONES_PERFIL.replace('<dd class="detail-position__position">Mediapunta Falsa</dd>', "")
    assert lector.leer_perfil(perfil(posiciones=una))["posiciones_secundarias"] == ["Extremo Falso"]
    ninguna = (
        '<div class="detail-position"><div class="detail-position__box"><dt class="detail-position__title">Posición principal :</dt>'
        '<dd class="detail-position__position">Portero Falso</dd></div></div>'
    )
    leido = lector.leer_perfil(perfil(posiciones=ninguna))
    assert leido["posicion_principal"] == "Portero Falso" and leido["posiciones_secundarias"] == []


@pytest.mark.parametrize(("viejo", "nuevo", "mensaje"), [
    ("1,99 m", "199 cm", "altura"), ("17/08/1993 (38)", "17 de agosto", "nacimiento"), ("31/12/2032", "2032", "fecha"),
])
def test_perfil_un_formato_desconocido_falla(lector, viejo, nuevo, mensaje) -> None:
    with pytest.raises(ValueError, match=mensaje):
        lector.leer_perfil(perfil().replace(viejo, nuevo))


def test_perfil_valor_desconocido_falla(lector) -> None:
    with pytest.raises(ValueError, match="valor"):
        lector.leer_perfil(perfil(cabecera=cabecera_perfil(valor="318 <span>mil USD</span>")))


# --- traspasos --------------------------------------------------------------------------------------------------------------------------------------------------------------------

def movimiento(
    jugador_id: int, nombre: str, posicion: str, edad: str, banderas: tuple[str, ...], club: str | None, club_id: int, coste: str, *, club_sin_enlace: str | None = None,
) -> str:
    if club_sin_enlace is None:
        celda_club = (
            f'<table class="inline-table"><tbody><tr><td rowspan="2"><a href="/club-x/startseite/verein/{club_id}" title="{club}"><img alt="{club}" class="tiny_wappen" src="e.png"/></a> </td>'
            f'<td class="hauptlink"><a href="/club-x/startseite/verein/{club_id}" title="{club}">Abrev.</a> </td></tr><tr><td>{bandera("País Uno")} <a href="/liga/transfers/wettbewerb/ZZ01/saison_id/2030" '
            f'title="Liga Falsa">Liga Falsa</a> </td></tr></tbody></table>'
        )
    else:
        celda_club = f'<table class="inline-table"><tbody><tr><td class="hauptlink">{club_sin_enlace}</td></tr></tbody></table>'
    celda_coste = f'<a href="/jumplist/transfers/spieler/{jugador_id}/transfer_id/7">{coste}</a>' if coste else ""
    return (
        f'<tr class="odd"><td class="bg_Sturm"> </td><td class=""> <table class="inline-table"><tbody><tr><td rowspan="2"><img alt="{nombre}" class="bilderrahmen-fixed" src="f.png"/> </td>'
        f'<td class="hauptlink"><a href="/jugador-x/profil/spieler/{jugador_id}" title="{nombre}">{nombre}</a> </td></tr><tr><td>{posicion}</td></tr></tbody></table></td>'
        f'<td class="zentriert">{edad}</td><td class="zentriert">{"".join(bandera(pais) for pais in banderas)}</td><td>{celda_club}</td><td class="rechts hauptlink bg_blau_20">{celda_coste}</td></tr>'
    )


def tabla_traspasos(titulo: str, columna_club: str, *filas: str) -> str:
    return (
        f'<div class="box"><h2 class="content-box-headline">{titulo}</h2><table class="items"><thead><tr><th class="zentriert ma_pos"></th><th>Jugadores</th><th class="zentriert">Edad</th>'
        f'<th class="zentriert">Nac.</th><th>{columna_club}</th><th class="rechts">Coste</th></tr></thead><tbody>{"".join(filas)}</tbody>'
        f'<tfoot><tr><td class="rechts" colspan="6">Suma: 0 </td></tr><tr><td class="rechts" colspan="6">Edad media: 20,3 </td></tr></tfoot></table></div>'
    )


def traspasos(llegadas: tuple[str, ...], salidas: tuple[str, ...], *, canonico: str | None = "https://www.transfermarkt.es/club-falso/transfers/verein/444", salidas_primero: bool = False) -> str:
    altas, bajas = tabla_traspasos("Altas", "Último club", *llegadas), tabla_traspasos("Bajas", "Nuevo club", *salidas)
    cuerpo = bajas + altas if salidas_primero else altas + bajas
    return pagina("Club Falso - Fichajes 30/31 | Transfermarkt", cuerpo, canonico=canonico, temporada="30/31")


ALTAS = (
    movimiento(111, "Jugador Uno", "Delantero Falso", "28", ("País Uno",), "Club Previo", 333, "Libre"),
    movimiento(222, "Jugador Dos", "Portero Falso", "31", ("País Dos", "País Tres"), "Club Lejano", 555, "261 mil €"),
    movimiento(333, "Jugador Tres", "Pivote Falso", "-", (), "Club Previo", 333, "Cesión"),
)
BAJAS = (
    movimiento(444, "Jugador Cuatro", "Lateral Falso", "22", ("País Uno",), "Club Nuevo", 666, "Fin de cesión 30/06/2031"),
    movimiento(555, "Jugador Cinco", "Defensa Falso", "25", ("País Uno",), "Club Nuevo", 666, "?"),
)


def test_traspasos_completo_separa_llegadas_y_salidas(lector) -> None:
    resultado = lector.leer_traspasos(traspasos(ALTAS, BAJAS))
    assert (resultado["club"], resultado["club_id"], resultado["temporada"]) == ("Club Falso", 444, "30/31")
    assert [m["jugador_id"] for m in resultado["llegadas"]] == [111, 222, 333]
    assert [m["jugador_id"] for m in resultado["salidas"]] == [444, 555]
    assert resultado["llegadas"][0] == {
        "jugador_id": 111, "nombre": "Jugador Uno", "edad": 28, "nacionalidades": ["País Uno"], "posicion": "Delantero Falso", "club_contraparte": "Club Previo", "club_contraparte_id": 333,
        "valor_eur": None, "importe_texto": "Libre",
    }


def test_traspasos_doble_nacionalidad_e_importe_en_euros(lector) -> None:
    segundo = lector.leer_traspasos(traspasos(ALTAS, BAJAS))["llegadas"][1]
    assert segundo["nacionalidades"] == ["País Dos", "País Tres"]
    assert segundo["valor_eur"] == 261_000 and segundo["importe_texto"] == "261 mil €"
    assert segundo["club_contraparte"] == "Club Lejano" and segundo["club_contraparte_id"] == 555


def test_traspasos_importes_sin_cifra_se_guardan_tal_cual(lector) -> None:
    resultado = lector.leer_traspasos(traspasos(ALTAS, BAJAS))
    assert [(m["importe_texto"], m["valor_eur"]) for m in resultado["llegadas"][::2]] == [("Libre", None), ("Cesión", None)]
    assert [(m["importe_texto"], m["valor_eur"]) for m in resultado["salidas"]] == [("Fin de cesión 30/06/2031", None), ("?", None)]


def test_traspasos_el_reparto_sale_del_rotulo_de_la_columna_y_no_del_orden(lector) -> None:
    resultado = lector.leer_traspasos(traspasos(ALTAS, BAJAS, salidas_primero=True))
    assert [m["jugador_id"] for m in resultado["llegadas"]] == [111, 222, 333]
    assert [m["jugador_id"] for m in resultado["salidas"]] == [444, 555]


def test_traspasos_campos_ausentes_son_none(lector) -> None:
    vacio = movimiento(666, "Jugador Seis", "", "-", (), None, 0, "", club_sin_enlace="")
    movimiento_leido = lector.leer_traspasos(traspasos((vacio,), ()))["llegadas"][0]
    assert movimiento_leido == {
        "jugador_id": 666, "nombre": "Jugador Seis", "edad": None, "nacionalidades": [], "posicion": None, "club_contraparte": None, "club_contraparte_id": None,
        "valor_eur": None, "importe_texto": None,
    }


def test_traspasos_contraparte_sin_enlace_conserva_el_texto(lector) -> None:
    sin_club = movimiento(777, "Jugador Siete", "Portero Falso", "30", ("País Uno",), None, 0, "Libre", club_sin_enlace="Sin club")
    leido = lector.leer_traspasos(traspasos((sin_club,), ()))["llegadas"][0]
    assert leido["club_contraparte"] == "Sin club" and leido["club_contraparte_id"] is None


def test_traspasos_una_sola_tabla_deja_la_otra_vacia(lector) -> None:
    html = pagina("Club Falso - Fichajes 30/31 | Transfermarkt", tabla_traspasos("Bajas", "Nuevo club", *BAJAS), canonico="https://www.transfermarkt.es/club-falso/transfers/verein/444")
    resultado = lector.leer_traspasos(html)
    assert resultado["llegadas"] == [] and len(resultado["salidas"]) == 2


def test_traspasos_sin_ninguna_tabla_de_movimientos_falla(lector) -> None:
    with pytest.raises(ValueError, match="traspasos no reconocidos"):
        lector.leer_traspasos(pagina("Club Falso - Fichajes 30/31 | Transfermarkt", "", canonico="https://www.transfermarkt.es/club-falso/transfers/verein/444"))


@pytest.mark.parametrize("etiqueta", ["Jugadores", "Edad", "Nac.", "Coste"])
def test_traspasos_una_columna_renombrada_falla_y_dice_cual(lector, etiqueta) -> None:
    html = traspasos(ALTAS, BAJAS).replace(f">{etiqueta}</th>", ">Renombrada</th>")
    with pytest.raises(ValueError, match=f"^traspasos no reconocidos.*«{re.escape(etiqueta)}»"):
        lector.leer_traspasos(html)


@pytest.mark.parametrize("renombrada", ["Último club", "Nuevo club"])
def test_traspasos_una_tabla_sin_columna_de_club_falla_en_vez_de_quedar_vacia(lector, renombrada) -> None:
    html = traspasos(ALTAS, BAJAS).replace(f"<th>{renombrada}</th>", "<th>Renombrada</th>")
    with pytest.raises(ValueError, match="^traspasos no reconocidos.*«Último club» o «Nuevo club»"):
        lector.leer_traspasos(html)


def test_traspasos_una_tabla_con_las_dos_columnas_de_club_falla(lector) -> None:
    html = traspasos(ALTAS, BAJAS).replace("<th>Último club</th>", "<th>Último club</th><th>Nuevo club</th>")
    with pytest.raises(ValueError, match="una, y solo una"):
        lector.leer_traspasos(html)


def test_traspasos_un_jugador_repetido_en_la_misma_lista_falla_pero_en_las_dos_no(lector) -> None:
    uno = movimiento(111, "Jugador Uno", "Delantero Falso", "28", ("País Uno",), "Club Previo", 333, "Libre")
    otro = movimiento(222, "Jugador Dos", "Delantero Falso", "28", ("País Uno",), "Club Previo", 333, "Libre")
    with pytest.raises(ValueError, match="traspasos no reconocidos.*111.*dos veces"):
        lector.leer_traspasos(traspasos((uno, otro, uno), ()))
    with pytest.raises(ValueError, match="traspasos no reconocidos.*111.*dos veces"):
        lector.leer_traspasos(traspasos((), (uno, uno)))
    resultado = lector.leer_traspasos(traspasos((uno,), (uno,)))   # llegó y se fue: pasa en la muestra real
    assert [m["jugador_id"] for m in resultado["llegadas"]] == [111] and [m["jugador_id"] for m in resultado["salidas"]] == [111]


def test_traspasos_un_jugador_con_dos_filas_distintas_en_la_misma_lista_se_acepta(lector) -> None:
    primera = movimiento(111, "Jugador Uno", "Delantero Falso", "28", ("País Uno",), "Club Previo", 333, "Cesión")
    otro_club = movimiento(111, "Jugador Uno", "Delantero Falso", "28", ("País Uno",), "Club Lejano", 555, "Cesión")
    otro_importe = movimiento(111, "Jugador Uno", "Delantero Falso", "28", ("País Uno",), "Club Previo", 333, "Libre")
    resultado = lector.leer_traspasos(traspasos((primera, otro_club, otro_importe), (primera, otro_club)))
    assert [(m["jugador_id"], m["club_contraparte"], m["importe_texto"]) for m in resultado["llegadas"]] == [(111, "Club Previo", "Cesión"), (111, "Club Lejano", "Cesión"), (111, "Club Previo", "Libre")]
    assert len(resultado["salidas"]) == 2


AVISO = '<tr class="odd"><td class="hauptlink" colspan="6">Sin movimientos registrados</td></tr>'


def test_traspasos_una_tabla_reconocida_con_una_fila_de_aviso_da_lista_vacia(lector) -> None:
    resultado = lector.leer_traspasos(traspasos((AVISO,), BAJAS))
    assert resultado["llegadas"] == [] and len(resultado["salidas"]) == 2
    assert lector.leer_traspasos(traspasos((AVISO,), (AVISO,)))["llegadas"] == []


def test_traspasos_una_fila_de_una_celda_que_no_ocupa_todo_el_ancho_sigue_fallando(lector) -> None:
    corta = AVISO.replace('colspan="6"', 'colspan="3"')
    with pytest.raises(ValueError, match="traspasos no reconocidos|estructura no reconocida"):
        lector.leer_traspasos(traspasos((corta,), BAJAS))


def test_la_fila_de_aviso_solo_se_salta_en_traspasos(lector) -> None:
    aviso_plantilla = AVISO.replace('colspan="6"', 'colspan="10"')
    with pytest.raises(ValueError, match="no reconocid"):
        lector.leer_plantilla(plantilla(aviso_plantilla))


def test_traspasos_la_misma_bandera_repetida_cuenta_una_vez(lector) -> None:
    repetido = movimiento(111, "Jugador Uno", "Delantero Falso", "28", ("País Uno", "País Dos", "País Uno"), "Club Previo", 333, "Libre")
    assert lector.leer_traspasos(traspasos((repetido,), ()))["llegadas"][0]["nacionalidades"] == ["País Uno", "País Dos"]


@pytest.mark.parametrize(("coste", "euros", "texto"), [("Cesión: 7,7 M€", 7_700_000, "Cesión: 7,7 M€"), ("261 mil €", 261_000, "261 mil €"), ("12 M€", 12_000_000, "12 M€")])
def test_traspasos_importe_en_euros_con_o_sin_palabras_delante(lector, coste, euros, texto) -> None:
    leido = lector.leer_traspasos(traspasos((movimiento(111, "Jugador Uno", "Delantero Falso", "28", ("País Uno",), "Club Previo", 333, coste),), ()))["llegadas"][0]
    assert leido["valor_eur"] == euros and leido["importe_texto"] == texto


@pytest.mark.parametrize("coste", ["1.200.000 €", "12 345 €", "mucho €", "1,2,3 M€"])
def test_traspasos_un_importe_con_otro_formato_falla_en_vez_de_devolver_otra_cifra(lector, coste) -> None:
    malo = movimiento(111, "Jugador Uno", "Delantero Falso", "28", ("País Uno",), "Club Previo", 333, coste)
    with pytest.raises(ValueError, match="importe no reconocido"):
        lector.leer_traspasos(traspasos((malo,), ()))


def test_traspasos_un_importe_desconocido_falla(lector) -> None:
    malo = movimiento(111, "Jugador Uno", "Portero Falso", "28", ("País Uno",), "Club Previo", 333, "mucho €")
    with pytest.raises(ValueError, match="importe"):
        lector.leer_traspasos(traspasos((malo,), ()))


def test_traspasos_una_fila_sin_enlace_al_jugador_falla(lector) -> None:
    sin_enlace = movimiento(111, "Jugador Uno", "Portero Falso", "28", ("País Uno",), "Club Previo", 333, "Libre").replace('<a href="/jugador-x/profil/spieler/111" title="Jugador Uno">', "<a>")
    with pytest.raises(ValueError, match="enlace"):
        lector.leer_traspasos(traspasos((sin_enlace,), ()))


# --- páginas de otro tipo ---------------------------------------------------------------------------------------------------------------------------------------------------------

PAGINAS = {
    "inicio": inicio(),
    "plantilla": plantilla(jugador()),
    "perfil": perfil(),
    "traspasos": traspasos(ALTAS, BAJAS),
}
LECTORES = {"inicio": "leer_inicio_liga", "plantilla": "leer_plantilla", "perfil": "leer_perfil", "traspasos": "leer_traspasos"}
OTRAS = {
    "desafio": "<html><head><title>Just a moment...</title></head><body><h1>Verificando que eres humano</h1><div id='challenge'></div></body></html>",
    "404": "<html><head><title>404</title></head><body><p>Página no encontrada</p></body></html>",
    "vacia": "",
}


PREFIJOS = {"inicio": "inicio de liga no reconocido", "plantilla": "plantilla no reconocida", "perfil": "perfil no reconocido", "traspasos": "traspasos no reconocidos"}


@pytest.mark.parametrize(("tipo", "otra"), [(tipo, otra) for tipo in LECTORES for otra in [*[t for t in PAGINAS if t != tipo], *OTRAS]])
def test_cada_lector_rechaza_las_paginas_de_otro_tipo(lector, tipo, otra) -> None:
    html = PAGINAS.get(otra) or OTRAS[otra]
    with pytest.raises(ValueError, match=f"^{PREFIJOS[tipo]}: "):   # el género va bien en cada tipo
        getattr(lector, LECTORES[tipo])(html)


ROTAS = {
    "inicio con una fila de otro ancho": ("leer_inicio_liga", inicio(clubes=(fila_club(111, "Club Falso", "30", "23,8", "7", "210 mil €", "6,30 M€").replace('<td class="rechts">210 mil €</td>', ""),))),
    "inicio con un club sin enlace": ("leer_inicio_liga", inicio().replace('href="/club-falso/startseite/verein/111/saison_id/2030"', 'href="#"')),
    "plantilla con una fila de otro ancho": ("leer_plantilla", plantilla(jugador().replace('<td class="zentriert">31/12/2032</td>', ""))),
    "plantilla con una fila sin enlace": ("leer_plantilla", plantilla(jugador()).replace('<a href="/jugador-uno/profil/spieler/111">', "<a>")),
    "traspasos con una fila de otro ancho": ("leer_traspasos", traspasos((ALTAS[0].replace('<td class="zentriert">28</td>', ""),), ())),
    "traspasos con una fila sin enlace": ("leer_traspasos", traspasos((ALTAS[0].replace('href="/jugador-x/profil/spieler/111"', 'href="#"'),), ())),
}


@pytest.mark.parametrize("caso", list(ROTAS))
def test_todos_los_errores_de_estructura_dicen_no_reconocid(lector, caso) -> None:
    nombre, html = ROTAS[caso]
    with pytest.raises(ValueError, match="no reconocid"):
        getattr(lector, nombre)(html)


@pytest.mark.parametrize("tipo", list(LECTORES))
def test_cada_lector_acepta_su_propio_tipo(lector, tipo) -> None:
    assert getattr(lector, LECTORES[tipo])(PAGINAS[tipo])


# --- sin red ----------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_el_modulo_no_importa_nada_de_red() -> None:
    prohibidos = {"requests", "httpx", "urllib", "urllib3", "socket", "http", "aiohttp"}
    arbol = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    importados = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            importados.update(alias.name.split(".")[0] for alias in nodo.names)
        elif isinstance(nodo, ast.ImportFrom) and nodo.module:
            importados.add(nodo.module.split(".")[0])
    assert importados, "el análisis no encontró ningún import: la prueba no estaría mirando nada"
    assert not importados & prohibidos
