"""Minutos juntos exactos de dos compañeros con ``player_stints`` (B0 del plan), para comparar con la estimación de ``teammates.py`` sin tocar esa tabla.

``teammates.py`` estima: un titular ocupa de 0 a sus minutos y un suplente de (duración − sus minutos) al final; falla con el suplente que luego sale y con el titular que
sale antes que entre otro. Aquí, donde los dos jugadores tienen el minuto exacto (``source`` en ``EXACT_SOURCES`` y sin ``review``), se usa el intervalo real
``[minute_in, minute_out)``; si alguno de los dos no es exacto, se queda la estimación (la misma función ``interval`` de ``teammates.py``). Módulo puro.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from gronestats.analysis.teammates import CAREER, interval, match_length, overlap_minutes

EXACT_SOURCES = ("dechalaca", "sofascore")


def _exact(row: Any, sources: tuple[str, ...]) -> bool:
    return (not pd.isna(row.source)) and row.source in sources and not bool(row.review) and not pd.isna(row.minute_in)


def match_overlaps(stints: pd.DataFrame, sources: tuple[str, ...] = EXACT_SOURCES) -> pd.DataFrame:
    """Una fila por pareja (``player_id < mate_id``) del mismo equipo y partido: ``exact_minutes`` (nulo si alguno no es exacto), ``estimated_minutes`` (la regla de ``teammates.py``),
    ``minutes`` (el exacto donde existe y si no el estimado) y ``exact``. El partido dura lo que más jugó alguien o el último cambio (al menos 90)."""
    rows = []
    for (season, match_id, team_id), group in stints[stints["minutes"].fillna(0) > 0].groupby(["season", "match_id", "team_id"]):
        played = list(group.itertuples(index=False))
        length = max([match_length(int(item.minutes) for item in played), *(float(item.minute_out) for item in played if not pd.isna(item.minute_out))])
        spans = []
        for item in played:
            started = bool(item.is_starter) if not pd.isna(item.is_starter) else int(item.minutes) >= 90
            estimated = interval(int(item.minutes), started, length)
            exact = None
            if _exact(item, sources):
                exact = (float(item.minute_in), length if pd.isna(item.minute_out) else float(item.minute_out))
            spans.append((int(item.player_id), estimated, exact))
        spans.sort()
        for i, (first, est_a, exact_a) in enumerate(spans):
            for second, est_b, exact_b in spans[i + 1:]:
                estimated = overlap_minutes(est_a, est_b)
                exact = None if exact_a is None or exact_b is None else overlap_minutes(exact_a, exact_b)
                rows.append({"season": int(season), "match_id": int(match_id), "team_id": int(team_id), "player_id": first, "mate_id": second,
                             "exact_minutes": exact, "estimated_minutes": estimated, "minutes": estimated if exact is None else exact, "exact": exact is not None})
    return pd.DataFrame(rows, columns=["season", "match_id", "team_id", "player_id", "mate_id", "exact_minutes", "estimated_minutes", "minutes", "exact"])


def season_pair_minutes(stints: pd.DataFrame, sources: tuple[str, ...] = EXACT_SOURCES) -> pd.DataFrame:
    """Suma por temporada, equipo y pareja: ``minutes`` (exacto donde existe), ``estimated_minutes``, ``matches`` (partidos en que coincidieron o no; los dos jugaron) y ``exact_matches``."""
    per_match = match_overlaps(stints, sources)
    return per_match.groupby(["season", "team_id", "player_id", "mate_id"], as_index=False).agg(
        minutes=("minutes", "sum"), estimated_minutes=("estimated_minutes", "sum"), matches=("match_id", "nunique"), exact_matches=("exact", "sum"))


def _summary(difference: pd.Series) -> dict[str, float]:
    gap = difference.abs()
    return {"parejas": int(len(difference)), "media_diferencia_abs": float(gap.mean()) if len(gap) else 0.0, "mediana_diferencia_abs": float(gap.median()) if len(gap) else 0.0,
            "media_diferencia": float(difference.mean()) if len(gap) else 0.0, "pct_mas_de_10": float((gap > 10).mean() * 100) if len(gap) else 0.0,
            "max_diferencia_abs": float(gap.max()) if len(gap) else 0.0}


def compare_with_pairs(pairs: pd.DataFrame, season_minutes: pd.DataFrame) -> dict[str, Any]:
    """Cuánto cambian los minutos juntos de ``player_pairs`` (``minutes_together``, estimados) al usar los exactos: solo filas de temporada (no la carrera), una por pareja.

    Devuelve ``parejas``, ``media_diferencia_abs``, ``mediana_diferencia_abs``, ``media_diferencia`` (exacto − publicado), ``pct_mas_de_10`` y ``max_diferencia_abs``; además
    ``metodo`` con lo mismo entre el exacto y la estimación recalculada aquí (solo el efecto del método, sin otras diferencias de datos con la tabla publicada)."""
    published = pairs[(pairs["season"] != CAREER) & (pairs["player_id"] < pairs["mate_id"])]
    published = published.groupby(["season", "player_id", "mate_id"], as_index=False)["minutes_together"].sum()  # dos clubes en la misma temporada se suman, como en ``pair_table``
    computed = season_minutes.groupby(["season", "player_id", "mate_id"], as_index=False)[["minutes", "estimated_minutes"]].sum()
    joined = published.merge(computed, on=["season", "player_id", "mate_id"], how="inner")
    result = _summary(joined["minutes"] - joined["minutes_together"])
    result["metodo"] = _summary(computed["minutes"] - computed["estimated_minutes"])
    return result
