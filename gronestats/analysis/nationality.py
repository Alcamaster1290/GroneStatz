"""Nacionalidad de cada jugador y si es extranjero, a partir del país que trae cada fila de «Player Stats» (staging de cada temporada).

El dato de origen (SofaScore) trae UN país por fila (jugador y partido), como texto con la forma de un dict de Python:
``"{'alpha2': 'PE', 'alpha3': 'PER', 'name': 'Peru', 'slug': 'peru'}"``. Un mismo jugador puede llegar con países distintos en partidos o temporadas distintos: se toman TODOS
(la unión) y la regla se aplica sobre ese conjunto.

Regla del dueño: extranjero = jugador SIN ninguna nacionalidad peruana entre las que se conocen; con al menos una peruana es peruano. Un país ausente, vacío (``"{}"``) o ilegible es
DESCONOCIDO: no cuenta como nacionalidad, y un jugador sin ninguna nacionalidad conocida queda con ``is_foreign`` nulo (nunca falso por omisión).

Límite que no se esconde: con un solo país por fila, un doble nacional cuya otra nacionalidad es la peruana, y que el dato nunca registró como peruano, sale como extranjero.
``is_foreign`` es una ESTIMACIÓN por defecto a partir de lo que el dato trae, no un registro oficial de nacionalidad (``ESTIMATE_NOTE`` va al manifiesto).
La unión es RETROACTIVA: un país peruano visto en cualquier temporada vuelve peruano al jugador en todas, y ``main_country`` (el más frecuente) puede no ser ``PE`` aunque ``is_foreign``
sea falso: la decisión es ``is_foreign``.

Módulo puro (solo pandas y la biblioteca estándar: la API importa ``COLUMNS`` a través del esquema). La lectura del staging vive en ``web_bundle/player_rows.py``.

Columnas de ``player_nationality`` (``nationality_table``):

- ``player_id``: id del jugador (el mismo de ``players`` y ``player_match``), único.
- ``nationalities``: los alpha2 conocidos, únicos y en orden alfabético, unidos con «|» (``"AR|PE"``); nulo si no hay ninguno.
- ``main_country``: el alpha2 más frecuente entre las filas con dato (empate: el de la temporada más reciente; si sigue, el alfabético); nulo si no hay ninguno.
- ``is_foreign``: verdadero si hay nacionalidades y ninguna es ``PE``; falso si alguna es ``PE``; nulo si no hay ninguna.
- ``seasons``: temporadas en que el jugador aparece en el staging (con o sin país).
- ``n_rows``: filas con un país legible.
"""

from __future__ import annotations

import ast
import re
from typing import Any

import pandas as pd

PERU = "PE"
SEPARATOR = "|"
COLUMNS = ("player_id", "nationalities", "main_country", "is_foreign", "seasons", "n_rows")
ALPHA2 = re.compile(r"^[A-Z]{2}$")
ESTIMATE_NOTE = (
    "is_foreign es una estimación: el dato trae un solo país por fila, así que un doble nacional cuya nacionalidad peruana nunca aparece se cuenta como extranjero; "
    "sin ningún país conocido queda nulo (desconocido). La unión es retroactiva: quien figura como peruano en cualquier temporada cuenta como peruano en todas las suyas, "
    "así que los extranjeros de años pasados reflejan lo que se sabe hoy. main_country es el país más frecuente y puede no ser PE aunque is_foreign sea falso: para saber si es "
    "extranjero se usa is_foreign, no main_country."
)


