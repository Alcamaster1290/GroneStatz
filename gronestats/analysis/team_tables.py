"""Tablas de equipo del release: ``team_match`` (una fila por equipo y partido) y ``team_season`` (cada métrica con su puesto y z en la liga de su temporada).

Existen para contestar «¿jugó peor el equipo X en la temporada A que en la B?» sin reconstruir a mano el equipo-partido, el espejo del rival, los puntos
esperados ni el puesto dentro de cada liga (las temporadas tienen 18 o 19 equipos: por eso el z y el puesto se calculan dentro de su propia liga).

Reglas:
- Un partido cuenta si tiene marcador y no está anulado (el ``status`` viene nulo en 2024-2026: nulo = se jugó). Los adjudicados suman puntos pero no traen tiros: su xG es nulo.
- Un dato que el partido no trae es nulo, nunca un cero. Si el partido tiene algún tiro, el equipo sin tiros tiene xG 0.
- ``xpts`` son los puntos esperados con dos Poisson independientes (xG propio y xG en contra).
- Los minutos «ganando, empatando y perdiendo» salen de los tiros de gol y solo se publican si esos goles cuadran con el marcador (los autogoles no son tiros).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from gronestats.analysis.match_status import is_administrative, is_annulled

MATCH_MINUTES = 90
MAX_GOALS = 25  # corte de la suma de Poisson: con xG de hasta 5 la masa por encima de 25 goles es < 1e-9

TEAM_MATCH_COLUMNS = (
    "season", "tournament", "round_number", "match_id", "date", "team_id", "opp_id", "is_home", "administrative",
    "gf", "ga", "points", "win", "clean_sheet",
    "xg", "xga", "npxg", "npxga", "xpts", "xg_provider", "xga_provider",
    "shots", "shots_against", "shots_on_target", "shots_on_target_against", "shots_inside_box", "shots_inside_box_against",
    "pens_for", "pens_against", "pen_goals_for", "pen_goals_against",
    "rest_days", "lead_minutes", "level_minutes", "trail_minutes",
)

_PROVIDER = ("shots", "shots_on_target", "shots_inside_box")


def expected_points(xg_for: float, xg_against: float) -> float:
    """Puntos esperados de un partido con goles Poisson independientes de medias ``xg_for`` y ``xg_against``."""
    if pd.isna(xg_for) or pd.isna(xg_against):
        return float("nan")
    ks = np.arange(MAX_GOALS + 1)
    factorial = np.array([math.factorial(int(k)) for k in ks], dtype=float)
    own = np.exp(-xg_for) * xg_for**ks / factorial
    other = np.exp(-xg_against) * xg_against**ks / factorial
    grid = np.outer(own, other)
    win, draw = np.tril(grid, -1).sum(), np.trace(grid)
    return float(3 * win + draw)


def _played(matches: pd.DataFrame) -> pd.DataFrame:
    played = matches[matches["home_score"].notna() & matches["away_score"].notna() & ~is_annulled(matches["status"])]
    return played.assign(date=pd.to_datetime(played["date"]))


def _long(played: pd.DataFrame) -> pd.DataFrame:
    base = ["season", "tournament", "round_number", "match_id", "date"]
    administrative = is_administrative(played["status"]).to_numpy()
    home = played[base].assign(team_id=played["home_id"], opp_id=played["away_id"], is_home=True, gf=played["home_score"], ga=played["away_score"], administrative=administrative)
    away = played[base].assign(team_id=played["away_id"], opp_id=played["home_id"], is_home=False, gf=played["away_score"], ga=played["home_score"], administrative=administrative)
    rows = pd.concat([home, away], ignore_index=True)
    rows[["team_id", "opp_id", "gf", "ga"]] = rows[["team_id", "opp_id", "gf", "ga"]].astype(int)
    rows["points"] = np.select([rows["gf"] > rows["ga"], rows["gf"] == rows["ga"]], [3, 1], 0)
    rows["win"] = rows["gf"] > rows["ga"]
    rows["clean_sheet"] = rows["ga"] == 0
    return rows


def _from_shots(shots: pd.DataFrame) -> pd.DataFrame:
    """xG, xG sin penales y penales por (temporada, partido, equipo); solo los partidos que tienen algún tiro."""
    open_play = shots[shots["situation"].astype("string") != "shootout"]
    penalty = open_play["situation"].astype("string") == "penalty"
    frame = open_play.assign(
        _xg=open_play["xg"].astype(float), _npxg=open_play["xg"].astype(float).where(~penalty, 0.0), _pen=penalty.astype(int), _pen_goal=(penalty & open_play["is_goal"].astype(bool)).astype(int)
    )
    return frame.groupby(["season", "match_id", "team_id"], as_index=False).agg(xg=("_xg", "sum"), npxg=("_npxg", "sum"), pens=("_pen", "sum"), pen_goals=("_pen_goal", "sum"))


def _with_mirror(rows: pd.DataFrame, own: pd.DataFrame, columns: dict[str, str], against: dict[str, str]) -> pd.DataFrame:
    """Une las columnas propias por (temporada, partido, equipo) y las del rival por (temporada, partido, rival)."""
    keyed = own.rename(columns=columns)
    rows = rows.merge(keyed[["season", "match_id", "team_id", *columns.values()]], on=["season", "match_id", "team_id"], how="left")
    mirror = own.rename(columns={"team_id": "opp_id", **against})
    return rows.merge(mirror[["season", "match_id", "opp_id", *against.values()]], on=["season", "match_id", "opp_id"], how="left")


def _score_state(rows: pd.DataFrame, shots: pd.DataFrame) -> pd.DataFrame:
    """Minutos ganando, empatando y perdiendo de cada equipo, con los tiros de gol; nulos si el partido no tiene tiros o sus goles no cuadran con el marcador."""
    goals = shots[shots["is_goal"].astype(bool) & (shots["situation"].astype("string") != "shootout") & shots["minute"].notna()]
    by_match = {key: group for key, group in goals.groupby(["season", "match_id"])}
    with_shots = set(zip(shots["season"], shots["match_id"]))
    empty = goals.iloc[0:0]
    result = []
    for row in rows.itertuples():
        key = (row.season, row.match_id)
        group = by_match.get(key, empty)
        scored, conceded = group[group["team_id"] == row.team_id], group[group["team_id"] == row.opp_id]
        if key not in with_shots or len(scored) != row.gf or len(conceded) != row.ga:
            result.append((row.season, row.match_id, row.team_id, np.nan, np.nan, np.nan))
            continue
        events = sorted([(min(max(float(m), 0.0), MATCH_MINUTES), 1) for m in scored["minute"]] + [(min(max(float(m), 0.0), MATCH_MINUTES), -1) for m in conceded["minute"]])
        spans = {1: 0.0, 0: 0.0, -1: 0.0}
        clock, margin = 0.0, 0
        for minute, step in [*events, (float(MATCH_MINUTES), 0)]:
            spans[int(np.sign(margin))] += minute - clock
            clock, margin = minute, margin + step
        result.append((row.season, row.match_id, row.team_id, round(spans[1]), round(spans[0]), round(spans[-1])))
    states = pd.DataFrame(result, columns=["season", "match_id", "team_id", "lead_minutes", "level_minutes", "trail_minutes"])
    return rows.merge(states, on=["season", "match_id", "team_id"], how="left")


def _rest_days(rows: pd.DataFrame) -> pd.Series:
    chain = rows[~rows["administrative"]].sort_values(["season", "team_id", "date", "match_id"])
    gaps = chain.assign(day=chain["date"].dt.normalize()).groupby(["season", "team_id"])["day"].diff().dt.days  # días de calendario, no horas de saque
    return gaps.reindex(rows.index)


def team_match_table(matches: pd.DataFrame, shots: pd.DataFrame, team_stats: pd.DataFrame) -> pd.DataFrame:
    """Una fila por equipo y partido jugado de la fase regular, con el espejo del rival en las columnas ``*_against`` y ``xga``."""
    rows = _long(_played(matches)).reset_index(drop=True)
    totals = _from_shots(shots)
    present = shots[["season", "match_id"]].drop_duplicates().assign(_has=True)
    rows = rows.merge(present, on=["season", "match_id"], how="left")
    rows = _with_mirror(rows, totals, {"xg": "xg", "npxg": "npxg", "pens": "pens_for", "pen_goals": "pen_goals_for"}, {"xg": "xga", "npxg": "npxga", "pens": "pens_against", "pen_goals": "pen_goals_against"})
    has = rows.pop("_has").notna()
    for column in ("xg", "xga", "npxg", "npxga", "pens_for", "pens_against", "pen_goals_for", "pen_goals_against"):
        rows[column] = rows[column].where(~has | rows[column].notna(), 0.0).where(has)  # partido con tiros y equipo sin tiros = 0; sin tiros en el partido = nulo
    for column in ("pens_for", "pens_against", "pen_goals_for", "pen_goals_against"):
        rows[column] = rows[column].astype("Int64")
    rows["xpts"] = [expected_points(a, b) for a, b in zip(rows["xg"], rows["xga"])]
    rows = _with_mirror(
        rows, team_stats, {**{name: name for name in _PROVIDER}, "xg_provider": "xg_provider"}, {**{name: f"{name}_against" for name in _PROVIDER}, "xg_provider": "xga_provider"}
    )
    rows["rest_days"] = _rest_days(rows)
    rows = _score_state(rows, shots)
    for column in TEAM_MATCH_COLUMNS:
        if column not in rows.columns:
            rows[column] = np.nan
    return rows[list(TEAM_MATCH_COLUMNS)].sort_values(["season", "date", "match_id", "team_id"]).reset_index(drop=True)


@dataclass(frozen=True)
class Metric:
    name: str
    column: str
    how: str  # mean | sum | rate
    lower_is_better: bool | None  # None = descriptiva: sin puesto ni z


def _catalog() -> tuple[Metric, ...]:
    return (
        Metric("matches", "match_id", "count", None),
        Metric("points_per_match", "points", "mean", False),
        Metric("gf_per_match", "gf", "mean", False),
        Metric("ga_per_match", "ga", "mean", True),
        Metric("gd_per_match", "gd", "mean", False),
        Metric("clean_sheet_rate", "clean_sheet", "mean", False),
        Metric("xg_per_match", "xg", "mean", False),
        Metric("xga_per_match", "xga", "mean", True),
        Metric("xgd_per_match", "xgd", "mean", False),
        Metric("npxg_per_match", "npxg", "mean", False),
        Metric("npxga_per_match", "npxga", "mean", True),
        Metric("xpts_per_match", "xpts", "mean", False),
        Metric("points_over_xpts", "points_over_xpts", "mean", False),
        Metric("xg_provider_per_match", "xg_provider", "mean", False),
        Metric("xga_provider_per_match", "xga_provider", "mean", True),
        Metric("shots_per_match", "shots", "mean", False),
        Metric("shots_against_per_match", "shots_against", "mean", True),
        Metric("shots_on_target_per_match", "shots_on_target", "mean", False),
        Metric("shots_on_target_against_per_match", "shots_on_target_against", "mean", True),
        Metric("shots_inside_box_per_match", "shots_inside_box", "mean", False),
        Metric("shots_inside_box_against_per_match", "shots_inside_box_against", "mean", True),
        Metric("pens_for_total", "pens_for", "sum", False),
        Metric("pens_against_total", "pens_against", "sum", True),
        Metric("pen_goals_against_total", "pen_goals_against", "sum", True),
        Metric("points_home_per_match", "points_home", "mean", False),
        Metric("points_away_per_match", "points_away", "mean", False),
        Metric("lead_minutes_per_match", "lead_minutes", "mean", False),
        Metric("trail_minutes_per_match", "trail_minutes", "mean", True),
    )


METRIC_NAMES = tuple(metric.name for metric in _catalog())
DEFAULT_METRICS = (
    "matches", "points_per_match", "gd_per_match", "gf_per_match", "ga_per_match", "clean_sheet_rate", "xg_per_match", "xga_per_match", "xgd_per_match",
    "npxga_per_match", "xpts_per_match", "points_over_xpts", "pens_against_total",
)


def _prepared(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    frame["gd"] = frame["gf"] - frame["ga"]
    if {"xg", "xga"} <= set(frame.columns):
        frame["xgd"] = frame["xg"].astype(float) - frame["xga"].astype(float)
    if {"points", "xpts"} <= set(frame.columns):
        frame["points_over_xpts"] = (frame["points"] - frame["xpts"]).where(frame["xpts"].notna())
    if "is_home" in frame.columns:
        frame["points_home"] = frame["points"].where(frame["is_home"].astype(bool))
        frame["points_away"] = frame["points"].where(~frame["is_home"].astype(bool))
    frame["clean_sheet"] = frame["clean_sheet"].astype(float)
    return frame


def _scoped(frame: pd.DataFrame) -> list[tuple[str, pd.DataFrame]]:
    """Cada torneo corto y la acumulada de la temporada (todos sus partidos)."""
    scopes = [(name, group) for name, group in frame.groupby("tournament")]
    return [*scopes, ("Acumulada", frame)]


def team_season_table(team_match: pd.DataFrame) -> pd.DataFrame:
    """Formato largo: (temporada, torneo, equipo, métrica) → valor, puesto, z y tamaño de la liga.

    El puesto es 1 para el mejor y el z es positivo cuando el equipo es mejor que la media de su liga (se invierte en las métricas donde menos es mejor),
    así que dos temporadas con 18 y 19 equipos se comparan sin sesgo. La métrica sin dato no tiene fila.
    """
    prepared = _prepared(team_match)
    out = []
    for season, season_frame in prepared.groupby("season"):
        for tournament, frame in _scoped(season_frame):
            for metric in _catalog():
                if metric.column not in frame.columns:
                    continue
                grouped = frame.groupby("team_id")[metric.column]
                coverage = grouped.count().astype(float)
                if metric.how == "count":
                    values = grouped.count().astype(float)
                elif metric.how == "sum":
                    values = grouped.sum(min_count=1).astype(float)
                else:
                    values = grouped.mean().astype(float)
                values = values.dropna()
                if values.empty:
                    continue
                pool = len(values)
                if metric.lower_is_better is None:
                    rank, z = pd.Series(np.nan, index=values.index), pd.Series(np.nan, index=values.index)
                else:
                    scored = values / coverage.reindex(values.index) if metric.how == "sum" else values  # un total se ordena por partido con dato: sin tiros cargados no hay penales que contar
                    rank = scored.rank(ascending=metric.lower_is_better, method="min")
                    spread = scored.std(ddof=0)
                    z = (scored - scored.mean()) / spread if spread > 0 else pd.Series(0.0, index=values.index)
                    z = -z if metric.lower_is_better else z
                out.append(pd.DataFrame({"season": season, "tournament": tournament, "team_id": values.index, "metric": metric.name, "value": values.to_numpy(), "rank": rank.to_numpy(), "z": z.to_numpy(), "pool": pool}))
    if not out:
        return pd.DataFrame(columns=["season", "tournament", "team_id", "metric", "value", "rank", "z", "pool"])
    table = pd.concat(out, ignore_index=True)
    table["rank"] = table["rank"].astype("Int64")
    return table
