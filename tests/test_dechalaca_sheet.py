from __future__ import annotations

from pathlib import Path

import pytest

from gronestats.scrapers.dechalaca.models import Match
from gronestats.scrapers.dechalaca.ficha_sheet import (
    extract_sheet_url,
    parse_ficha_sheet,
)

FIXTURES = Path(__file__).with_name("fixtures") / "dechalaca"
ARTICLE = FIXTURES / "ficha_alianza_boys.html"
SHEET = FIXTURES / "sheet_alianza_boys.html"

MATCH = Match(
    match_id="alianza-lima-b-boys-b",
    fase="fase-regional",
    url="https://dechalaca.com/fichas/liga3-2025-fase-regional/alianza-lima-b-boys-b",
    local="Alianza Lima B",
    visitante="Sport Boys B",
    goles_local=3,
    goles_visitante=0,
)


def _article() -> str:
    return ARTICLE.read_text(encoding="utf-8")


def _sheet() -> str:
    return SHEET.read_text(encoding="utf-8")


# --- extract_sheet_url -------------------------------------------------------

def test_extract_sheet_url_returns_pubhtml_spreadsheet() -> None:
    url = extract_sheet_url(_article())
    assert url is not None
    assert "docs.google.com/spreadsheets" in url
    assert "pubhtml" in url
    # el src decodificado no debe contener entidades HTML
    assert "&amp;" not in url


def test_extract_sheet_url_none_when_absent() -> None:
    assert extract_sheet_url("<html><body><iframe src='https://zeno.fm/x'></iframe></body></html>") is None


def test_extract_sheet_url_convierte_el_formato_antiguo_de_las_fichas_anteriores_a_2025_a_la_ruta_de_la_hoja() -> None:
    """Regresión: las fichas de 2020-2024 embeben `docs.google.com/spreadsheet/pub?key=` (sin «s»), que hoy sirve un visor con JavaScript y la hoja se pide a `pubhtml/sheet`."""
    legacy = "https://docs.google.com/spreadsheet/pub?key=1ujr-CsLOmfAA0T-Z3Yqe5pJimIw55vuUp-yWx6jeoPc"
    html = f"<html><body><iframe src='https://zeno.fm/player/x'></iframe><iframe src='{legacy}'></iframe></body></html>"

    assert extract_sheet_url(html) == "https://docs.google.com/spreadsheets/d/1ujr-CsLOmfAA0T-Z3Yqe5pJimIw55vuUp-yWx6jeoPc/pubhtml/sheet?headers=false&gid=0"


def test_extract_sheet_url_encuentra_la_clave_antigua_aunque_no_sea_el_primer_parametro() -> None:
    html = "<iframe src='https://docs.google.com/spreadsheet/pub?hl=es&amp;key=AbC-123_x&amp;output=html'></iframe>"

    assert extract_sheet_url(html) == "https://docs.google.com/spreadsheets/d/AbC-123_x/pubhtml/sheet?headers=false&gid=0"


# --- meta --------------------------------------------------------------------

def test_meta_arbitro_estadio_fecha_dts() -> None:
    data = parse_ficha_sheet(_sheet(), match=MATCH)
    meta = data["meta"]
    assert "Lecca" in (meta["arbitro"] or "")
    assert "Sotil" in (meta["estadio"] or "")
    assert "03/08/2025" in (meta["fecha"] or "")
    assert "Aparicio" in (meta["dt_local"] or "")
    assert "Vásquez" in (meta["dt_visitante"] or "")


# --- goals -------------------------------------------------------------------

def test_goals_exactly_three_all_local() -> None:
    data = parse_ficha_sheet(_sheet(), match=MATCH)
    goals = data["goals"]
    assert len(goals) == 3
    assert all(g["equipo"] == MATCH.local for g in goals)
    minutos = {g["minuto"] for g in goals}
    assert {75, 78, 92} <= minutos
    arrasco = [g for g in goals if "Arrasco" in g["jugador"]]
    assert len(arrasco) == 1
    assert arrasco[0]["minuto"] == 78


# --- lineups -----------------------------------------------------------------

def test_lineups_starters_counts_per_team() -> None:
    data = parse_ficha_sheet(_sheet(), match=MATCH)
    lineups = data["lineups"]
    for equipo in (MATCH.local, MATCH.visitante):
        starters = [p for p in lineups if p["equipo"] == equipo and p["es_titular"]]
        assert 10 <= len(starters) <= 11, f"{equipo}: {len(starters)} titulares"


def test_lineups_has_arrasco_and_int_dorsal() -> None:
    data = parse_ficha_sheet(_sheet(), match=MATCH)
    lineups = data["lineups"]
    arrasco = [p for p in lineups if "Arrasco" in p["jugador"] and p["equipo"] == MATCH.local]
    assert len(arrasco) == 1
    assert arrasco[0]["dorsal"] == 10
    assert arrasco[0]["es_titular"] is True
    assert any(isinstance(p["dorsal"], int) for p in lineups)


def test_lineups_nota_is_float_or_none() -> None:
    data = parse_ficha_sheet(_sheet(), match=MATCH)
    lineups = data["lineups"]
    for p in lineups:
        assert p["nota"] is None or isinstance(p["nota"], float)
    # al menos un jugador con nota numérica
    assert any(isinstance(p["nota"], float) for p in lineups)


def test_lineups_substitution_minutes_best_effort() -> None:
    data = parse_ficha_sheet(_sheet(), match=MATCH)
    lineups = data["lineups"]
    # Gallardo entra al 10' (suplente, Alianza)
    gallardo = [p for p in lineups if "Gallardo" in p["jugador"]]
    assert len(gallardo) == 1
    assert gallardo[0]["es_titular"] is False
    assert gallardo[0]["min_entra"] == 10
    # Paz sale al 87' (titular, Alianza)
    paz = [p for p in lineups if "Paz" in p["jugador"] and p["equipo"] == MATCH.local]
    assert len(paz) == 1
    assert paz[0]["es_titular"] is True
    assert paz[0]["min_sale"] == 87


# --- cards -------------------------------------------------------------------

def test_cards_has_red_and_yellows() -> None:
    data = parse_ficha_sheet(_sheet(), match=MATCH)
    cards = data["cards"]
    rojas = [c for c in cards if c["tipo"] == "roja"]
    assert len(rojas) >= 1
    # Contreras (Sport Boys B) tiene doble amarilla -> roja al 85
    contreras_roja = [c for c in rojas if "Contreras" in c["jugador"]]
    assert len(contreras_roja) == 1
    assert contreras_roja[0]["minuto"] == 85
    assert contreras_roja[0]["equipo"] == MATCH.visitante
    # Arrasco (Alianza) tiene amarilla al 78
    arrasco_am = [
        c for c in cards
        if "Arrasco" in c["jugador"] and c["tipo"] == "amarilla"
    ]
    assert len(arrasco_am) == 1
    assert arrasco_am[0]["minuto"] == 78
    assert arrasco_am[0]["equipo"] == MATCH.local


def test_cards_all_tipos_valid() -> None:
    data = parse_ficha_sheet(_sheet(), match=MATCH)
    for c in data["cards"]:
        assert c["tipo"] in ("amarilla", "roja")
        assert c["minuto"] is None or isinstance(c["minuto"], int)


# --- substitutions team-scoping (regression) ---------------------------------

def _row(cells: list[str]) -> str:
    return "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"