def parse_country(value: Any) -> str | None:
    """El alpha2 (dos letras mayúsculas) del país de una fila, o ``None`` si falta, está vacío o no se puede leer. Acepta el texto del dict o el dict ya leído; nunca lanza."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, str):
        try:
            value = ast.literal_eval(value.strip())
        except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
            return None
    if not isinstance(value, dict):
        return None
    code = value.get("alpha2")
    if not isinstance(code, str):
        return None
    code = code.strip().upper()
    return code if ALPHA2.match(code) else None


def is_foreign_from(nationalities: list[str] | tuple[str, ...]) -> bool | None:
    """La regla del dueño sobre un conjunto de alpha2: ``None`` sin ninguno, ``False`` con alguno peruano, ``True`` si todos son de otro país."""
    if not nationalities:
        return None
    return PERU not in nationalities


def nationality_table(rows: pd.DataFrame) -> pd.DataFrame:
    """Una fila por jugador (``COLUMNS``) a partir de las filas del staging con ``player_id``, ``season`` y ``country`` (texto crudo o dict). Jugadores sin ningún país legible
    también salen, con ``nationalities``, ``main_country`` e ``is_foreign`` nulos. Orden: ``player_id``."""
    if rows.empty:
        return _empty()
    frame = pd.DataFrame({
        "player_id": pd.to_numeric(rows["player_id"], errors="coerce"),
        "season": pd.to_numeric(rows["season"], errors="coerce"),
        "code": [parse_country(value) for value in rows["country"]],
    })
    frame = frame[frame["player_id"].notna()].astype({"player_id": "int64"})
    if frame.empty:
        return _empty()
    seasons = frame.groupby("player_id")["season"].nunique()
    known = frame[frame["code"].notna()]
    counts = known.groupby(["player_id", "code"]).agg(n=("code", "size"), last=("season", "max")).reset_index()
    main = counts.sort_values(["player_id", "n", "last", "code"], ascending=[True, False, False, True]).drop_duplicates("player_id").set_index("player_id")["code"]
    codes = counts.groupby("player_id")["code"].agg(lambda values: tuple(sorted(set(values))))
    n_rows = known.groupby("player_id").size()
    out = pd.DataFrame({"player_id": seasons.index.astype("int64")})
    found = out["player_id"].map(codes)
    out["nationalities"] = found.map(lambda values: SEPARATOR.join(values) if isinstance(values, tuple) else None).astype("string")
    out["main_country"] = out["player_id"].map(main).astype("string")
    out["is_foreign"] = pd.array([is_foreign_from(values) if isinstance(values, tuple) else None for values in found], dtype="boolean")
    out["seasons"] = out["player_id"].map(seasons).astype("int64")
    out["n_rows"] = out["player_id"].map(n_rows).fillna(0).astype("int64")
    return out.sort_values("player_id", ignore_index=True)[list(COLUMNS)]


def nationality_errors(table: pd.DataFrame) -> list[str]:
    """Reglas de contenido de ``player_nationality`` (vacía si las cumple): ``player_id`` entero y único; alpha2 de dos letras mayúsculas; ``main_country`` entre las
    ``nationalities``; ``is_foreign`` booleano (o nulo) y coherente con ``nationalities`` (nulo solo sin nacionalidades); ``n_rows`` 0 exactamente cuando no hay nacionalidades;
    ``seasons`` ≥ 1."""
    errors: list[str] = []
    if not set(table["is_foreign"].dropna().unique()) <= {True, False}:
        errors.append("is_foreign: hay valores que no son booleanos")
    ids = pd.to_numeric(table["player_id"], errors="coerce")
    if ids.isna().any() or not (ids.dropna() % 1 == 0).all():
        errors.append("player_id: hay ids nulos o no enteros")
    if ids.duplicated().any():
        errors.append(f"player_id: {int(ids.duplicated().sum())} jugadores repetidos")
    bad_codes, bad_main, bad_flag, bad_rows = [], [], [], []
    for row in table.itertuples(index=False):
        raw = row.nationalities
        codes = [] if raw is None or (not isinstance(raw, str) and pd.isna(raw)) else str(raw).split(SEPARATOR)
        main = row.main_country if isinstance(row.main_country, str) else None
        if any(not ALPHA2.match(code) for code in codes) or codes != sorted(set(codes)) or (main is not None and not ALPHA2.match(main)):
            bad_codes.append(row.player_id)
        if (main is None) != (not codes) or (main is not None and main not in codes):
            bad_main.append(row.player_id)
        flag = None if pd.isna(row.is_foreign) else bool(row.is_foreign)
        if flag != is_foreign_from(codes):
            bad_flag.append(row.player_id)
        if pd.isna(row.n_rows) or (int(row.n_rows) == 0) != (not codes) or pd.isna(row.seasons) or int(row.seasons) < 1:
            bad_rows.append(row.player_id)
    for label, ids_bad in (("alpha2 mal formados o desordenados", bad_codes), ("main_country fuera de nationalities", bad_main),
                           ("is_foreign no coincide con nationalities", bad_flag), ("n_rows o seasons incoherentes", bad_rows)):
        if ids_bad:
            errors.append(f"{label}: {len(ids_bad)} jugadores (p. ej. {ids_bad[:3]})")
    return errors


def nationality_coverage(table: pd.DataFrame | None, player_match: pd.DataFrame) -> dict[str, int]:
    """Cuántos jugadores con minutos (``minutesplayed`` > 0 en ``player_match``) tienen nacionalidad conocida, cuántos no (sin fila o con fila sin país) y cuántos son
    extranjeros según la regla. Informa; no es una regla del contrato."""
    minutes = pd.to_numeric(player_match["minutesplayed"], errors="coerce")
    played = pd.Index(pd.to_numeric(player_match.loc[minutes > 0, "player_id"], errors="coerce").dropna().astype("int64").unique())
    if table is None or table.empty:
        return {"players_with_minutes": int(len(played)), "with_data": 0, "without_data": int(len(played)), "without_row": int(len(played)), "foreign": 0}
    flags = table.set_index(table["player_id"].astype("int64"))["is_foreign"]
    mine = flags.reindex(played)
    return {
        "players_with_minutes": int(len(played)),
        "with_data": int(mine.notna().sum()),
        "without_data": int(mine.isna().sum()),
        "without_row": int((~played.isin(flags.index)).sum()),
        "foreign": int(mine.fillna(False).astype(bool).sum()),
    }


def _empty() -> pd.DataFrame:
    return pd.DataFrame({
        "player_id": pd.Series(dtype="int64"), "nationalities": pd.Series(dtype="string"), "main_country": pd.Series(dtype="string"),
        "is_foreign": pd.Series(dtype="boolean"), "seasons": pd.Series(dtype="int64"), "n_rows": pd.Series(dtype="int64"),
    })
