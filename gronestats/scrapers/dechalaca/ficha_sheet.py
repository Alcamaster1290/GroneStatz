"""Capa 2 PRIMARIA: parser de la ficha embebida como Google Sheet publicado.

Cada ficha de dechalaca embebe "La Ficha" completa como una hoja de cálculo de
Google publicada en HTML (`docs.google.com/spreadsheets/d/e/.../pubhtml`), vía un
`<iframe>` cuyo `src` está en el HTML ESTÁTICO del artículo. Ese pubhtml devuelve
un único `<table>` (~44 filas) con TODOS los datos del partido.

Este módulo:
  1. `extract_sheet_url(article_html)` -> localiza el src del iframe de la hoja.
  2. `parse_ficha_sheet(sheet_html, match=...)` -> parsea la tabla a un dict.

Es determinista (sin visión en runtime). La vía de visión (`lineup_extractor`)
es solo un fallback para fichas que no expongan su hoja publicada.

Layout de la tabla (verificado sobre el fixture alianza-lima-b-boys-b):
  La PRIMERA celda de cada fila es el número de fila del gutter de Google Sheets
  (1, 2, 3, ...); el contenido real empieza en la celda de índice 1.

  - Cabecera meta: filas con etiquetas EST (estadio), CIU (ciudad), FEC (fecha),
    HOR (hora), TOR (torneo) en la columna izquierda; ARB (árbitro) y asistentes
    en la derecha.
  - Fila de equipos+formaciones: "Alianza Lima B (4-2-3-1)" | "Sport Boys B (...)".
  - Fila de cabecera de jugadores: `# Jugadores 1A 2A TR Nota` (x2: local | visita).
  - Filas de jugadores (13 celdas: gutter + 6 local + 6 visita). Por bloque:
    [dorsal, nombre, 1A(min amarilla 1), 2A(min amarilla 2), TR(min roja), nota].
    Los primeros ~11 son titulares; el resto, suplentes.
  - Fila DT: `DT <nombre local> DT <nombre visita>`.
  - Cabecera de cambios: `MIN Entra Sale` (x2), seguida de las filas de cambios.
  - Cabecera de goles: `MIN Anotador Cuerpo Tipo` (x2), seguida de los goles.
  - Tanda de penales (solo si el partido se definió así): título «Definición de penales», cabecera `ORD Jugador Condición` (x2) y una fila por cobro, local a la
    izquierda y visitante a la derecha. Las hojas de 2020-2021 la titulan «Penales» y su cabecera dice `Ejecutante`.
"""
from __future__ import annotations

import difflib
import html as _html
import re
import unicodedata
from collections import Counter
from typing import Any

from bs4 import BeautifulSoup

from .models import Match
from .normalize import fold
from .repair import repair_sheet

__all__ = ["extract_sheet_url", "has_row_headers", "has_sheet_table", "parse_ficha_sheet", "penalty_totals"]

_LEGACY_SHEET_KEY_RE = re.compile(r"docs\.google\.com/spreadsheet/pub\?(?:[^#]*?&)?key=([\w-]+)")


# ---------------------------------------------------------------------------
# extract_sheet_url
# ---------------------------------------------------------------------------

def extract_sheet_url(article_html: str) -> str | None:
    """Devuelve el src del iframe de Google Sheets (pubhtml) o None si no existe.

    Hay otros iframes en la página (radio zeno.fm, Facebook); se elige SOLO el de Google Sheets: el formato
    actual `docs.google.com/spreadsheets/d/e/.../pubhtml` o el antiguo `docs.google.com/spreadsheet/pub?key=`
    de las fichas anteriores a 2025. Ese enlace hoy sirve un visor con JavaScript y sin tabla, que pide la hoja a
    `docs.google.com/spreadsheets/d/<clave>/pubhtml/sheet?headers=false&gid=0`: se devuelve esa ruta (la tabla
    llega sin la columna de números de fila; ver `has_row_headers`).
    El src se devuelve decodificado (`&amp;`->`&`).
    """
    soup = BeautifulSoup(article_html, "lxml")
    for iframe in soup.find_all("iframe"):
        src = "".join(_html.unescape(iframe.get("src") or "").split())   # algunas fichas parten la clave con saltos de línea y Google responde 404
        legacy = _LEGACY_SHEET_KEY_RE.search(src)
        if legacy:
            return f"https://docs.google.com/spreadsheets/d/{legacy.group(1)}/pubhtml/sheet?headers=false&gid=0"
        if "docs.google.com/spreadsheets" in src:
            return src
    return None


