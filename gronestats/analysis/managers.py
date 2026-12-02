"""Tramos de técnico: cuántos partidos, con qué resultados y entre qué fechas dirigió cada técnico a cada equipo.

Módulo puro (sin lectura de archivos), igual que ``style.py``: recibe una fila por equipo y partido y la tabla de técnicos, y devuelve los tramos.

* Un tramo es una racha de partidos seguidos del mismo equipo con el mismo técnico. Un técnico que vuelve deja dos tramos (A, B, A son tres).
* Un partido sin técnico en la tabla (vacío o nulo) no rompe el tramo —A, sin dato, A es un solo tramo— y no cuenta para nadie: se cuenta aparte
  con ``without_manager``.
* Solo cuentan los partidos con marcador.
* ``pct_pts`` es el porcentaje de los puntos posibles (3 por partido), entero y con las mitades hacia arriba: 12,5 % es 13 y no 12 como daría ``round``.
"""

from __future__ import annotations

import math

import pandas as pd

COLUMNS = ["team", "manager", "stint", "partidos", "g", "e", "p", "pts", "pct_pts", "desde", "hasta"]


def _played(team_games: pd.DataFrame, managers: pd.DataFrame) -> pd.DataFrame:
    """Los partidos con marcador, con su técnico (nulo si no hay), en orden de equipo, fecha y partido."""
    games = team_games[team_games["gf"].notna() & team_games["gc"].notna()]
    if len(managers):
        text = managers["manager"].astype("string").str.strip()
        named = managers.assign(manager=managers["manager"].where(text.notna() & (text != ""), None))   # un vacío es sin dato
    else:
        named = pd.DataFrame(columns=["match", "team", "manager"])
    joined = games.merge(named[["match", "team", "manager"]].drop_duplicates(["match", "team"]), on=["match", "team"], how="left")
    return joined.sort_values(["team", "date", "match"], kind="stable").reset_index(drop=True)


def without_manager(team_games: pd.DataFrame, managers: pd.DataFrame) -> pd.DataFrame:
    """Partidos jugados de cada equipo cuyo técnico no consta: `team, partidos_sin_dato` (solo equipos con alguno)."""
    games = _played(team_games, managers)
    missing = games[games["manager"].isna()].groupby("team").size()
    return pd.DataFrame({"team": missing.index, "partidos_sin_dato": missing.values}, columns=["team", "partidos_sin_dato"]).reset_index(drop=True)


def stints(team_games: pd.DataFrame, managers: pd.DataFrame) -> pd.DataFrame:
    """Un tramo por fila (`COLUMNS`). `team_games`: `match, team, date, gf, gc`; `managers`: `match, team, manager`."""
    rows = []
    for team, games in _played(team_games, managers).groupby("team", sort=True):
        known = games[games["manager"].notna()]
        counter: dict[str, int] = {}
        block = (known["manager"] != known["manager"].shift()).cumsum()
        for _, run in known.groupby(block, sort=True):
            manager = run["manager"].iloc[0]
            counter[manager] = counter.get(manager, 0) + 1
            wins, draws = int((run["gf"] > run["gc"]).sum()), int((run["gf"] == run["gc"]).sum())
            n = len(run)
            points = 3 * wins + draws
            rows.append({
                "team": team, "manager": manager, "stint": counter[manager], "partidos": n, "g": wins, "e": draws, "p": n - wins - draws, "pts": points,
                "pct_pts": math.floor(100 * points / (3 * n) + 0.5), "desde": run["date"].min(), "hasta": run["date"].max(),
            })
    return pd.DataFrame(rows, columns=COLUMNS)
