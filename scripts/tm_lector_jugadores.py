"""Lector local de los inicios de liga, plantillas, perfiles de jugador y traspasos de Transfermarkt, guardados a mano como HTML. No abre la red: recibe el texto de la página.

Uso privado (plan `docs/superpowers/plans/2026-12-21-transfermarkt-referencia-privada.md`): las páginas viven en `gronestats/data/transfermarkt/muestra/` (ignorada por git) y nada
suyo se versiona. Las pruebas usan HTML inventado con la misma estructura.

Funciones: `leer_inicio_liga`, `leer_plantilla`, `leer_perfil` y `leer_traspasos`. Lo que la página no trae queda en `None` o `[]`: no se deduce ni se rellena. Una página que no es del
tipo esperado (desafío, 404, otro tipo) o cuya estructura cambió falla con `ValueError("<tipo> no reconocido: …")`, y un valor, una fecha o una altura con formato desconocido falla con
el `ValueError` de `tm_comun`: nunca se devuelve una cifra distinta de la escrita ni se convierte un rótulo renombrado en un «no hay dato» silencioso.

Estructura que se lee (por etiqueta, clase y rótulo de columna, no por posición):
- Tablas `table.items`: cada columna se busca por el texto de su `th` (la columna oculta `th.hide` no tiene celda en el `tbody` y no cuenta). Una fila con otro número de celdas que la
  cabecera falla. Las filas de `tfoot` (totales) no se leen. Si una tabla se reconoce como de un tipo de página y le falta un rótulo que traen todas las páginas reales de ese tipo,
  el error nombra el rótulo ausente. Solo son opcionales las dos columnas de valor del inicio de Liga 3, y van juntas.
- Inicio de liga: tabla de clubes (columnas «Club» y «Equipo») y tablas `table.livescore` con filas `tr.begegnungZeile`. La fecha de un partido solo aparece en la primera fila de su día:
  una celda de fecha vacía hereda la anterior de la misma tabla (en toda la muestra cada tabla empieza con fecha y las fechas crecen; si la tabla empezara sin fecha queda `None`).
- Plantilla detallada: diez columnas fijas; el club previo y el importe del fichaje salen del enlace de la columna «antes» (su `title` es «<club>: Ablöse <importe>»).
- Perfil: la cabecera `header.data-header` (microdatos `itemprop`, valor de mercado) y el bloque `div.info-table`. La cabecera solo trae la primera nacionalidad; el bloque trae todas.
- Traspasos: dos tablas, la de llegadas (columna «Último club») y la de salidas (columna «Nuevo club»); un jugador puede estar en las dos y puede tener varias filas en una (dos cesiones); solo falla la fila entera repetida.
- Nombres de club: se usa el título del enlace (nombre completo, «Club Falso») y no el texto visible, que en los partidos viene abreviado.
- `temporada` es el texto de la página: la opción elegida del selector `saison_id` o, si falta, el último año o par de años del título («2026» en inicio y plantilla, «25/26» en traspasos).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tm_comun  # noqa: E402  (el import depende del sys.path de arriba)

TIPOS = {"inicio de liga": "inicio de liga no reconocido", "plantilla": "plantilla no reconocida", "perfil": "perfil no reconocido", "traspasos": "traspasos no reconocidos"}

COLUMNAS_CLUBES = {"Equipo": "jugadores", "Edad": "edad_media", "Extranjeros": "extranjeros"}
COLUMNAS_VALOR = {"Valor de mercado medio": "valor_medio_eur", "Valor de mercado total": "valor_total_eur"}   # el inicio de Liga 3 no las trae
COLUMNAS_PLANTILLA = ("#", "Jugadores", "F. Nacim./Edad", "Nac.", "Altura", "Pie", "Fichado", "antes", "Contrato", "Valor de mercado")
COLUMNAS_CLUB_DE_TRASPASO = ("Último club", "Nuevo club")
COLUMNAS_TRASPASO = ("Jugadores", "Edad", "Nac.", "Coste")
ROTULOS_LEIDOS = ("F. Nacim./Edad", "Lugar de nac.", "Nacionalidad", "Altura", "Pie", "Agente", "Club actual", "Fichado", "Contrato hasta")   # rótulos del `info-table` que se usan
ROTULOS_CONOCIDOS = ("Nombre completo", "Posición", "Opción de contrato", "Proveedor", "Redes sociales")   # los que traen los perfiles reales y no entran en el contrato

NACIMIENTO = re.compile(r"^(?P<fecha>\d{1,2}/\d{1,2}/\d{4})(?:\s*\((?P<edad>\d+)\))?$")   # «17/08/1993 (38)»
FECHA_SUELTA = re.compile(r"\d{1,2}/\d{1,2}/\d{4}")
MARCADOR = re.compile(r"^(?P<local>\d+):(?P<visitante>\d+)$")
SIN_JUGAR = re.compile(r"^(?:\D*|\d{1,2}:\d{2})$")   # lo que muestra un partido sin marcador: «aplazado», «-:-», vacío o una hora «20:00»
# Un importe es una cifra («321 mil €», «7,7 M€») sola o tras palabras sin dígitos («Cesión: 7,7 M€»); «1.200.000 €» o «12 345 €» no encajan y fallan en vez de leerse como «000 €».
IMPORTE = re.compile(r"^(?:[^\d€]*?[:\s]\s*)?(?P<cifra>\d+(?:,\d+)?\s*(?:M|mil)?\s*€)$")
TITULO_ANTERIOR = re.compile(r"^(?P<club>.*?):\s*Ablöse\s*(?P<importe>.*)$")   # «<club>: Ablöse Libre», «<club>: Ablöse 321 mil €»
DECIMAL = re.compile(r"^\d+(?:,\d+)?$")
TEMPORADA = re.compile(r"\b(?:\d{4}|\d{2}/\d{2})\b")   # «2031» o «30/31»
ENLACE_JUGADOR = re.compile(r"/profil/spieler/\d+")
ENLACE_CLUB = re.compile(r"/verein/\d+")


def _error(tipo: str, detalle: str) -> ValueError:
    return ValueError(f"{TIPOS[tipo]}: {detalle}")


def _texto(elemento) -> str:
    return tm_comun.limpio(elemento.get_text(" "))


def _sopa(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


def _nombre(enlace) -> str:
    """Título del enlace (nombre completo del club) o, si no lo tiene, su texto."""
    return tm_comun.limpio(enlace.get("title")) or _texto(enlace)


def _titulo_de_pagina(sopa: BeautifulSoup, tipo: str) -> str:
    h1 = sopa.find("h1")
    texto = _texto(h1) if h1 is not None else ""
    if not texto:
        raise _error(tipo, "la página no tiene título (h1)")
    return texto


def _id_de_pagina(sopa: BeautifulSoup, clave: str) -> int | None:
    return tm_comun.id_de_enlace(tm_comun.enlace_canonico(sopa), clave)


def _temporada(sopa: BeautifulSoup) -> str | None:
    selector = sopa.find("select", attrs={"name": "saison_id"})
    elegida = selector.find("option", selected=True) if selector is not None else None
    if elegida is not None and _texto(elegida):
        return _texto(elegida)
    titulo = tm_comun.limpio(sopa.title.get_text()) if sopa.title is not None else ""
    encontradas = TEMPORADA.findall(titulo.split("|")[0])
    return encontradas[-1] if encontradas else None


def _entero(texto: str | None, que: str) -> int | None:
    plano = tm_comun.limpio(texto)
    if plano in tm_comun.SIN_DATO:
        return None
    if not plano.isdigit():
        raise ValueError(f"{que} no reconocido: {texto!r}")
    return int(plano)


def _decimal(texto: str | None, que: str) -> float | None:
    plano = tm_comun.limpio(texto)
    if plano in tm_comun.SIN_DATO:
        return None
    if not DECIMAL.match(plano):
        raise ValueError(f"{que} no reconocido: {texto!r}")
    return float(plano.replace(",", "."))


def _sin_dato(texto: str | None) -> str | None:
    plano = tm_comun.limpio(texto)
    return None if plano in tm_comun.SIN_DATO else plano


def _euros_del_importe(texto: str | None) -> int | None:
    """Euros si el texto trae una cifra («321 mil €», «Cesión: 7,7 M€»); None si no hay «€» («Libre», «?», «-»). Un importe con otro formato falla."""
    plano = tm_comun.limpio(texto)
    if "€" not in plano:
        return None
    encontrado = IMPORTE.match(plano)
    if not encontrado:
        raise ValueError(f"importe no reconocido: {texto!r}")
    return tm_comun.valor_en_euros(encontrado["cifra"])


def _nacionalidades(celda) -> list[str]:
    paises: list[str] = []
    for bandera in celda.find_all("img", class_="flaggenrahmen"):
        pais = tm_comun.limpio(bandera.get("title") or bandera.get("alt"))
        if pais and pais not in paises:
            paises.append(pais)
    return paises


def _nacimiento(texto: str | None) -> tuple[str | None, int | None]:
    plano = tm_comun.limpio(texto)
    if plano in tm_comun.SIN_DATO:
        return None, None
    encontrado = NACIMIENTO.match(plano)
    if not encontrado:
        raise ValueError(f"fecha de nacimiento no reconocida: {texto!r}")
    return tm_comun.fecha_a_iso(encontrado["fecha"]), (int(encontrado["edad"]) if encontrado["edad"] else None)


def _posicion_en_celda(celda) -> str | None:
    """La posición va en la segunda fila de la tabla interior que lleva la foto y el nombre."""
    interior = celda.find("table")
    filas = interior.find_all("tr") if interior is not None else []
    return _sin_dato(_texto(filas[1])) if len(filas) > 1 else None


def _columnas(tabla) -> tuple[dict[str, int], int]:
    """Etiqueta de cada `th` -> índice de su celda en las filas del `tbody`, y cuántas celdas tiene cada fila."""
    cabecera = tabla.find("thead")
    fila = (cabecera if cabecera is not None else tabla).find("tr")
    mapa: dict[str, int] = {}
    indice = 0
    for th in (fila.find_all("th", recursive=False) if fila is not None else []):
        if "hide" in (th.get("class") or []):
            continue
        etiqueta = _texto(th)
        if etiqueta:
            mapa.setdefault(etiqueta, indice)
        indice += int(th.get("colspan") or 1)
    return mapa, indice


def _tablas(sopa: BeautifulSoup, *etiquetas: str):
    """Las `table.items` que tienen todas esas columnas, con su mapa de columnas y su ancho."""
    for tabla in sopa.find_all("table", class_="items"):
        mapa, ancho = _columnas(tabla)
        if all(etiqueta in mapa for etiqueta in etiquetas):
            yield tabla, mapa, ancho


def _exigir(mapa: dict[str, int], etiquetas: tuple[str, ...], tipo: str) -> None:
    for etiqueta in etiquetas:
        if etiqueta not in mapa:
            raise _error(tipo, f"a la tabla le falta la columna «{etiqueta}»")


def _filas(tabla, ancho: int, *, con_aviso: bool = False):
    """Las celdas de cada fila del `tbody`. Con `con_aviso`, una fila de una sola celda que ocupa todo el ancho (el aviso de «sin movimientos») se salta."""
    cuerpo = tabla.find("tbody")
    for fila in (cuerpo if cuerpo is not None else tabla).find_all("tr", recursive=False):
        celdas = fila.find_all("td", recursive=False)
        if con_aviso and len(celdas) == 1 and int(celdas[0].get("colspan") or 1) == ancho:
            continue
        if len(celdas) != ancho:
            raise ValueError(f"estructura no reconocida: fila de {len(celdas)} celdas en una tabla de {ancho} columnas")
        yield celdas


def _celda(celdas, mapa: dict[str, int], etiqueta: str):
    indice = mapa.get(etiqueta)
    return None if indice is None else celdas[indice]


# --- inicio de liga ---------------------------------------------------------------------------------------------------------------------------------------------------------------

def _club_de_fila(celdas) -> tuple[int, str]:
    for celda in celdas:
        enlace = celda.find("a", href=ENLACE_CLUB) if "hauptlink" in (celda.get("class") or []) else None
        if enlace is not None:
            return tm_comun.id_de_enlace(enlace.get("href"), "verein"), _nombre(enlace)
    raise _error("inicio de liga", "fila de la tabla de clubes sin enlace al club")


def _clubes(sopa: BeautifulSoup) -> list[dict]:
    encontrada = next(_tablas(sopa, "Club", "Equipo"), None)
    if encontrada is None:
        raise _error("inicio de liga", "no hay tabla de clubes (columnas «Club» y «Equipo»)")
    tabla, mapa, ancho = encontrada
    _exigir(mapa, tuple(COLUMNAS_CLUBES), "inicio de liga")
    columnas = dict(COLUMNAS_CLUBES)
    if any(etiqueta in mapa for etiqueta in COLUMNAS_VALOR):   # las dos de valor van juntas o no hay ninguna (Liga 3)
        _exigir(mapa, tuple(COLUMNAS_VALOR), "inicio de liga")
        columnas.update(COLUMNAS_VALOR)
    clubes = []
    for celdas in _filas(tabla, ancho):
        club_id, nombre = _club_de_fila(celdas)
        club = {"club_id": club_id, "nombre": nombre, "jugadores": None, "edad_media": None, "extranjeros": None, "valor_medio_eur": None, "valor_total_eur": None}
        for etiqueta, campo in columnas.items():
            texto = _texto(celdas[mapa[etiqueta]])
            if campo == "edad_media":
                club[campo] = _decimal(texto, "edad media")
            elif campo in ("jugadores", "extranjeros"):
                club[campo] = _entero(texto, campo)
            else:
                club[campo] = tm_comun.valor_en_euros(texto)
        clubes.append(club)
    return clubes


def _id_de_partido(fila) -> int | None:
    enlace = fila.find("a", href=re.compile(r"/spielbericht/"))
    if enlace is not None:
        encontrado = tm_comun.id_de_enlace(enlace.get("href"), "spielbericht")
        if encontrado is not None:
            return encontrado
    for valor in (fila.get("data-id"), fila.get("id")):
        if valor and valor.isdigit():
            return int(valor)
    marca = fila.find(attrs={"data-match": True})   # un partido aplazado no tiene enlace ni id en la fila, pero sí en la casilla de apuestas
    if marca is not None and marca["data-match"].isdigit():
        return int(marca["data-match"])
    return None


def _goles(fila) -> tuple[int | None, int | None]:
    resultado = fila.find("span", class_="matchresult")
    if resultado is None:
        raise _error("inicio de liga", "partido sin celda de resultado (span.matchresult)")
    texto = _texto(resultado)
    clases = resultado.get("class") or []
    if "live" in clases:
        return None, None   # en juego: el marcador del momento no es el final
    if "finished" not in clases:
        if not SIN_JUGAR.match(texto):   # un marcador sin la clase `finished` no se da por «no jugado»: la página cambió
            raise ValueError(f"resultado no reconocido (sin la clase «finished»): {texto!r}")
        return None, None
    encontrado = MARCADOR.match(texto)
    if not encontrado:
        raise ValueError(f"resultado no reconocido: {texto!r}")
    return int(encontrado["local"]), int(encontrado["visitante"])


def _equipo_de_partido(fila, clase: str) -> str:
    celda = fila.find("td", class_=clase)
    nombre = celda.find("span", class_="vereinsname") if celda is not None else None
    enlace = nombre.find("a") if nombre is not None else None
    if enlace is None:
        raise _error("inicio de liga", f"partido sin nombre de club ({clase})")
    return _nombre(enlace)


def _partidos(sopa: BeautifulSoup) -> list[dict]:
    partidos = []
    for tabla in sopa.find_all("table", class_="livescore"):
        fecha = None
        for fila in tabla.find_all("tr", class_="begegnungZeile"):
            marca = fila.find(class_="spielzeitpunkt")
            nueva = tm_comun.fecha_a_iso(_texto(marca)) if marca is not None else None
            fecha = nueva or fecha
            goles_local, goles_visitante = _goles(fila)
            partidos.append({
                "partido_id": _id_de_partido(fila), "fecha": fecha, "local": _equipo_de_partido(fila, "verein-heim"), "visitante": _equipo_de_partido(fila, "verein-gast"),
                "goles_local": goles_local, "goles_visitante": goles_visitante,
            })
    return partidos


def leer_inicio_liga(html: str) -> dict:
    """Clubes y partidos de la jornada de la portada de una liga. `temporada` es el texto del selector de la página («2026»).

    Las columnas de valor de los clubes son opcionales (Liga 3 no las trae: `valor_medio_eur` y `valor_total_eur` quedan en None) y van juntas. `partido_id` es None si la fila
    no trae ningún id; un partido sin jugar, aplazado o en juego (`matchresult` con clase `live`) tiene los goles en None: el marcador del momento no es el final.
    """
    sopa = _sopa(html)
    competicion = _titulo_de_pagina(sopa, "inicio de liga")
    return {"competicion": competicion, "temporada": _temporada(sopa), "clubes": _clubes(sopa), "partidos": _partidos(sopa)}


# --- plantilla --------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _jugador_de_celda(celda) -> tuple[int | None, str | None]:
    enlace = celda.find("a", href=ENLACE_JUGADOR)
    if enlace is None:
        return None, None
    return tm_comun.id_de_enlace(enlace.get("href"), "spieler"), _nombre(enlace)


def _club_anterior(celda) -> tuple[str | None, str | None, int | None]:
    """(club previo, importe del fichaje tal cual, importe en euros). El `title` del enlace es «<club>: Ablöse <importe>» («Libre», «?», «-» o una cifra)."""
    enlace = celda.find("a", title=True)
    titulo = tm_comun.limpio(enlace["title"]) if enlace is not None else ""
    encontrado = TITULO_ANTERIOR.match(titulo) if titulo else None
    if titulo and ":" in titulo and not encontrado:
        raise _error("plantilla", f"título del club anterior sin «Ablöse»: {titulo!r}")
    importe = (encontrado["importe"] or None) if encontrado else None
    escudo = celda.find("img")
    # El nombre sale primero del enlace (su título sin la parte del importe, o su texto) y luego del escudo: el `title` del escudo a veces trae solo «: Ablöse <importe>», sin club.
    candidatos = [
        encontrado["club"] if encontrado else titulo, _texto(enlace) if enlace is not None else "", escudo.get("alt") if escudo is not None else "",
        escudo.get("title") if escudo is not None else "", _texto(celda),
    ]
    for candidato in candidatos:
        nombre = tm_comun.limpio(candidato)
        if nombre and nombre not in tm_comun.SIN_DATO and not nombre.startswith(":") and "Ablöse" not in nombre:
            return nombre, importe, _euros_del_importe(importe)
    return None, importe, _euros_del_importe(importe)


def leer_plantilla(html: str) -> dict:
    """Plantilla detallada de un club. `temporada` es el texto del selector de la página («2026»).

    Además de lo del contrato original, cada jugador trae `importe_anterior_texto` (lo que sigue a «Ablöse » en el enlace del club anterior, tal cual: «Libre», «?», «-» o «261 mil €»;
    None si la celda va vacía) e `importe_anterior_eur` (euros si el texto trae cifra; None en los demás casos). Las diez columnas son obligatorias y un `jugador_id` repetido falla.
    """
    sopa = _sopa(html)
    club = _titulo_de_pagina(sopa, "plantilla")
    encontrada = next(_tablas(sopa, "Jugadores", "F. Nacim./Edad"), None)
    if encontrada is None:
        raise _error("plantilla", "no hay tabla con las columnas «Jugadores» y «F. Nacim./Edad»")
    tabla, mapa, ancho = encontrada
    _exigir(mapa, COLUMNAS_PLANTILLA, "plantilla")
    jugadores = []
    vistos: set[int] = set()
    for celdas in _filas(tabla, ancho):
        jugador_id, nombre = _jugador_de_celda(celdas[mapa["Jugadores"]])
        if jugador_id is None:
            raise _error("plantilla", "fila sin enlace al jugador (/profil/spieler/<id>)")
        if jugador_id in vistos:
            raise _error("plantilla", f"el jugador {jugador_id} aparece dos veces")
        vistos.add(jugador_id)
        texto = {etiqueta: _texto(celdas[indice]) for etiqueta, indice in mapa.items()}
        fecha_nacimiento, edad = _nacimiento(texto["F. Nacim./Edad"])
        club_anterior, importe_texto, importe_eur = _club_anterior(celdas[mapa["antes"]])
        jugadores.append({
            "jugador_id": jugador_id, "nombre": nombre, "dorsal": _entero(texto["#"], "dorsal"), "posicion": _posicion_en_celda(celdas[mapa["Jugadores"]]),
            "fecha_nacimiento": fecha_nacimiento, "edad": edad, "nacionalidades": _nacionalidades(celdas[mapa["Nac."]]), "altura_cm": tm_comun.altura_en_cm(texto["Altura"]),
            "pie": _sin_dato(texto["Pie"]), "fichado": tm_comun.fecha_a_iso(texto["Fichado"]), "club_anterior": club_anterior,
            "importe_anterior_texto": importe_texto, "importe_anterior_eur": importe_eur, "contrato_hasta": tm_comun.fecha_a_iso(texto["Contrato"]),
            "valor_eur": tm_comun.valor_en_euros(texto["Valor de mercado"]),
        })
    return {"club": club, "club_id": _id_de_pagina(sopa, "verein"), "temporada": _temporada(sopa), "jugadores": jugadores}


# --- perfil -----------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _etiquetas_de_cabecera(cabecera) -> dict:
    """Etiqueta («Fichado», «Contrato hasta») -> el elemento `data-header__content` que la acompaña."""
    datos = {}
    for elemento in cabecera.find_all(class_="data-header__label"):
        contenido = elemento.find(class_="data-header__content")
        etiqueta = tm_comun.limpio(next(elemento.stripped_strings, "")).rstrip(":").strip()
        if contenido is not None and etiqueta:
            datos.setdefault(etiqueta, contenido)
    return datos


def _etiquetas_de_datos(sopa: BeautifulSoup) -> dict:
    """Etiqueta -> valor del bloque `info-table` (un `span` de rótulo seguido de un `span` en negrita)."""
    datos = {}
    caja = sopa.find(class_="info-table")
    for rotulo in (caja.find_all("span", class_="info-table__content--regular") if caja is not None else []):
        valor = rotulo.find_next_sibling()
        if valor is not None and "info-table__content--bold" in (valor.get("class") or []):
            datos.setdefault(_texto(rotulo).rstrip(":").strip(), valor)
    return datos


def _rotulos_de_datos(sopa: BeautifulSoup) -> list[str]:
    """Todos los rótulos del bloque `info-table`, tengan valor o no."""
    caja = sopa.find(class_="info-table")
    return [_texto(rotulo).rstrip(":").strip() for rotulo in (caja.find_all("span", class_="info-table__content--regular") if caja is not None else [])]


def _de(etiqueta: str, *fuentes: dict):
    """El elemento de esa etiqueta en la primera fuente que lo tenga."""
    return next((fuente[etiqueta] for fuente in fuentes if etiqueta in fuente), None)


def _texto_de(elemento) -> str | None:
    return None if elemento is None else _sin_dato(_texto(elemento))


def _valor_de_mercado(cabecera) -> tuple[int | None, str | None]:
    caja = cabecera.find(class_="data-header__market-value-wrapper")
    if caja is None:
        return None, None
    fecha = None
    revision = caja.find(class_="data-header__last-update")
    if revision is not None:
        encontrada = FECHA_SUELTA.search(revision.get_text(" "))
        if not encontrada:
            raise ValueError(f"fecha de la revisión del valor no reconocida: {_texto(revision)!r}")
        fecha = tm_comun.fecha_a_iso(encontrada.group())
        revision.extract()
    return tm_comun.valor_en_euros(_texto(caja)), fecha


def _posiciones(sopa: BeautifulSoup, cabecera_posicion) -> tuple[str | None, list[str], list[str]]:
    """Principal y secundarias del bloque `detail-position` (un `dt` de rótulo seguido de uno o más `dd`); si falta, la posición de la cabecera. El tercer valor son los rótulos que no reconoce."""
    principal, secundarias, desconocidos = None, [], []
    caja = sopa.find(class_="detail-position")
    for rotulo in (caja.find_all("dt") if caja is not None else []):
        destino = []
        for hermano in rotulo.find_next_siblings():
            if hermano.name == "dt":
                break
            if hermano.name == "dd" and _texto(hermano):
                destino.append(_texto(hermano))
        etiqueta = _texto(rotulo).rstrip(":").strip()
        if etiqueta.lower().startswith("posición principal"):
            principal = destino[0] if destino else principal
        elif etiqueta.lower().startswith("posici") and "secundaria" in etiqueta.lower():
            secundarias.extend(destino)
        elif etiqueta and etiqueta not in desconocidos:
            desconocidos.append(etiqueta)
    return principal or _texto_de(cabecera_posicion), secundarias, desconocidos


def leer_perfil(html: str) -> dict:
    """Perfil de un jugador. Las nacionalidades salen del rótulo «Nacionalidad» del bloque de datos (trae todas); si ese rótulo falta y la cabecera sí trae una, falla porque la cabecera
    solo trae la primera. Sin nacionalidad en ninguna parte queda `[]`.

    Campo aditivo `rotulos_sin_leer`: los rótulos del `info-table` y del `detail-position` que la página trae y no se reconocen (ni se leen ni se sabe que no hacen falta). Un rótulo
    renombrado deja su campo en None; aquí queda a la vista. Los tres perfiles reales dan `[]`.
    """
    sopa = _sopa(html)
    cabecera = sopa.find("header", class_="data-header")
    h1 = cabecera.find("h1") if cabecera is not None else None
    if h1 is None or (sopa.find(class_="info-table") is None and cabecera.find(attrs={"itemprop": "birthDate"}) is None):
        raise _error("perfil", "falta la cabecera del jugador o su bloque de datos")
    for numero in h1.find_all(class_="data-header__shirt-number"):
        numero.extract()
    nombre = _texto(h1)
    if not nombre:
        raise _error("perfil", "la cabecera no trae el nombre del jugador")
    en_cabecera, en_datos = _etiquetas_de_cabecera(cabecera), _etiquetas_de_datos(sopa)

    def microdato(propiedad: str):
        return cabecera.find(attrs={"itemprop": propiedad})

    fecha_nacimiento, _ = _nacimiento(_texto_de(microdato("birthDate") or _de("F. Nacim./Edad", en_datos)))
    if "Nacionalidad" in en_datos:
        nacionalidades = _nacionalidades(en_datos["Nacionalidad"])
    else:
        nacionalidades = _nacionalidades(microdato("nationality")) if microdato("nationality") is not None else []
        if nacionalidades:
            raise _error("perfil", "el bloque de datos no trae «Nacionalidad» y la cabecera solo trae la primera nacionalidad")
    posicion_principal, posiciones_secundarias, rotulos_de_posicion = _posiciones(sopa, en_cabecera.get("Posición"))
    rotulos_sin_leer = [r for r in dict.fromkeys(_rotulos_de_datos(sopa)) if r and r not in ROTULOS_LEIDOS + ROTULOS_CONOCIDOS] + rotulos_de_posicion
    valor_eur, valor_fecha = _valor_de_mercado(cabecera)
    club_actual = _de("Club actual", en_datos)
    if club_actual is None:
        club_actual = cabecera.find(class_="data-header__club")
    id_jugador = _id_de_pagina(sopa, "spieler")
    marca = sopa.find("tm-watchlist", attrs={"player-id": True})
    if id_jugador is None and marca is not None and marca["player-id"].isdigit():
        id_jugador = int(marca["player-id"])
    return {
        "jugador_id": id_jugador, "nombre": nombre, "fecha_nacimiento": fecha_nacimiento,
        "lugar_nacimiento": _texto_de(microdato("birthPlace") or _de("Lugar de nac.", en_datos)), "nacionalidades": nacionalidades,
        "altura_cm": tm_comun.altura_en_cm(_texto_de(microdato("height") or _de("Altura", en_datos))), "pie": _texto_de(_de("Pie", en_datos)),
        "posicion_principal": posicion_principal, "posiciones_secundarias": posiciones_secundarias, "valor_eur": valor_eur, "valor_fecha": valor_fecha,
        "club_actual": _texto_de(club_actual), "contrato_hasta": tm_comun.fecha_a_iso(_texto_de(_de("Contrato hasta", en_datos, en_cabecera))),
        "fichado": tm_comun.fecha_a_iso(_texto_de(_de("Fichado", en_datos, en_cabecera))), "agente": _texto_de(_de("Agente", en_datos, en_cabecera)),
        "rotulos_sin_leer": rotulos_sin_leer,
    }


# --- traspasos --------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _contraparte(celda) -> tuple[str | None, int | None]:
    principal = celda.find(class_="hauptlink")
    enlace = (principal if principal is not None else celda).find("a", href=ENLACE_CLUB)
    if enlace is None:
        enlace = celda.find("a", href=ENLACE_CLUB)
    if enlace is not None:
        return _nombre(enlace), tm_comun.id_de_enlace(enlace.get("href"), "verein")
    return _sin_dato(_texto(principal if principal is not None else celda)), None


def _importe(celda) -> tuple[int | None, str | None]:
    """El importe en euros si la celda lo trae («321 mil €», «Cesión: 7,7 M€») y el texto tal cual; «Libre», «?» o «Cesión» no tienen cifra."""
    texto = _texto(celda)
    return _euros_del_importe(texto), texto or None


def _movimientos(tabla, mapa: dict[str, int], ancho: int, columna_club: str, vistos: set[tuple]) -> list[dict]:
    movimientos = []
    for celdas in _filas(tabla, ancho, con_aviso=True):
        jugador_id, nombre = _jugador_de_celda(celdas[mapa["Jugadores"]])
        if nombre is None:
            raise _error("traspasos", "fila sin enlace al jugador (/profil/spieler/<id>)")
        contraparte, contraparte_id = _contraparte(celdas[mapa[columna_club]])
        valor_eur, importe_texto = _importe(celdas[mapa["Coste"]])
        fila_entera = (jugador_id, contraparte, importe_texto)   # un jugador con dos cesiones en la temporada tiene dos filas distintas; la misma fila dos veces es un duplicado
        if fila_entera in vistos:
            raise _error("traspasos", f"la fila del jugador {jugador_id} con {contraparte!r} e importe {importe_texto!r} aparece dos veces en la misma lista")
        vistos.add(fila_entera)
        movimientos.append({
            "jugador_id": jugador_id, "nombre": nombre, "edad": _entero(_texto(celdas[mapa["Edad"]]), "edad"), "nacionalidades": _nacionalidades(celdas[mapa["Nac."]]),
            "posicion": _posicion_en_celda(celdas[mapa["Jugadores"]]), "club_contraparte": contraparte, "club_contraparte_id": contraparte_id, "valor_eur": valor_eur,
            "importe_texto": importe_texto,
        })
    return movimientos


def leer_traspasos(html: str) -> dict:
    """Altas y bajas de un club. `temporada` es el texto del selector de la página («25/26», no «2026»).

    Una tabla es de traspasos si trae «Último club», «Nuevo club» o las columnas «Jugadores» y «Coste»; entonces debe traer una (y solo una) de las dos de club y las cuatro fijas. Una
    sola tabla deja la otra lista vacía; ninguna tabla falla. Una tabla reconocida cuyo cuerpo es una única fila de aviso (una celda con colspan igual al ancho) da lista vacía. Un
    jugador puede estar en llegadas y en salidas y tener varias filas en la misma lista (dos cesiones); solo falla la fila entera repetida (mismo jugador, club e importe).
    """
    sopa = _sopa(html)
    club = _titulo_de_pagina(sopa, "traspasos")
    llegadas: list[dict] = []
    salidas: list[dict] = []
    filas_llegadas: set[tuple] = set()
    filas_salidas: set[tuple] = set()
    encontradas = 0
    for tabla in sopa.find_all("table", class_="items"):
        mapa, ancho = _columnas(tabla)
        de_club = [etiqueta for etiqueta in COLUMNAS_CLUB_DE_TRASPASO if etiqueta in mapa]
        if not de_club and not ("Jugadores" in mapa and "Coste" in mapa):
            continue   # otra tabla de la página (clasificación, goleadores…)
        if len(de_club) != 1:
            raise _error("traspasos", "la tabla debe traer una, y solo una, de las columnas «Último club» o «Nuevo club»")
        _exigir(mapa, COLUMNAS_TRASPASO, "traspasos")
        llegada = de_club[0] == "Último club"
        destino, vistos = (llegadas, filas_llegadas) if llegada else (salidas, filas_salidas)
        destino.extend(_movimientos(tabla, mapa, ancho, de_club[0], vistos))
        encontradas += 1
    if not encontradas:
        raise _error("traspasos", "no hay tablas de llegadas («Último club») ni de salidas («Nuevo club»)")
    return {"club": club, "club_id": _id_de_pagina(sopa, "verein"), "temporada": _temporada(sopa), "llegadas": llegadas, "salidas": salidas}