def _synthetic_same_surname_sheet() -> str:
    """Tabla mínima estilo Google Sheets con el MISMO nombre normalizado
    ("Pérez, Juan") como titular en AMBOS equipos, y un cambio que saca al
    "Pérez, Juan" SOLO por el lado VISITANTE (bloque derecho).

    Caso discriminante: con un único índice plano nombre->jugador
    (first-write-wins), "Pérez, Juan" resuelve SIEMPRE al del local (parseado
    primero), por lo que un cambio del visitante escribiría `min_sale` en el
    jugador del LOCAL (fuga entre equipos). El matching por equipo lo evita.

    Estructura reflejada del fixture real: primera celda = gutter de la fila;
    fila de cabecera de jugadores `# Jugadores 1A 2A TR Nota` (x2, local|visita);
    filas de jugador de 13 celdas (gutter + 6 local + 6 visita); cabecera de
    cambios `MIN Entra Sale` (x2) y filas de cambio de 7 celdas (gutter + 6).
    """
    rows = [
        # gutter + 6 local + 6 visita
        _row(["8", "#", "Jugadores", "1A", "2A", "TR", "Nota",
              "#", "Jugadores", "1A", "2A", "TR", "Nota"]),
        # Titular local: Pérez, Juan  ||  Titular visita: Pérez, Juan (mismo nombre)
        _row(["9", "10", "Pérez, Juan", "", "", "", "14",
              "7", "Pérez, Juan", "", "", "", "13"]),
        # Un suplente por lado (para que quien entra sea un banco válido)
        _row(["10", "18", "Gómez, Luis", "", "", "", "",
              "20", "Silva, Marco", "", "", "", ""]),
        # Cabecera de cambios: MIN Entra Sale (x2)
        _row(["30", "MIN", "Entra", "Sale", "MIN", "Entra", "Sale"]),
        # Cambio SOLO en el lado visitante (bloque derecho): entra Silva,
        # sale Pérez, Juan al 63'. El lado local no registra ningún cambio.
        _row(["31", "-", "-", "-", "63", "Silva, Marco", "Pérez, Juan"]),
    ]
    return "<html><body><table>" + "".join(rows) + "</table></body></html>"


def test_substitutions_are_team_scoped_no_cross_team_leakage() -> None:
    match = Match(
        match_id="synthetic-same-surname",
        fase="fase-regional",
        url="https://example.test/synthetic",
        local="Equipo Local",
        visitante="Equipo Visita",
        goles_local=0,
        goles_visitante=0,
    )
    data = parse_ficha_sheet(_synthetic_same_surname_sheet(), match=match)
    lineups = data["lineups"]

    perez_local = [
        p for p in lineups
        if p["jugador"] == "Pérez, Juan" and p["equipo"] == match.local
    ]
    perez_visita = [
        p for p in lineups
        if p["jugador"] == "Pérez, Juan" and p["equipo"] == match.visitante
    ]
    assert len(perez_local) == 1
    assert len(perez_visita) == 1

    # El cambio del lado visitante afecta SOLO al Pérez del visitante.
    assert perez_visita[0]["min_sale"] == 63
    # El Pérez del LOCAL NO debe ser tocado (sin fuga entre equipos).
    # Con el índice plano buggeado este valor sería 63 (colisión).
    assert perez_local[0]["min_sale"] is None


def test_los_goleadores_no_se_leen_como_suplentes_en_la_final_con_9_titulares() -> None:
    """Regresión: la tabla de goles seguía a la de cambios y marcaba como suplentes a quienes anotaron."""
    sheet = (FIXTURES / "sheet_final_u_b_juventus.html").read_text(encoding="utf-8")
    match = Match(
        match_id="final-universitario-b-2-juventus-huamachuco-1",
        fase="fase-final",
        url="",
        local="Universitario B",
        visitante="Juventus Huamachuco",
        goles_local=2,
        goles_visitante=1,
    )

    lineups = parse_ficha_sheet(sheet, match=match)["lineups"]

    for team in (match.local, match.visitante):
        assert sum(1 for p in lineups if p["equipo"] == team and p["es_titular"]) == 11
    urtecho = next(p for p in lineups if p["jugador"] == "Urtecho, Eduardo")
    assert urtecho["es_titular"] and urtecho["min_entra"] is None and urtecho["min_sale"] == 81
    osorio = next(p for p in lineups if p["jugador"] == "Osorio, Sebastián")
    assert not osorio["es_titular"] and osorio["min_entra"] == 46


def test_una_errata_en_la_tabla_de_cambios_se_asocia_por_parecido_y_queda_anotada() -> None:
    """Regresión: `Sotelo, Ghian Lucc/a` (hoja) no encontraba a `Sotelo, Ghian Lucca` (alineación) y el cambio se perdía."""
    sheet = (FIXTURES / "sheet_usd_u_b_errata.html").read_text(encoding="utf-8")
    match = Match(match_id="union-santo-domingo-universitario-b", fase="fase-regional", url="", local="Unión Santo Domingo", visitante="Universitario B", goles_local=0, goles_visitante=0)

    result = parse_ficha_sheet(sheet, match=match)

    sotelo = next(p for p in result["lineups"] if p["jugador"] == "Sotelo, Ghian Lucca")
    assert sotelo["min_sale"] is not None
    assert any("Lucc/a" in n and "por parecido" in n for n in result["notes"])
    for team in (match.local, match.visitante):
        propios = [p for p in result["lineups"] if p["equipo"] == team]
        assert sum(p["min_entra"] is not None for p in propios) == sum(p["min_sale"] is not None for p in propios)


def test_la_leyenda_que_sigue_a_los_cambios_en_un_partido_sin_goles_no_se_lee_como_cambio() -> None:
    """Regresión: «Capitán», «MIN» y «Tarjeta amarilla» llegaban a la búsqueda de jugadores como si fueran nombres."""
    from gronestats.scrapers.dechalaca.ficha_sheet import _apply_substitutions

    rows = [
        ["MIN", "Entra", "Sale", "MIN", "Entra", "Sale"],
        ["46", "Osorio, Sebastián", "Cabanillas, Fabián", "-", "-", "-"],
        ["", "Capitán", "", "La figura", "MIN", "Tarjeta amarilla", "MIN", "Tarjeta roja"],
    ]
    lineups = [
        {"equipo": "L", "jugador": "Osorio, Sebastián", "es_titular": True, "min_entra": None, "min_sale": None},
        {"equipo": "L", "jugador": "Cabanillas, Fabián", "es_titular": True, "min_entra": None, "min_sale": None},
    ]
    match = Match(match_id="x", fase="f", url="", local="L", visitante="V", goles_local=0, goles_visitante=0)

    notes = _apply_substitutions(rows, lineups, match)

    assert notes == []
    assert lineups[0]["min_entra"] == 46 and lineups[1]["min_sale"] == 46


