"""Normalización de lo extraído de las fichas: texto, personas, jugadores y fechas.

Las fichas no traen identificadores: un jugador o un técnico es solo un nombre escrito a mano en una hoja de
cálculo, con tildes, mayúsculas, orden (`Apellido, Nombre` o `Nombre Apellido`) y erratas que cambian de un partido
a otro. Este módulo les da una clave estable sin inventar identidades:

* se unen solas las grafías que solo difieren en tildes, mayúsculas, espacios, puntuación u orden de las palabras;
* las que difieren en letras (`Whilder` / `Wildher` / `Torrres`) NO se unen: se listan para revisar, con el dorsal y
  los partidos como evidencia, y la decisión queda en una tabla versionada de alias;
* dos grafías que aparecen en el mismo partido del mismo club son dos personas y nunca se unen.
"""
from __future__ import annotations

import csv
import difflib
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

FUZZY_MIN_RATIO = 0.88

_DATE_RE = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4,5})")
_WEEKDAYS = {"lunes": 0, "martes": 1, "miercoles": 2, "jueves": 3, "viernes": 4, "sabado": 5, "domingo": 6}


def clean_text(value: object) -> str | None:
    """Texto sin espacios de más y en NFC; `None` si queda vacío o es el guion de «sin dato» de la hoja."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(value))).strip()
    return None if text in ("", "-") else text


def fold(value: object) -> str:
    """Minúsculas, sin tildes ni puntuación, palabras separadas por un espacio."""
    base = unicodedata.normalize("NFKD", clean_text(value) or "")
    base = "".join(c for c in base if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", base).strip()


_NAME_KEEP = " ,'.-"
_APOSTROPHES = {ord(char): "'" for char in "\u2019\u00b4`\u02bc\u2018"}


def clean_player_name(value: object) -> str | None:
    """El nombre de un jugador sin el ruido de la hoja: símbolos sueltos (`Jef}erson` -> `Jeferson`), comas dobles o de más y espacios.

    Se conservan letras (con tildes), dígitos (dos jugadores no se funden por un número), espacios, apóstrofos, guiones y puntos. La primera coma separa el apellido del nombre; las demás se vuelven espacios
    (`Castillo, Jesús, Abdallah` -> `Castillo, Jesús Abdallah`). Sin letras queda `None`."""
    text = clean_text(value)
    if text is None:
        return None
    text = text.translate(_APOSTROPHES)   # `D´Alessandro`, `D’Alessandro`... valen lo mismo que `D'Alessandro`
    text = "".join(char for char in text if char.isalnum() or char in _NAME_KEEP)
    pieces = [piece.strip() for piece in text.split(",") if piece.strip()]
    if not any(char.isalpha() for char in text) or not pieces:
        return None
    text = pieces[0] if len(pieces) == 1 else f"{pieces[0]}, {' '.join(pieces[1:])}"
    return re.sub(r"\s+", " ", text).strip() or None


def person_key(name: object) -> str:
    """Clave de una persona: las palabras del nombre plegadas y ordenadas, así `Gallardo, Giordan`, `Gallardo Giordan` y
    `Giordan Gallardo` coinciden."""
    return " ".join(sorted(fold(clean_player_name(name)).split()))


def has_accents(text: str) -> bool:
    return unicodedata.normalize("NFD", text) != text


def display_name(name: object) -> str | None:
    """`Aparicio, Kenji` -> `Kenji Aparicio`; sin coma se deja como viene. Sin símbolos sueltos ni comas de más (`clean_player_name`)."""
    text = clean_player_name(name)
    if text is None:
        return None
    if "," in text:
        last, first = (part.strip() for part in text.split(",", 1))
        return f"{first} {last}".strip()
    return text


def parse_fecha(text: str | None) -> date | None:
    """`Domingo 03/08/2025` -> 2025-08-03 (día/mes/año, con o sin el día de la semana)."""
    m = _DATE_RE.search((text or "").replace("//", "/"))   # una errata de la hoja: «29/08//2026»
    if not m:
        return None
    day_, month, year_text = int(m.group(1)), int(m.group(2)), m.group(3)
    try:
        if len(year_text) == 4 and 2015 <= int(year_text) <= 2030:
            return date(int(year_text), month, day_)
        return _repaired_year(text or "", day_, month, year_text)
    except ValueError:
        return None


def _repaired_year(text: str, day_: int, month: int, year_text: str) -> date | None:
    """Un año con un dígito de más o de menos (`22020`, `2920`) se repara solo si el día de la semana del texto deja un único año cercano posible (2015-2030, a una letra de distancia)."""
    first = fold(text).split(" ")[0] if text else ""
    if first not in _WEEKDAYS:
        return None
    found = []
    for year in range(2015, 2031):
        target = str(year)
        near = sum(a != b for a, b in zip(year_text, target)) <= 1 and len(year_text) == len(target) or (len(year_text) == len(target) + 1 and any(year_text[:i] + year_text[i + 1:] == target for i in range(len(year_text))))
        try:
            if near and date(year, month, day_).weekday() == _WEEKDAYS[first]:
                found.append(date(year, month, day_))
        except ValueError:
            continue
    return found[0] if len(found) == 1 else None


def parse_fecha_iso(text: object) -> tuple[date | None, bool | None]:
    """(fecha, coincide el día de la semana). `Domingo 03/08/2025` -> (2025-08-03, True).

    El segundo valor es `None` si el texto no trae día de la semana; `False` delata una fecha o un día mal escritos."""
    raw = clean_text(text) or ""
    day = parse_fecha(raw)
    if day is None:
        iso = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", raw)
        try:
            return (date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3))), None) if iso else (None, None)
        except ValueError:
            return None, None
    first = fold(raw).split(" ")[0] if raw else ""
    if first not in _WEEKDAYS:
        return day, None
    return day, day.weekday() == _WEEKDAYS[first]


def canonical_spelling(variants: Counter) -> str:
    """La grafía más frecuente; en empate, la que lleva tildes y luego la primera en orden alfabético."""
    return sorted(variants.items(), key=lambda kv: (-kv[1], not has_accents(kv[0]), kv[0]))[0][0]


def load_club_aliases(path: Path | None, league: str) -> dict[str, str]:
    """Nombres de club normalizados a mano (`liga,variante,club,evidencia`) de una liga: {variante plegada: nombre del club}.

    El sitio escribe un mismo club de varias formas (`Aurich`, `Juan Aurich`; `Pacífico`, `Pacifico FC`, `Pacífico FC`) y sin esto un club se parte en varios."""
    if path is None or not Path(path).exists():
        return {}
    with Path(path).open(encoding="utf-8-sig", newline="") as fh:
        return {fold(r["variante"]): r["club"] for r in csv.DictReader(fh) if r.get("club") and r["liga"] == league}


def canonical_club(name: object, aliases: dict[str, str]) -> object:
    """El nombre normalizado del club, o el mismo nombre si no tiene alias."""
    return aliases.get(fold(name), name)


def load_player_aliases(path: Path | None, club_aliases: dict[str, str] | None = None) -> dict[tuple[str, str], str]:
    """Alias revisados a mano (`club,variante,canonico`): {(club, clave de la variante): clave canónica}.

    El club de cada fila vale con cualquiera de sus grafías: se pasa por `club_aliases` para compararlo con el nombre normalizado."""
    if path is None or not Path(path).exists():
        return {}
    clubs = club_aliases or {}
    with Path(path).open(encoding="utf-8-sig", newline="") as fh:
        return {(fold(canonical_club(r["club"], clubs)), person_key(r["variante"])): person_key(r["canonico"]) for r in csv.DictReader(fh) if r.get("canonico")}


def load_coach_aliases(path: Path | None, club_aliases: dict[str, str] | None = None) -> dict[tuple[str, str], tuple[str, str]]:
    """Alias de técnicos revisados a mano (`club,variante,canonico,evidencia`): {(club, clave de la variante): (clave canónica, nombre mostrado)}.

    Un técnico se identifica sin club (cambia de equipo), así que el alias solo vale en los partidos de ese club: un `Góngora` de otro club no se toca."""
    if path is None or not Path(path).exists():
        return {}
    clubs = club_aliases or {}
    with Path(path).open(encoding="utf-8-sig", newline="") as fh:
        return {
            (fold(canonical_club(r["club"], clubs)), person_key(r["variante"])): (person_key(r["canonico"]), display_name(r["canonico"]))
            for r in csv.DictReader(fh)
            if r.get("canonico")
        }


def load_score_overrides(path: Path | None, league: str, season: int) -> dict[str, tuple[int, int]]:
    """Marcadores verificados a mano (`league,season,match_uid,goles_local,goles_visitante,evidencia`) de una competición: {match_uid: (goles_local, goles_visitante)}."""
    if path is None or not Path(path).exists():
        return {}
    with Path(path).open(encoding="utf-8-sig", newline="") as fh:
        return {
            r["match_uid"]: (int(r["goles_local"]), int(r["goles_visitante"]))
            for r in csv.DictReader(fh)
            if r.get("match_uid") and r["league"] == league and int(r["season"]) == season
        }


def load_unassigned_dorsals(path: Path | None, club_aliases: dict[str, str] | None = None) -> set[tuple[str, str, int]]:
    """Dorsales que se dejan vacíos a mano (`club,jugador,dorsal`): {(club, clave del jugador, dorsal)}. El club se normaliza como en `load_player_aliases`."""
    if path is None or not Path(path).exists():
        return set()
    clubs = club_aliases or {}
    with Path(path).open(encoding="utf-8-sig", newline="") as fh:
        return {(fold(canonical_club(r["club"], clubs)), person_key(r["jugador"]), int(r["dorsal"])) for r in csv.DictReader(fh) if r.get("dorsal")}


def load_excluded_players(path: Path | None, league: str, club_aliases: dict[str, str] | None = None) -> set[tuple[str, str]]:
    """Jugadores que se borran de las alineaciones a mano (`liga,club,jugador,minutos,motivo`) de una liga: {(club, clave del jugador)}.

    Son los que quedaron en duda de identidad (`dechalaca_alias_jugadores_pendientes.csv`) y suman menos de 90 minutos. El club se normaliza como en `load_player_aliases`."""
    if path is None or not Path(path).exists():
        return set()
    clubs = club_aliases or {}
    with Path(path).open(encoding="utf-8-sig", newline="") as fh:
        return {(fold(canonical_club(r["club"], clubs)), person_key(r["jugador"])) for r in csv.DictReader(fh) if r.get("jugador") and r["liga"] == league}


def drop_excluded_players(lineups: pd.DataFrame, excluded: set[tuple[str, str]]) -> pd.DataFrame:
    """Quita de las alineaciones todas las filas de los jugadores excluidos (se aplica antes de unir las variantes de nombre)."""
    if not excluded or lineups.empty:
        return lineups
    rows = [(fold(club), person_key(name)) in excluded for club, name in zip(lineups["equipo"], lineups["jugador"])]
    return lineups[~np.array(rows, dtype=bool)].reset_index(drop=True)


def unassign_dorsals(lineups: pd.DataFrame, unassigned: set[tuple[str, str, int]]) -> pd.DataFrame:
    """Vacía el dorsal indicado de cada jugador, solo en las filas donde lo lleva. El jugador y el resto de sus datos se conservan."""
    if not unassigned:
        return lineups
    out = lineups.copy()
    rows = [(fold(club), person_key(name), dorsal) in unassigned for club, name, dorsal in zip(out["equipo"], out["jugador"], out["dorsal"])]
    out.loc[rows, "dorsal"] = float("nan")
    return out


def resolve_players(
    lineups: pd.DataFrame,
    *,
    aliases: dict[tuple[str, str], str] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Clave y nombre canónico de cada jugador dentro de su club.

    `lineups` trae `match_id, equipo, jugador, dorsal`. Devuelve (`lineups` con `player_key` y `jugador_display`,
    la tabla de jugadores del club, las parejas por revisar). Las parejas solo se sugieren; no se aplican.
    """
    aliases = aliases or {}
    frame = lineups.copy()
    frame["player_key"] = [
        aliases.get((fold(club), key), key) for club, key in zip(frame["equipo"], (person_key(n) for n in frame["jugador"]))
    ]

    canonical: dict[tuple[str, str], str] = {}
    for (club, key), group in frame.groupby(["equipo", "player_key"]):
        spellings = Counter(group["jugador"])
        own = Counter({name: n for name, n in spellings.items() if person_key(name) == key})   # las grafías del canónico; el resto son alias
        canonical[(club, key)] = display_name(canonical_spelling(own or spellings))
    frame["jugador_display"] = [canonical[(c, k)] for c, k in zip(frame["equipo"], frame["player_key"])]

    players = (
        frame.groupby(["equipo", "player_key"])
        .agg(
            jugador_display=("jugador_display", "first"),
            variantes=("jugador", lambda s: " | ".join(sorted(set(s)))),
            dorsales=("dorsal", lambda s: " ".join(str(int(x)) for x in sorted(set(s.dropna())))),
            partidos=("match_id", "nunique"),
        )
        .reset_index()
    )

    review: list[dict] = []
    for club, group in players.groupby("equipo"):
        rows = group.to_dict("records")
        per_match = frame[frame["equipo"] == club].groupby("match_id")["player_key"].agg(set)
        for i, a in enumerate(rows):
            for b in rows[i + 1:]:
                ratio = difflib.SequenceMatcher(None, a["player_key"], b["player_key"]).ratio()
                if ratio < FUZZY_MIN_RATIO:
                    continue
                if any(a["player_key"] in keys and b["player_key"] in keys for keys in per_match):
                    continue  # juegan en el mismo partido: son dos personas
                review.append(
                    {
                        "club": club,
                        "variante_a": a["variantes"],
                        "variante_b": b["variantes"],
                        "parecido": round(ratio, 2),
                        "dorsales_a": a["dorsales"],
                        "dorsales_b": b["dorsales"],
                        "partidos_a": a["partidos"],
                        "partidos_b": b["partidos"],
                        "mismo_dorsal": bool(set(a["dorsales"].split()) & set(b["dorsales"].split())),
                    }
                )
    columns = ["club", "variante_a", "variante_b", "parecido", "dorsales_a", "dorsales_b", "partidos_a", "partidos_b", "mismo_dorsal"]
    return frame, players, pd.DataFrame(review, columns=columns)


