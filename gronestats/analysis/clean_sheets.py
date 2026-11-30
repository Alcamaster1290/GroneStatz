"""Vallas invictas de los arqueros.

Una valla invicta es un partido en que el arquero jugó ``CLEAN_SHEET_MIN_MINUTES`` o más como arquero y su equipo no recibió gol. La fuente no la trae por jugador, así que se
cuenta desde las alineaciones y el marcador. Solo cuentan los partidos jugados: ni los anulados ni los que la federación adjudicó (ahí el marcador no es lo que pasó en la cancha).
Con 60 minutos o con cualquier otro mínimo entre 1 y 90 sale el mismo ranking de 2026; el de 60 evita dar la valla a un arquero que solo entró al final.
"""

from __future__ import annotations

import pandas as pd

from gronestats.analysis.match_status import is_annulled, is_official_award

CLEAN_SHEET_MIN_MINUTES = 60


def clean_sheets(appearances: pd.DataFrame, matches: pd.DataFrame, min_minutes: int = CLEAN_SHEET_MIN_MINUTES) -> pd.Series:
    """Vallas invictas por jugador (índice ``player_id``; solo los que tienen al menos una).

    ``appearances``: ``match_id``, ``player_id``, ``team_id``, ``position``, ``minutesplayed``. ``matches``: ``match_id``, ``home_id``, ``away_id``, ``home_score``, ``away_score``, ``status``."""
    played = matches[matches["home_score"].notna() & matches["away_score"].notna() & ~is_official_award(matches["status"]) & ~is_annulled(matches["status"])]
    keepers = appearances[(appearances["position"] == "G") & (appearances["minutesplayed"] >= min_minutes)]
    joined = keepers.merge(played[["match_id", "home_id", "away_id", "home_score", "away_score"]], on="match_id")
    conceded = joined["away_score"].where(joined["team_id"] == joined["home_id"], joined["home_score"])
    return joined[conceded == 0].groupby("player_id").size()