def test_un_autogol_se_marca_y_queda_acreditado_al_equipo_beneficiado() -> None:
    """La hoja lista el autogol en el bloque del equipo al que se le acredita, con «Autogol» en la columna Tipo."""
    rows = [
        _row(["40", "MIN", "Anotador", "Cuerpo", "Tipo", "MIN", "Anotador", "Cuerpo", "Tipo"]),
        _row(["41", "35", "Ortiz, Marcos", "Izquierda", "Autogol", "7", "Contreras, Manuel", "Cabeza", "Jugada"]),
        _row(["42", "48", "Gironda, Ángelo", "Derecha", "Jugada", "-", "-", "-", "-"]),
    ]
    sheet = "<html><body><table>" + "".join(rows) + "</table></body></html>"
    match = Match(match_id="x", fase="f", url="", local="Alianza Lima B", visitante="Huaral", goles_local=2, goles_visitante=1)

    goals = parse_ficha_sheet(sheet, match=match)["goals"]

    assert goals == [
        {"equipo": "Alianza Lima B", "jugador": "Ortiz, Marcos", "minuto": 35, "es_autogol": True},
        {"equipo": "Huaral", "jugador": "Contreras, Manuel", "minuto": 7, "es_autogol": False},
        {"equipo": "Alianza Lima B", "jugador": "Gironda, Ángelo", "minuto": 48, "es_autogol": False},
    ]


def _jugador(name: str, *, titular: bool) -> dict:
    return {"equipo": "L", "jugador": name, "es_titular": titular, "min_entra": None, "min_sale": None}


def _aplicar_cambio(lineups: list[dict], *, entra: str, sale: str) -> list[str]:
    """Aplica un único cambio al minuto 90 del local (`L`) y devuelve las notas del parser."""
    from gronestats.scrapers.dechalaca.ficha_sheet import _apply_substitutions

    rows = [["MIN", "Entra", "Sale", "MIN", "Entra", "Sale"], ["90", entra, sale, "-", "-", "-"]]
    match = Match(match_id="x", fase="f", url="", local="L", visitante="V", goles_local=0, goles_visitante=0)
    return _apply_substitutions(rows, lineups, match)


def test_un_nombre_de_pila_distinto_en_la_tabla_de_cambios_se_asocia_por_apellido_unico_y_queda_anotado() -> None:
    """Regresión: `Mejía, Hiroshi` (cambios) y `Mejía, Yamil` (alineación) son la misma persona y el cambio se perdía."""
    lineups = [_jugador("Mejía, Yamil", titular=True), _jugador("Sifuentes, José", titular=False)]

    notes = _aplicar_cambio(lineups, entra="Sifuentes, José", sale="Mejía, Hiroshi")

    assert lineups[0]["min_sale"] == 90 and lineups[1]["min_entra"] == 90
    assert len(notes) == 1 and "Hiroshi" in notes[0] and "Yamil" in notes[0] and "por apellido" in notes[0]


def test_el_respaldo_por_apellido_no_convierte_a_un_titular_en_el_que_entra() -> None:
    """Quien entra no puede ser un titular: `Guzmán, Piero` no está en la alineación y `Guzmán, Rafael` juega desde el inicio."""
    lineups = [_jugador("Guzmán, Rafael", titular=True), _jugador("Sifuentes, José", titular=True)]

    notes = _aplicar_cambio(lineups, entra="Guzmán, Piero", sale="Sifuentes, José")

    assert lineups[0]["es_titular"] is True and lineups[0]["min_entra"] is None
    assert any("Guzmán, Piero" in n and "no está en la alineación" in n for n in notes)


def test_con_dos_jugadores_del_mismo_apellido_no_se_adivina_a_cual_se_refiere_el_cambio() -> None:
    lineups = [_jugador("Guzmán, Rafael", titular=True), _jugador("Guzmán, Piero", titular=True), _jugador("Sifuentes, José", titular=False)]

    notes = _aplicar_cambio(lineups, entra="Sifuentes, José", sale="Guzmán, Luis")

    assert lineups[0]["min_sale"] is None and lineups[1]["min_sale"] is None
    assert any("Guzmán, Luis" in n and "no está en la alineación" in n for n in notes)


def test_una_tabla_sin_columna_de_numeros_de_fila_se_parsea_con_row_headers_false() -> None:
    """La ruta `pubhtml/sheet?headers=false` (fichas anteriores a 2025) no trae la columna con el número de fila."""
    rows = [
        _row(["MIN", "Anotador", "Cuerpo", "Tipo", "MIN", "Anotador", "Cuerpo", "Tipo"]),
        _row(["35", "Ortiz, Marcos", "Izquierda", "Autogol", "7", "Contreras, Manuel", "Cabeza", "Jugada"]),
    ]
    sheet = "<table>" + "".join(rows) + "</table>"
    match = Match(match_id="x", fase="f", url="", local="Alianza Lima B", visitante="Huaral", goles_local=1, goles_visitante=1)

    goals = parse_ficha_sheet(sheet, match=match, row_headers=False)["goals"]

    assert [(g["equipo"], g["jugador"], g["minuto"]) for g in goals] == [("Alianza Lima B", "Ortiz, Marcos", 35), ("Huaral", "Contreras, Manuel", 7)]


def test_se_detecta_si_la_tabla_trae_la_columna_de_numeros_de_fila() -> None:
    from gronestats.scrapers.dechalaca.ficha_sheet import has_row_headers

    assert has_row_headers(_sheet()) is True                                   # hoja publicada de 2025: cada fila empieza con su número
    assert has_row_headers("<table><tr><td>MIN</td><td>Entra</td></tr></table>") is False


def test_una_url_de_hoja_con_saltos_de_linea_dentro_de_la_clave_se_limpia() -> None:
    """Regresión: la ficha asa-fc-ad-tahuishco trae `…JlU` + dos saltos de línea + `/pubhtml…` y Google respondía 404."""
    cortada = "https://docs.google.com/spreadsheets/d/e/2PACX-1vQsbSk" + chr(10) + chr(10) + "/pubhtml?widget=false&headers=false"
    html = '<html><body><iframe src="' + cortada + '"></iframe></body></html>'

    assert extract_sheet_url(html) == "https://docs.google.com/spreadsheets/d/e/2PACX-1vQsbSk/pubhtml?widget=false&headers=false"


def _tabla_de_goles(*filas: list[str]) -> str:
    cabecera = _row(["40", "MIN", "Anotador", "Cuerpo", "Tipo", "MIN", "Anotador", "Cuerpo", "Tipo"])
    return "<html><body><table>" + cabecera + "".join(_row(f) for f in filas) + "</table></body></html>"


def _partido_goles() -> Match:
    return Match(match_id="x", fase="f", url="", local="Juventud Cautivo", visitante="Stein", goles_local=2, goles_visitante=1)


def test_un_gol_sin_minuto_en_la_hoja_sigue_siendo_un_gol() -> None:
    """Regresión: Juventud Cautivo 7-1 Stein listaba sus 8 goles con la celda de minuto vacía y el parser los descartaba."""
    sheet = _tabla_de_goles(
        ["41", "", "Sosa, Derbi", "Cabeza", "Jugada", "", "Navarro, Gino", "Derecha", "Penal"],
        ["42", "", "Arellano, Erick", "Izquierda", "Jugada", "", "", "", ""],
    )

    goals = parse_ficha_sheet(sheet, match=_partido_goles())["goals"]

    assert [(g["equipo"], g["jugador"], g["minuto"]) for g in goals] == [
        ("Juventud Cautivo", "Sosa, Derbi", None), ("Stein", "Navarro, Gino", None), ("Juventud Cautivo", "Arellano, Erick", None),
    ]


