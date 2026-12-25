"""Lector local de las fichas de partido de Transfermarkt (pestaña de alineaciones), guardadas a mano como HTML. No abre la red: recibe el texto de la página.

Uso privado (plan `docs/superpowers/plans/2026-12-21-transfermarkt-referencia-privada.md`): las páginas viven en `gronestats/data/transfermarkt/muestra/` (ignorada por git) y nada
suyo se versiona. Las pruebas usan HTML inventado con la misma estructura.

`leer_ficha(html)` devuelve el partido, los dos equipos y, por equipo, titulares y suplentes en el orden en que la página los muestra. Cada jugador trae `orden`, `dorsal`, `nombre`,
`jugador_id`, `edad`, `posicion`, `valor_eur`, `capitan` y `nacionalidades` (lista de países en el orden de las banderas de la página, sin repetidos; `[]` si no hay bandera; este
último campo es una ampliación del contrato original). Lo que la página no trae queda en `None`, `[]` o `False`: no se deduce ni se rellena.

Falla en vez de perder datos: una página que no es una ficha de alineaciones, una caja con un rótulo que no es «Formación inicial», «Banquillo» ni «Entrenador», una caja «Formación inicial» sin jugadores, una fila de jugador sin su tabla interna o sin celda de dorsal,
una edad que no es «(NN Años)», una bandera sin nombre o un mismo `jugador_id` repetido en una lista lanzan `ValueError("ficha no reconocida: …")` (o el de `tm_comun` para un valor o
una fecha con formato desconocido).

Estructura que se lee (por etiqueta, clase y rótulo, no por posición en el texto):
- Cabecera `.sb-spielbericht-head`: competición, `.sb-team.sb-heim` y `.sb-gast` (club y enlace `/verein/<id>`), `.sb-endstand` (goles) y `.sb-datum`.
- Tres filas `.sb-formation` con una caja por equipo y el rótulo en su `h2`: «Formación inicial», «Banquillo» y «Entrenador». Cada jugador es una fila `tr` con `td.rueckennummer`
  (dorsal y posición en el título), un enlace `a.wichtig` (`/spieler/<id>`), la edad «(25 Años)», la posición y el valor «Posición, valor», si es capitán `.kapitaenicon-table`, y
  en la tercera celda, fuera de la tabla interna, una bandera `img.flaggenrahmen` por nacionalidad.
- El id del partido sale del enlace canónico: el primer `/spielbericht/` de la página suele ser otro partido (la ida, la jornada).
"""

from __future__ import annotations

import re
import sys
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tm_comun  # noqa: E402  (el import depende del sys.path de arriba)

