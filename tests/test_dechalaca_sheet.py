from __future__ import annotations

from pathlib import Path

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