def has_row_headers(sheet_html: str) -> bool:
    """¿Cada fila empieza con su número (la columna `row-headers-background` de la hoja publicada)? La ruta `headers=false` no la trae."""
    return BeautifulSoup(sheet_html, "lxml").find("th", class_="row-headers-background") is not None


def has_sheet_table(sheet_html: str) -> bool:
    """¿Es una hoja publicada en HTML? Otras páginas de Google (el visor de Drive) no traen ninguna `<table>`."""
    return BeautifulSoup(sheet_html, "lxml").find("table") is not None


_SHEET_COMPETITION = re.compile(r"Liga\s?(\d)\s+(\d{4})\s*/")


def foreign_sheet_reason(sheet_html: str, *, match: Match, competition: tuple[int, int] | None = None) -> str | None:
    """Por qué la hoja enlazada no es la de este partido (el sitio a veces cuelga la de otro), o `None` si puede serlo.

    - Si el contenido no nombra a ninguno de los dos clubes, la hoja es de otro partido: el partido del índice existe pero su hoja no (se conserva sin alineaciones).
      Con que aparezca uno se acepta: los nombres del índice y de la hoja no siempre se escriben igual.
    - Si nombra a los clubes pero su título trae otra competición (`Liga2 2026 / Fase Regional ...`) que la `competition` (nivel, temporada) que se procesa, el partido es de
      esa otra competición y el índice lo listó de más."""
    soup = BeautifulSoup(sheet_html, "lxml")
    text = fold(soup.get_text(" ", strip=True))
    if not any(fold(club) in text for club in (match.local, match.visitante)):
        return "no nombra a ninguno de los dos clubes"
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    found = _SHEET_COMPETITION.search(title)
    if competition and found and (int(found[1]), int(found[2])) != competition:
        return f"la hoja es de Liga {found[1]} {found[2]}"
    return None


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).upper()


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _cell_texts(tr: Any) -> list[str]:
    """Textos de las celdas de una fila. NO expande colspans: cada <td>/<th> = 1 item."""
    return [_clean(c.get_text()) for c in tr.find_all(["td", "th"])]


def _to_int_minute(raw: str | None) -> int | None:
    """'92+' -> 92, "85'" -> 85, '46' -> 46, '' / '-' -> None."""
    if not raw:
        return None
    m = re.search(r"\d+", raw)
    return int(m.group()) if m else None


def _to_int(raw: str | None) -> int | None:
    if not raw or raw == "-":
        return None
    m = re.fullmatch(r"\d+", raw)
    return int(m.group()) if m else None


def _to_float(raw: str | None) -> float | None:
    if not raw or raw == "-":
        return None
    try:
        return float(raw.replace(",", "."))
    except ValueError:
        return None


def _norm_name(name: str) -> str:
    """Clave de comparación de nombres: sin acentos, sin espacios extra, mayúsculas."""
    return _strip_accents(_clean(name))


# ---------------------------------------------------------------------------
# parse_ficha_sheet
# ---------------------------------------------------------------------------

def parse_ficha_sheet(sheet_html: str, *, match: Match, row_headers: bool = True) -> dict:
    """`row_headers=False` si la tabla no trae la columna con el número de fila (ruta `pubhtml/sheet?headers=false`).

    `penales` es la tanda de un partido definido así (ver `_parse_penalties`) o `None` si la hoja no la trae."""
    soup = BeautifulSoup(sheet_html, "lxml")
    table = soup.find("table")
    if table is None:
        return {"meta": _empty_meta(), "goals": [], "lineups": [], "cards": [], "penales": None, "notes": []}

    # Cada fila lleva un gutter con el número de fila como primera celda; lo
    # descartamos para trabajar con las columnas reales de contenido.
    rows: list[list[str]] = []
    for tr in table.find_all("tr"):
        cells = _cell_texts(tr)
        rows.append(cells[1:] if cells and row_headers else cells)

    meta = _parse_meta(rows, match)
    lineups = _parse_lineups(rows, match)
    notes = _apply_substitutions(rows, lineups, match)
    cards = _parse_cards(rows, match)
    goals = _parse_goals(rows, match)
    notes += _resolve_scorers(goals, lineups, match)
    notes += repair_sheet(goals, lineups, match)
    penales, penalty_notes = _parse_penalties(rows, match)
    notes += penalty_notes

    return {"meta": meta, "goals": goals, "lineups": lineups, "cards": cards, "penales": penales, "notes": notes}


