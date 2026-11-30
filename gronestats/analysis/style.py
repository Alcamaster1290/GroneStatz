"""Estilo de juego de un equipo: cómo juega, medido en bloques consecutivos de partidos.

Un bloque son ``BLOCK_SIZE`` partidos seguidos del torneo (el último puede quedar incompleto). Cada bloque trae el promedio por partido de lo que hace el equipo y de lo que le hacen, y su figura. Con
cinco partidos una cifra se mueve mucho por azar (un partido de 70 % de posesión cambia el bloque entero), así que la web muestra el torneo entero al lado y marca los bloques incompletos: es una
descripción de tendencias, no una medición de estilo.

Los partidos llegan como los arma ``api/queries.py``: ``result`` G/E/P, goles, y las estadísticas de equipo del propio equipo (``own``) y del rival (``rival``), o ``None`` si el partido no las tiene.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

BLOCK_SIZE = 5
#: minutos mínimos para que una actuación cuente en la figura, y actuaciones mínimas del jugador en el bloque: con una sola, la «figura» es el mejor partido de alguien, no una tendencia.
FIGURE_MIN_MINUTES = 45
FIGURE_MIN_MATCHES = 2


def blocks(games: Sequence[dict[str, Any]], size: int = BLOCK_SIZE) -> list[list[dict[str, Any]]]:
    """Los partidos por fecha, en grupos consecutivos de ``size``."""
    ordered = sorted(games, key=lambda game: (game["date"] or "", game["match_id"]))
    return [ordered[start : start + size] for start in range(0, len(ordered), size)]


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def per_match(games: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Promedios por partido de los ``games``. Los de equipo (posesión, tiros, xG...) se promedian solo entre los partidos que tienen estadísticas (``with_stats``); ``None`` si ninguno las tiene.

    El porcentaje de pases es el total de precisos sobre el total de pases, no el promedio de los porcentajes de cada partido."""
    points = sum(3 if game["result"] == "G" else 1 if game["result"] == "E" else 0 for game in games)
    counted = [game for game in games if game["own"] is not None and game["rival"] is not None]

    def own(key: str) -> float | None:
        return _mean([game["own"][key] for game in counted if game["own"].get(key) is not None])

    def rival(key: str) -> float | None:
        return _mean([game["rival"][key] for game in counted if game["rival"].get(key) is not None])

    passes = sum(game["own"]["passes"] for game in counted if game["own"].get("passes"))
    accurate = sum(game["own"]["accurate_passes"] for game in counted if game["own"].get("passes") and game["own"].get("accurate_passes") is not None)
    return {
        "matches": len(games), "with_stats": len(counted), "points": points, "points_per_match": points / len(games) if games else None,
        "goals_for": _mean([game["goals_for"] for game in games]), "goals_against": _mean([game["goals_against"] for game in games]),
        "xg_for": own("xg"), "xg_against": rival("xg"), "possession": own("possession"), "shots_for": own("shots"), "shots_against": rival("shots"),
        "shots_on_target_for": own("shots_on_target"), "pass_pct": accurate / passes if passes else None, "fouls": own("fouls"),
    }


def figure(appearances: Sequence[dict[str, Any]]) -> dict[str, Any] | None:
    """El jugador con mejor valoración media entre los que jugaron al menos ``FIGURE_MIN_MATCHES`` partidos de ``FIGURE_MIN_MINUTES`` o más; desempata quien jugó más y luego el menor ``player_id``.

    ``appearances``: ``player_id``, ``rating`` y ``minutes`` de cada actuación del equipo en el bloque."""
    ratings: dict[int, list[float]] = {}
    for item in appearances:
        if item["rating"] is not None and item["minutes"] is not None and item["minutes"] >= FIGURE_MIN_MINUTES:
            ratings.setdefault(int(item["player_id"]), []).append(float(item["rating"]))
    eligible = {player: values for player, values in ratings.items() if len(values) >= FIGURE_MIN_MATCHES}
    if not eligible:
        return None
    best = min(eligible, key=lambda player: (-sum(eligible[player]) / len(eligible[player]), -len(eligible[player]), player))
    return {"player_id": best, "rating": sum(eligible[best]) / len(eligible[best]), "matches": len(eligible[best])}
