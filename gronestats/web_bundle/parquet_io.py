"""Lectura de parquet solo con DuckDB. La API que se despliega en Vercel no instala pyarrow (≈140 MB): los nombres de columna, las filas duplicadas por clave y la lectura a DataFrame salen de aquí."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Sequence

import duckdb
import pandas as pd


def _source(path: Path | str) -> str:
    return "read_parquet('" + Path(path).as_posix().replace("'", "''") + "')"


def _quote(columns: Iterable[str]) -> str:
    return ", ".join('"' + name.replace('"', '""') + '"' for name in columns)


def parquet_columns(path: Path | str) -> list[str]:
    """Los nombres de columna en el orden del archivo (lo que daría ``pyarrow.parquet.read_schema(path).names``)."""
    con = duckdb.connect(":memory:")
    try:
        return [column[0] for column in con.execute(f"SELECT * FROM {_source(path)} LIMIT 0").description]
    finally:
        con.close()


def count_duplicated_keys(path: Path | str, key: Sequence[str]) -> int:
    """Filas repetidas por ``key``, como ``DataFrame.duplicated().sum()``: los vacíos cuentan como iguales entre sí."""
    con = duckdb.connect(":memory:")
    try:
        source, columns = _source(path), _quote(key)
        total, distinct = con.execute(f"SELECT (SELECT count(*) FROM {source}), (SELECT count(*) FROM (SELECT DISTINCT {columns} FROM {source}))").fetchone()
        return int(total - distinct)
    finally:
        con.close()


def read_parquet_frame(path: Path | str, columns: Sequence[str] | None = None) -> pd.DataFrame:
    """El archivo (o solo ``columns``, en ese orden) como DataFrame, sin pyarrow."""
    con = duckdb.connect(":memory:")
    try:
        return con.execute(f"SELECT {_quote(columns) if columns else '*'} FROM {_source(path)}").df()
    finally:
        con.close()