def test_una_fila_de_goles_con_celdas_vacias_de_mas_no_pierde_el_gol_ni_corta_la_lista() -> None:
    """Regresión: en Cienciano 1-2 Cusco y UTC 2-6 Melgar una fila de goles llega con 10 celdas (dos vacías de más entre los bloques): el gol de la visita se leía vacío
    y, como la fila parecía sin goles, se descartaba la lista entera desde ahí (en el 2-6 faltaban dos goles)."""
    sheet = _tabla_de_goles(
        ["39", "71", "Hohberg, Alejandro", "Derecha", "Jugada", "37", "Tévez, Juan Manuel", "Izquierda", "Jugada"],
        ["40", "", "", "", "", "", "", "43", "Tévez, Juan Manuel", "Derecha", "Jugada"],
        ["41", "", "", "", "", "85", "Colitto, Lucas", "Derecha", "Jugada"],
    )
    match = Match(match_id="x", fase="f", url="", local="Cienciano", visitante="Cusco", goles_local=1, goles_visitante=3)

    goals = parse_ficha_sheet(sheet, match=match)["goals"]

    assert [(g["equipo"], g["jugador"], g["minuto"]) for g in goals] == [
        ("Cienciano", "Hohberg, Alejandro", 71), ("Cusco", "Tévez, Juan Manuel", 37), ("Cusco", "Tévez, Juan Manuel", 43), ("Cusco", "Colitto, Lucas", 85),
    ]


def test_la_leyenda_que_sigue_a_los_goles_no_se_lee_como_gol_aunque_traiga_un_numero_suelto() -> None:
    """Regresión: en Alianza Lima B - Amazon Callao la fila «3 | Capitán | | La figura» se contaba como un segundo gol."""
    sheet = _tabla_de_goles(
        ["41", "3", "Muñoz, Mathias", "Derecha", "Jugada", "", "", "", ""],
        ["42", "3", "Capitán", "", "La figura", "MIN", "Tarjeta amarilla", "MIN", "Tarjeta roja"],
        ["43", "20 Genial / 19 Excelente / 18-17 Muy bien", "", "", "", "", "", "", ""],
    )

    goals = parse_ficha_sheet(sheet, match=_partido_goles())["goals"]

    assert [g["jugador"] for g in goals] == ["Muñoz, Mathias"]


def _hoja_con_alineaciones_y_goles(goles: list[list[str]]) -> str:
    filas = [
        _row(["8", "#", "Jugadores", "1A", "2A", "TR", "Nota", "#", "Jugadores", "1A", "2A", "TR", "Nota"]),
        _row(["9", "9", "Herrera, Reiser", "", "", "", "", "7", "Velásquez, Kevin", "", "", "", ""]),
        _row(["10", "5", "Bravo, Aldair", "", "", "", "", "3", "Medina, Andrés", "", "", "", ""]),
        _row(["11", "6", "Medina, Wildens", "", "", "", "", "4", "Medina, Wildems", "", "", "", ""]),
        _row(["40", "MIN", "Anotador", "Cuerpo", "Tipo", "MIN", "Anotador", "Cuerpo", "Tipo"]),
    ] + [_row(g) for g in goles]
    return "<html><body><table>" + "".join(filas) + "</table></body></html>"


def test_un_goleador_con_errata_se_asocia_por_parecido_a_la_alineacion_de_su_equipo_y_queda_anotado() -> None:
    """Regresión: `Herrrera, Reiser` (gol) y `Herrera, Reiser` (alineación) eran dos personas y el gol salía como error."""
    match = Match(match_id="x", fase="f", url="", local="AD Tahuishco", visitante="Ucayali FC", goles_local=1, goles_visitante=0)
    sheet = _hoja_con_alineaciones_y_goles([["41", "25", "Herrrera, Reiser", "Derecha", "Jugada", "", "", "", ""]])

    result = parse_ficha_sheet(sheet, match=match)

    assert result["goals"][0]["jugador"] == "Herrera, Reiser"
    assert any("Herrrera, Reiser" in n and "Herrera, Reiser" in n and "por parecido" in n for n in result["notes"])


def test_un_autogol_con_errata_se_busca_en_la_alineacion_del_club_rival() -> None:
    match = Match(match_id="x", fase="f", url="", local="AD Tahuishco", visitante="Ucayali FC", goles_local=1, goles_visitante=0)
    sheet = _hoja_con_alineaciones_y_goles([["41", "25", "Velasquez, Kevinn", "Derecha", "Autogol", "", "", "", ""]])   # lo metió un jugador del visitante

    goal = parse_ficha_sheet(sheet, match=match)["goals"][0]

    assert goal["equipo"] == "AD Tahuishco" and goal["es_autogol"] is True and goal["jugador"] == "Velásquez, Kevin"


def test_un_goleador_ambiguo_o_sin_parecido_no_se_reescribe() -> None:
    """Dos jugadores del mismo equipo a una letra del goleador (`Wildens` y `Wildans` frente a `Wildins`): no se adivina."""
    match = Match(match_id="x", fase="f", url="", local="AD Tahuishco", visitante="Ucayali FC", goles_local=2, goles_visitante=0)
    filas = [
        _row(["8", "#", "Jugadores", "1A", "2A", "TR", "Nota", "#", "Jugadores", "1A", "2A", "TR", "Nota"]),
        _row(["9", "6", "Medina, Wildens", "", "", "", "", "7", "Soto, Ana", "", "", "", ""]),
        _row(["10", "8", "Medina, Wildans", "", "", "", "", "3", "Ruiz, Leo", "", "", "", ""]),
        _row(["40", "MIN", "Anotador", "Cuerpo", "Tipo", "MIN", "Anotador", "Cuerpo", "Tipo"]),
        _row(["41", "25", "Medina, Wildins", "Derecha", "Jugada", "", "", "", ""]),      # a una letra de dos
        _row(["42", "30", "Pérez, Roberto", "Derecha", "Jugada", "", "", "", ""]),       # no se parece a nadie
    ]
    sheet = "<html><body><table>" + "".join(filas) + "</table></body></html>"

    result = parse_ficha_sheet(sheet, match=match)

    assert [g["jugador"] for g in result["goals"]] == ["Medina, Wildins", "Pérez, Roberto"]
    assert not any("gol de" in n for n in result["notes"])


def _hoja_con_jugadores(locales: list[str], visitantes: list[str], goles: list[list[str]]) -> str:
    filas = [_row(["8", "#", "Jugadores", "1A", "2A", "TR", "Nota", "#", "Jugadores", "1A", "2A", "TR", "Nota"])]
    for i, (local, visita) in enumerate(zip(locales, visitantes), start=1):
        filas.append(_row([str(8 + i), str(i), local, "", "", "", "", str(i), visita, "", "", "", ""]))
    filas.append(_row(["40", "MIN", "Anotador", "Cuerpo", "Tipo", "MIN", "Anotador", "Cuerpo", "Tipo"]))
    return "<html><body><table>" + "".join(filas) + "".join(_row(g) for g in goles) + "</table></body></html>"


def _goleador_local(nombre: str) -> list[list[str]]:
    return [["41", "25", nombre, "Derecha", "Jugada", "", "", "", ""]]


def _tahuishco(goles_local: int = 1) -> Match:
    return Match(match_id="x", fase="f", url="", local="AD Tahuishco", visitante="Ucayali FC", goles_local=goles_local, goles_visitante=0)