def _resolve_scorers(goals: list[dict], lineups: list[dict], match: Match) -> list[str]:
    """Reescribe al goleador con la grafía de la alineación cuando su nombre solo difiere por una errata o por nombres de pila de más o de menos.

    Se busca en la alineación del club del anotador (el rival, si es autogol) y solo se acepta un único candidato (ver `_similar_name`);
    si hay dos o ninguno el nombre se deja como está y el control de calidad lo señala. Cada cambio se anota."""
    notes: list[str] = []
    pools: dict[str, dict[str, str]] = {}
    for p in lineups:
        pools.setdefault(p["equipo"], {})[_norm_name(p["jugador"])] = p["jugador"]
    for goal in goals:
        club = (match.visitante if goal["equipo"] == match.local else match.local) if goal.get("es_autogol") else goal["equipo"]
        pool = pools.get(club, {})
        key = _norm_name(goal["jugador"])
        if key in pool:
            continue
        found = _similar_name(key, list(pool))
        if found:
            reason, name = found
            notes.append(f"gol de {club}: «{goal['jugador']}» se asoció a «{pool[name]}» {reason}")
            goal["jugador"] = pool[name]
    return notes


def _words(name: str) -> list[str]:
    return re.findall(r"[A-Z0-9]+", _norm_name(name))


def _contains_the_other(a: list[str], b: list[str]) -> bool:
    """¿Todas las palabras de uno están en el otro, que trae más? El más corto debe tener al menos dos (apellido y un nombre de pila): una sola no identifica."""
    small, big = sorted((set(a), set(b)), key=len)
    return len(small) >= 2 and small < big


def _same_letters_moved(a: list[str], b: list[str]) -> bool:
    """¿Mismas palabras salvo una, escrita con las mismas letras en otro orden (`Áxel` / `Álex`)? Con al menos dos palabras: el apellido coincide."""
    only_a, only_b = Counter(a) - Counter(b), Counter(b) - Counter(a)
    if len(a) < 2 or sum(only_a.values()) != 1 or sum(only_b.values()) != 1:
        return False
    (x,), (y,) = only_a, only_b
    return sorted(x) == sorted(y)


def _similar_name(key: str, pool: list[str]) -> tuple[str, str] | None:
    """(motivo, nombre) del único nombre de `pool` que se parece a `key`, o `None` si no hay ninguno o hay dos.

    Se prueba de lo más a lo menos estricto: a una errata de distancia (`_CLOSE_NAME_RATIO`), con nombres de pila de más o de menos
    (`Cuero, José` / `Cuero, José Adalberto`) y con un nombre de pila de las mismas letras en otro orden. Dos candidatos del mismo criterio no se desempatan."""
    words = _words(key)
    criteria = (
        ("por parecido", difflib.get_close_matches(key, pool, n=2, cutoff=_CLOSE_NAME_RATIO)),
        ("por nombres de pila de más o de menos", [n for n in pool if _contains_the_other(words, _words(n))]),
        ("por las mismas letras en otro orden", [n for n in pool if _same_letters_moved(words, _words(n))]),
    )
    for reason, names in criteria:
        if names:
            return (reason, names[0]) if len(names) == 1 else None
    return None


def _empty_meta() -> dict:
    return {
        "fecha": None,
        "arbitro": None,
        "estadio": None,
        "dt_local": None,
        "dt_visitante": None,
    }


# --- meta -------------------------------------------------------------------

# etiqueta (sin acentos) -> valor está en la celda siguiente de la MISMA fila
_META_LABELS = {
    "EST": "estadio",
    "FEC": "fecha",
    "ARB": "arbitro",
}