ROTULOS = {"formación inicial": "titulares", "banquillo": "suplentes", "entrenador": "entrenador"}
EDAD = re.compile(r"^\((?P<edad>\d{1,3})\s*a[ñn]os\)$", re.IGNORECASE)   # «(25 Años)», y nada más en la celda
GOLES_AL_FINAL = re.compile(r"^\s*(?P<local>\d+)\s*:\s*(?P<visitante>\d+)")   # «1:0» al principio del texto (el descanso va en otro nodo)
FECHA_TITULO = re.compile(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b")
FECHA_ENLACE = re.compile(r"/datum/(?P<fecha>\d{4}-\d{2}-\d{2})\b")
# Una formación escrita («4-3-3», «4-2-3-1»): de tres a cinco cifras sueltas unidas por guiones que suman los diez jugadores de campo
ESQUEMA = re.compile(r"(?<![\d\-.,/:])\d(?:-\d){2,4}(?![\d\-])")
POSICION_EN_ESTILO = ("left", "top")


def _no_reconocida(motivo: str, titulo: str = "") -> ValueError:
    return ValueError(f"ficha no reconocida: {motivo}" + (f" (título: {titulo[:80]!r})" if titulo else ""))


def _id_del_partido(sopa: BeautifulSoup) -> int | None:
    ident = tm_comun.id_de_enlace(tm_comun.enlace_canonico(sopa), "spielbericht")
    if ident is not None:
        return ident
    nodo = sopa.select_one("span.oddsServe[data-match]")
    return int(nodo["data-match"]) if nodo and nodo["data-match"].isdigit() else None


def _es_pestana_de_alineaciones(sopa: BeautifulSoup) -> bool:
    return "/aufstellung/" in (tm_comun.enlace_canonico(sopa) or "")


def _fecha(sopa: BeautifulSoup, titulo: str) -> str | None:
    encontrada = FECHA_TITULO.search(titulo)
    if encontrada:
        return tm_comun.fecha_a_iso(encontrada.group())   # «15/03/31» falla: no se adivina el siglo
    enlace = sopa.select_one(".sb-datum a[href*='/datum/']")
    desde_enlace = FECHA_ENLACE.search(enlace["href"]) if enlace else None
    return date.fromisoformat(desde_enlace["fecha"]).isoformat() if desde_enlace else None


def _goles(sopa: BeautifulSoup) -> tuple[int | None, int | None]:
    final = sopa.select_one(".sb-endstand")
    if final is None:
        return None, None
    primero = next((t for t in final.find_all(string=True, recursive=False) if tm_comun.limpio(t)), "")   # el descanso «(0:0)» va en un div hijo
    encontrado = GOLES_AL_FINAL.match(primero)
    return (int(encontrado["local"]), int(encontrado["visitante"])) if encontrado else (None, None)


def _equipo_de_cabecera(cabecera, clase: str, titulo: str) -> tuple[str, int | None]:
    caja = cabecera.select_one(f".sb-team.{clase}")
    enlace = caja.select_one("a.sb-vereinslink") if caja else None
    nombre = tm_comun.limpio(enlace.get_text()) if enlace else ""
    if not nombre:
        raise _no_reconocida(f"la cabecera no trae el club «{clase}»", titulo)
    return nombre, tm_comun.id_de_enlace(enlace.get("href"), "verein")


def _edad(enlace) -> int | None:
    """La edad de la celda del nombre: lo que queda junto al enlace debe ser «(NN Años)»; solo una celda vacía da None."""
    resto = tm_comun.limpio(" ".join(t for t in enlace.parent.find_all(string=True) if t.find_parent("a", class_="wichtig") is None))
    if not resto:
        return None
    encontrada = EDAD.match(resto)
    if encontrada is None:
        raise _no_reconocida(f"edad con formato desconocido: {resto!r}")
    return int(encontrada["edad"])


def _nacionalidades(fila) -> list[str]:
    """Los países de las banderas de la fila (fuera de la tabla interna, donde va el retrato), en el orden de la página y sin repetir."""
    paises: list[str] = []
    for bandera in fila.find_all("img", class_="flaggenrahmen"):
        if bandera.find_parent("table", class_="inline-table") is not None:
            continue
        pais = tm_comun.limpio(bandera.get("title") or bandera.get("alt"))
        if not pais:
            raise _no_reconocida("una bandera de la fila no trae el nombre del país")
        if pais not in paises:
            paises.append(pais)
    return paises


def _leer_jugador(fila, orden: int) -> dict:
    celda = fila.find("td", class_="rueckennummer", recursive=False)
    enlace = fila.select_one("a.wichtig")
    nombre = tm_comun.limpio(enlace.get_text() if enlace else "") or tm_comun.limpio(enlace.get("title") if enlace else "")
    if not nombre:
        raise _no_reconocida("una fila de jugador no trae el nombre")
    internas = fila.find("table", class_="inline-table")
    if internas is None:
        raise _no_reconocida(f"la fila de un jugador no trae su tabla interna (nombre, edad, posición y valor): {nombre!r}")
    nodo_dorsal = celda.select_one(".rn_nummer") or celda
    dorsal = tm_comun.limpio(nodo_dorsal.get_text())

    lineas = internas.find_all("tr")
    linea = tm_comun.limpio(lineas[1].get_text(" ")) if len(lineas) > 1 else ""   # «Posición, valor»; el valor puede faltar
    posicion = tm_comun.limpio(celda.get("title"))
    valor = None
    if "," in linea:
        posicion_linea, texto_valor = (parte.strip() for parte in linea.split(",", 1))   # la posición no lleva coma; el valor sí («4,56 M€»)
        valor = tm_comun.valor_en_euros(texto_valor)
        posicion = posicion or posicion_linea
    elif linea.endswith("€"):
        valor = tm_comun.valor_en_euros(linea)
    else:
        posicion = posicion or linea

    return {
        "orden": orden,
        "dorsal": int(dorsal) if dorsal.isdigit() else None,
        "nombre": nombre,
        "jugador_id": tm_comun.id_de_enlace(enlace.get("href"), "spieler"),
        "edad": _edad(enlace),
        "posicion": posicion or None,
        "valor_eur": valor,
        "capitan": fila.select_one(".kapitaenicon-table") is not None,
        "nacionalidades": _nacionalidades(fila),
    }


def _leer_jugadores(caja, rotulo: str) -> list[dict]:
    """Los jugadores de una caja «titulares» o «suplentes»; falla si la caja trae filas sin dorsal, si faltan los titulares o si un jugador sale dos veces."""
    tabla = caja.find("table", class_="items")
    filas = [tr for tr in tabla.find_all("tr") if tr.find_parent("table") is tabla] if tabla is not None else []   # las `tr` de la tabla interna no cuentan
    if not filas:
        if rotulo == "titulares" or caja.select_one("a[href*='/spieler/']") is not None:
            raise _no_reconocida(f"la caja de {rotulo} no trae ninguna fila de jugador")
        return []   # un banquillo vacío sin ningún jugador dentro
    if any(tr.find("td", class_="rueckennummer", recursive=False) is None for tr in filas):
        raise _no_reconocida(f"una fila de {rotulo} no trae la celda de dorsal (`rueckennummer`)")
    jugadores = [_leer_jugador(fila, orden) for orden, fila in enumerate(filas, start=1)]
    ids = [jugador["jugador_id"] for jugador in jugadores if jugador["jugador_id"] is not None]
    repetidos = sorted({ident for ident in ids if ids.count(ident) > 1})
    if repetidos:
        raise _no_reconocida(f"la lista de {rotulo} repite al jugador {repetidos}")
    return jugadores


def _formacion_escrita(caja) -> str | None:
    """La formación solo si la página la escribe en la caja del equipo (fuera de la tabla de jugadores) y suma diez jugadores de campo."""
    partes = [
        t for t in caja.find_all(string=True)
        if type(t) is NavigableString and t.parent.name not in ("script", "style") and t.find_parent("table", class_="items") is None
    ]
    for encontrada in ESQUEMA.finditer(tm_comun.limpio(" ".join(partes))):
        if sum(int(cifra) for cifra in encontrada.group().split("-")) == 10:
            return encontrada.group()
    return None


def _coloca(nodo) -> bool:
    """Un elemento con su propio par de coordenadas: `left` y `top` en el estilo (no `margin-left`), o `data-x` y `data-y`."""
    estilo = nodo.get("style") or ""
    en_estilo = all(re.search(rf"(?<![\w-]){lado}\s*:", estilo) for lado in POSICION_EN_ESTILO)
    return en_estilo or (nodo.has_attr("data-x") and nodo.has_attr("data-y"))


def _ids_colocados(sopa: BeautifulSoup) -> set[int]:
    """Jugadores que la página coloca uno a uno: un elemento con coordenadas cuyo contenido es exactamente un jugador (un contenedor con todos no cuenta)."""
    colocados: set[int] = set()
    for nodo in sopa.find_all(_coloca):
        enlaces = ([nodo] if nodo.name == "a" else []) + nodo.find_all("a", href=True)
        ids = {tm_comun.id_de_enlace(enlace.get("href"), "spieler") for enlace in enlaces} - {None}
        if len(ids) == 1:
            colocados |= ids
    return colocados


def _cajas_por_lado(sopa: BeautifulSoup, ids_clubes: tuple[int | None, int | None], titulo: str) -> dict[str, dict[str, object]]:
    """Las cajas «Formación inicial», «Banquillo» y «Entrenador» de cada lado, emparejadas por el id del club o, si no lo hay, por su columna."""
    cajas: dict[str, dict[str, object]] = {"local": {}, "visitante": {}}
    filas = sopa.select(".sb-formation")
    for fila in filas:
        for columna, caja in enumerate(fila.select("div.box")):
            cabecera = caja.find("h2")
            texto = tm_comun.limpio(cabecera.get_text()) if cabecera else ""
            clave = ROTULOS.get(ESQUEMA.sub("", texto).strip(" :()-").casefold())   # el rótulo puede llevar la formación escrita al lado
            if clave is None:   # una caja con otro rótulo (p. ej. un «Banquillo» renombrado) no se ignora: sus jugadores se perderían sin aviso
                raise _no_reconocida(f"rótulo desconocido en las filas de alineación: {texto!r}", titulo)
            enlace = cabecera.find("a", href=True)
            id_caja = tm_comun.id_de_enlace(enlace["href"], "verein") if enlace else None
            if id_caja is not None and ids_clubes[0] != ids_clubes[1] and id_caja in ids_clubes:
                lado = "local" if id_caja == ids_clubes[0] else "visitante"
            else:
                lado = "local" if columna == 0 else "visitante"
            if clave in cajas[lado]:
                raise _no_reconocida(f"el bloque «{clave}» aparece repetido", titulo)
            cajas[lado][clave] = caja
    if filas and not any("titulares" in lado for lado in cajas.values()):
        raise _no_reconocida("las filas de alineación no traen ningún rótulo «Formación inicial»", titulo)
    return cajas


def leer_ficha(html: str) -> dict:
    """La ficha de partido de una página de alineaciones; ver el docstring del módulo para el contenido y los fallos."""
    sopa = BeautifulSoup(html, "html.parser")
    titulo = tm_comun.limpio(sopa.title.get_text()) if sopa.title else ""
    cabecera = sopa.select_one(".sb-spielbericht-head")
    if cabecera is None:
        raise _no_reconocida("la página no trae la cabecera del partido", titulo)
    if not sopa.select_one(".sb-formation") and not _es_pestana_de_alineaciones(sopa):
        raise _no_reconocida("la página no trae bloques de alineación ni es la pestaña de alineaciones", titulo)

    local, id_local = _equipo_de_cabecera(cabecera, "sb-heim", titulo)
    visitante, id_visitante = _equipo_de_cabecera(cabecera, "sb-gast", titulo)
    cajas = _cajas_por_lado(sopa, (id_local, id_visitante), titulo)
    colocados = _ids_colocados(sopa)
    goles_local, goles_visitante = _goles(sopa)
    competicion = cabecera.select_one(".direct-headline__header")

    equipos = []
    for lado, club, club_id in (("local", local, id_local), ("visitante", visitante, id_visitante)):
        propias = cajas[lado]
        titulares = _leer_jugadores(propias["titulares"], "titulares") if "titulares" in propias else []
        suplentes = _leer_jugadores(propias["suplentes"], "suplentes") if "suplentes" in propias else []
        entrenador = propias["entrenador"].select_one("a.wichtig") if "entrenador" in propias else None
        equipos.append({
            "lado": lado,
            "club": club,
            "club_id": club_id,
            "formacion_escrita": _formacion_escrita(propias["titulares"]) if "titulares" in propias else None,
            "entrenador": tm_comun.limpio(entrenador.get_text()) or None if entrenador else None,
            "hay_coordenadas": any(jugador["jugador_id"] in colocados for jugador in titulares),
            "titulares": titulares,
            "suplentes": suplentes,
        })

    return {
        "partido_id": _id_del_partido(sopa),
        "titulo": titulo,
        "fecha": _fecha(sopa, titulo),
        "competicion": tm_comun.limpio(competicion.get_text()) or None if competicion else None,
        "local": local,
        "visitante": visitante,
        "goles_local": goles_local,
        "goles_visitante": goles_visitante,
        "equipos": equipos,
    }
