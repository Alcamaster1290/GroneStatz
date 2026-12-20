"""El motivo y la fuente de cada resultado administrativo (walkover, anulación o adjudicación), de ``partidos_motivos.csv`` a ``matches.result_note``.

``docs/recursos-dashboard/datos-de-apoyo/partidos_motivos.csv`` lleva una fila por partido (``liga, temporada, partido, motivo, fuente, url, consultado``):

* ``partido`` es el ``slug`` en Liga 2 y 3 y el ``match_id`` en Liga 1.
* ``motivo`` es una frase en español claro (hasta 230 caracteres) y ``fuente`` el nombre corto de dónde sale (hasta 60).
* ``url`` son las direcciones completas separadas por `` | `` y ``consultado`` la fecha en que se leyeron; ninguna de las dos se publica.

``result_note`` (texto, hasta 300 caracteres) es «<motivo> Fuente: <fuente>.» y la llevan los dos paquetes en ``matches``; el resto de partidos, nulo.
Los constructores (``build`` y ``competitions_build``) usan este módulo para validar el CSV y adjuntar la nota. Una fila rota, un partido que no existe, una nota sobre un partido que no es un resultado administrativo (walkover en Liga 2 y 3; anulado, adjudicado o 3-0 sin jugar en Liga 1) o la falta del archivo detienen el release;
un walkover, una anulación o una adjudicación sin fila NO lo detiene: entra en el conteo «sin motivo documentado» del informe de cada constructor.

La web pública no nombra a DeChalaca ni a SofaScore: el validador rechaza esas palabras (sin importar mayúsculas) en el motivo, la fuente y las URL.

Dos columnas opcionales al final, ``cancha`` y ``oficial`` (formato ``G-G``, local primero; vacías las dos o con valor las dos y distintas entre sí), marcan los partidos cuyo resultado
cambió una resolución oficial («en mesa»): ``cancha`` es el marcador jugado, que se anuló, y ``oficial`` el que cuenta. Llegan a ``matches`` como cuatro columnas enteras anulables,
siempre juntas: ``field_home_score``, ``field_away_score`` (cancha) y ``official_home_score``, ``official_away_score``; nulas en los demás partidos. ``home_score`` y ``away_score`` NO cambian
de significado: son los de cancha en Liga 2 y 3 (la tabla usa el oficial con una fila de ``competiciones_ajustes_tabla.csv``) y los oficiales en Liga 1. Por eso el marcador guardado
debe ser exactamente uno de los dos y el partido, coherente con ese modo:

* Liga 2 y 3: guardado igual a ``cancha`` y el partido NO es walkover (la nota puede ir en un partido que no es walkover), o guardado igual a ``oficial`` y el partido ES un walkover.
* Liga 1: guardado igual a ``oficial`` y el partido está adjudicado (``awarded``).

Cualquier otra combinación detiene el release. Los CSV de siete columnas (sin ``cancha`` ni ``oficial``) se siguen leyendo.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Iterable

import pandas as pd

from gronestats.analysis.match_status import ADMINISTRATIVE_STATUSES, ANNULLED_STATUS, AWARDED_STATUS

NOTES_FILE = "partidos_motivos.csv"
COLUMNS = ("liga", "temporada", "partido", "motivo", "fuente", "url", "consultado")
RESULT_COLUMNS = ("cancha", "oficial")   # opcionales: el resultado en mesa (marcador de cancha anulado y marcador oficial), local primero
SCORE_COLUMNS = ("field_home_score", "field_away_score", "official_home_score", "official_away_score")   # las cuatro de ``matches``, siempre juntas
LIGAS = ("liga-1", "liga-2", "liga-3")
MAX_MOTIVO = 230
MAX_FUENTE = 60
MAX_NOTE = 300     # 230 + « Fuente: » (9) + 60 + « . » (1)
FORBIDDEN_WORDS = ("dechalaca", "sofascore")
_SENTENCE_END = (".", "!", "?", "…")
_SCORE = re.compile(r"(0|[1-9][0-9]{0,2})-(0|[1-9][0-9]{0,2})")   # solo dígitos ASCII (no «١-٢»), canónico: sin ceros a la izquierda («01-1») y de hasta tres cifras


@dataclass(frozen=True)
class MatchNote:
    liga: str
    season: int
    match: str          # slug (Liga 2 y 3) o match_id como texto (Liga 1)
    motivo: str
    fuente: str
    url: str
    consultado: str
    cancha: str = ""    # marcador de cancha («1-1», local primero), anulado por la resolución; vacío si el resultado no cambió en mesa
    oficial: str = ""   # marcador oficial («0-3»); siempre junto con ``cancha``

    @property
    def text(self) -> str:
        return note_text(self.motivo, self.fuente)

    @property
    def has_override(self) -> bool:
        return bool(self.cancha and self.oficial)

    @property
    def field_score(self) -> tuple[int, int] | None:
        return _parse_score(self.cancha)

    @property
    def official_score(self) -> tuple[int, int] | None:
        return _parse_score(self.oficial)


def note_text(motivo: str, fuente: str) -> str:
    """«<motivo> Fuente: <fuente>.»; si el motivo no cierra con punto (o ! ? …) se le pone."""
    motivo = motivo.strip()
    if not motivo.endswith(_SENTENCE_END):
        motivo += "."
    return f"{motivo} Fuente: {fuente.strip()}."


def _parse_score(text: str) -> tuple[int, int] | None:
    """«1-1» -> (1, 1); lo que no sea un marcador G-G no es nada."""
    if not _SCORE.fullmatch(text or ""):
        return None
    home, away = text.split("-")
    return int(home), int(away)


def _show(score: tuple[int, int]) -> str:
    return f"{score[0]}-{score[1]}"


def result_override(field_home: object, field_away: object, official_home: object, official_away: object) -> dict[str, dict[str, int]] | None:
    """El ``result_override`` que sirven las dos APIs: ``{"field": {"home", "away"}, "official": {"home", "away"}}``, o ``None`` si el partido no cambió en mesa (las cuatro nulas)."""
    values = [None if value is None or pd.isna(value) else int(value) for value in (field_home, field_away, official_home, official_away)]   # pd.isna cubre None, NaN y pd.NA
    if any(value is None for value in values):
        return None
    return {"field": {"home": values[0], "away": values[1]}, "official": {"home": values[2], "away": values[3]}}


def override_problems(matches: pd.DataFrame) -> list[str]:
    """Lo que no cuadra en las cuatro columnas del resultado oficial de un paquete ya armado (``field_*`` y ``official_*`` de ``matches``): una a medias, negativos o los dos marcadores iguales.
    Un paquete sin las columnas (anterior al esquema 1.5.0) no se juzga aquí: de eso se queja la comprobación de columnas."""
    columns = ["field_home_score", "field_away_score", "official_home_score", "official_away_score"]
    if any(column not in matches.columns for column in columns):
        return []
    frame = matches[columns].astype("Int64")
    present = frame.notna()
    out: list[str] = []
    half = int((present.any(axis=1) & ~present.all(axis=1)).sum())
    if half:
        out.append(f"{half} partidos con el resultado oficial a medias (field_* y official_* van juntos o los cuatro nulos)")
    negative = int((frame < 0).any(axis=1).fillna(False).sum())
    if negative:
        out.append(f"{negative} partidos con un marcador oficial o de cancha negativo")
    same = int(((frame["field_home_score"] == frame["official_home_score"]) & (frame["field_away_score"] == frame["official_away_score"])).fillna(False).sum())
    if same:
        out.append(f"{same} partidos con el marcador de cancha igual al oficial: no hay nada que anular")
    return out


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
        present = [column for column in RESULT_COLUMNS if column in header]
        if 0 < len(present) < len(RESULT_COLUMNS):
            lacking = [column for column in RESULT_COLUMNS if column not in header]
            return [], [f"{NOTES_FILE}: falta la columna {lacking[0]!r}; `cancha` y `oficial` van las dos o ninguna"]
        rows = list(reader)
    notes: list[MatchNote] = []
    errors: list[str] = []
    seen: set[tuple[str, int, str]] = set()
    for number, row in enumerate(rows, start=2):   # la fila 1 es el encabezado
        problems = _row_errors(row)
        if problems:
            errors.extend(f"{NOTES_FILE} fila {number}: {problem}" for problem in problems)
            continue
        note = MatchNote(
            row["liga"].strip(), int(row["temporada"].strip()), row["partido"].strip(), row["motivo"].strip(), row["fuente"].strip(), (row["url"] or "").strip(), (row["consultado"] or "").strip(),
            (row.get("cancha") or "").strip(), (row.get("oficial") or "").strip(),
        )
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
    problems.extend(_override_row_errors(get("cancha"), get("oficial")))
    consulted = get("consultado")
    if consulted:
        try:
            date.fromisoformat(consulted)
        except ValueError:
            problems.append(f"consultado {consulted!r} no es una fecha AAAA-MM-DD")
    if not problems and len(note_text(get("motivo"), get("fuente"))) > MAX_NOTE:
        problems.append(f"el texto armado (motivo + fuente) pasa de {MAX_NOTE} caracteres")
    return problems


def _override_row_errors(cancha: str, oficial: str) -> list[str]:
    """``cancha`` y ``oficial``: las dos vacías, o las dos con formato G-G y distintas entre sí."""
    if not cancha and not oficial:
        return []
    if not cancha or not oficial:
        return [f"{'oficial' if cancha else 'cancha'} vacío: `cancha` y `oficial` van las dos o ninguna"]
    problems = [f"{column} {value!r} no es un marcador G-G (por ejemplo 1-1, local primero)" for column, value in (("cancha", cancha), ("oficial", oficial)) if _parse_score(value) is None]
    if not problems and _parse_score(cancha) == _parse_score(oficial):
        problems.append(f"cancha y oficial son iguales ({cancha!r}): una resolución cambia el resultado, los dos marcadores deben diferir")
    return problems


def _score_series(values: dict[object, int], index: pd.Index) -> pd.Series:
    return pd.Series(list(values.values()), index=list(values.keys()), dtype="Int64").reindex(index).astype("Int64")


def _frame_with_note(matches: pd.DataFrame, notes: dict[object, str], overrides: dict[object, tuple[tuple[int, int], tuple[int, int]]] | None = None) -> pd.DataFrame:
    """``matches`` con ``result_note`` y las cuatro columnas de marcador: ``overrides`` es ``{posición: (cancha, oficial)}``; los demás partidos quedan con nulos."""
    out = matches.copy()
    out["result_note"] = pd.Series(list(notes.values()), index=list(notes.keys()), dtype="string").reindex(out.index).astype("string")
    overrides = overrides or {}
    columns = {
        "field_home_score": {key: pair[0][0] for key, pair in overrides.items()}, "field_away_score": {key: pair[0][1] for key, pair in overrides.items()},
        "official_home_score": {key: pair[1][0] for key, pair in overrides.items()}, "official_away_score": {key: pair[1][1] for key, pair in overrides.items()},
    }
    for column in SCORE_COLUMNS:
        out[column] = _score_series(columns[column], out.index)
    return out


def _stored_score(matches: pd.DataFrame, position: object) -> tuple[int, int] | None:
    if "home_score" not in matches.columns or "away_score" not in matches.columns:
        return None
    home, away = matches.at[position, "home_score"], matches.at[position, "away_score"]
    return None if pd.isna(home) or pd.isna(away) else (int(home), int(away))


def _competition_override_error(note: MatchNote, where: str, stored: tuple[int, int] | None, walkover: bool) -> str | None:
    """Liga 2 y 3: el guardado es el de cancha (y el partido NO es walkover) o el oficial (y SÍ es walkover); cualquier otra combinación es error."""
    field, official = note.field_score, note.official_score
    if stored is None:
        return f"{where}: el partido está sin marcador guardado; no hay con qué comparar cancha ({note.cancha}) y oficial ({note.oficial})"
    if stored == field:
        if walkover:
            return f"{where}: el marcador guardado {_show(stored)} es el de cancha, pero el partido es un walkover; en un walkover el guardado ya es el oficial y va en `oficial`"
        return None
    if stored == official:
        if not walkover:
            return f"{where}: el marcador guardado {_show(stored)} es el oficial, pero el partido no es un walkover; si {_show(stored)} es el de cancha, va en `cancha`"
        return None
    return f"{where}: el marcador guardado {_show(stored)} no coincide ni con cancha ({note.cancha}) ni con oficial ({note.oficial})"


def _liga1_override_error(note: MatchNote, where: str, stored: tuple[int, int] | None, status: str) -> str | None:
    """Liga 1: el guardado ya es el oficial y el partido está adjudicado; el de cancha solo viaja en ``cancha``."""
    field, official = note.field_score, note.official_score
    if stored is None:
        return f"{where}: el partido está sin marcador guardado; no hay con qué comparar cancha ({note.cancha}) y oficial ({note.oficial})"
    if stored == official:
        if status != AWARDED_STATUS:
            return f"{where}: el partido no está adjudicado (estado {status!r}); cancha y oficial solo van en un adjudicado, cuyo marcador guardado ya es el oficial"
        return None
    if stored == field:
        return f"{where}: en Liga 1 el marcador guardado ya es el oficial, pero {_show(stored)} coincide con `cancha`; el guardado debe ser `oficial` y el de cancha va en `cancha`"
    return f"{where}: el marcador guardado {_show(stored)} no coincide ni con cancha ({note.cancha}) ni con oficial ({note.oficial})"


def attach_competition_notes(matches: pd.DataFrame, notes: Iterable[MatchNote], scope: set[tuple[str, int]]) -> tuple[pd.DataFrame, list[str], list[str]]:
    """``matches`` de Liga 2 y 3 con la columna ``result_note``. Devuelve (tabla, errores, partidos sin motivo documentado).

    Solo cuentan las notas de Liga 2 y 3 de las temporadas de ``scope`` (``{(liga, temporada)}``, lo que se está construyendo): las demás son de otro paquete o de otra corrida.
    Una nota cuyo ``slug`` no existe en esa liga y temporada, o es de un partido que no es ``walkover``, es error; la excepción son las filas con ``cancha`` y ``oficial`` (un resultado cambiado en
    mesa), que valen en un partido que no es walkover si su marcador guardado es el de ``cancha``, y en un walkover si es el ``oficial``. Esas filas llenan las cuatro columnas de marcador;
    ``home_score`` y ``away_score`` no se tocan. Sin motivo documentado: los partidos con ``walkover`` y sin nota, como ``"liga-2 2026 w-o-a-b"``."""
    index = {(row.liga, int(row.season), row.slug): position for position, row in zip(matches.index, matches.itertuples())}
    is_walkover = matches["walkover"].astype("boolean").fillna(False).astype(bool) if "walkover" in matches.columns else pd.Series(False, index=matches.index)
    found: dict[object, str] = {}
    overrides: dict[object, tuple[tuple[int, int], tuple[int, int]]] = {}
    errors: list[str] = []
    for note in notes:
        if note.liga == "liga-1" or (note.liga, note.season) not in scope:
            continue
        where = f"{NOTES_FILE}: {note.liga} {note.season} {note.match!r}"
        position = index.get((note.liga, note.season, note.match))
        if position is None:
            errors.append(f"{where}: el partido no existe en el release")
            continue
        if note.has_override:
            problem = _competition_override_error(note, where, _stored_score(matches, position), bool(is_walkover[position]))
            if problem:
                errors.append(problem)
                continue
        elif not is_walkover[position]:
            errors.append(f"{where}: el partido no es un walkover; la nota solo va en los resultados de oficio")
            continue
        text = note.text
        problems = text_errors(text, where)
        errors.extend(problems)
        if not problems:
            found[position] = text
            if note.has_override:
                overrides[position] = (note.field_score, note.official_score)
    out = _frame_with_note(matches, found, overrides)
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
    no es un resultado administrativo, es error. Una fila con ``cancha`` y ``oficial`` exige un adjudicado (``awarded``) cuyo marcador guardado ya es el ``oficial``: el ``official_*`` de la tabla
    es la copia de ese marcador y el ``field_*`` el de ``cancha``. Sin motivo documentado: los anulados, los adjudicados y los ``canceled``/``postponed`` que traen marcador (3-0 administrativo) y no tienen nota."""
    wanted = {int(season) for season in seasons}
    administrative = _administrative(matches)
    by_id = {int(row.match_id): (position, int(row.season)) for position, row in zip(matches.index, matches.itertuples())}
    found: dict[object, str] = {}
    overrides: dict[object, tuple[tuple[int, int], tuple[int, int]]] = {}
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
        if note.has_override:
            raw_status = matches.at[position, "status"] if "status" in matches.columns else None
            status = "" if raw_status is None or pd.isna(raw_status) else str(raw_status).lower()
            problem = _liga1_override_error(note, where, _stored_score(matches, position), status)
            if problem:
                errors.append(problem)
                continue
        text = note.text
        problems = text_errors(text, where)
        errors.extend(problems)
        if not problems:
            found[position] = text
            if note.has_override:
                overrides[position] = (note.field_score, note.official_score)
    out = _frame_with_note(matches, found, overrides)
    bare = out[administrative & out["result_note"].isna() & out["season"].isin(wanted)]
    return out, errors, sorted(int(value) for value in bare["match_id"])
