"""Lectura del staging de jugadores al construir el bundle. Vive fuera de ``analysis.player_scouting`` porque necesita pyarrow y la API desplegada (que importa ese módulo) no lo instala."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq  # acepta columnas que difieren solo en mayúsculas (`shortName` y `shortname`); DuckDB las toma por duplicadas

from gronestats.analysis.player_metrics import SOURCE
from gronestats.analysis.player_scouting import ROW_COLUMNS


def load_player_rows(data_dir: Path, season: int) -> pd.DataFrame:
    """``Player Stats`` de la temporada (staging) con solo las columnas que usa el cálculo y que existen en ese año.

    Los minutos salen de ``player_match`` (curated), el mismo dato que usa el resto de la web: en 2025 SofaScore no trae los minutos de
    1 106 filas con estadísticas completas y la capa curated los completa."""
    path = Path(data_dir) / str(season) / "staging" / "player_stats_raw.parquet"
    if not path.exists():
        return pd.DataFrame()
    wanted = {*ROW_COLUMNS, *SOURCE.values()}
    rows = pd.read_parquet(path, columns=[name for name in pq.read_schema(path).names if name in wanted])
    curated = Path(data_dir) / str(season) / "dashboard" / "current" / "player_match.parquet"
    if curated.exists():
        minutes = pd.read_parquet(curated, columns=["match_id", "player_id", "minutesplayed"]).rename(columns={"player_id": "id", "minutesplayed": "curated_minutes"})
        rows = rows.merge(minutes.drop_duplicates(["match_id", "id"]), on=["match_id", "id"], how="left")
        curated_minutes = pd.to_numeric(rows["curated_minutes"], errors="coerce")
        rows["minutesPlayed"] = curated_minutes.where(curated_minutes.notna(), pd.to_numeric(rows["minutesPlayed"], errors="coerce"))
        rows = rows.drop(columns="curated_minutes")
    return rows


def load_country_rows(data_dir: Path, season: int) -> pd.DataFrame | None:
    """``player_id``, ``season`` y ``country`` (texto crudo) del staging de la temporada para ``analysis.nationality``. ``None`` si falta el archivo o no trae ``id`` y
    ``country``: esa temporada no aporta nacionalidades y el manifiesto la cuenta como faltante."""
    path = Path(data_dir) / str(season) / "staging" / "player_stats_raw.parquet"
    if not path.exists():
        return None
    names = pq.read_schema(path).names
    if "id" not in names or "country" not in names:
        return None
    rows = pd.read_parquet(path, columns=["id", "country"]).rename(columns={"id": "player_id"})
    return rows.assign(season=int(season))[["player_id", "season", "country"]]
