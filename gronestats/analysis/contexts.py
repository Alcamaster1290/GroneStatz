"""Récord de un equipo en los partidos de un mismo contexto (nivel del rival, importancia del partido).

Trabaja sobre los partidos del equipo como los arma ``api/queries.py`` (``result`` G/E/P desde su punto de vista, ``goals_for``, ``goals_against``, ``status``, ``rival`` con su ``level`` e
``importance`` con su ``band_name``). Es descriptivo: cada grupo es una submuestra pequeña, y el contexto no se reparte al azar (los candidatos juegan más partidos decisivos, por ejemplo),
así que no se saca de aquí una causa.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from typing import Any

from gronestats.analysis.altitude import points_pct

#: niveles del rival, de más a menos exigente. Son fijos por club (``docs/recursos-dashboard/DECISIONES.md``).
LEVELS = ("Candidato", "Competitivo", "Promedio", "Descenso")
#: bandas de importancia (derrotas que el equipo aún podía permitirse para llegar al umbral de campeón; ``docs/recursos-dashboard/importancia-y-probabilidad.md``).
BANDS = ("Asegurado", "Baja", "Media", "Alta", "Crítica", "Fuera de alcance")


def played_games(games: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Los partidos con marcador que cuentan: sin los aplazados y sin los anulados."""
    return [game for game in games if game["result"] is not None and game["status"] != "annulled"]


def record(games: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Partidos, G-E-P, puntos, porcentaje de puntos (0 a 1; ``None`` sin partidos) y goles de los ``games`` ya jugados."""
    wins, draws = sum(1 for game in games if game["result"] == "G"), sum(1 for game in games if game["result"] == "E")
    losses = len(games) - wins - draws
    return {
        "played": len(games), "wins": wins, "draws": draws, "losses": losses, "points": 3 * wins + draws, "pct": points_pct(wins, draws, losses),
        "goals_for": sum(game["goals_for"] or 0 for game in games), "goals_against": sum(game["goals_against"] or 0 for game in games),
    }


def split(games: Sequence[dict[str, Any]], key: Callable[[dict[str, Any]], str | None], order: Sequence[str]) -> list[dict[str, Any]]:
    """Un récord por cada valor de ``order`` (en ese orden, también los que no tienen partidos); los partidos cuyo ``key`` es otro o ``None`` no entran en ninguno."""
    return [{"key": value, **record([game for game in games if key(game) == value])} for value in order]