def attach_player_keys(
    table: pd.DataFrame, lineups: pd.DataFrame, *, club_col: str = "equipo", aliases: dict[tuple[str, str], str] | None = None
) -> pd.DataFrame:
    """`player_key` y `jugador_display` para goles o tarjetas, buscando al jugador en las alineaciones de su club.

    `club_col` es la columna con el club del jugador (en un autogol no es el equipo al que se acredita el gol).
    Si el nombre no está en ninguna alineación del club (un goleador escrito de una forma que nunca sale en las alineaciones) se le aplica el
    alias revisado a mano, igual que a los jugadores; si tampoco lo tiene, conserva su propia clave (el reporte de calidad lo señala)."""
    aliases = aliases or {}
    lookup: dict[tuple[str, str], tuple[str, str]] = {}
    shown: dict[tuple[str, str], str] = {}
    for row in lineups.itertuples():
        lookup.setdefault((row.equipo, person_key(row.jugador)), (row.player_key, row.jugador_display))
        shown.setdefault((row.equipo, row.player_key), row.jugador_display)
    out = table.copy()
    keys, displays = [], []
    for club, name in zip(out[club_col], out["jugador"]):
        if (club, person_key(name)) in lookup:
            key, display = lookup[(club, person_key(name))]
        else:
            key = aliases.get((fold(club), person_key(name)), person_key(name))
            display = shown.get((club, key), display_name(name))
        keys.append(key)
        displays.append(display)
    out["player_key"], out["jugador_display"] = keys, displays
    return out


def resolve_people(names: pd.Series) -> dict[str, tuple[str, str]]:
    """Para técnicos (que cambian de club): {nombre tal como viene: (clave, nombre canónico)} con la grafía más frecuente."""
    by_key: dict[str, Counter] = defaultdict(Counter)
    for name in names.dropna():
        by_key[person_key(name)][name] += 1
    shown = {key: display_name(canonical_spelling(counter)) for key, counter in by_key.items()}
    return {name: (person_key(name), shown[person_key(name)]) for name in names.dropna().unique()}