def _parse_meta(rows: list[list[str]], match: Match) -> dict:
    meta = _empty_meta()
    for cells in rows:
        for i, raw in enumerate(cells):
            label = _strip_accents(raw)
            key = _META_LABELS.get(label)
            if key and meta[key] is None and i + 1 < len(cells):
                value = cells[i + 1]
                meta[key] = value or None
        # Fila de DTs: "DT <local> DT <visita>"
        if cells and _strip_accents(cells[0]) == "DT":
            dts = [
                cells[i + 1]
                for i, raw in enumerate(cells)
                if _strip_accents(raw) == "DT" and i + 1 < len(cells)
            ]
            if dts:
                meta["dt_local"] = dts[0] or None
            if len(dts) > 1:
                meta["dt_visitante"] = dts[1] or None
    return meta


# --- lineups ----------------------------------------------------------------

_MAX_STARTERS = 11


def _find_player_header(rows: list[list[str]]) -> int | None:
    """Índice de la fila de cabecera de jugadores (`# Jugadores 1A 2A TR Nota`)."""
    for idx, cells in enumerate(rows):
        norm = [_strip_accents(c) for c in cells]
        if "JUGADORES" in norm and "NOTA" in norm and "#" in cells:
            return idx
    return None


def _is_player_row(cells: list[str]) -> bool:
    """Fila de jugador: 12 columnas de contenido (6 local + 6 visita)."""
    return len(cells) >= 12


def _parse_lineups(rows: list[list[str]], match: Match) -> list[dict]:
    header = _find_player_header(rows)
    if header is None:
        return []

    lineups: list[dict] = []
    count = {match.local: 0, match.visitante: 0}

    for cells in rows[header + 1:]:
        if not _is_player_row(cells):
            # primera fila no-jugador tras la cabecera => fin de la sección
            break
        left = cells[0:6]
        right = cells[6:12]
        for block, equipo in ((left, match.local), (right, match.visitante)):
            dorsal_raw, name = block[0], block[1]
            if not name or name == "-":
                continue
            n = count[equipo]
            count[equipo] = n + 1
            nota = _to_float(block[5]) if len(block) > 5 else None
            # es_titular se decide por POSICIÓN de la fila: la hoja lista primero a
            # los 11 titulares y luego a los suplentes, así que los primeros
            # `_MAX_STARTERS` de cada equipo se marcan como titulares. Después,
            # `_apply_substitutions` baja a False a los que entraron desde el banco;
            # y `validate_record` (que exige 10–11 titulares por equipo) es la red de
            # seguridad si el orden de la hoja no respetara esta convención.
            lineups.append(
                {
                    "equipo": equipo,
                    "jugador": name,
                    "dorsal": _to_int(dorsal_raw),
                    "posicion": None,  # la hoja no trae posición por jugador
                    "es_titular": n < _MAX_STARTERS,
                    "min_entra": None,
                    "min_sale": None,
                    "nota": nota,
                }
            )
    return lineups


# --- substitutions (min_entra / min_sale) -----------------------------------

def _find_subs_header(rows: list[list[str]]) -> int | None:
    for idx, cells in enumerate(rows):
        norm = [_strip_accents(c) for c in cells]
        if "ENTRA" in norm and "SALE" in norm and "MIN" in norm:
            return idx
    return None


_CLOSE_NAME_RATIO = 0.9


def _lookup_player(by_name: dict[str, dict], raw: str, equipo: str, notes: list[str], *, entering: bool) -> dict | None:
    """El jugador de la alineación al que se refiere un nombre de la tabla de cambios.

    Primero por nombre normalizado. Si hay una errata en la hoja (`Lucc/a` por `Lucca`), se acepta el único nombre
    del mismo equipo que se le parece mucho y se anota. Si el nombre de pila no coincide (`Mejía, Hiroshi` por
    `Mejía, Yamil`), se acepta al único jugador del equipo con ese apellido, si puede hacer ese cambio, y se anota;
    si hay dos o ninguno no se adivina y se anota igual."""
    key = _norm_name(raw)
    player = by_name.get(key)
    if player is not None:
        return player
    close = difflib.get_close_matches(key, list(by_name), n=2, cutoff=_CLOSE_NAME_RATIO)
    if len(close) == 1:
        notes.append(f"cambio de {equipo}: «{raw}» se asoció a «{by_name[close[0]]['jugador']}» por parecido")
        return by_name[close[0]]
    surname = _surname(raw)
    same_surname = [p for p in by_name.values() if surname and _surname(p["jugador"]) == surname]
    if len(same_surname) == 1 and _can_take_the_change(same_surname[0], entering=entering):
        notes.append(f"cambio de {equipo}: «{raw}» se asoció a «{same_surname[0]['jugador']}» por apellido")
        return same_surname[0]
    notes.append(f"cambio de {equipo}: «{raw}» no está en la alineación")
    return None


