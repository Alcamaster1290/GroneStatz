"""Estadísticas de jugador por temporada para scouting: totales, percentiles por rol y jugadores parecidos.

Parte de «Player Stats» (staging, 64 estadísticas por jugador y partido) y de los tiros con xG propio. Reglas:

- Una fila cuenta si el jugador jugó (minutos > 0). SofaScore omite las estadísticas en cero: goles y asistencias nulos de quien jugó son 0;
  las demás son 0 solo en partidos con detalle (``touches`` presente). En un partido sin detalle son un dato ausente y sus minutos no se cuentan.
- Una estadística solo existe en una temporada si se registró (``MIN_FILL``). Si no, el total es nulo: nunca un cero inventado.
- Los tiros salen de los tiros con xG propio (sin autogoles ni tandas de penales). Hay partidos sin mapa de tiros: sus minutos no entran
  en el per-90 de tiros ni de xG.
- Percentiles y parecidos comparan solo dentro de la misma temporada y el mismo rol, entre quienes jugaron ``MIN_POOL_MINUTES``.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from gronestats.analysis.player_metrics import (
    KEEPER_ONLY,
    METRICS,
    MIN_FILL,
    MIN_POOL_MINUTES,
    MIN_POOL_SIZE,
    NEIGHBOURS,
    NO_DETAIL_BASIS,
    PROFILES,
    ROLES,
    SHOT_COLUMNS,
    SOURCE,
    TIMED_COLUMNS,
    Metric,
)

ROW_COLUMNS = ("id", "teamId", "match_id", "position", "substitute", "minutesPlayed", "rating", "dateOfBirthTimestamp", "height", "touches")
NOT_A_SHOT = ("autogol", "tanda")  # prefijos de ``xg_source`` de filas que no son un tiro del jugador
PENALTY = "penal"
PERCENTILE_COLUMNS = ["season", "player_id", "role", "metric", "value", "percentile", "pool", "rank", "mean"]
SIMILARITY_COLUMNS = ["season", "player_id", "neighbor_id", "rank", "similarity"]


def load_player_rows(data_dir: Path, season: int) -> pd.DataFrame:
    """``Player Stats`` de la temporada (staging) con solo las columnas que usa el cálculo y que existen en ese año.

    Los minutos salen de ``player_match`` (curated), el mismo dato que usa el resto de la web: en 2025 SofaScore no trae los minutos de
    1 106 filas con estadísticas completas y la capa curated los completa."""
    path = Path(data_dir) / str(season) / "staging" / "player_stats_raw.parquet"
    if not path.exists():
        return pd.DataFrame()
    wanted = {*ROW_COLUMNS, *SOURCE.values()}
    import pyarrow.parquet as pq  # solo al construir el bundle (la API desplegada no instala pyarrow); acepta columnas que difieren solo en mayúsculas (`shortName` y `shortname`), DuckDB no

    rows = pd.read_parquet(path, columns=[name for name in pq.read_schema(path).names if name in wanted])
    curated = Path(data_dir) / str(season) / "dashboard" / "current" / "player_match.parquet"
    if curated.exists():
        minutes = pd.read_parquet(curated, columns=["match_id", "player_id", "minutesplayed"]).rename(columns={"player_id": "id", "minutesplayed": "curated_minutes"})
        rows = rows.merge(minutes.drop_duplicates(["match_id", "id"]), on=["match_id", "id"], how="left")
        curated_minutes = pd.to_numeric(rows["curated_minutes"], errors="coerce")
        rows["minutesPlayed"] = curated_minutes.where(curated_minutes.notna(), pd.to_numeric(rows["minutesPlayed"], errors="coerce"))
        rows = rows.drop(columns="curated_minutes")
    return rows


def shooter_totals(shots: pd.DataFrame) -> pd.DataFrame:
    """Tiros, tiros al arco (gol o atajada), xG y xG sin penales por jugador. Sin autogoles ni tandas."""
    source = shots["xg_source"].astype(str)
    valid = ~source.str.startswith(NOT_A_SHOT)
    shots, source = shots[valid], source[valid]
    xg = pd.to_numeric(shots["xg"], errors="coerce").fillna(0.0)
    frame = pd.DataFrame(
        {"player_id": shots["player_id"].astype(int), "shots": 1, "shots_on_target": shots["shot_type"].isin(("goal", "save")).astype(int), "xg": xg, "npxg": xg.where(~source.str.startswith(PENALTY), 0.0)}
    )
    return frame.groupby("player_id").sum()


def _dominant(rows: pd.DataFrame, column: str) -> pd.Series:
    """Valor de ``column`` con más minutos por jugador (empata el menor)."""
    by = rows.dropna(subset=[column]).groupby(["id", column])["minutes"].sum().reset_index().sort_values(["id", "minutes", column], ascending=[True, False, True])
    return by.drop_duplicates("id").set_index("id")[column]


def build_player_season(rows: pd.DataFrame, shots: pd.DataFrame, season: int) -> pd.DataFrame:
    """Una fila por jugador con sus totales de la temporada. ``shots`` trae los tiros con ``xg_source`` (puede ir vacío)."""
    if rows.empty:
        return pd.DataFrame()
    minutes = pd.to_numeric(rows["minutesPlayed"], errors="coerce").fillna(0)
    timed = minutes > 0
    goals_and_assists = {column: pd.to_numeric(rows[SOURCE[column]], errors="coerce").fillna(0) if SOURCE[column] in rows.columns else pd.Series(0.0, index=rows.index) for column in NO_DETAIL_BASIS}
    active = timed | (goals_and_assists["goals"] > 0) | (goals_and_assists["assists"] > 0)  # un gol sin minutos registrados sigue siendo un gol
    rows = rows[active].assign(minutes=minutes[active], is_timed=timed[active])
    goals_and_assists = {column: values[active] for column, values in goals_and_assists.items()}
    rows["is_detail"] = (rows["touches"].notna() if "touches" in rows.columns else False) & rows["is_timed"]
    is_keeper = rows["position"].eq("G")
    shot_matches = {int(match) for match in shots["match_id"]} if not shots.empty else set()
    rows["has_shots"] = rows["match_id"].isin(shot_matches)
    by_player = rows["id"]

    totals: dict[str, pd.Series] = {}
    for column in NO_DETAIL_BASIS:
        totals[column] = goals_and_assists[column].groupby(by_player).sum()
        totals[f"{column}_timed"] = goals_and_assists[column].where(rows["is_timed"], 0).groupby(by_player).sum()
    for column, source in SOURCE.items():
        if source not in rows.columns or column in NO_DETAIL_BASIS:
            continue
        values = pd.to_numeric(rows[source], errors="coerce")
        scope = rows["is_detail"] & (is_keeper == (column in KEEPER_ONLY))  # los de arquero se evalúan entre arqueros, el resto entre jugadores de campo
        if not scope.any() or values[scope].notna().mean() < MIN_FILL:
            continue
        totals[column] = values.where(~(values.isna() & rows["is_detail"]), 0).groupby(by_player).sum(min_count=1)

    grouped = rows.groupby("id")
    frame = pd.DataFrame({"matches": rows["is_timed"].groupby(by_player).sum(), "minutes": grouped["minutes"].sum()})
    frame["starts"] = (~rows["substitute"].astype(bool) & rows["is_timed"]).groupby(by_player).sum() if "substitute" in rows.columns else np.nan
    frame["minutes_detail"] = rows["minutes"].where(rows["is_detail"], 0).groupby(by_player).sum()
    frame["minutes_shots"] = rows["minutes"].where(rows["has_shots"], 0).groupby(by_player).sum()
    frame["rating"] = pd.to_numeric(rows["rating"], errors="coerce").groupby(by_player).mean() if "rating" in rows.columns else np.nan
    frame["role"] = _dominant(rows, "position").where(lambda series: series.isin(ROLES))
    frame["team_id"] = _dominant(rows, "teamId")
    birth = pd.to_datetime(grouped["dateOfBirthTimestamp"].first(), unit="s", errors="coerce") if "dateOfBirthTimestamp" in rows.columns else pd.Series(pd.NaT, index=frame.index)
    frame["age"] = ((datetime(season, 7, 1) - birth).dt.days / 365.25).round(1)  # edad a mitad de temporada
    frame["height"] = pd.to_numeric(grouped["height"].first(), errors="coerce") if "height" in rows.columns else np.nan

    shooters = shooter_totals(shots) if not shots.empty else pd.DataFrame(columns=list(SHOT_COLUMNS), dtype=float)
    for column in SHOT_COLUMNS:
        frame[column] = shooters[column].reindex(frame.index).fillna(0).where(frame["minutes_shots"] > 0)  # sin un partido con tiros registrados no hay dato
    for column in (*SOURCE, *TIMED_COLUMNS):
        frame[column] = totals[column].reindex(frame.index) if column in totals else np.nan
    return frame.assign(season=season, player_id=frame.index.astype(int)).reset_index(drop=True)


def metric_values(frame: pd.DataFrame, metric: Metric) -> pd.Series:
    """Valor de la métrica por fila (por 90 o porcentaje). Nulo si la estadística no se registró o falta denominador."""
    if any(column not in frame.columns or frame[column].isna().all() for column in metric.columns):
        return pd.Series(np.nan, index=frame.index, dtype=float)
    num = frame[list(metric.numerators)].sum(axis=1, min_count=len(metric.numerators))
    if metric.kind == "per90":
        return num / frame[metric.basis].where(lambda minutes: minutes > 0) * 90
    den = frame[list(metric.den)].sum(axis=1, min_count=len(metric.den))
    return (num / den * 100).where(den >= metric.min_den)


def _pools(player_season: pd.DataFrame):
    """Cada grupo (temporada, rol) con solo los jugadores que alcanzan los minutos mínimos."""
    eligible = player_season[player_season["role"].isin(ROLES) & (player_season["minutes"] >= MIN_POOL_MINUTES)]
    for (season, role), pool in eligible.groupby(["season", "role"]):
        yield int(season), str(role), pool


def compute_percentiles(player_season: pd.DataFrame) -> pd.DataFrame:
    """Percentil de cada jugador elegible en cada métrica de su rol: ``(menores + ½ iguales) / n``, orientado a que más alto sea mejor."""
    frames = []
    for season, role, pool in _pools(player_season):
        for key in PROFILES[role]:
            metric = METRICS[key]
            values = metric_values(pool, metric).dropna()
            if len(values) < MIN_POOL_SIZE:
                continue
            below = values.rank(method="min") - 1
            equal = values.groupby(values).transform("size")
            percentile = (below + 0.5 * equal) / len(values) * 100
            rank = values.rank(ascending=metric.lower_is_better, method="min").astype(int)  # 1 = el mejor del grupo; los empatados comparten puesto
            frames.append(
                pd.DataFrame(
                    {"season": season, "player_id": pool.loc[values.index, "player_id"].astype(int), "role": role, "metric": key, "value": values,
                     "percentile": (100 - percentile if metric.lower_is_better else percentile).round(1), "pool": len(values), "rank": rank, "mean": float(values.mean())}
                )
            )
    return pd.concat(frames, ignore_index=True)[PERCENTILE_COLUMNS] if frames else pd.DataFrame(columns=PERCENTILE_COLUMNS)


def compute_similarity(player_season: pd.DataFrame) -> pd.DataFrame:
    """Los ``NEIGHBOURS`` jugadores más cercanos de cada elegible: distancia entre sus métricas estandarizadas (z) dentro del grupo.

    ``similarity`` = 100 cuando el perfil es idéntico y baja con la diferencia media por métrica en desviaciones estándar (0 desde 2). Un dato
    ausente cuenta como el promedio del grupo. Hacen falta al menos tres métricas con datos."""
    frames = []
    for season, role, pool in _pools(player_season):
        columns = {key: metric_values(pool, METRICS[key]) for key in PROFILES[role]}
        columns = {key: values for key, values in columns.items() if values.notna().sum() >= MIN_POOL_SIZE}
        if len(pool) < 2 or len(columns) < 3:
            continue
        matrix = pd.DataFrame(columns).astype(float)
        z = ((matrix - matrix.mean()) / matrix.std(ddof=0).replace(0, 1)).fillna(0).to_numpy(dtype=float)
        distance = np.sqrt(((z[:, None, :] - z[None, :, :]) ** 2).sum(axis=-1))
        np.fill_diagonal(distance, np.inf)
        ids = pool["player_id"].astype(int).to_numpy()
        for row, player_id in enumerate(ids):
            nearest = np.argsort(distance[row], kind="stable")[: min(NEIGHBOURS, len(ids) - 1)]
            for rank, other in enumerate(nearest, start=1):
                rms = distance[row, other] / np.sqrt(z.shape[1])
                frames.append({"season": season, "player_id": int(player_id), "neighbor_id": int(ids[other]), "rank": rank, "similarity": round(100 * (1 - min(float(rms), 2.0) / 2), 1)})
    return pd.DataFrame(frames, columns=SIMILARITY_COLUMNS)
