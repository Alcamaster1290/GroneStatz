"""Vallas invictas de los jugadores.

Una valla invicta es un partido en que el jugador estuvo ``CLEAN_SHEET_MIN_MINUTES`` o más en la cancha y su equipo no recibió gol. Para el arquero es su cifra de oficio; para
defensas y mediocampistas dice cuánto cierra el equipo con ellos. La fuente no la trae por jugador, así que se cuenta desde las alineaciones y el marcador. Solo cuentan los partidos
jugados: ni los anulados ni los que la federación adjudicó (ahí el marcador no es lo que pasó en la cancha).
Con 60 minutos o con cualquier otro mínimo entre 1 y 90 sale el mismo ranking de arqueros de 2026; el de 60 evita dar la valla a quien solo entró al final.

Que el equipo no reciba gol con él en la cancha no quiere decir que él lo evitó: pesan el rival, la sede y el resto de la defensa. Por eso se mide también cómo le fue al equipo sin él.
"""

from __future__ import annotations

import pandas as pd

from gronestats.analysis.match_status import is_annulled, is_official_award

CLEAN_SHEET_MIN_MINUTES = 60
GAME_COLUMNS = ["match_id", "season", "tournament", "round_number", "date", "team_id", "rival_id", "is_home", "goals_for", "goals_against"]


def _played(matches: pd.DataFrame) -> pd.DataFrame:
    return matches[matches["home_score"].notna() & matches["away_score"].notna() & ~is_official_award(matches["status"]) & ~is_annulled(matches["status"])]


def clean_sheets(appearances: pd.DataFrame, matches: pd.DataFrame, min_minutes: int = CLEAN_SHEET_MIN_MINUTES) -> pd.Series:
    """Vallas invictas por arquero (índice ``player_id``; solo los que tienen al menos una).

    ``appearances``: ``match_id``, ``player_id``, ``team_id``, ``position``, ``minutesplayed``. ``matches``: ``match_id``, ``home_id``, ``away_id``, ``home_score``, ``away_score``, ``status``."""
    played = _played(matches)
    keepers = appearances[(appearances["position"] == "G") & (appearances["minutesplayed"] >= min_minutes)]
    joined = keepers.merge(played[["match_id", "home_id", "away_id", "home_score", "away_score"]], on="match_id")
    conceded = joined["away_score"].where(joined["team_id"] == joined["home_id"], joined["home_score"])
    return joined[conceded == 0].groupby("player_id").size()


def team_games(matches: pd.DataFrame) -> pd.DataFrame:
    """Un renglón por equipo y partido jugado, con los goles a favor y en contra desde su punto de vista.

    ``matches`` trae además de lo de ``clean_sheets`` ``season``, ``tournament``, ``round_number`` y ``date``."""
    played = _played(matches)
    shared = {"match_id": played["match_id"], "season": played["season"], "tournament": played["tournament"], "round_number": played["round_number"], "date": played["date"]}
    home = pd.DataFrame({**shared, "team_id": played["home_id"], "rival_id": played["away_id"], "is_home": True, "goals_for": played["home_score"], "goals_against": played["away_score"]})
    away = pd.DataFrame({**shared, "team_id": played["away_id"], "rival_id": played["home_id"], "is_home": False, "goals_for": played["away_score"], "goals_against": played["home_score"]})
    return pd.concat([home, away], ignore_index=True)[GAME_COLUMNS]


def involvement(minutes: pd.DataFrame, games: pd.DataFrame, min_minutes: int = CLEAN_SHEET_MIN_MINUTES) -> pd.DataFrame:
    """Los partidos de un jugador y los que el equipo jugó sin él, para compararlos.

    ``minutes``: ``match_id``, ``team_id``, ``minutesplayed`` del jugador. ``games``: ``team_games``. Por cada equipo con el que jugó, trae los partidos de ese equipo entre el primero y el último
    en que el jugador pisó la cancha (antes de que llegara o después de que se fuera no es «sin él»). ``stint`` es ``with`` (``min_minutes`` o más), ``partial`` (menos) u ``out`` (no jugó);
    ``clean_sheet`` es que el equipo no recibió gol."""
    played = minutes[minutes["minutesplayed"] > 0]
    mine = games.merge(played[["match_id", "team_id", "minutesplayed"]], on=["match_id", "team_id"], how="left")
    mine["minutes"] = pd.to_numeric(mine["minutesplayed"]).fillna(0)
    present = mine[mine["minutes"] > 0]
    first, last = present.groupby("team_id")["date"].min(), present.groupby("team_id")["date"].max()
    inside = (mine["date"] >= mine["team_id"].map(first)) & (mine["date"] <= mine["team_id"].map(last))
    mine = mine[(mine["minutes"] > 0) | inside].drop(columns="minutesplayed")
    mine = mine.assign(stint=mine["minutes"].map(lambda value: "with" if value >= min_minutes else "partial" if value > 0 else "out"), clean_sheet=mine["goals_against"] == 0)
    return mine.sort_values(["date", "match_id"]).reset_index(drop=True)


def _block(frame: pd.DataFrame) -> dict[str, int]:
    return {"matches": int(len(frame)), "clean_sheets": int(frame["clean_sheet"].sum()), "goals_against": int(frame["goals_against"].sum())}


def summarize(mine: pd.DataFrame) -> dict[str, object]:
    """Partidos, vallas invictas y goles recibidos con el jugador (``with``) y sin él (``out``); los ``partial`` solo se cuentan, porque no son ni una cosa ni la otra."""
    return {"with": _block(mine[mine["stint"] == "with"]), "without": _block(mine[mine["stint"] == "out"]), "partial": int((mine["stint"] == "partial").sum())}
