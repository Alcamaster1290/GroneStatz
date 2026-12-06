"""Nivel de cada equipo en cada temporada (E6 de ``docs/plan-respuesta-rapida-comparar-temporadas.md``).

La etiqueta ``teams.level`` es fija por club: salió de la tabla acumulada de 2024 (18 equipos: puestos 1-4 «Candidato», 5-8 «Competitivo»,
9-14 «Promedio» y 15-18 «Descenso») y se heredó al resto de años. Aquí se aplica la misma regla a cada temporada con su propia acumulada,
con los cortes en proporción al tamaño de la liga (18 o 19 equipos). Función pura: no lee archivos.
"""

from __future__ import annotations

import math

import pandas as pd

from gronestats.analysis.contexts import LEVELS

#: columnas de la salida; la clave única es (``season``, ``team_id``).
COLUMNS = ("season", "team_id", "level", "final_pos", "basis")
#: la liga de referencia (acumulada 2024) y el último puesto de cada nivel en ella; «Descenso» es el resto.
REFERENCE_SIZE = 18
REFERENCE_CUTS = (4, 8, 14)
#: estados de un partido sin marcador que no deja nada pendiente.
CLOSED_STATUSES = {"annulled", "canceled", "cancelled"}


def level_cuts(n_teams: int) -> tuple[int, ...]:
    """El último puesto de «Candidato», «Competitivo» y «Promedio» en una liga de ``n_teams`` (redondeo hacia arriba en el medio, no bancario)."""
    return tuple(int(math.floor(n_teams * cut / REFERENCE_SIZE + 0.5)) for cut in REFERENCE_CUTS)


def _level(rank: int, cuts: tuple[int, ...]) -> str:
    for level, last in zip(LEVELS, cuts):
        if rank <= last:
            return level
    return LEVELS[-1]


def _current_table(season_rows: pd.DataFrame) -> tuple[pd.DataFrame, bool]:
    """La acumulada final (``round_number`` 0) y ``True``; sin ella, la última fecha del torneo más avanzado (Clausura antes que Apertura) y ``False``."""
    final = season_rows[(season_rows["tournament"] == "Acumulada") & (season_rows["round_number"] == 0)]
    if not final.empty:
        return final, True
    for tournament in ("Clausura", "Apertura"):
        rows = season_rows[season_rows["tournament"] == tournament]
        if not rows.empty:
            return rows[rows["round_number"] == rows["round_number"].max()], False
    return season_rows.iloc[0:0], False


def _seasons_with_pending(matches: pd.DataFrame | None) -> set[int]:
    """Temporadas con algún partido sin marcador que no esté anulado ni cancelado (un aplazado cuenta como pendiente)."""
    if matches is None or matches.empty:
        return set()
    no_score = matches["home_score"].isna() | matches["away_score"].isna()
    status = matches["status"].astype("string").str.lower().fillna("")
    pending = matches[no_score & ~status.isin(CLOSED_STATUSES)]
    return {int(season) for season in pending["season"].dropna().unique()}


def season_levels(standings: pd.DataFrame, matches: pd.DataFrame | None = None) -> pd.DataFrame:
    """Una fila por (temporada, equipo) que figura en la tabla de esa temporada: su nivel, su puesto y en qué tabla se basa.

    - Tabla: la acumulada final (``tournament`` «Acumulada», ``round_number`` 0). Sin ella (temporada en curso), la tabla actual: la última fecha
      del Clausura o, si no empezó, del Apertura.
    - Orden: el de ``standings.pos`` (que ya resuelve los empates de puntos); el nivel sale del lugar en ese orden, con los cortes de ``level_cuts``.
    - ``basis``: «final» si la tabla es la acumulada final y ``matches`` (opcional) no tiene partidos pendientes en esa temporada; «parcial» si no.
    - Un equipo que no jugó la temporada no tiene fila."""
    if standings.empty:
        return pd.DataFrame(columns=list(COLUMNS))
    pending = _seasons_with_pending(matches)
    rows = []
    for season, season_rows in standings.groupby("season", sort=True):
        table, is_final = _current_table(season_rows)
        table = table.sort_values(["pos", "team_id"], kind="mergesort")
        cuts = level_cuts(len(table))
        basis = "final" if is_final and int(season) not in pending else "parcial"
        for rank, row in enumerate(table.itertuples(index=False), start=1):
            rows.append({"season": int(season), "team_id": int(row.team_id), "level": _level(rank, cuts), "final_pos": int(row.pos), "basis": basis})
    return pd.DataFrame(rows, columns=list(COLUMNS))
