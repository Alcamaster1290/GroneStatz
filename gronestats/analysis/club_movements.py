"""Ascensos, descensos, retiros, expulsiones y reposiciones de clubes entre Liga 1, 2 y 3: plantilla por temporada, validación de los movimientos y estado de cada partido en el calendario."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

LIGAS = ("liga-1", "liga-2", "liga-3")
DESTINOS = (*LIGAS, "fuera")
LEVEL_TYPES = ("ascenso", "descenso", "descenso_administrativo")  # cambian de liga al terminar la temporada
ENTRY_TYPES = ("reposicion", "ingreso")  # entran a una liga que no ganaron en la cancha, o desde fuera de las tres
MID_TOURNAMENT = ("retiro", "expulsion", "descalificacion", "licencia_revocada")  # salen con el torneo en marcha
EXIT_TYPES = LEVEL_TYPES + MID_TOURNAMENT
MOVEMENT_TYPES = LEVEL_TYPES + ENTRY_TYPES + MID_TOURNAMENT
MOMENTS = ("antes_del_torneo", "a_mitad_de_torneo", "fin_de_temporada")
CONFIDENCE = ("alta", "media", "baja")
PUBLIC_CONFIDENCE = ("alta", "media")  # la web no muestra `baja`
CALENDAR_STATUSES = ("played", "awarded", "annulled", "postponed")
CSV_COLUMNS = ("club_id", "liga", "temporada", "tipo", "momento", "fecha", "desde_liga", "hacia_liga", "motivo", "partidos_afectados", "fuentes", "confianza")
MOVEMENT_TABLE_COLUMNS = ("club_id", "liga", "season", "tipo", "momento", "fecha", "desde_liga", "hacia_liga", "motivo", "partidos_afectados", "confianza")
SEASON_COLUMNS = ("liga", "season", "club_id", "club_key", "team_id", "name", "n_matches", "first_date", "last_date")
GAP_COLUMNS = ("season", "kind", "scope", "reason", "source")


def normalize_calendar_status(status: object, home_score: object, away_score: object, walkover: bool = False) -> str:
    """Una sola palabra por partido para todas las ligas: jugado, adjudicado (W.O. o resultado administrativo), anulado o aplazado."""
    text = "" if status is None or (not isinstance(status, str) and pd.isna(status)) else str(status).strip().lower()
    has_score = not (pd.isna(home_score) or pd.isna(away_score))
    if text == "annulled":
        return "annulled"
    if walkover or text == "awarded" or (text in ("postponed", "canceled") and has_score):
        return "awarded"
    if not has_score:
        return "postponed"
    return "played"