def test_un_goleador_con_mas_nombres_de_pila_que_la_alineacion_se_asocia_al_jugador_de_su_equipo() -> None:
    """Binacional 2020: el gol de `Rodríguez, Marco Aldair` y la alineación con `Rodríguez, Aldair` eran dos personas y el gol salía como error."""
    sheet = _hoja_con_jugadores(["Rodríguez, Aldair", "Bravo, Luis"], ["Soto, Ana", "Ruiz, Leo"], _goleador_local("Rodríguez, Marco Aldair"))

    result = parse_ficha_sheet(sheet, match=_tahuishco())

    assert result["goals"][0]["jugador"] == "Rodríguez, Aldair"
    assert any("Rodríguez, Marco Aldair" in n and "Rodríguez, Aldair" in n and "se asoció" in n for n in result["notes"])


def test_un_goleador_con_menos_nombres_de_pila_que_la_alineacion_se_asocia_al_jugador_de_su_equipo() -> None:
    sheet = _hoja_con_jugadores(["Cuero, José Adalberto", "Bravo, Luis"], ["Soto, Ana", "Ruiz, Leo"], _goleador_local("Cuero, José"))

    assert parse_ficha_sheet(sheet, match=_tahuishco())["goals"][0]["jugador"] == "Cuero, José Adalberto"


def test_un_goleador_que_cabe_en_dos_jugadores_del_equipo_no_se_reescribe() -> None:
    sheet = _hoja_con_jugadores(["García, Luis Miguel", "García, Luis Alberto"], ["Soto, Ana", "Ruiz, Leo"], _goleador_local("García, Luis"))

    result = parse_ficha_sheet(sheet, match=_tahuishco())

    assert result["goals"][0]["jugador"] == "García, Luis" and not any("gol de" in n for n in result["notes"])


def test_un_goleador_con_otro_nombre_de_pila_no_se_asocia_al_del_mismo_apellido() -> None:
    sheet = _hoja_con_jugadores(["Rojas, Fabio", "Bravo, Luis"], ["Soto, Ana", "Ruiz, Leo"], _goleador_local("Rojas, Renato"))

    assert parse_ficha_sheet(sheet, match=_tahuishco())["goals"][0]["jugador"] == "Rojas, Renato"


def test_un_goleador_de_una_sola_palabra_no_se_asocia_a_nadie() -> None:
    sheet = _hoja_con_jugadores(["Gómez, Juan", "Bravo, Luis"], ["Soto, Ana", "Ruiz, Leo"], _goleador_local("Gómez"))

    assert parse_ficha_sheet(sheet, match=_tahuishco())["goals"][0]["jugador"] == "Gómez"


def test_un_goleador_con_las_letras_del_nombre_de_pila_cambiadas_de_lugar_se_asocia_al_unico_del_apellido() -> None:
    """Universitario 2021: `Valera. Áxel` en la hoja de goles y `Valera, Álex` en la alineación."""
    sheet = _hoja_con_jugadores(["Valera, Álex", "Urruti, Luis"], ["Soto, Ana", "Ruiz, Leo"], _goleador_local("Valera. Áxel"))

    result = parse_ficha_sheet(sheet, match=_tahuishco())

    assert result["goals"][0]["jugador"] == "Valera, Álex" and any("Valera. Áxel" in n and "Valera, Álex" in n for n in result["notes"])


def test_un_goleador_con_otro_nombre_de_pila_que_no_comparte_todas_las_letras_no_se_asocia() -> None:
    sheet = _hoja_con_jugadores(["Pérez, Josué", "Bravo, Luis"], ["Soto, Ana", "Ruiz, Leo"], _goleador_local("Pérez, Jesús"))

    assert parse_ficha_sheet(sheet, match=_tahuishco())["goals"][0]["jugador"] == "Pérez, Jesús"


def test_el_autogol_con_el_nombre_incompleto_se_busca_en_la_alineacion_del_rival() -> None:
    sheet = _hoja_con_jugadores(["Bravo, Luis", "Bravo, Pedro"], ["Medina, Andrés Felipe", "Ruiz, Leo"], [["41", "25", "Medina, Andrés", "Derecha", "Autogol", "", "", "", ""]])

    goal = parse_ficha_sheet(sheet, match=_tahuishco())["goals"][0]

    assert goal["equipo"] == "AD Tahuishco" and goal["es_autogol"] is True and goal["jugador"] == "Medina, Andrés Felipe"


def test_la_hoja_corrige_un_autogol_sin_marcar_y_lo_anota() -> None:
    """Stein 2022: `Quina, Nelinho` (de Universitario) figuraba como gol de Stein sin la marca de autogol, y el marcador 1-0 solo cuadra así."""
    sheet = _hoja_con_jugadores(["Bravo, Luis", "Ruiz, Leo"], ["Quina, Nelinho", "Soto, Ana"], _goleador_local("Quina, Nelinho"))

    result = parse_ficha_sheet(sheet, match=_tahuishco())

    assert result["goals"][0]["es_autogol"] is True and result["goals"][0]["equipo"] == "AD Tahuishco"
    assert any("Quina, Nelinho" in n and "autogol" in n for n in result["notes"])


# --- hojas que no son del partido (el sitio enlaza a veces la hoja de otro) ---------------------------------------------------------------

def _hoja(titulo: str, cuerpo: str) -> str:
    return f"<html><head><title>{titulo}</title></head><body><table><tr><td>{cuerpo}</td></tr></table></body></html>"


def test_hoja_de_otra_competicion_se_detecta_por_el_titulo():
    from gronestats.scrapers.dechalaca.ficha_sheet import foreign_sheet_reason

    html = _hoja("Liga2 2026 / Fase Regional / Grupo 1 - Fecha 15 / Ficha Alianza Lima B - Sport Boys B - Google Drive", "Alianza Lima B Sport Boys B")
    assert foreign_sheet_reason(html, match=MATCH, competition=(3, 2025)) == "la hoja es de Liga 2 2026"
    assert foreign_sheet_reason(html, match=MATCH, competition=None) is None   # sin competición conocida solo cuenta el contenido


def test_hoja_que_no_nombra_a_ningun_club_es_ajena():
    from gronestats.scrapers.dechalaca.ficha_sheet import foreign_sheet_reason

    html = _hoja("Liga3 2025 / Fase Regional / Ficha Cantolao - Pirata FC - Google Drive", "Academia Deportiva Cantolao Pirata FC")
    assert foreign_sheet_reason(html, match=MATCH, competition=(3, 2025)) == "no nombra a ninguno de los dos clubes"


def test_hoja_con_un_solo_club_reconocible_se_acepta():
    from gronestats.scrapers.dechalaca.ficha_sheet import foreign_sheet_reason

    html = _hoja("Liga3 2025 / Fase Regional / Ficha Alianza Lima B - Boys - Google Drive", "Alianza Lima B Boys")   # `Sport Boys B` escrito distinto
    assert foreign_sheet_reason(html, match=MATCH, competition=(3, 2025)) is None


def test_hoja_sin_titulo_de_competicion_se_juzga_por_su_contenido():
    from gronestats.scrapers.dechalaca.ficha_sheet import foreign_sheet_reason

    html = _hoja("Hoja de cálculo sin título - Google Drive", "Alianza Lima B Sport Boys B")
    assert foreign_sheet_reason(html, match=MATCH, competition=(3, 2025)) is None


def test_hoja_de_otra_competicion_que_tampoco_nombra_a_los_clubes_es_de_otro_partido():
    """Caso real: el índice de Liga 3 listaba Cristal B - Coopsol con la hoja de Cantolao - Pirata (Liga 2). El partido de Liga 3 existe; su hoja no."""
    from gronestats.scrapers.dechalaca.ficha_sheet import foreign_sheet_reason

    html = _hoja("Liga2 2026 / Fase Regional / Grupo 1 - Fecha 15 / Ficha Cantolao - Pirata FC - Google Drive", "Academia Deportiva Cantolao Pirata FC")
    assert foreign_sheet_reason(html, match=MATCH, competition=(3, 2025)) == "no nombra a ninguno de los dos clubes"