def _can_take_the_change(player: dict, *, entering: bool) -> bool:
    """Quien entra viene del banco y aún no había entrado; quien sale aún no había salido."""
    if entering:
        return not player["es_titular"] and player["min_entra"] is None
    return player["min_sale"] is None


def _surname(name: str) -> str:
    """Apellido normalizado de `Apellido, Nombre`; vacío si el nombre no trae coma."""
    return _norm_name(name.split(",", 1)[0]) if "," in name else ""


def _apply_substitutions(rows: list[list[str]], lineups: list[dict], match: Match) -> list[str]:
    """Best-effort: mapea min_entra (suplente que "Entra") y min_sale (titular que "Sale").

    Layout por fila de cambio (celdas de contenido, sin gutter), un bloque por
    equipo: [MIN, Entra(nombre), Sale(nombre)]. El bloque izquierdo es del local y
    el derecho del visitante, igual que en la sección de jugadores.

    El emparejamiento por nombre normalizado es POR EQUIPO: se construye un índice
    nombre->jugador para el local y otro para el visitante, y cada bloque se resuelve
    contra el índice de SU equipo. Así, cuando un mismo apellido/nombre normalizado
    existe en ambas escuadras, un cambio del local nunca toca a un jugador del
    visitante (ni viceversa), evitando escribir min_entra/min_sale/es_titular en el
    jugador equivocado.
    """
    notes: list[str] = []
    header = _find_subs_header(rows)
    if header is None:
        return notes

    by_name_local: dict[str, dict] = {}
    by_name_visitante: dict[str, dict] = {}
    for p in lineups:
        index = by_name_local if p["equipo"] == match.local else by_name_visitante
        index.setdefault(_norm_name(p["jugador"]), p)

    for cells in rows[header + 1:]:
        # Fin de sección: fila que ya no tiene el patrón de cambios...
        if len(cells) < 6:
            break
        # ...o la cabecera de la sección siguiente (goles: `MIN Anotador Cuerpo Tipo`). Sin este corte, las
        # filas de goles se leían como cambios y el anotador quedaba como suplente que "entró" al minuto del gol.
        if _strip_accents(cells[0]) == "MIN":
            break
        # Un cambio siempre trae su minuto (o `-` si ese lado no tuvo): la leyenda `Capitán / La figura / MIN ...`
        # que sigue en los partidos sin goles no lo trae y no es un cambio.
        if not any(re.match(r"\d", c) for c in (cells[0], cells[3])):
            break
        # Bloque izquierdo -> local ; bloque derecho -> visitante.
        blocks = (
            (cells[0], cells[1], cells[2], by_name_local, match.local),
            (cells[3], cells[4], cells[5], by_name_visitante, match.visitante),
        )
        any_valid = False
        for minute_raw, entra, sale, by_name, equipo in blocks:
            minute = _to_int_minute(minute_raw)
            if entra and entra != "-":
                any_valid = True
                p = _lookup_player(by_name, entra, equipo, notes, entering=True)
                if p is not None:
                    p["min_entra"] = minute
                    p["es_titular"] = False
            if sale and sale != "-":
                any_valid = True
                p = _lookup_player(by_name, sale, equipo, notes, entering=False)
                if p is not None:
                    p["min_sale"] = minute
        if not any_valid:
            break
    return notes


# --- cards ------------------------------------------------------------------

def _parse_cards(rows: list[list[str]], match: Match) -> list[dict]:
    """Tarjetas desde las columnas 1A/2A (amarillas) y TR (roja) de cada jugador."""
    header = _find_player_header(rows)
    if header is None:
        return []

    cards: list[dict] = []
    for cells in rows[header + 1:]:
        if not _is_player_row(cells):
            break
        left = cells[0:6]
        right = cells[6:12]
        for block, equipo in ((left, match.local), (right, match.visitante)):
            name = block[1]
            if not name or name == "-":
                continue
            # 1A, 2A -> amarillas ; TR -> roja
            for yellow_raw in (block[2], block[3]):
                if yellow_raw and yellow_raw != "-":
                    cards.append(
                        {
                            "equipo": equipo,
                            "jugador": name,
                            "tipo": "amarilla",
                            "minuto": _to_int_minute(yellow_raw),
                        }
                    )
            red_raw = block[4]
            if red_raw and red_raw != "-":
                cards.append(
                    {
                        "equipo": equipo,
                        "jugador": name,
                        "tipo": "roja",
                        "minuto": _to_int_minute(red_raw),
                    }
                )
    return cards


