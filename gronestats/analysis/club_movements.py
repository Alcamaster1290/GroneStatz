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


def _iso(value: object) -> str | None:
    return None if pd.isna(value) else pd.Timestamp(value).strftime("%Y-%m-%d")


def _liga1_rows(matches: pd.DataFrame, teams: pd.DataFrame) -> pd.DataFrame:
    if matches.empty:
        return pd.DataFrame(columns=SEASON_COLUMNS)
    sides = pd.concat(
        [
            matches[["season", "home_id", "date"]].rename(columns={"home_id": "team_id"}),
            matches[["season", "away_id", "date"]].rename(columns={"away_id": "team_id"}),
        ],
        ignore_index=True,
    )
    sides["date"] = pd.to_datetime(sides["date"], errors="coerce")
    grouped = sides.groupby(["season", "team_id"]).agg(n_matches=("date", "size"), first_date=("date", "min"), last_date=("date", "max")).reset_index()
    names = dict(zip(teams["team_id"], teams["name"]))
    grouped["liga"] = "liga-1"
    grouped["club_key"] = None
    grouped["club_id"] = grouped["team_id"].astype(int).astype(str)
    grouped["name"] = grouped["team_id"].map(names)
    grouped["first_date"] = grouped["first_date"].map(_iso)
    grouped["last_date"] = grouped["last_date"].map(_iso)
    return grouped[list(SEASON_COLUMNS)]


def _competition_rows(matches: pd.DataFrame | None, teams: pd.DataFrame, group_teams: pd.DataFrame | None) -> pd.DataFrame:
    if group_teams is None or group_teams.empty:
        return pd.DataFrame(columns=SEASON_COLUMNS)
    members = group_teams[["liga", "season", "club_key"]].drop_duplicates()
    if matches is not None and not matches.empty:
        sides = pd.concat(
            [
                matches[["liga", "season", "home_key", "date"]].rename(columns={"home_key": "club_key"}),
                matches[["liga", "season", "away_key", "date"]].rename(columns={"away_key": "club_key"}),
            ],
            ignore_index=True,
        )
        sides["date"] = pd.to_datetime(sides["date"], errors="coerce")
        stats = sides.groupby(["liga", "season", "club_key"]).agg(n_matches=("date", "size"), first_date=("date", "min"), last_date=("date", "max")).reset_index()
        members = members.merge(stats, how="left", on=["liga", "season", "club_key"])
    else:
        members = members.assign(n_matches=0, first_date=pd.NaT, last_date=pd.NaT)
    members = members.merge(teams[["club_key", "name", "team_id"]], how="left", on="club_key")
    members["n_matches"] = members["n_matches"].fillna(0).astype(int)
    members["team_id"] = members["team_id"].astype("Int64")
    members["club_id"] = [str(int(team)) if pd.notna(team) else key for team, key in zip(members["team_id"], members["club_key"])]
    members["first_date"] = members["first_date"].map(_iso)
    members["last_date"] = members["last_date"].map(_iso)
    return members[list(SEASON_COLUMNS)]


def build_club_seasons(
    liga1_matches: pd.DataFrame, liga1_teams: pd.DataFrame, comp_matches: pd.DataFrame | None = None, comp_teams: pd.DataFrame | None = None, comp_group_teams: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Una fila por club, liga y temporada. El club se identifica por su ``team_id`` (el mismo en las tres ligas) y, si no lo tiene, por su ``club_key``."""
    frames = [_liga1_rows(liga1_matches, liga1_teams)]
    if comp_teams is not None:
        frames.append(_competition_rows(comp_matches, comp_teams, comp_group_teams))
    frames = [frame for frame in frames if len(frame)]
    if not frames:
        return pd.DataFrame(columns=SEASON_COLUMNS)
    result = pd.concat(frames, ignore_index=True)
    result["season"] = result["season"].astype(int)
    result["team_id"] = result["team_id"].astype("Int64")
    return result.sort_values(["liga", "season", "club_id"]).reset_index(drop=True)
