"""Ejes del radar del comparador de jugadores (Tiro, Pase, Regate, Defensa, Intensidad, Resistencia). Módulo puro: sin pandas ni base de datos.

Qué mide cada eje (0 a 100, más alto siempre es mejor). Todo sale de los **percentiles** que ya calcula ``player_scouting`` frente a los jugadores de la
misma posición y temporada con al menos ``MIN_POOL_MINUTES``; el eje es el **promedio simple de los percentiles de sus métricas** (las que el perfil de la
posición incluye y la temporada registró). Un eje sin ninguna métrica para la posición no tiene valor (``None``), nunca 0:

- Tiro:        goles, xG sin penales, tiros por 90 y % de tiros al arco.
- Pase:        asistencias, xA, pases clave, pases por 90, precisión de pases y de pases largos.
- Regate:      regates ganados (por 90 y %), conducciones progresivas, veces despojado (invertido: menos es mejor) y faltas recibidas.
- Defensa:     entradas, intercepciones, entradas + intercepciones, despejes y bloqueos, y faltas cometidas (invertido).
- Intensidad:  recuperaciones, % de duelos ganados y duelos aéreos ganados (por 90 y %). No existe presión ni distancia por jugador: la distancia recorrida y
               los sprints solo se registran por equipo, y por eso no entran.
- Resistencia: NO es condición física medida. SofaScore no da distancia ni sprints por jugador. Es la **carga de minutos**: el promedio de dos percentiles
               dentro del mismo grupo, el de minutos totales y el de minutos por partido jugado (cuánto aguanta cuando juega).

El «promedio de la posición» de cada eje es la media del valor del eje de todos los jugadores del grupo (los que alcanzan los minutos mínimos), con la misma
definición de arriba. Como cada percentil promedia 50, ronda 50 pero se calcula, no se supone.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from gronestats.analysis.player_metrics import MIN_POOL_SIZE, PROFILES

AXES: tuple[tuple[str, str], ...] = (
    ("tiro", "Tiro"),
    ("pase", "Pase"),
    ("regate", "Regate"),
    ("defensa", "Defensa"),
    ("intensidad", "Intensidad"),
    ("resistencia", "Resistencia"),
)

# Cada métrica de PROFILES cuenta en un solo eje; «resistencia» no usa métricas del perfil sino la carga de minutos.
AXIS_METRICS: dict[str, tuple[str, ...]] = {
    "tiro": ("goals_p90", "npxg_p90", "shots_p90", "sot_pct"),
    "pase": ("assists_p90", "xa_p90", "key_passes_p90", "passes_p90", "pass_pct", "long_ball_pct"),
    "regate": ("dribbles_won_p90", "dribble_pct", "prog_carries_p90", "dispossessed_p90", "fouled_p90"),
    "defensa": ("tackles_p90", "interceptions_p90", "ti_p90", "clearances_p90", "blocks_p90", "fouls_p90"),
    "intensidad": ("recoveries_p90", "duel_pct", "aerials_won_p90", "aerial_pct"),
    "resistencia": (),
}

PLURALS = {"Arquero": "arqueros", "Defensa": "defensas", "Mediocampista": "mediocampistas", "Delantero": "delanteros"}


def axis_metrics(axis: str, role: str) -> tuple[str, ...]:
    """Métricas del eje que el perfil de la posición incluye."""
    profile = PROFILES[role]
    return tuple(key for key in AXIS_METRICS[axis] if key in profile)


def _mean(values: Sequence[float]) -> float | None:
    return round(sum(values) / len(values), 1) if values else None


def axis_score(axis: str, role: str, percentiles: Mapping[str, float | None]) -> float | None:
    """Promedio de los percentiles disponibles del eje; ``None`` si no hay ninguno (no es 0)."""
    return _mean([float(percentiles[key]) for key in axis_metrics(axis, role) if percentiles.get(key) is not None])


def load_percentiles(pool: Sequence[tuple[float, float]]) -> dict[int, dict[str, float]]:
    """Percentil de minutos totales y de minutos por partido de cada elemento del pool ``(minutos, partidos)``, con la fórmula de ``compute_percentiles``.

    Vacío si el grupo es más chico que ``MIN_POOL_SIZE`` (con tan pocos el percentil no dice nada).
    """
    if len(pool) < MIN_POOL_SIZE:
        return {}

    def ranks(values: list[float]) -> list[float]:
        return [(sum(other < value for other in values) + 0.5 * sum(other == value for other in values)) / len(values) * 100 for value in values]

    minutes = ranks([float(entry[0]) for entry in pool])
    per_match = ranks([float(entry[0]) / entry[1] if entry[1] else 0.0 for entry in pool])
    return {index: {"minutes": minutes[index], "per_match": per_match[index]} for index in range(len(pool))}


def build_radar(
    role: str,
    role_label: str,
    players: Sequence[Mapping[str, Any]],
    pool_percentiles: Mapping[int, Mapping[str, float | None]],
    pool_load: Mapping[int, tuple[float, float]],
) -> dict[str, Any]:
    """Valores del radar. ``players``: ``player_id`` y ``eligible``; ``pool_percentiles`` y ``pool_load`` (minutos, partidos): todo el grupo de la posición, por jugador."""
    ids = list(pool_load)
    ranked = load_percentiles([pool_load[player_id] for player_id in ids])
    load = {player_id: ranked[index] for index, player_id in enumerate(ids) if index in ranked}

    def score(axis: str, player_id: int) -> float | None:
        if axis == "resistencia":
            ranks = load.get(player_id)
            return _mean([ranks["minutes"], ranks["per_match"]]) if ranks else None
        return axis_score(axis, role, pool_percentiles.get(player_id, {}))

    axes = []
    for key, label in AXES:
        average = _mean([value for player_id in set(pool_percentiles) | set(load) if (value := score(key, player_id)) is not None])
        metrics = ["minutes", "per_match"] if key == "resistencia" and load else list(axis_metrics(key, role))
        axes.append({"key": key, "label": label, "metrics": metrics, "available": average is not None, "average": average})
    entries = [{"player_id": int(player["player_id"]), "values": {key: (score(key, int(player["player_id"])) if player.get("eligible") else None) for key, _ in AXES}} for player in players]
    return {"axes": axes, "players": entries, "average_label": f"Promedio de {PLURALS.get(role_label, role_label.lower() + 's')}"}