# --- goals ------------------------------------------------------------------

def _find_goals_header(rows: list[list[str]]) -> int | None:
    for idx, cells in enumerate(rows):
        norm = [_strip_accents(c) for c in cells]
        if "ANOTADOR" in norm and "MIN" in norm:
            return idx
    return None


def _parse_goals(rows: list[list[str]], match: Match) -> list[dict]:
    """Goles: por fila, bloque local [MIN, Anotador, Cuerpo, Tipo] y bloque visita.

    El anotador vacío indica que ese lado no marcó en esa fila. El bloque es el del equipo al que se le acredita el
    gol: en un autogol (`Tipo` = «Autogol») el anotador juega en el club rival.
    """
    header = _find_goals_header(rows)
    if header is None:
        return []

    goals: list[dict] = []
    for cells in rows[header + 1:]:
        if len(cells) < 8:
            break
        # La leyenda que sigue a los goles («Capitán | | La figura | MIN | Tarjeta amarilla…») no es un gol, aunque a veces traiga un número suelto en MIN.
        if _strip_accents(cells[1]) == "CAPITAN" or _strip_accents(cells[3]) == "LA FIGURA":
            break
        if len(cells) > 8 and not any(cells[4:-4]):
            cells = cells[:4] + cells[-4:]   # alguna fila llega con celdas vacías de más entre los dos bloques y el de la visita queda desplazado
        blocks = (
            (cells[0], cells[1], cells[3], match.local),   # MIN, Anotador, Tipo, equipo
            (cells[4], cells[5], cells[7], match.visitante),
        )
        row_had_goal = False
        for minute_raw, scorer, tipo, equipo in blocks:
            minute = _to_int_minute(minute_raw)   # None si el autor dejó el minuto vacío: sigue siendo un gol
            if scorer and scorer != "-":
                row_had_goal = True
                goals.append(
                    {
                        "equipo": equipo,
                        "jugador": scorer,
                        "minuto": minute,
                        "es_autogol": _strip_accents(tipo) == "AUTOGOL",
                    }
                )
        if not row_had_goal:
            break
    return goals


# --- penales ----------------------------------------------------------------

_PENALTY_TITLES = {"DEFINICION DE PENALES", "PENALES"}   # las hojas recientes titulan la sección «Definición de penales»; las de 2020-2021, «Penales»
_KNOWN_CONDITIONS = {"CONVERTIDO", "ATAJADO", "ESTRELLADO", "DESVIADO"}   # las condiciones vistas en las hojas; cualquier otra se conserva pero se avisa


def _find_penalties_header(rows: list[list[str]]) -> int | None:
    """Índice de la cabecera `ORD Jugador Condición` (x2) de la tanda: la fila que sigue al título de la sección. Las hojas antiguas dicen `Ejecutante` en vez de `Jugador`."""
    for idx, cells in enumerate(rows[:-1]):
        if cells and _strip_accents(cells[0]) in _PENALTY_TITLES:
            following = rows[idx + 1]
            if following and _strip_accents(following[0]) == "ORD":
                return idx + 1
    return None


def _club_named_by(header: str, match: Match) -> str | None:
    """El club del partido que nombra el encabezado de equipo de la hoja (`Unión Comercio (4-3-2-1)`), o `None` si no nombra a ninguno.

    Se compara por palabras completas y sin tildes. Si nombra a los dos (un filial: `Alianza Lima` y `Alianza Lima B`) gana el de nombre más largo."""
    text = f" {fold(header)} "
    named = [club for club in (match.local, match.visitante) if f" {fold(club)} " in text]
    return max(named, key=lambda club: len(fold(club))) if named else None


