"""El motivo y la fuente de cada resultado administrativo (walkover, anulación o adjudicación), de ``partidos_motivos.csv`` a ``matches.result_note``.

``docs/recursos-dashboard/datos-de-apoyo/partidos_motivos.csv`` lleva una fila por partido (``liga, temporada, partido, motivo, fuente, url, consultado``):

* ``partido`` es el ``slug`` en Liga 2 y 3 y el ``match_id`` en Liga 1.
* ``motivo`` es una frase en español claro (hasta 230 caracteres) y ``fuente`` el nombre corto de dónde sale (hasta 60).
* ``url`` son las direcciones completas separadas por `` | `` y ``consultado`` la fecha en que se leyeron; ninguna de las dos se publica.

``result_note`` (texto, hasta 300 caracteres) es «<motivo> Fuente: <fuente>.» y la llevan los dos paquetes en ``matches``; el resto de partidos, nulo.
Los constructores (``build`` y ``competitions_build``) usan este módulo para validar el CSV y adjuntar la nota. Una fila rota, un partido que no existe, una nota sobre un partido que no es un resultado administrativo (walkover en Liga 2 y 3; anulado, adjudicado o 3-0 sin jugar en Liga 1) o la falta del archivo detienen el release;
un walkover, una anulación o una adjudicación sin fila NO lo detiene: entra en el conteo «sin motivo documentado» del informe de cada constructor.

La web pública no nombra a DeChalaca ni a SofaScore: el validador rechaza esas palabras (sin importar mayúsculas) en el motivo, la fuente y las URL.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Iterable

import pandas as pd

from gronestats.analysis.match_status import ADMINISTRATIVE_STATUSES, ANNULLED_STATUS, AWARDED_STATUS

NOTES_FILE = "partidos_motivos.csv"
COLUMNS = ("liga", "temporada", "partido", "motivo", "fuente", "url", "consultado")
LIGAS = ("liga-1", "liga-2", "liga-3")
MAX_MOTIVO = 230
MAX_FUENTE = 60
MAX_NOTE = 300     # 230 + « Fuente: » (9) + 60 + « . » (1)
FORBIDDEN_WORDS = ("dechalaca", "sofascore")
_SENTENCE_END = (".", "!", "?", "…")


@dataclass(frozen=True)
class MatchNote:
    liga: str
    season: int
    match: str          # slug (Liga 2 y 3) o match_id como texto (Liga 1)
    motivo: str
    fuente: str
    url: str
    consultado: str

    @property
    def text(self) -> str:
        return note_text(self.motivo, self.fuente)


def note_text(motivo: str, fuente: str) -> str:
    """«<motivo> Fuente: <fuente>.»; si el motivo no cierra con punto (o ! ? …) se le pone."""
    motivo = motivo.strip()
    if not motivo.endswith(_SENTENCE_END):
        motivo += "."
    return f"{motivo} Fuente: {fuente.strip()}."


def forbidden_word(text: str) -> str | None:
    folded = text.casefold()
    return next((word for word in FORBIDDEN_WORDS if word in folded), None)


def text_errors(text: str, where: str) -> list[str]:
    """Los errores de un texto que se publicará (``result_note``): largo máximo y palabras prohibidas."""
    errors: list[str] = []
    if len(text) > MAX_NOTE:
        errors.append(f"{where}: el texto mide {len(text)} caracteres y el máximo es {MAX_NOTE}")
    word = forbidden_word(text)
    if word:
        errors.append(f"{where}: el texto nombra a {word}, que la web pública no nombra")
    return errors


def load_match_notes(path: Path, *, required: bool = False) -> tuple[list[MatchNote], list[str]]:
    """Las notas del CSV y sus errores. Sin archivo no hay notas ni errores, salvo con ``required`` (lo que usan los constructores: sin el CSV un release saldría sin notas y sin aviso).
    Una fila con error no entra en la lista; una fila repetida deja la primera."""
    path = Path(path)
    if not path.exists():
        if required:
            return [], [f"{NOTES_FILE}: no existe ({path}); los constructores lo exigen (puede ir solo con la cabecera) para que ningún release salga sin sus notas por descuido"]
        return [], []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        header = reader.fieldnames or []
        missing = [column for column in COLUMNS if column not in header]
        if missing:
            return [], [f"{NOTES_FILE}: faltan columnas {missing}"]
        rows = list(reader)
    notes: list[MatchNote] = []
    errors: list[str] = []
    seen: set[tuple[str, int, str]] = set()
    for number, row in enumerate(rows, start=2):   # la fila 1 es el encabezado
        problems = _row_errors(row)
        if problems:
            errors.extend(f"{NOTES_FILE} fila {number}: {problem}" for problem in problems)
            continue
        note = MatchNote(row["liga"].strip(), int(row["temporada"].strip()), row["partido"].strip(), row["motivo"].strip(), row["fuente"].strip(), (row["url"] or "").strip(), (row["consultado"] or "").strip())
        key = (note.liga, note.season, note.match)
        if key in seen:
            errors.append(f"{NOTES_FILE} fila {number}: partido repetido ({note.liga} {note.season} {note.match!r})")
            continue
        seen.add(key)
        notes.append(note)
    return notes, errors


def _row_errors(row: dict[str, str | None]) -> list[str]:
    """Los problemas de una fila; vacío si cumple todas las reglas."""
    get = lambda column: (row.get(column) or "").strip()  # noqa: E731
    problems: list[str] = []
    liga = get("liga")
    if liga not in LIGAS:
        problems.append(f"liga {liga!r} desconocida (usar {', '.join(LIGAS)})")
    if not get("temporada").isdigit():
        problems.append(f"temporada {get('temporada')!r} no es un año")
    match = get("partido")
    if not match:
        problems.append("partido vacío")
    elif liga == "liga-1" and not match.isdigit():
        problems.append(f"partido {match!r}: en Liga 1 va el match_id (solo dígitos)")
    for column, limit in (("motivo", MAX_MOTIVO), ("fuente", MAX_FUENTE)):
        value = get(column)
        if not value:
            problems.append(f"{column} vacío")
        elif len(value) > limit:
            problems.append(f"{column} mide {len(value)} caracteres y el máximo es {limit}")
    for column in ("motivo", "fuente", "url"):
        word = forbidden_word(get(column))
        if word:
            problems.append(f"{column} nombra a {word}, que la web pública no nombra (dejar esa URL fuera)")
    consulted = get("consultado")
    if consulted:
        try:
            date.fromisoformat(consulted)
        except ValueError:
            problems.append(f"consultado {consulted!r} no es una fecha AAAA-MM-DD")
    if not problems and len(note_text(get("motivo"), get("fuente"))) > MAX_NOTE:
        problems.append(f"el texto armado (motivo + fuente) pasa de {MAX_NOTE} caracteres")
    return problems


def _frame_with_note(matches: pd.DataFrame, notes: dict[object, str]) -> pd.DataFrame:
    out = matches.copy()
    out["result_note"] = pd.Series(list(notes.values()), index=list(notes.keys()), dtype="string").reindex(out.index).astype("string")
    return out


def attach_competition_notes(matches: pd.DataFrame, notes: Iterable[MatchNote], scope: set[tuple[str, int]]) -> tuple[pd.DataFrame, list[str], list[str]]:
    """``matches`` de Liga 2 y 3 con la columna ``result_note``. Devuelve (tabla, errores, partidos sin motivo documentado).

    Solo cuentan las notas de Liga 2 y 3 de las temporadas de ``scope`` (``{(liga, temporada)}``, lo que se está construyendo): las demás son de otro paquete o de otra corrida.
    Una nota cuyo ``slug`` no existe en esa liga y temporada, o es de un partido que no es ``walkover``, es error. Sin motivo documentado: los partidos con ``walkover`` y sin nota, como ``"liga-2 2026 w-o-a-b"``."""
    index = {(row.liga, int(row.season), row.slug): position for position, row in zip(matches.index, matches.itertuples())}
    is_walkover = matches["walkover"].astype("boolean").fillna(False).astype(bool) if "walkover" in matches.columns else pd.Series(False, index=matches.index)
    found: dict[object, str] = {}
    errors: list[str] = []
    for note in notes:
        if note.liga == "liga-1" or (note.liga, note.season) not in scope:
            continue
        where = f"{NOTES_FILE}: {note.liga} {note.season} {note.match!r}"
        position = index.get((note.liga, note.season, note.match))
        if position is None:
            errors.append(f"{where}: el partido no existe en el release")
            continue
        if not is_walkover[position]:
            errors.append(f"{where}: el partido no es un walkover; la nota solo va en los resultados de oficio")
            continue
        text = note.text
        problems = text_errors(text, where)
        errors.extend(problems)
        if not problems:
            found[position] = text
    out = _frame_with_note(matches, found)
    walkover = out["walkover"].astype("boolean").fillna(False).astype(bool) if "walkover" in out.columns else pd.Series(False, index=out.index)
    bare = out[walkover & out["result_note"].isna()]
    return out, errors, sorted(f"{row.liga} {int(row.season)} {row.slug}" for row in bare.itertuples())


def _administrative(matches: pd.DataFrame) -> pd.Series:
    """Los resultados administrativos de Liga 1: anulados, adjudicados y ``canceled``/``postponed`` con marcador (3-0 sin partido jugado). Un aplazado sin marcador aún no es un resultado."""
    if "status" not in matches.columns:
        return pd.Series(False, index=matches.index)
    status = matches["status"].astype("string").fillna("").str.lower()
    scored = matches["home_score"].notna() & matches["away_score"].notna() if {"home_score", "away_score"} <= set(matches.columns) else pd.Series(False, index=matches.index)
    return status.isin({ANNULLED_STATUS, AWARDED_STATUS}) | (status.isin(ADMINISTRATIVE_STATUSES) & scored)


def attach_liga1_notes(matches: pd.DataFrame, notes: Iterable[MatchNote], seasons: Iterable[int]) -> tuple[pd.DataFrame, list[str], list[int]]:
    """``matches`` de Liga 1 con la columna ``result_note``. Devuelve (tabla, errores, ``match_id`` sin motivo documentado).

    Solo cuentan las notas de Liga 1 de las ``seasons`` que se construyen. Una nota cuyo ``match_id`` no existe, o es de otra temporada que la que dice el CSV, o es de un partido que
    no es un resultado administrativo, es error. Sin motivo documentado: los anulados, los adjudicados y los ``canceled``/``postponed`` que traen marcador (3-0 administrativo) y no tienen nota."""
    wanted = {int(season) for season in seasons}
    administrative = _administrative(matches)
    by_id = {int(row.match_id): (position, int(row.season)) for position, row in zip(matches.index, matches.itertuples())}
    found: dict[object, str] = {}
    errors: list[str] = []
    for note in notes:
        if note.liga != "liga-1" or note.season not in wanted:
            continue
        where = f"{NOTES_FILE}: liga-1 {note.season} partido {note.match}"
        hit = by_id.get(int(note.match))
        if hit is None:
            errors.append(f"{where}: el partido no existe en el release")
            continue
        position, season = hit
        if season != note.season:
            errors.append(f"{where}: el partido es de la temporada {season}, no de {note.season}")
            continue
        if not administrative[position]:
            errors.append(f"{where}: el partido no es un resultado administrativo (anulado, adjudicado o 3-0 sin jugar); la nota solo va ahí")
            continue
        text = note.text
        problems = text_errors(text, where)
        errors.extend(problems)
        if not problems:
            found[position] = text
    out = _frame_with_note(matches, found)
    bare = out[administrative & out["result_note"].isna() & out["season"].isin(wanted)]
    return out, errors, sorted(int(value) for value in bare["match_id"])