# --- definición de penales -----------------------------------------------------------------------------------------------------------------

MANNUCCI_COMERCIO = FIXTURES / "sheet_definiciones_mannucci_comercio_penales.html"   # copia de la hoja real de la vuelta del Repechaje de Liga 2 2026 (3-1 en penales)
ALIANZA_CRISTAL = FIXTURES / "sheet_final_alianza_lima_cristal_penales.html"         # copia de la hoja real de la final de Liga 1 2025 (4-5 en penales)
PARTIDO_MANNUCCI = Match(match_id="mannucci-comercio", fase="definiciones", url="u", local="Mannucci", visitante="Comercio", goles_local=2, goles_visitante=2)
PARTIDO_FINAL = Match(match_id="alianza-lima-34-cristal-35", fase="definiciones", url="u", local="Alianza Lima", visitante="Cristal", goles_local=3, goles_visitante=3)


def _cobro(orden: int, jugador: str, resultado: str) -> dict:
    return {"orden": orden, "jugador": jugador, "resultado": resultado}


def _convertidos(cobros: list[dict]) -> int:
    return sum(1 for c in cobros if c["resultado"] == "Convertido")


def test_la_hoja_de_una_tanda_trae_los_cobros_de_cada_equipo_y_omite_los_guiones() -> None:
    """Mannucci 3 - 1 Comercio: 4 cobros por lado y las filas 9 y 10 (`-`) son cobros que no se patearon."""
    penales = parse_ficha_sheet(MANNUCCI_COMERCIO.read_text(encoding="utf-8"), match=PARTIDO_MANNUCCI)["penales"]

    assert penales["local"] == [
        _cobro(1, "Aparicio, Koichi", "Convertido"), _cobro(3, "Murillo, Miguel Ángel", "Convertido"),
        _cobro(5, "Malpartida, Mauricio", "Convertido"), _cobro(7, "Acosta, Felipe", "Atajado"),
    ]
    assert penales["visitante"] == [
        _cobro(2, "Guerrero, Gino", "Convertido"), _cobro(4, "Peralta, Juan Martín", "Estrellado"),
        _cobro(6, "Álvarez, Emiliano", "Atajado"), _cobro(8, "Navea, Javier", "Atajado"),
    ]
    assert (_convertidos(penales["local"]), _convertidos(penales["visitante"])) == (3, 1)


def test_la_hoja_de_la_final_trae_cinco_cobros_por_lado_con_el_atajado_de_pena() -> None:
    """Alianza Lima 4 - 5 Cristal: Peña (el primero del local) fue atajado y los diez cobros tienen jugador."""
    penales = parse_ficha_sheet(ALIANZA_CRISTAL.read_text(encoding="utf-8"), match=PARTIDO_FINAL)["penales"]

    assert [(c["orden"], c["jugador"], c["resultado"]) for c in penales["local"]] == [
        (1, "Peña, Sergio", "Atajado"), (3, "Castillo, Eryc", "Convertido"), (5, "Trauco, Miguel", "Convertido"),
        (7, "Lavandeira, Pablo", "Convertido"), (9, "Barcos, Hernán", "Convertido"),
    ]
    assert [c["orden"] for c in penales["visitante"]] == [2, 4, 6, 8, 10]
    assert (_convertidos(penales["local"]), _convertidos(penales["visitante"])) == (4, 5)


def test_la_tanda_no_altera_lo_demas_que_lee_la_hoja() -> None:
    """La sección de penales cuelga después de los goles: los goles y las alineaciones siguen igual (2 goles de cada lado en la hoja de Mannucci)."""
    data = parse_ficha_sheet(MANNUCCI_COMERCIO.read_text(encoding="utf-8"), match=PARTIDO_MANNUCCI)

    assert [(g["equipo"], g["jugador"], g["minuto"]) for g in data["goals"]] == [
        ("Mannucci", "Murillo, Johan", 78), ("Comercio", "Álvarez, Emiliano", 31), ("Mannucci", "Caballero, José Eduardo", 96), ("Comercio", "Goluz, Breidy", 39),
    ]
    assert len(data["lineups"]) == 40 and data["meta"]["fecha"] == "Martes 08/12/2026"