def _penalty_blocks(rows: list[list[str]], match: Match) -> tuple[bool, str | None]:
    """(¿los bloques de la hoja van al revés del partido?, aviso) según la fila de equipos que antecede a la cabecera de jugadores (`FC Carlos Stein (5-trapecio-1) | Unión Comercio (4-3-2-1)`).

    Normalmente el bloque izquierdo es el local, pero no siempre (Comercio-Stein 2021 lista a Stein a la izquierda siendo el visitante). Se asigna por el nombre del equipo del encabezado;
    si no hay forma de saber cuál encabeza cuál (no hay fila de equipos o sus nombres no son los del partido) se asume izquierdo = local y se avisa."""
    header = _find_player_header(rows)
    names = [c for c in rows[header - 1] if c] if header else []
    if len(names) == 2:
        left, right = (_club_named_by(name, match) for name in names)
        if (left, right) == (match.local, match.visitante):
            return False, None
        if (left, right) == (match.visitante, match.local):
            return True, f"tanda de penales: la hoja lista a «{names[0]}» a la izquierda y a «{names[1]}» a la derecha, al revés del partido ({match.local} - {match.visitante}): bloques invertidos; se asignó cada bloque por el nombre de su equipo"
        why = f"el encabezado dice «{names[0]}» y «{names[1]}»"
    else:
        why = "la hoja no trae la fila con los nombres de los equipos"
    return False, f"tanda de penales: no se pudo saber a qué equipo corresponde cada bloque de la hoja ({why}); se asumió que el bloque de la izquierda es el local ({match.local})"


def _parse_penalties(rows: list[list[str]], match: Match) -> tuple[dict | None, list[str]]:
    """La tanda de penales de la hoja y los avisos de lo que no se reconoció, o `(None, [])` si la hoja no trae la sección (o trae la plantilla vacía).

    Por fila, un bloque izquierdo `[ORD, Jugador, Condición]` y uno derecho. Cada bloque es de un equipo que se decide por el nombre del encabezado de equipos (ver `_penalty_blocks`),
    nunca por la paridad de ORD: cobra primero quien cobre primero (en Chankas CYC-Alianza Universidad 2023 el local trae los ORD pares y el visitante los impares).
    Los cobros que no se patearon vienen como `-` y se omiten. Devuelve `{"local": [{"orden": 1, "jugador": "...", "resultado": "Convertido"}, ...], "visitante": [...]}`
    (local y visitante del partido); el total de cada equipo es el número de `Convertido` (ver `penalty_totals`)."""
    header = _find_penalties_header(rows)
    if header is None:
        return None, []

    tanda: dict[str, list[dict]] = {"izquierdo": [], "derecho": []}
    notes: list[str] = []
    for cells in rows[header + 1:]:
        # la tanda termina en la primera fila sin número de cobro en ninguno de sus dos lados (`Incidencias`, la leyenda de colores, filas vacías); un lado sin patear puede traer `-` en su ORD
        if len(cells) < 6 or not any(re.fullmatch(r"\d+", cells[i]) for i in (0, 3)):
            break
        for block, side in ((cells[0:3], "izquierdo"), (cells[3:6], "derecho")):
            orden, jugador, resultado = block
            if not jugador or jugador == "-":
                continue
            if _strip_accents(resultado) not in _KNOWN_CONDITIONS:
                notes.append(f"tanda de penales (bloque {side}): condición «{resultado}» desconocida para {jugador}; no cuenta como convertido")
            tanda[side].append({"orden": _to_int(orden), "jugador": jugador, "resultado": resultado})
    if not tanda["izquierdo"] and not tanda["derecho"]:
        return None, []   # la plantilla de la sección sin ningún cobro no es una tanda de 0-0
    swapped, blocks_note = _penalty_blocks(rows, match)
    if blocks_note:
        notes.insert(0, blocks_note)
    left, right = (tanda["derecho"], tanda["izquierdo"]) if swapped else (tanda["izquierdo"], tanda["derecho"])
    return {"local": left, "visitante": right}, notes


def penalty_totals(tanda: dict) -> tuple[int, int]:
    """(penales del local, penales del visitante) de la tanda que devuelve `parse_ficha_sheet`: el número de cobros `Convertido` de cada equipo."""
    local, visitante = (sum(1 for cobro in tanda[side] if _strip_accents(cobro["resultado"]) == "CONVERTIDO") for side in ("local", "visitante"))
    return local, visitante
