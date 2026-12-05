"""Partidos en altura: qué es «llano» y qué es «altura», y cómo se mide el rendimiento en cada uno.

La altitud de un partido es la de la sede donde se jugó (no la del club local según el fixture): el rendimiento en altura depende del aire que se respira en la cancha.

- **Llano**: sede de menos de ``LLANO_MAX_M`` metros. **Altura**: sede de ``ALTURA_MIN_M`` metros o más. Entre los dos cortes (sin sedes así en 2026) el partido no es ninguno de los dos.
- **Club de altura / de llano**: según su sede habitual, la mediana de la altitud de sus partidos de local, con los mismos cortes.
- Un partido sin altitud de la sede no es llano ni altura; solo entra en «todas».

Los cortes son constantes del módulo y las funciones las leen al llamarse, para poder cambiarlos en las pruebas.
"""

from __future__ import annotations

import math
from typing import Any

import pandas as pd

LLANO_MAX_M = 1500  # exclusivo: menos de esto es llano
ALTURA_MIN_M = 2000  # inclusivo: esto o más es altura
FILTERS = ("todas", "llano", "altura")


def band(meters: Any) -> str | None:
    """«llano», «altura», «media» (entre los cortes) o ``None`` si no hay altitud."""
    if meters is None or pd.isna(meters):
        return None
    value = float(meters)
    if value < LLANO_MAX_M:
        return "llano"
    return "altura" if value >= ALTURA_MIN_M else "media"


def mask(altitudes: pd.Series, selected: str) -> pd.Series:
    """Filas cuyo partido entra en el filtro: todas (incluso sin altitud), solo las de llano o solo las de altura."""
    if selected == "todas":
        return pd.Series(True, index=altitudes.index)
    if selected not in FILTERS:
        raise ValueError(f"altura desconocida: {selected}")
    return altitudes.map(band) == selected


def cut_text(selected: str) -> str:
    """Los metros del corte con punto de millar, para decirlo en pantalla."""
    thousands = lambda value: f"{value:,}".replace(",", ".")  # noqa: E731
    return f"menos de {thousands(LLANO_MAX_M)} m" if selected == "llano" else f"{thousands(ALTURA_MIN_M)} m o más"


def home_altitudes(matches: pd.DataFrame) -> pd.Series:
    """Sede habitual de cada club: la mediana de la altitud de sus partidos de local (``home_id``, ``altitude_m``). Un club sin partidos de local con altitud no tiene."""
    return matches.groupby("home_id")["altitude_m"].median().dropna()


def result_letter(goals_for: float, goals_against: float) -> str:
    return "G" if goals_for > goals_against else "E" if goals_for == goals_against else "P"


def club_rows(sides: pd.DataFrame, bases: pd.Series, club_band: str, venue_band: str) -> list[dict]:
    """Los clubes de ``club_band`` (por su sede habitual) frente a los partidos que jugaron en sedes de ``venue_band``, del que más puntos saca al que menos.

    ``sides`` trae un partido jugado por fila y por equipo (``match_id``, ``team_id``, ``rival_id``, ``is_home``, ``gf``, ``ga``, ``altitude_m`` y lo que se quiera mostrar del partido).
    El efecto es el % de puntos de local menos el % en ese contexto, y «de local» es ser local por fixture en una sede del mismo tipo que la habitual: así un «local» de llano que
    juega en una sede de altura no cuenta como de local. Un club sin partidos en el contexto no aparece.
    """
    clubs = {int(team) for team, meters in bases.items() if band(meters) == club_band}
    mine = sides[sides["team_id"].isin(clubs)]
    venue = mine["altitude_m"].map(band)
    rows = []
    for team, games in mine.groupby("team_id"):
        context = games[venue.loc[games.index] == venue_band]
        if context.empty:
            continue
        if "date" in context:
            context = context.sort_values("date")
        home = games[games["is_home"].astype(bool) & (venue.loc[games.index] == club_band)]
        record = _record(context)
        home_record = _record(home)
        pct, home_pct = points_pct(*record), points_pct(*home_record)
        rows.append(
            {
                "team_id": int(team), "base_altitude_m": float(bases[team]), "played": len(context), "wins": record[0], "draws": record[1], "losses": record[2],
                "points": 3 * record[0] + record[1], "pct": pct, "home_played": len(home), "home_pct": home_pct,
                "effect": None if pct is None or home_pct is None else home_pct - pct,
                "matches": [{**row, "result": result_letter(row["gf"], row["ga"])} for row in context.drop(columns=["team_id"]).to_dict("records")],
            }
        )
    return sorted(rows, key=lambda row: (-row["pct"], -row["played"], row["team_id"]))


def _record(games: pd.DataFrame) -> tuple[int, int, int]:
    wins, draws = int((games["gf"] > games["ga"]).sum()), int((games["gf"] == games["ga"]).sum())
    return wins, draws, len(games) - wins - draws


def points_pct(wins: int, draws: int, losses: int) -> float | None:
    """Puntos obtenidos sobre los posibles (3 por partido), de 0 a 1; ``None`` sin partidos."""
    games = wins + draws + losses
    return None if games == 0 else (3 * wins + draws) / (3 * games)


def round_pct(value: float) -> int:
    """Porcentaje entero con las mitades hacia arriba (12,5 → 13), no hacia el par como ``round``."""
    return int(math.floor(value * 100 + 0.5 + 1e-9))