def _sin_numeros_de_fila(sheet_html: str) -> str:
    """La misma hoja como la sirve la ruta `pubhtml/sheet?headers=false`: sin la columna con el número de fila."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(sheet_html, "lxml")
    for th in soup.find_all("th"):
        th.decompose()
    return str(soup)


def test_la_tanda_se_lee_igual_en_una_tabla_sin_columna_de_numeros_de_fila() -> None:
    from gronestats.scrapers.dechalaca.ficha_sheet import has_row_headers

    for path, partido in ((MANNUCCI_COMERCIO, PARTIDO_MANNUCCI), (ALIANZA_CRISTAL, PARTIDO_FINAL)):
        html = path.read_text(encoding="utf-8")
        sin_numeros = _sin_numeros_de_fila(html)
        assert has_row_headers(sin_numeros) is False

        assert parse_ficha_sheet(sin_numeros, match=partido, row_headers=False)["penales"] == parse_ficha_sheet(html, match=partido)["penales"]


def test_una_hoja_sin_la_seccion_de_penales_da_none() -> None:
    assert parse_ficha_sheet(_sheet(), match=MATCH)["penales"] is None
    assert parse_ficha_sheet("<html><body>sin tabla</body></html>", match=MATCH)["penales"] is None


ENCABEZADO_DE_JUGADORES = ["#", "Jugadores", "1A", "2A", "TR", "Nota", "#", "Jugadores", "1A", "2A", "TR", "Nota"]


def _hoja_con_tanda(*filas: list[str], equipos: list[str] | None = ("Alianza Lima B (4-2-3-1)", "Sport Boys B (4-4-2)")) -> str:
    """Tabla mínima: la fila de equipos con su formación y la cabecera de jugadores (como las hojas reales; `equipos=None` las omite), la tanda y lo que la sigue."""
    arriba = [list(equipos), ENCABEZADO_DE_JUGADORES] if equipos else []
    cabecera = [["Definición de penales"], ["ORD", "Jugador", "Condición", "ORD", "Jugador", "Condición"]]
    cierre = [["Incidencias"], ["51+", "Un jugador fue amonestado en el banco"]]
    return "<table>" + "".join(_row(["40"] + cells) for cells in (*arriba, *cabecera, *filas, *cierre)) + "</table>"


def test_una_seccion_de_penales_sin_ningun_cobro_real_no_es_una_tanda() -> None:
    """Una plantilla con la sección y solo guiones no cuenta como 0-0: el partido queda sin tanda."""
    hoja = _hoja_con_tanda(["1", "-", "-", "2", "-", "-"], ["3", "-", "-", "4", "-", "-"])

    assert parse_ficha_sheet(hoja, match=MATCH)["penales"] is None


def test_la_tanda_se_corta_en_la_primera_fila_que_no_es_un_cobro_y_conserva_el_resultado_tal_como_viene() -> None:
    """`Incidencias` y la leyenda que siguen a la tanda no son cobros; una condición poco común (`Poste`) se conserva y no cuenta como convertido."""
    hoja = _hoja_con_tanda(["1", "Ortiz, Marcos", "Convertido", "2", "Soto, Ana", "Poste"], ["3", "Gómez, Luis", "convertido ", "4", "-", "-"])

    penales = parse_ficha_sheet(hoja, match=MATCH)["penales"]

    assert penales == {
        "local": [_cobro(1, "Ortiz, Marcos", "Convertido"), _cobro(3, "Gómez, Luis", "convertido")],
        "visitante": [_cobro(2, "Soto, Ana", "Poste")],
    }


def test_una_condicion_desconocida_se_conserva_avisa_y_no_cuenta_como_convertida() -> None:
    """Una errata como `Convertdo` no debe restar un penal en silencio: el cobro queda en la lista, el total no lo cuenta y la nota lo señala."""
    from gronestats.scrapers.dechalaca.ficha_sheet import penalty_totals

    data = parse_ficha_sheet(_hoja_con_tanda(["1", "Ortiz, Marcos", "Convertido", "2", "Soto, Ana", "Convertdo"]), match=MATCH)

    assert penalty_totals(data["penales"]) == (1, 0)
    assert data["penales"]["visitante"] == [_cobro(2, "Soto, Ana", "Convertdo")]
    assert any("Convertdo" in n and "Soto, Ana" in n for n in data["notes"])
    assert not any("tanda" in n for n in parse_ficha_sheet(_hoja_con_tanda(["1", "Ortiz, Marcos", "Atajado", "2", "Soto, Ana", "Desviado"]), match=MATCH)["notes"])   # las condiciones vistas no avisan


def test_el_total_de_la_tanda_cuenta_los_convertidos_sin_importar_mayusculas_ni_acentos() -> None:
    from gronestats.scrapers.dechalaca.ficha_sheet import penalty_totals

    tanda = {"local": [_cobro(1, "A", "convertido"), _cobro(3, "B", "CONVERTIDO"), _cobro(5, "C", "Atajado")], "visitante": [_cobro(2, "D", "Estrellado")]}

    assert penalty_totals(tanda) == (2, 0)


def test_la_tanda_de_las_hojas_de_2020_y_2021_se_asigna_por_bloque_y_no_por_la_paridad_de_orden() -> None:
    """Comercio-Stein 2021 titula la sección `Penales`, usa `Ejecutante` y el visitante cobra primero: sus ORD son los impares y están a la derecha, pero el bloque izquierdo sigue siendo el local.
    Filas copiadas de la hoja real (`reducido-comercio-stein`), recortadas a los primeros cobros; `Desviado` viene de la de Cristal-Ayacucho 2020."""
    from gronestats.scrapers.dechalaca.ficha_sheet import penalty_totals

    hoja = "<table>" + "".join(_row(["34"] + cells) for cells in (
        ["Alianza Lima B (4-2-3-1)", "Sport Boys B (4-4-2)"], ENCABEZADO_DE_JUGADORES,
        ["Penales"], ["ORD", "Ejecutante", "Condición", "ORD", "Ejecutante", "Condición"],
        ["2", "Salas, Víctor", "Convertido", "1", "Almirón, Sergio", "Convertido"],
        ["4", "Brundo, Stefano", "Atajado", "3", "Muñoz, Julián", "Convertido"],
        ["6", "Ramírez, Mario", "Convertido", "5", "Ibargüen, Edis", "Desviado"],
        ["", "Capitán", "", "La figura", "MIN", "Tarjeta amarilla", "MIN", "Tarjeta roja"],
    )) + "</table>"

    data = parse_ficha_sheet(hoja, match=MATCH)

    assert [(c["orden"], c["jugador"]) for c in data["penales"]["local"]] == [(2, "Salas, Víctor"), (4, "Brundo, Stefano"), (6, "Ramírez, Mario")]
    assert [(c["orden"], c["jugador"]) for c in data["penales"]["visitante"]] == [(1, "Almirón, Sergio"), (3, "Muñoz, Julián"), (5, "Ibargüen, Edis")]
    assert penalty_totals(data["penales"]) == (2, 2)
    assert data["notes"] == []


CHANKAS_ALIANZA_U = FIXTURES / "sheet_reducido_chankas_alianza_universidad_penales.html"        # copia de la hoja real del Reducido 2023 de Liga 2: el local cobra segundo (ORD pares a la izquierda), 3-2
LLACUABAMBA_SAN_MARTIN = FIXTURES / "sheet_reducido_final_llacuabamba_san_martin_penales.html"   # copia de la hoja real de la final del Reducido 2023: 3-4 y el cobro 10 del visitante sin patear


def test_el_bloque_izquierdo_es_el_local_aunque_cobre_segundo_y_sus_orden_sean_pares() -> None:
    """Chankas CYC (local) - Alianza Universidad: la izquierda trae los ORD 2, 4, 6, 8, 10 y la derecha los 1, 3, 5, 7, 9. La paridad no decide el equipo: lo decide el bloque (3-2, como el índice «3(3) - 1(2)»)."""
    from gronestats.scrapers.dechalaca.ficha_sheet import penalty_totals

    partido = Match(match_id="x", fase="reducido", url="u", local="Chankas CYC", visitante="Alianza Universidad", goles_local=3, goles_visitante=1)
    data = parse_ficha_sheet(CHANKAS_ALIANZA_U.read_text(encoding="utf-8"), match=partido)

    assert [(c["orden"], c["jugador"], c["resultado"]) for c in data["penales"]["local"]] == [
        (2, "López, Carlos Augusto", "Convertido"), (4, "Vásquez, Yoffré", "Atajado"), (6, "Robles, Ademar", "Convertido"),
        (8, "Benites, Arly", "Atajado"), (10, "Ramos, Luis Alejandro", "Convertido"),
    ]
    assert [(c["orden"], c["jugador"], c["resultado"]) for c in data["penales"]["visitante"]] == [
        (1, "Vásquez, Omar", "Desviado"), (3, "Sernaqué, Jorginho", "Convertido"), (5, "Pajoy, Lionard", "Convertido"),
        (7, "Ibargüen, Jhon", "Estrellado"), (9, "Tito, Raúl", "Atajado"),
    ]
    assert penalty_totals(data["penales"]) == (3, 2)
    assert data["notes"] == []   # `Desviado` es una condición conocida: no hay aviso


def test_un_cobro_sin_patear_en_un_solo_bloque_no_corta_la_tanda_ni_se_cuenta() -> None:
    """Llacuabamba 3 - 4 San Martín: el visitante no cobró el 10 (`-`) y el local sí cobró el 9 (`Desviado`, no suma)."""
    from gronestats.scrapers.dechalaca.ficha_sheet import penalty_totals

    partido = Match(match_id="x", fase="reducido", url="u", local="Llacuabamba", visitante="San Martín", goles_local=1, goles_visitante=0)
    penales = parse_ficha_sheet(LLACUABAMBA_SAN_MARTIN.read_text(encoding="utf-8"), match=partido)["penales"]

    assert [c["orden"] for c in penales["local"]] == [1, 3, 5, 7, 9]
    assert [c["orden"] for c in penales["visitante"]] == [2, 4, 6, 8]
    assert penales["local"][-1] == _cobro(9, "García, Luis", "Desviado")
    assert penalty_totals(penales) == (3, 4)


def test_un_cobro_sin_patear_en_medio_de_un_bloque_no_corta_la_tanda() -> None:
    """Los cobros que no se patearon no tienen por qué estar al final de ambos bloques: la fila 3-4 trae el local sin cobro y el visitante con él, y la 5-6 sigue."""
    from gronestats.scrapers.dechalaca.ficha_sheet import penalty_totals

    hoja = _hoja_con_tanda(["1", "Ortiz, Marcos", "Convertido", "2", "Soto, Ana", "Convertido"], ["-", "-", "-", "4", "Díaz, Eva", "Atajado"], ["5", "Gómez, Luis", "Convertido", "6", "Paz, Rosa", "Convertido"])

    penales = parse_ficha_sheet(hoja, match=MATCH)["penales"]

    assert [c["orden"] for c in penales["local"]] == [1, 5] and [c["orden"] for c in penales["visitante"]] == [2, 4, 6]
    assert penalty_totals(penales) == (2, 2)


# --- a qué equipo pertenece cada bloque de la tanda ------------------------------------------------------------------------------------------

COMERCIO_STEIN = FIXTURES / "sheet_reducido_comercio_stein_penales.html"                  # copia de la hoja real de Comercio-Stein 2021 (Reducido): los bloques van invertidos respecto al partido
PARTIDO_COMERCIO_STEIN = Match(match_id="comercio-stein", fase="reducido", url="u", local="Comercio", visitante="Stein", goles_local=0, goles_visitante=0)


def test_los_bloques_invertidos_de_la_hoja_se_asignan_por_el_nombre_del_equipo_del_encabezado() -> None:
    """Comercio-Stein 2021: la fila de equipos dice `FC Carlos Stein` a la izquierda y `Unión Comercio` a la derecha, pero el partido es Comercio (local) - Stein. Stein convirtió 7 y Comercio 6 (el índice dice «0(6) - 0(7)»)."""
    from gronestats.scrapers.dechalaca.ficha_sheet import penalty_totals

    data = parse_ficha_sheet(COMERCIO_STEIN.read_text(encoding="utf-8"), match=PARTIDO_COMERCIO_STEIN)

    penales = data["penales"]
    assert penalty_totals(penales) == (6, 7)
    assert [c["orden"] for c in penales["local"]] == [1, 3, 5, 7, 9, 11, 13, 15, 17] and penales["local"][0]["jugador"] == "Almirón, Sergio"      # Comercio: el bloque derecho
    assert [c["orden"] for c in penales["visitante"]] == [2, 4, 6, 8, 10, 12, 14, 16, 18] and penales["visitante"][0]["jugador"] == "Salas, Víctor"   # Stein: el bloque izquierdo
    nota = [n for n in data["notes"] if "tanda" in n]
    assert len(nota) == 1 and "invertidos" in nota[0] and "FC Carlos Stein" in nota[0]   # no se corrige en silencio


def test_sin_los_nombres_de_equipo_en_la_hoja_la_tanda_cae_a_izquierdo_igual_local_y_lo_anota() -> None:
    from gronestats.scrapers.dechalaca.ficha_sheet import penalty_totals

    hoja = _hoja_con_tanda(["1", "Ortiz, Marcos", "Convertido", "2", "Soto, Ana", "Atajado"], equipos=None)

    data = parse_ficha_sheet(hoja, match=MATCH)

    assert penalty_totals(data["penales"]) == (1, 0)   # izquierda = local
    notas = [n for n in data["notes"] if "tanda" in n]
    assert len(notas) == 1 and "izquierda" in notas[0]


def test_un_encabezado_que_no_nombra_a_los_clubes_del_partido_tampoco_decide_y_se_anota() -> None:
    hoja = _hoja_con_tanda(["1", "Ortiz, Marcos", "Convertido", "2", "Soto, Ana", "Atajado"], equipos=["Otro Club (4-4-2)", "Otro Rival (4-4-2)"])

    notes = parse_ficha_sheet(hoja, match=MATCH)["notes"]

    assert any("tanda" in n and "izquierda" in n for n in notes)


def test_el_encabezado_decide_aunque_un_club_lleve_el_nombre_del_otro() -> None:
    """`Alianza Lima` y `Alianza Lima B` (un filial) se distinguen: gana el nombre más largo que el encabezado contiene."""
    from gronestats.scrapers.dechalaca.ficha_sheet import penalty_totals

    match = Match(match_id="x", fase="f", url="u", local="Alianza Lima", visitante="Alianza Lima B", goles_local=0, goles_visitante=0)
    fila = ["1", "Ortiz, Marcos", "Convertido", "2", "Soto, Ana", "Atajado"]

    normal = parse_ficha_sheet(_hoja_con_tanda(fila, equipos=["Alianza Lima (4-2-3-1)", "Alianza Lima B (4-4-2)"]), match=match)
    invertida = parse_ficha_sheet(_hoja_con_tanda(fila, equipos=["Alianza Lima B (4-4-2)", "Alianza Lima (4-2-3-1)"]), match=match)

    assert penalty_totals(normal["penales"]) == (1, 0) and not [n for n in normal["notes"] if "tanda" in n]
    assert penalty_totals(invertida["penales"]) == (0, 1) and [c["jugador"] for c in invertida["penales"]["visitante"]] == ["Ortiz, Marcos"]


HOJAS_REALES_CON_TANDA = [   # (fixture, local y visitante del índice, penales que dice el índice, ¿bloques invertidos en la hoja?)
    ("sheet_fase_2_cristal_ayacucho_penales.html", "Cristal", "Ayacucho", (2, 3), False),
    ("sheet_final_alianza_lima_cristal_penales.html", "Alianza Lima", "Cristal", (4, 5), False),
    ("sheet_reducido_comercio_stein_penales.html", "Comercio", "Stein", (6, 7), True),
    ("sheet_reducido_chankas_alianza_universidad_penales.html", "Chankas CYC", "Alianza Universidad", (3, 2), False),
    ("sheet_reducido_final_llacuabamba_san_martin_penales.html", "Llacuabamba", "San Martín", (3, 4), False),
    ("sheet_definiciones_comerciantes_vallejo_penales.html", "Comerciantes FC", "Vallejo", (2, 4), False),
    ("sheet_definiciones_mannucci_comercio_penales.html", "Mannucci", "Comercio", (3, 1), False),
    ("sheet_final_huancayo_b_nacional_penales.html", "Huancayo B", "Nacional FBC", (4, 2), False),
]


@pytest.mark.parametrize(("archivo", "local", "visitante", "indice", "invertida"), HOJAS_REALES_CON_TANDA, ids=[h[0] for h in HOJAS_REALES_CON_TANDA])
def test_los_totales_de_cada_hoja_real_coinciden_con_el_indice_y_solo_avisa_la_que_viene_invertida(archivo, local, visitante, indice, invertida) -> None:
    """Las ocho hojas reales con tanda que hay en la caché: con los bloques asignados por el nombre del equipo, la hoja y el índice dicen lo mismo."""
    from gronestats.scrapers.dechalaca.ficha_sheet import has_row_headers, penalty_totals

    html = (FIXTURES / archivo).read_text(encoding="utf-8")
    partido = Match(match_id="x", fase="f", url="u", local=local, visitante=visitante, goles_local=0, goles_visitante=0)

    data = parse_ficha_sheet(html, match=partido, row_headers=has_row_headers(html))

    assert penalty_totals(data["penales"]) == indice
    assert bool([n for n in data["notes"] if "tanda" in n]) is invertida
