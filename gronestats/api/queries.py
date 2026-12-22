"""Una función por endpoint. Reciben el ``Release`` abierto y devuelven diccionarios listos para JSON.

Aquí solo se filtra, se une y se agrega según lo que el usuario elige; las reglas de dominio (importancia, probabilidad,
formaciones, tablas oficiales) vienen ya calculadas en el release. Un dato que falta en origen se devuelve como ``None`` con
``missing_reason``, nunca como cero.
"""

from __future__ import annotations

import json
import re
import unicodedata
import weakref
from datetime import datetime, timedelta
from typing import Any

import numpy as np
import pandas as pd

from gronestats.analysis import altitude as elevation
from gronestats.analysis.clean_sheets import CLEAN_SHEET_MIN_MINUTES, clean_sheets, involvement, summarize, team_games
from gronestats.analysis.contexts import BANDS, LEVELS, played_games, record, split
from gronestats.analysis.club_movements import LIGAS, MOVEMENT_GROUPS, movement_group, normalize_calendar_status
from gronestats.analysis.match_status import is_annulled, is_official_award
from gronestats.analysis.final_simulation import RealLeg, simulate_before_each_match, simulate_final_stage
from gronestats.api.upcoming import schedule_legs
from gronestats.analysis.final_stage import plan_final_stage, rules_for
from gronestats.analysis.player_metrics import METRICS, MIN_POOL_MINUTES, PROFILES, ROLES, per90_parts
from gronestats.analysis.player_axes import build_radar
from gronestats.analysis.player_scouting import metric_values
from gronestats.analysis.positions import LABELS as POSITION_LABELS
from gronestats.analysis.positions import MIN_MINUTES as POSITION_MIN_MINUTES
from gronestats.analysis.positions import standard_position
from gronestats.analysis.teammates import MIN_MINUTES as TEAMMATE_MIN_MINUTES
from gronestats.analysis.team_metrics import GROUPS as TEAM_GROUPS
from gronestats.analysis.team_metrics import METRICS as TEAM_METRICS
from gronestats.analysis.team_metrics import OWN_XG_KEY, TeamMetric
from gronestats.analysis.style import BLOCK_SIZE, blocks, figure, per_match
from gronestats.analysis.scenario import elo_settings, sanctions_from_table, scenario_frame, simulate_scenario, tournament_state
from gronestats.analysis.title_race import EloParams
from gronestats.api.store import Release, records
from gronestats.web_bundle.match_notes import result_override

STALE_AFTER_HOURS = 48
TOURNAMENT_ORDER = ("Apertura", "Clausura", "Acumulada")
HEATMAP_BINS = 20  # cuadrícula de 5 unidades sobre la cancha de 100 × 100
# Los partidos que cuentan para un jugador en la temporada: los de liga y los de la fase final (``final_matches``, que no están en ``matches``). No es «todo lo que haya en
# ``player_match``»: esa tabla trae también partidos que no se publican (los play-offs de descenso de 2022). Lo del equipo y las tablas siguen usando solo ``matches``.
PLAYER_MATCHES = "(SELECT match_id, season, date, home_id, away_id FROM matches UNION ALL SELECT match_id, season, date, home_id, away_id FROM final_matches)"


class NotFound(LookupError):
    """El recurso pedido no existe en el release."""


class Invalid(ValueError):
    """La combinación pedida no se puede calcular (por ejemplo, comparar un club consigo mismo)."""


def _py(value: Any) -> Any:
    """Escalar de pandas/numpy a Python; los nulos pasan a ``None``."""
    if value is None or (not isinstance(value, (str, bytes)) and pd.isna(value)):
        return None
    return value.item() if hasattr(value, "item") else value


def _int(value: Any) -> int | None:
    value = _py(value)
    return None if value is None else int(value)


def _iso(value: Any) -> str | None:
    value = _py(value)
    return None if value is None else pd.Timestamp(value).isoformat()


def _ref(release: Release, team_id: Any) -> dict[str, Any] | None:
    return release.team(_int(team_id))


def _default_tournament(available: list[str]) -> str | None:
    return "Clausura" if "Clausura" in available else "Apertura" if "Apertura" in available else (available[0] if available else None)


def release_info(release: Release) -> dict[str, Any]:
    manifest = release.manifest
    return {
        "release_id": release.release_id,
        "schema_version": manifest["schema_version"],
        "built_at": manifest.get("built_at"),
        "data_as_of": manifest.get("data_as_of"),
        "seasons": sorted(manifest.get("seasons", []), reverse=True),
        "models": manifest.get("models", {}),
    }


def seasons(release: Release) -> dict[str, Any]:
    table = release.q("SELECT season, tournament, MAX(round_number) AS rounds FROM standings GROUP BY 1, 2")
    result = []
    for season in sorted({int(value) for value in table["season"]}, reverse=True):
        rows = table[table["season"] == season]
        tournaments = [name for name in TOURNAMENT_ORDER if name in set(rows["tournament"])]
        result.append({"season": season, "tournaments": tournaments, "rounds": {row.tournament: int(row.rounds) for row in rows.itertuples() if row.tournament != "Acumulada"}})
    return {"release_id": release.release_id, "seasons": result}


def teams(release: Release, season: int | None) -> dict[str, Any]:
    if season is None:
        frame = release.q("SELECT team_id FROM teams ORDER BY name")
    else:
        frame = release.q("SELECT t.team_id FROM teams t WHERE t.team_id IN (SELECT home_id FROM matches WHERE season = ? UNION SELECT away_id FROM matches WHERE season = ?) ORDER BY t.name", [season, season])
    return {"release_id": release.release_id, "teams": [release.team(int(team_id)) for team_id in frame["team_id"]]}


def standings(release: Release, season: int, tournament: str | None, round_number: int | None) -> dict[str, Any]:
    available = [str(name) for name in release.q("SELECT DISTINCT tournament FROM standings WHERE season = ?", [season])["tournament"]]
    if not available:
        raise NotFound(f"no hay tabla de posiciones de {season}")
    tournament = tournament or _default_tournament(available)
    if tournament not in available:
        raise NotFound(f"{season} no tiene el torneo {tournament}")
    rounds = int(release.q("SELECT MAX(round_number) AS r FROM standings WHERE season = ? AND tournament = ?", [season, tournament])["r"].iloc[0])
    selected = 0 if tournament == "Acumulada" else (rounds if round_number is None else round_number)
    frame = release.q("SELECT pos, team_id, pj, pg, pe, pp, gf, gc, dg, pts FROM standings WHERE season = ? AND tournament = ? AND round_number = ? ORDER BY pos", [season, tournament, selected])
    if frame.empty:
        raise NotFound(f"{season} {tournament} no tiene la fecha {selected}")
    rows = [{**row, **{key: value for key, value in (release.team(row["team_id"]) or {}).items() if key != "team_id"}} for row in records(frame)]
    return {"release_id": release.release_id, "season": season, "tournament": tournament, "round_number": selected, "rounds": 0 if tournament == "Acumulada" else rounds, "rows": rows}


TOURNAMENT_PHASES = ("Apertura", "Clausura")


def _final_standings(release: Release, season: int, tournament: str) -> pd.DataFrame:
    """Última tabla del torneo (o la acumulada) con sanciones: posición y puntos oficiales de cada equipo."""
    final = 0 if tournament == "Acumulada" else release.q("SELECT MAX(round_number) AS r FROM standings WHERE season = ? AND tournament = ?", [season, tournament])["r"].iloc[0]
    if pd.isna(final):
        return pd.DataFrame(columns=["team_id", "pos", "pts"])
    return release.q("SELECT team_id, pos, pts FROM standings WHERE season = ? AND tournament = ? AND round_number = ?", [season, tournament, int(final)])


def points_race(release: Release, season: int, tournament: str) -> dict[str, Any]:
    """Evolución de los puntos jornada a jornada, para animar la carrera de barras.

    La jornada k es el k-ésimo partido de cada equipo, en el orden del fixture (torneo, fecha); un partido aplazado cuenta en su fecha, como en las
    tablas. Así todos los equipos llevan los mismos partidos en cada cuadro, también en los años de 19 equipos con fecha libre. «Acumulada» sigue de
    Apertura a Clausura. Las sanciones de puntos se aplican en el último partido de cada torneo (y lo que falte para la acumulada oficial, en el último
    del año), de modo que el último cuadro coincide con la tabla oficial. En un torneo en curso, quien aún no jugó su partido k conserva sus puntos."""
    official = _final_standings(release, season, tournament)
    if official.empty:
        raise NotFound(f"no hay tabla de {tournament} {season}")
    played = release.q(
        "SELECT tournament, round_number, match_id, date, home_id, away_id, home_score, away_score FROM matches "
        "WHERE season = ? AND home_score IS NOT NULL AND away_score IS NOT NULL AND lower(coalesce(status, '')) <> 'annulled'",
        [season],
    )
    sides = []
    for mine, other, scored, conceded, home in (("home_id", "away_id", "home_score", "away_score", True), ("away_id", "home_id", "away_score", "home_score", False)):
        sides.append(
            pd.DataFrame(
                {"team_id": played[mine], "opp_id": played[other], "gf": played[scored], "gc": played[conceded], "home": home, "tournament": played["tournament"],
                 "round_number": played["round_number"], "date": played["date"], "match_id": played["match_id"]}
            )
        )
    games = pd.concat(sides, ignore_index=True)
    games = games[games["tournament"].isin(TOURNAMENT_PHASES if tournament == "Acumulada" else (tournament,))]
    games = games.assign(pts=((games["gf"] > games["gc"]) * 3 + (games["gf"] == games["gc"]) * 1).astype(int), phase=games["tournament"].map(TOURNAMENT_PHASES.index))
    games = games.sort_values(["team_id", "phase", "round_number", "date", "match_id"]).reset_index(drop=True)
    games["k"] = games.groupby("team_id").cumcount() + 1
    games["adj"] = 0
    # sanciones: lo que falta entre los puntos de los partidos y la tabla oficial, en el último partido de cada torneo
    phases = TOURNAMENT_PHASES if tournament == "Acumulada" else (tournament,)
    for phase in phases:
        final = _final_standings(release, season, phase).set_index("team_id")["pts"]
        in_phase = games[games["tournament"] == phase]
        gap = final.sub(in_phase.groupby("team_id")["pts"].sum(), fill_value=0).astype(int)
        for team_id, diff in gap.items():
            if diff != 0 and team_id in set(in_phase["team_id"]):
                games.loc[in_phase[in_phase["team_id"] == team_id].index[-1], "adj"] += diff
    if tournament == "Acumulada":  # sanciones propias de la acumulada
        total = games.groupby("team_id")["pts"].sum() + games.groupby("team_id")["adj"].sum()
        for team_id, diff in official.set_index("team_id")["pts"].sub(total, fill_value=0).astype(int).items():
            if diff != 0 and team_id in set(games["team_id"]):
                games.loc[games[games["team_id"] == team_id].index[-1], "adj"] += diff
    games["cum"] = (games["pts"] + games["adj"]).groupby(games["team_id"]).cumsum()
    games["cum_gf"] = games.groupby("team_id")["gf"].cumsum()
    games["cum_gc"] = games.groupby("team_id")["gc"].cumsum()
    frames = int(games["k"].max())
    team_ids = [int(value) for value in official.sort_values("pos")["team_id"]]
    points = games.pivot(index="team_id", columns="k", values="cum").reindex(index=team_ids, columns=range(1, frames + 1)).ffill(axis=1).fillna(0).astype(int)
    goal_diff = (games.pivot(index="team_id", columns="k", values="cum_gf") - games.pivot(index="team_id", columns="k", values="cum_gc")).reindex(index=team_ids, columns=range(1, frames + 1)).ffill(axis=1).fillna(0)
    goals_for = games.pivot(index="team_id", columns="k", values="cum_gf").reindex(index=team_ids, columns=range(1, frames + 1)).ffill(axis=1).fillna(0)
    names = {team_id: (release.team(team_id) or {}).get("name", str(team_id)) for team_id in team_ids}
    positions = pd.DataFrame(0, index=team_ids, columns=range(1, frames + 1))
    for k in range(1, frames + 1):
        order = sorted(team_ids, key=lambda team_id: (-points.at[team_id, k], -goal_diff.at[team_id, k], -goals_for.at[team_id, k], names[team_id]))
        for position, team_id in enumerate(order, start=1):
            positions.at[team_id, k] = position
    official_position = official.set_index("team_id")["pos"]
    for team_id in team_ids:
        positions.at[team_id, frames] = int(official_position[team_id])  # el último cuadro es la tabla oficial, con sus desempates
    by_team = {team_id: group.set_index("k") for team_id, group in games.groupby("team_id")}
    series = []
    for team_id in team_ids:
        own = by_team.get(team_id)
        row = []
        for k in range(1, frames + 1):
            if own is None or k not in own.index:
                row.append(None)
                continue
            game = own.loc[k]
            row.append({"m": int(game["match_id"]), "o": int(game["opp_id"]), "h": bool(game["home"]), "gf": int(game["gf"]), "gc": int(game["gc"]), "pts": int(game["pts"]), "adj": int(game["adj"])})
        team = release.team(team_id) or {}
        series.append({**{key: team.get(key) for key in ("team_id", "name", "color", "crest")}, "points": [int(value) for value in points.loc[team_id]], "pos": [int(value) for value in positions.loc[team_id]], "games": row})
    first_phase = games[games["phase"] == 0].groupby("team_id").size().max() if tournament == "Acumulada" else None
    return {
        "release_id": release.release_id, "season": season, "tournament": tournament, "frames": frames, "teams": series,
        "phase_split": None if first_phase is None or pd.isna(first_phase) else int(first_phase),
        "note": "La jornada k es el k-ésimo partido de cada equipo en el orden del fixture; las sanciones de puntos se aplican en el último partido del torneo.",
    }


MATCH_SORTS = ("date", "goals", "xg")
MATCH_PAGE = 200


def _match_result(goals_for: pd.Series, goals_against: pd.Series) -> pd.Series:
    return pd.Series("E", index=goals_for.index).mask(goals_for > goals_against, "G").mask(goals_for < goals_against, "P")


OVERRIDE_COLUMNS = ("field_home_score", "field_away_score", "official_home_score", "official_away_score")


def _played_scores(frame: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """El marcador JUGADO en cancha de cada partido (local, visitante): ``field_*`` donde una resolución cambió el resultado en mesa y el guardado en los demás.

    En Liga 1 el guardado (``home_score``/``away_score``) ya es el oficial, el que cuenta la tabla; esto es solo para mostrar las listas partido a partido."""
    overridden = frame[list(OVERRIDE_COLUMNS)].notna().all(axis=1)   # las cuatro columnas van juntas: todas llenas o todas nulas
    home, away = frame["home_score"].astype("float64"), frame["away_score"].astype("float64")   # float con NaN: sin mezclar enteros y nulos al elegir (``where`` avisa del cambio de tipo)
    return home.where(~overridden, frame["field_home_score"].astype("float64")), away.where(~overridden, frame["field_away_score"].astype("float64"))


def matches_catalog(
    release: Release, season: int, tournament: str | None, round_number: int | None, team_id: int | None, opponent_id: int | None, condition: str, result: str | None,
    state: str, q: str | None, date_from: str | None, date_to: str | None, sort: str, order: str, limit: int, offset: int, altitude: str = "todas",
) -> dict[str, Any]:
    """Catálogo de partidos de una temporada con filtros (torneo, fecha, equipo y su rival, condición, resultado del equipo, jugados o pendientes, texto, fechas
    y llano o altura según la altitud de la sede), cada uno con su marcador y lo que se ve en televisión (xG, posesión, tiros), más un resumen del conjunto filtrado."""
    if (condition != "general" or result) and team_id is None:
        raise Invalid("la condición y el resultado son de un equipo: elige primero el equipo")
    try:
        start = pd.Timestamp(date_from) if date_from else None
        end = pd.Timestamp(date_to) + pd.Timedelta(days=1) if date_to else None
    except (ValueError, TypeError) as exc:
        raise Invalid("las fechas van como AAAA-MM-DD") from exc
    frame = release.q(
        "SELECT m.match_id, m.season, m.tournament, m.round_number, m.date, m.status, m.home_id, m.away_id, m.home_score, m.away_score, "
        "m.field_home_score, m.field_away_score, m.official_home_score, m.official_away_score, m.estadio, m.ciudad, m.arbitro, "
        "hx.value AS home_xg, ax.value AS away_xg, hs.possession AS home_possession, a_s.possession AS away_possession, hs.shots AS home_shots, a_s.shots AS away_shots, "
        "hs.shots_on_target AS home_sot, a_s.shots_on_target AS away_sot, v.altitud_msnm AS altitude_m "
        "FROM matches m "
        "LEFT JOIN venues v ON v.estadio = m.estadio AND v.ciudad = m.ciudad "
        "LEFT JOIN team_stat_values hx ON hx.match_id = m.match_id AND hx.team_id = m.home_id AND hx.key = 'xgOwn' "
        "LEFT JOIN team_stat_values ax ON ax.match_id = m.match_id AND ax.team_id = m.away_id AND ax.key = 'xgOwn' "
        "LEFT JOIN team_match_stats hs ON hs.match_id = m.match_id AND hs.team_id = m.home_id "
        "LEFT JOIN team_match_stats a_s ON a_s.match_id = m.match_id AND a_s.team_id = m.away_id WHERE m.season = ?",
        [season],
    )
    if frame.empty:
        raise NotFound(f"no hay partidos de {season}")
    counted = frame["home_score"].notna() & frame["away_score"].notna() & (frame["status"].fillna("").str.lower() != "annulled")
    mask = pd.Series(True, index=frame.index)
    if tournament and tournament != "Acumulada":
        mask &= frame["tournament"] == tournament
    if round_number is not None:
        mask &= frame["round_number"] == round_number
    if team_id is not None:
        is_home, is_away = frame["home_id"] == team_id, frame["away_id"] == team_id
        mask &= is_home | is_away
        if condition == "local":
            mask &= is_home
        elif condition == "visita":
            mask &= is_away
        if opponent_id is not None:
            mask &= (is_home & (frame["away_id"] == opponent_id)) | (is_away & (frame["home_id"] == opponent_id))
    elif opponent_id is not None:
        raise Invalid("el rival se elige junto con el equipo")
    mask &= elevation.mask(frame["altitude_m"], altitude)
    if state == "played":
        mask &= counted
    elif state == "pending":
        mask &= frame["home_score"].isna() | frame["away_score"].isna()
    if start is not None:
        mask &= frame["date"] >= start
    if end is not None:
        mask &= frame["date"] < end
    if q and q.strip():
        needle = _fold(q.strip())
        names = frame["home_id"].map(lambda value: (release.team(int(value)) or {}).get("name", "")) + " " + frame["away_id"].map(lambda value: (release.team(int(value)) or {}).get("name", ""))
        text = (names + " " + frame["estadio"].fillna("") + " " + frame["ciudad"].fillna("") + " " + frame["arbitro"].fillna("")).map(_fold)
        mask &= text.str.contains(needle, regex=False)
    # Las filas muestran lo JUGADO en cancha (``shown_*``, con ``result_override`` si una resolución lo cambió): de ahí salen su resultado G/E/P, el filtro por resultado y el orden por goles.
    # El resumen y todo lo que se compara con la tabla sigue con el marcador guardado, que en Liga 1 es el oficial.
    shown_home, shown_away = _played_scores(frame)
    frame = frame.assign(counted=counted, shown_home=shown_home, shown_away=shown_away)
    if team_id is not None:
        mine = frame["home_id"] == team_id
        goals_for, goals_against = frame["shown_home"].where(mine, frame["shown_away"]), frame["shown_away"].where(mine, frame["shown_home"])
        frame["result"] = _match_result(goals_for, goals_against).where(counted)
        frame["gf"], frame["ga"] = goals_for, goals_against
        if result:
            mask &= frame["result"] == {"win": "G", "draw": "E", "loss": "P"}[result]
    filtered = frame[mask]
    summary = _catalog_summary(filtered[filtered["counted"]], team_id)
    filtered = filtered.assign(goals=filtered["shown_home"] + filtered["shown_away"], xg=filtered["home_xg"] + filtered["away_xg"])
    key = {"date": "date", "goals": "goals", "xg": "xg"}[sort]
    ascending = order == "asc"
    filtered = filtered.sort_values([key, "match_id"], ascending=[ascending, ascending], na_position="last")
    page = filtered.iloc[offset : offset + limit]

    def ref(team: Any) -> dict[str, Any]:
        info = release.team(_int(team)) or {}
        return {key: info.get(key) for key in ("team_id", "name", "color", "crest")}

    rows = []
    for row in records(page):
        both = lambda name: {"home": row[f"home_{name}"], "away": row[f"away_{name}"]}  # noqa: E731
        override = result_override(*(row[name] for name in OVERRIDE_COLUMNS))
        shown = (override["field"]["home"], override["field"]["away"]) if override else (row["home_score"], row["away_score"])
        rows.append(
            {
                "match_id": row["match_id"], "season": row["season"], "tournament": row["tournament"], "round_number": row["round_number"], "date": row["date"], "status": row["status"], "calendar_status": normalize_calendar_status(row["status"], row["home_score"], row["away_score"]),
                "home": ref(row["home_id"]), "away": ref(row["away_id"]), "home_score": shown[0], "away_score": shown[1], "result_override": override,
                "estadio": row["estadio"], "ciudad": row["ciudad"], "altitude_m": row["altitude_m"], "arbitro": row["arbitro"], "xg": both("xg"), "possession": both("possession"), "shots": both("shots"), "shots_on_target": both("sot"),
                "result": row.get("result"),
            }
        )
    return {
        "release_id": release.release_id, "season": season, "total": int(len(filtered)), "limit": limit, "offset": offset, "summary": summary,
        "filters": {"tournament": tournament, "round": round_number, "team_id": team_id, "opponent_id": opponent_id, "condition": condition, "altitude": altitude, "result": result, "state": state, "q": q, "date_from": date_from, "date_to": date_to, "sort": sort, "order": order},
        "rows": rows,
    }


def _catalog_summary(played: pd.DataFrame, team_id: int | None) -> dict[str, Any]:
    """Resumen de los partidos jugados del conjunto filtrado: goles por partido, quién gana y xG; con un equipo elegido, su balance."""
    if played.empty:
        return {"matches": 0}
    goals = played["home_score"] + played["away_score"]
    xg = (played["home_xg"] + played["away_xg"]).dropna()
    summary: dict[str, Any] = {
        "matches": int(len(played)), "goals_per_match": round(float(goals.mean()), 3), "home_wins": int((played["home_score"] > played["away_score"]).sum()),
        "draws": int((played["home_score"] == played["away_score"]).sum()), "away_wins": int((played["home_score"] < played["away_score"]).sum()),
        "xg_per_match": round(float(xg.mean()), 3) if len(xg) else None, "xg_matches": int(len(xg)),
    }
    if team_id is not None:
        mine = played["home_id"] == team_id
        goals_for, goals_against = played["home_score"].where(mine, played["away_score"]), played["away_score"].where(mine, played["home_score"])
        wins, draws = int((goals_for > goals_against).sum()), int((goals_for == goals_against).sum())
        summary["team"] = {"wins": wins, "draws": draws, "losses": int(len(played) - wins - draws), "goals_for": int(goals_for.sum()), "goals_against": int(goals_against.sum()), "points": 3 * wins + draws}
    return summary


LEAGUE_SORTS = ("pts", "pj", "eff", "gf", "gc", "dg", "xg", "xga", "possession", "shots", "shots_against", "shots_on_target", "corners", "saves", "fouls", "yellow", "red")
STAT_COLUMNS = ("xg", "xga", "possession", "shots", "shots_against", "shots_on_target", "corners", "saves", "fouls", "yellow", "red")
DECIMAL_STATS = {"xg", "xga", "possession"}  # el resto son conteos: enteros cuando se piden los totales


def league_table(
    release: Release, season: int, tournament: str | None, round_number: int | None, condition: str, values: str, sort: str, order: str, altitude: str = "todas",
) -> dict[str, Any]:
    """Tabla de liga con estadísticas de equipo: resultados (los oficiales en «general», con sus sanciones) y, por partido o en total,
    xG, posesión, tiros, tiros recibidos, tiros al arco, córners, atajadas, faltas y tarjetas. «local» y «visita», y los partidos de llano o de altura (por la altitud
    de la sede), cuentan solo esos partidos y no llevan sanciones."""
    official = standings(release, season, tournament, round_number)
    tournament, selected_round = official["tournament"], official["round_number"]
    played = release.q(
        "SELECT m.match_id, m.tournament, m.round_number, m.home_id, m.away_id, m.home_score, m.away_score, v.altitud_msnm AS altitude_m FROM matches m "
        "LEFT JOIN venues v ON v.estadio = m.estadio AND v.ciudad = m.ciudad "
        "WHERE m.season = ? AND m.home_score IS NOT NULL AND m.away_score IS NOT NULL AND lower(coalesce(m.status, '')) <> 'annulled'",
        [season],
    )
    if tournament != "Acumulada":
        played = played[(played["tournament"] == tournament) & (played["round_number"] <= selected_round)]
    unknown_altitude = int(played["altitude_m"].isna().sum()) if altitude != "todas" else 0
    played = played[elevation.mask(played["altitude_m"], altitude)]
    home = pd.DataFrame({"match_id": played["match_id"], "team_id": played["home_id"], "opp_id": played["away_id"], "is_home": True, "gf": played["home_score"], "gc": played["away_score"]})
    away = pd.DataFrame({"match_id": played["match_id"], "team_id": played["away_id"], "opp_id": played["home_id"], "is_home": False, "gf": played["away_score"], "gc": played["home_score"]})
    sides = pd.concat([home, away], ignore_index=True)
    if condition == "local":
        sides = sides[sides["is_home"]]
    elif condition == "visita":
        sides = sides[~sides["is_home"]]
    sides = sides.assign(pg=(sides["gf"] > sides["gc"]).astype(int), pe=(sides["gf"] == sides["gc"]).astype(int), pp=(sides["gf"] < sides["gc"]).astype(int))

    stats = release.q("SELECT match_id, team_id, possession, shots, shots_on_target, corners, saves, fouls, xg FROM team_match_stats WHERE season = ?", [season])
    cards = release.q("SELECT match_id, team_id, yellow, red FROM team_cards WHERE season = ?", [season])
    against = stats[["match_id", "team_id", "xg", "shots"]].rename(columns={"team_id": "opp_id", "xg": "xga", "shots": "shots_against"})  # lo que hizo el rival en el mismo partido
    sides = sides.merge(stats, on=["match_id", "team_id"], how="left").merge(cards, on=["match_id", "team_id"], how="left").merge(against, on=["match_id", "opp_id"], how="left")

    grouped = sides.groupby("team_id")
    base = grouped.agg(pj=("match_id", "size"), pg=("pg", "sum"), pe=("pe", "sum"), pp=("pp", "sum"), gf=("gf", "sum"), gc=("gc", "sum"))
    totals = {column: grouped[column].sum(min_count=1) for column in STAT_COLUMNS}
    counts = {column: grouped[column].count() for column in STAT_COLUMNS}
    n_stats = grouped["shots"].count()

    def stat(team_id: int, column: str) -> float | int | None:
        total, count = totals[column].get(team_id), counts[column].get(team_id, 0)
        if total is None or pd.isna(total) or count == 0:
            return None
        if column == "possession" or values == "promedio":
            return float(total) / int(count)  # sumar porcentajes de posesión no tiene sentido: siempre el promedio
        return float(total) if column in DECIMAL_STATS else int(round(total))

    if condition == "general" and altitude == "todas":
        results = {int(row["team_id"]): {key: row[key] for key in ("pos", "pj", "pts", "gf", "gc", "dg")} for row in official["rows"]}
    else:
        results = {int(team): {"pj": int(row.pj), "pts": int(3 * row.pg + row.pe), "gf": int(row.gf), "gc": int(row.gc), "dg": int(row.gf - row.gc)} for team, row in base.iterrows()}
        ranked = sorted(results, key=lambda team: (-results[team]["pts"], -results[team]["dg"], -results[team]["gf"], team))
        for position, team in enumerate(ranked, start=1):
            results[team]["pos"] = position

    levels = _season_levels(release, season)
    rows = []
    for team_id, result in results.items():
        games = result["pj"]
        row = {
            "pos": int(result["pos"]), "team_id": team_id, "pj": games, "pts": result["pts"],
            "eff": result["pts"] / (3 * games) if games else None,
            "gf": result["gf"] / games if values == "promedio" and games else result["gf"],
            "gc": result["gc"] / games if values == "promedio" and games else result["gc"],
            "dg": result["dg"],
            **{column: stat(team_id, column) for column in STAT_COLUMNS},
            "n_stats": int(n_stats.get(team_id, 0)),
        }
        team = release.team(team_id) or {}
        rows.append({**row, **{key: team.get(key) for key in ("name", "color", "crest")}, "level": levels.get(team_id)})
    descending = order == "desc"
    rows.sort(key=lambda item: (item[sort] is None, -(item[sort] or 0) if descending else (item[sort] or 0), item["pos"]))
    return {
        "release_id": release.release_id, "season": season, "tournament": tournament, "round_number": selected_round, "rounds": official["rounds"],
        "condition": condition, "altitude": altitude, "values": values, "sort": sort, "order": order,
        "note": _league_note(condition, altitude, unknown_altitude),
        "rows": rows,
    }


def altitude_report(release: Release, season: int, tournament: str) -> dict[str, Any]:
    """Rendimiento según la altitud de la sede: los clubes de altura en el llano y los de llano en la altura, con su récord, % de puntos, efecto altura y partidos.

    La sede habitual de cada club sale de todos sus partidos de local de la temporada (aunque se pida un torneo) para que su clase no cambie de un torneo al otro."""
    frame = release.q(
        "SELECT m.match_id, m.tournament, m.round_number, m.date, m.status, m.home_id, m.away_id, m.home_score, m.away_score, m.estadio, m.ciudad, v.altitud_msnm AS altitude_m "
        "FROM matches m LEFT JOIN venues v ON v.estadio = m.estadio AND v.ciudad = m.ciudad WHERE m.season = ?",
        [season],
    )
    if frame.empty:
        raise NotFound(f"no hay partidos de {season}")
    bases = elevation.home_altitudes(frame)
    counted = frame["home_score"].notna() & frame["away_score"].notna() & (frame["status"].fillna("").str.lower() != "annulled")
    played = frame[counted & ((frame["tournament"] == tournament) if tournament != "Acumulada" else True)]
    shared = ["match_id", "tournament", "round_number", "date", "estadio", "ciudad", "altitude_m"]
    home = played[shared].assign(team_id=played["home_id"], rival_id=played["away_id"], is_home=True, gf=played["home_score"], ga=played["away_score"])
    away = played[shared].assign(team_id=played["away_id"], rival_id=played["home_id"], is_home=False, gf=played["away_score"], ga=played["home_score"])
    sides = pd.concat([home, away], ignore_index=True)

    def team_ref(team_id: Any) -> dict[str, Any]:
        info = release.team(_int(team_id)) or {}
        return {key: info.get(key) for key in ("team_id", "name", "color", "crest")}

    def clubs(club_band: str, venue_band: str) -> list[dict[str, Any]]:
        rows = []
        for club in elevation.club_rows(sides, bases, club_band, venue_band):
            matches = [
                {
                    "match_id": _int(match["match_id"]), "tournament": match["tournament"], "round_number": _int(match["round_number"]), "date": _iso(match["date"]), "home": bool(match["is_home"]),
                    "rival": team_ref(match["rival_id"]), "estadio": _py(match["estadio"]), "ciudad": _py(match["ciudad"]), "altitude_m": _py(match["altitude_m"]),
                    "gf": _int(match["gf"]), "ga": _int(match["ga"]), "result": match["result"],
                }
                for match in club["matches"]
            ]
            rows.append({**team_ref(club["team_id"]), **{key: club[key] for key in ("base_altitude_m", "played", "wins", "draws", "losses", "points", "pct", "home_played", "home_pct", "effect")}, "matches": matches})
        return rows

    return {
        "release_id": release.release_id, "season": season, "tournament": tournament, "cuts": {"llano_max_m": elevation.LLANO_MAX_M, "altura_min_m": elevation.ALTURA_MIN_M},
        "high_clubs": clubs("altura", "llano"), "low_clubs": clubs("llano", "altura"), "matches_considered": int(len(played)), "unknown_matches": int(played["altitude_m"].isna().sum()),
    }


def _league_note(condition: str, altitude: str, unknown_altitude: int) -> str | None:
    """Aviso al pie de la tabla cuando no es la oficial: sin sanciones, y qué sedes cuentan si se filtró por altura."""
    if condition == "general" and altitude == "todas":
        return None
    parts = ["Sin sanciones de puntos: se cuentan solo los partidos jugados de esa condición."]
    if altitude != "todas":
        parts.append(f"Solo partidos en sedes de {elevation.cut_text(altitude)}.")
        if unknown_altitude:
            parts.append(f"{unknown_altitude} {'partido sin altitud de la sede no cuenta' if unknown_altitude == 1 else 'partidos sin altitud de la sede no cuentan'}.")
    return " ".join(parts)


def _season_levels(release: Release, season: int) -> dict[int, str]:
    """Nivel de cada club en la temporada (por su puesto en la acumulada de ese año), no el nivel fijo de referencia de ``teams.level``."""
    return {int(row.team_id): row.level for row in release.q("SELECT team_id, level FROM team_level WHERE season = ?", [season]).itertuples()}


def _as_played(game: dict[str, Any], override: dict[str, dict[str, int]] | None) -> dict[str, Any]:
    """La fila de la tira de un equipo con el marcador JUGADO en cancha (``goals_for``, ``goals_against`` y ``result`` del lado del equipo) y su ``result_override``.

    ``game`` trae el marcador guardado (en Liga 1, el oficial); si una resolución lo cambió, ``override`` trae cancha y oficial y la fila pasa a mostrar la cancha. Sin override, la fila
    queda igual y solo gana ``result_override: None``."""
    if override is None:
        return {**game, "result_override": None}
    own, other = ("home", "away") if game["is_home"] else ("away", "home")
    scored, conceded = override["field"][own], override["field"][other]
    return {**game, "goals_for": scored, "goals_against": conceded, "result": "G" if scored > conceded else "E" if scored == conceded else "P", "result_override": override}


def team_matches(release: Release, team_id: int, season: int) -> dict[str, Any]:
    team = release.team(team_id)
    if team is None:
        raise NotFound(f"no existe el equipo {team_id}")
    matches = release.q(
        "SELECT m.match_id, m.tournament, m.round_number, m.date, m.status, m.home_id, m.away_id, m.home_score, m.away_score, "
        "m.field_home_score, m.field_away_score, m.official_home_score, m.official_away_score, m.estadio, m.ciudad, v.altitud_msnm AS altitude_m "
        "FROM matches m LEFT JOIN venues v ON v.estadio = m.estadio AND v.ciudad = m.ciudad "
        "WHERE m.season = ? AND (m.home_id = ? OR m.away_id = ?) ORDER BY m.date, m.match_id",
        [season, team_id, team_id],
    )
    if matches.empty:
        return {"release_id": release.release_id, "team": team, "season": season, "tournaments": {}, "missing_reason": "team_not_in_season"}
    own_altitudes = matches.loc[matches["home_id"] == team_id, "altitude_m"].dropna()
    base_altitude = float(own_altitudes.median()) if len(own_altitudes) else None
    lineups = {int(row.match_id): row for row in release.q("SELECT match_id, formation, defenders_ok, consistent FROM lineups WHERE season = ? AND team_id = ?", [season, team_id]).itertuples()}
    importance = {int(row["match_id"]): row for row in records(release.q("SELECT match_id, band, band_name, lives, threshold_used, matches_before, matches_remaining, points_before, points_needed FROM match_importance WHERE season = ? AND team_id = ?", [season, team_id]))}
    xg = {(int(row.match_id), int(row.team_id)): float(row.xg) for row in release.q("SELECT s.match_id, s.team_id, SUM(s.xg) AS xg FROM shot_events s JOIN matches m ON m.match_id = s.match_id WHERE m.season = ? AND (m.home_id = ? OR m.away_id = ?) GROUP BY 1, 2", [season, team_id, team_id]).itertuples()}
    cards = {
        (int(row.match_id), int(row.team_id)): (int(row.yellow), int(row.red))
        for row in release.q("SELECT c.match_id, c.team_id, c.yellow, c.red FROM team_cards c JOIN matches m ON m.match_id = c.match_id WHERE c.season = ? AND (m.home_id = ? OR m.away_id = ?)", [season, team_id, team_id]).itertuples()
    }
    season_levels = _season_levels(release, season)
    after: dict[int, float] = {}
    before: dict[int, float] = {}
    for _, group in release.q("SELECT tournament, match_id, k, p_title FROM title_probability WHERE season = ? AND team_id = ? ORDER BY tournament, k", [season, team_id]).groupby("tournament"):
        previous = None
        for row in group.itertuples():
            if pd.notna(row.match_id):
                after[int(row.match_id)] = float(row.p_title)
                before[int(row.match_id)] = previous if previous is not None else float(row.p_title)
            previous = float(row.p_title)
    # La predicción previa de verdad (``match_forecast``: el estado justo antes del partido, sin ver partidos simultáneos ni posteriores) manda; lo de arriba queda solo para el
    # partido que no tenga fila (un release viejo o un partido sin fecha).
    for row in release.q(
        "SELECT match_id, home_id, p_title_home_before, p_title_away_before, p_title_home_after, p_title_away_after FROM match_forecast WHERE season = ? AND (home_id = ? OR away_id = ?)", [season, team_id, team_id]
    ).itertuples():
        home = int(row.home_id) == team_id
        before[int(row.match_id)] = float(row.p_title_home_before if home else row.p_title_away_before)
        later = row.p_title_home_after if home else row.p_title_away_after
        if pd.notna(later):
            after[int(row.match_id)] = float(later)

    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in matches.itertuples():
        match_id, is_home = int(row.match_id), int(row.home_id) == team_id
        rival_id = int(row.away_id if is_home else row.home_id)
        scored, conceded = (_int(row.home_score), _int(row.away_score)) if is_home else (_int(row.away_score), _int(row.home_score))
        result = None if scored is None or conceded is None else "G" if scored > conceded else "E" if scored == conceded else "P"
        lineup = lineups.get(match_id)
        altitude = _py(row.altitude_m)
        own_cards, rival_cards = cards.get((match_id, team_id)), cards.get((match_id, rival_id))  # None = el partido no tiene estadísticas de equipo
        grouped.setdefault(str(row.tournament), []).append(
            {
                "match_id": match_id,
                "tournament": row.tournament,
                "round_number": _int(row.round_number),
                "date": _iso(row.date),
                "status": _py(row.status),
                "calendar_status": normalize_calendar_status(row.status, row.home_score, row.away_score),
                "is_home": is_home,
                "rival": {**rival, "level": season_levels.get(rival_id)} if (rival := release.team(rival_id)) else None,
                "estadio": _py(row.estadio),
                "ciudad": _py(row.ciudad),
                "altitude_m": altitude,
                "altitude_diff_m": None if altitude is None or base_altitude is None else float(altitude) - base_altitude,
                "goals_for": scored,
                "goals_against": conceded,
                "result": result,
                "xg_for": xg.get((match_id, team_id)),
                "xg_against": xg.get((match_id, rival_id)),
                "yellow_for": own_cards[0] if own_cards else None,
                "yellow_against": rival_cards[0] if rival_cards else None,
                "red_for": own_cards[1] if own_cards else None,
                "red_against": rival_cards[1] if rival_cards else None,
                "formation": _py(lineup.formation) if lineup is not None else None,
                "defenders_ok": bool(lineup.defenders_ok) if lineup is not None else None,
                "importance": importance.get(match_id),
                "p_title_before": before.get(match_id),
                "p_title_after": after.get(match_id),
            }
        )
    # ``grouped`` lleva el marcador guardado (el oficial) y de ahí salen los récords por altitud, nivel del rival e importancia, que se comparan con la tabla (y ``team_history``, que los
    # reutiliza). Las filas que se muestran (``tournaments``) pasan a lo jugado en cancha, con su ``result_override``.
    overrides = {int(row.match_id): result_override(row.field_home_score, row.field_away_score, row.official_home_score, row.official_away_score) for row in matches.itertuples()}
    shown = {name: [_as_played(game, overrides[game["match_id"]]) for game in games] for name, games in grouped.items()}
    return {
        "release_id": release.release_id, "team": team, "season": season, "team_level": season_levels.get(team_id), "base_altitude_m": base_altitude, "tournaments": shown,
        "altitude": {"cuts": {"llano_max_m": elevation.LLANO_MAX_M, "altura_min_m": elevation.ALTURA_MIN_M}, "base_band": elevation.band(base_altitude), "tournaments": _altitude_splits(grouped)},
        "contexts": {"tournaments": _context_splits(grouped)},
    }


def team_history(release: Release, team_id: int, tournament: str) -> dict[str, Any]:
    """Cómo le fue al equipo temporada por temporada según la altitud de la sede, el nivel del rival y la importancia del partido, del torneo pedido o de los dos juntos («Acumulada»).

    Reutiliza ``team_matches``: las cifras de cada temporada son las de su ficha. Una temporada sin ese torneo no aparece; van de la más antigua a la más reciente."""
    team = release.team(team_id)
    if team is None:
        raise NotFound(f"no existe el equipo {team_id}")
    seasons = release.q("SELECT DISTINCT season FROM matches WHERE home_id = ? OR away_id = ? ORDER BY season", [team_id, team_id])["season"]
    entries = []
    for season in (int(value) for value in seasons):
        page = team_matches(release, team_id, season)
        altitude = (page.get("altitude") or {}).get("tournaments", {}).get(tournament)
        contexts = (page.get("contexts") or {}).get("tournaments", {}).get(tournament)
        if altitude is None or contexts is None:
            continue
        entries.append({"season": season, "base_altitude_m": page["base_altitude_m"], "altitude": altitude, **contexts})
    return {"release_id": release.release_id, "team": team, "tournament": tournament, "seasons": entries}


def team_seasons(release: Release, team_id: int, metrics: list[str], tournament: str, seasons: list[int] | None) -> dict[str, Any]:
    """Las métricas del equipo temporada por temporada (de la más antigua a la más reciente), cada una con su valor, su puesto y su z dentro de la liga de esa temporada.

    Sirve para comparar al equipo con sí mismo entre años sin reconstruir el equipo-partido ni el puesto en cada liga (``team_season`` del release)."""
    team = release.team(team_id)
    if team is None:
        raise NotFound(f"no existe el equipo {team_id}")
    frame = release.q("SELECT season, metric, value, rank, z, pool FROM team_season WHERE team_id = ? AND tournament = ? ORDER BY season", [team_id, tournament])
    entries: dict[int, dict[str, Any]] = {}
    for row in frame.itertuples():
        if row.metric not in metrics or (seasons is not None and int(row.season) not in seasons):
            continue
        cell = {"value": None if pd.isna(row.value) else float(row.value), "rank": None if pd.isna(row.rank) else int(row.rank), "z": None if pd.isna(row.z) else float(row.z), "pool": int(row.pool)}
        entries.setdefault(int(row.season), {"season": int(row.season), "values": {}})["values"][row.metric] = cell
    return {"release_id": release.release_id, "team": team, "tournament": tournament, "metrics": metrics, "seasons": [entries[season] for season in sorted(entries)]}


def _played_season(release: Release, team_id: int, season: int) -> None:
    """404 si el equipo no jugó la temporada (una lista vacía parecería «sin datos»)."""
    if release.q("SELECT 1 FROM team_match WHERE team_id = ? AND season = ? LIMIT 1", [team_id, season]).empty:
        raise NotFound(f"el equipo {team_id} no jugó la temporada {season}")


def team_match_table(release: Release, team_id: int, season: int) -> dict[str, Any]:
    """Una fila por partido jugado de la fase regular del equipo en la temporada (``team_match`` del release), con el espejo del rival, el xG, los puntos esperados y el descanso."""
    team = release.team(team_id)
    if team is None:
        raise NotFound(f"no existe el equipo {team_id}")
    _played_season(release, team_id, season)
    frame = release.q("SELECT * FROM team_match WHERE team_id = ? AND season = ? ORDER BY date, match_id", [team_id, season])
    return {"release_id": release.release_id, "team": team, "season": season, "matches": records(frame)}


def _plain(value: Any) -> Any:
    """Estructura JSON: los NaN pasan a ``None`` y los tipos de numpy a los de Python."""
    if isinstance(value, dict):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    if isinstance(value, pd.DataFrame):
        return records(value)
    if hasattr(value, "item") and not isinstance(value, (str, bytes)):
        value = value.item()
    return None if isinstance(value, float) and value != value else value


def team_compare_seasons(release: Release, team_id: int, target: list[int], reference: list[int], n_boot: int) -> dict[str, Any]:
    """¿Jugó peor el equipo en ``target`` que en ``reference``? Aplica el método fijo de ``analysis.season_compare`` sobre ``team_match`` (diferencia de gol primero, intervalos del 95 %,
    descomposición de los goles en contra en tres partes, puntos esperados) y devuelve el veredicto con su informe en Markdown."""
    from dataclasses import asdict

    from gronestats.analysis.season_compare import compare_seasons, render_markdown

    team = release.team(team_id)
    if team is None:
        raise NotFound(f"no existe el equipo {team_id}")
    frame = release.q("SELECT * FROM team_match WHERE team_id = ?", [team_id])
    for label, years in (("objetivo", target), ("referencia", reference)):
        missing = [year for year in years if not (frame["season"] == year).any()]
        if missing:
            raise NotFound(f"el equipo {team_id} no jugó la temporada {missing[0]} ({label})")
    all_matches = release.q("SELECT * FROM team_match")
    result = compare_seasons(all_matches, team_id, tuple(target), tuple(reference), n_boot=n_boot)
    body = {key: value for key, value in asdict(result).items() if key not in ("n_boot", "seed")}
    for name, metric in result.metrics.items():
        body["metrics"][name].update(significant=metric.significant, direction=metric.direction)
    body["verdict_status"] = "frontera" if result.borderline else "firme"  # «frontera»: el IC95 que decide toca el cero dentro del error Monte Carlo
    return {"release_id": release.release_id, "team": team, **_plain(body), "markdown": render_markdown(result)}


LINES_METRIC = {"centrales": ("ga_pg", True), "medios": ("points_pg", False), "trios": ("points_pg", False), "delanteros": ("gf_pg", False)}  # (columna que ordena, menos es mejor)
LINES_NOTE_HEAD = (  # la única nota metodológica de «Estadísticas de Torneo» (Alvaro, 2026-12-19: sin etiquetas por fila); no nombra fuentes de datos
    "Cada combinación reúne a jugadores que fueron titulares juntos, al menos 45 minutos cada uno, en 3 partidos o más de la fase regular. Las cifras por 90 minutos cuentan solo el tiempo "
    "en que estuvieron juntos en cancha y se comparan con el resto del tiempo del equipo; las porterías imbatidas, los puntos y los goles por partido cuentan el partido entero. Cada cifra se "
    "expresa también frente a las demás combinaciones de la misma línea y temporada. El puntaje suma esas cifras con pesos que salen de un modelo que predice los puntos del equipo: las cifras "
    "de una mitad de los partidos de cada combinación (con tantos partidos de local como de visita) predicen los puntos de la otra mitad, y el modelo se entrena con cuatro temporadas y se "
    "comprueba en la quinta. Cada línea solo usa cifras que la describen (la defensa para los centrales, la creación para los medios, el ataque de los dos para los delanteros). Los "
    "pesos se publican, y la prueba con temporadas no vistas dice si combinar esas cifras rindió mejor o igual que la métrica anterior. Con pocos partidos, o pocos minutos juntos, el puntaje "
    "se acerca al promedio, para que una racha corta no pase por una combinación buena; los empates se ordenan por el resto de las cifras y las combinaciones sin datos para su puntaje van "
    "al final, sin puesto. "
)
LINES_NOTE_IMPROVES = (
    "El «% de mejora» es la probabilidad de que el equipo rinda mejor con la combinación que sin ella: su margen de error sale de cuánto varía un partido cualquiera de la línea, no solo "
    "de los partidos de esa combinación, así que con pocos partidos queda cerca de la mitad, y se muestra entre 10 % y 90 %: 90 % es alta probabilidad, no certeza. Solo se publica en "
    "las líneas donde, al partir los partidos en dos mitades equilibradas, la diferencia de una mitad anticipa la de la otra en temporadas que el modelo no vio. "
)
LINES_NOTE_NO_IMPROVES = "No se publica un «% de mejora»: con los datos actuales, la diferencia con y sin una combinación en una mitad de los partidos no anticipa la de la otra. "
LINES_NOTE_TAIL = (
    "No hay pases clave por jugador en los datos: las oportunidades creadas son los tiros y el xG del equipo mientras la combinación está en cancha, y las asistencias son el aporte "
    "individual. Una asociación no es una causa: las cifras describen al equipo con esa combinación, no el aporte aislado de sus jugadores."
)
LINES_NOTE = LINES_NOTE_HEAD + LINES_NOTE_IMPROVES + LINES_NOTE_TAIL  # con alguna línea que publica el «% de mejora»; ``lines_note`` elige


def lines_note(any_improves: bool) -> str:
    """La nota metodológica: explica el «% de mejora» solo si alguna línea lo publica; si ninguna, una frase corta."""
    return LINES_NOTE_HEAD + (LINES_NOTE_IMPROVES if any_improves else LINES_NOTE_NO_IMPROVES) + LINES_NOTE_TAIL


LINES_NO_SIGNAL_SCORE = ("En esta línea el puntaje no predijo los puntos del equipo mejor que el promedio en temporadas que el modelo no había visto: el orden resume lo ocurrido, "
                         "pero no anticipa qué combinación rendirá mejor.")
LINES_EQUIVALENT = ("En esta línea, en la prueba con temporadas no vistas, combinar estas cifras rindió igual que la métrica anterior, no mejor: el puntaje las resume "
                    "y da contexto, pero no es una mejora sobre ella.")
LINES_NO_SIGNAL_IMPROVES = ("En esta línea no se muestra el «% de mejora»: al partir los partidos en dos mitades, la diferencia con y sin la combinación en una mitad no anticipa la de la otra.")
LINES_MODEL_FIELDS = ("alpha", "alpha_infinite", "shrink_k", "prior_sd_improve", "improve_sigma", "improve_pairs", "improve_tau2_z", "n_obs", "n_combos", "train_seasons",
                      "baseline_variable", "prior_variable", "cv_spearman_model", "cv_spearman_baseline", "cv_spearman_xgd", "cv_rmse_model", "cv_rmse_baseline", "cv_rmse_xgd",
                      "cv_rmse_null", "cv_spearman_diff_mean", "cv_spearman_diff_se", "beats_current_metric", "equivalent_to_current_metric", "beats_null", "single_variable", "signal_score", "signal_improves", "signal", "tie_break", "cv_detail",
                      "fallback")  # iguales en todas las filas de una línea
LINES_WEIGHT_FIELDS = ("variable", "higher_is_better", "weight", "prior_weight", "baseline_weight", "is_baseline", "is_current_metric")
LINES_HIDDEN = ("sample", "distinguishable", "distinguishable_min", "p_better")  # etiquetas de antes: siguen en el paquete por compatibilidad, la web ya no las recibe


def lines_ranking(release: Release, line: str, season: int, min_matches: int | None, limit: int) -> dict[str, Any]:
    """Estadísticas de Torneo de una línea (duplas de centrales, duplas y tríos de medios o duplas de delanteros): las combinaciones en el orden de ``order`` (puesto por el
    puntaje encogido ``score_shrunk`` y, en los empates, ``model.tie_break``; ver ``analysis.line_score``), con sus columnas de ``line_combos`` salvo ``LINES_HIDDEN``, los pesos
    del puntaje de la línea (``weights``), su validación (``model``) y, si la línea no tiene señal, el aviso público de ``notice``.

    ``season`` 0 es toda la carrera 2022-2026. ``min_matches`` solo puede subir el mínimo: el release ya solo publica las que lo cumplen. ``metric`` y ``lower_is_better`` son la métrica
    única de antes (se conservan por compatibilidad; ``rank_metric`` es su puesto)."""
    from gronestats.analysis.lines import MIN_MATCHES, PUBLISHED_LINES

    if season != 0 and release.q("SELECT 1 FROM matches WHERE season = ? LIMIT 1", [season]).empty:
        raise NotFound(f"no existe la temporada {season}")
    metric, lower = LINES_METRIC[line]
    frame = release.q("SELECT * FROM line_combos WHERE line = ? AND season = ? AND matches >= ? ORDER BY \"order\", rank, matches DESC, team_id, player_ids LIMIT ?",
                      [line, season, int(min_matches or 0), limit])
    frame = frame.drop(columns=[column for column in LINES_HIDDEN if column in frame.columns])
    members = sorted({int(value) for ids in frame["player_ids"] for value in str(ids).split(",") if value})
    people = {int(item["player_id"]): item for item in records(release.q(f"SELECT player_id, name, short_name, photo FROM players WHERE player_id IN ({','.join('?' * len(members))})", members))} if members else {}
    rows = []
    for item in records(frame):
        ids = [int(value) for value in str(item["player_ids"]).split(",") if value]
        item["players"] = [{"player_id": value, "name": (people.get(value) or {}).get("name"), "short_name": (people.get(value) or {}).get("short_name"), "photo": Release.photo_url((people.get(value) or {}).get("photo"))} for value in ids]
        item["team"] = _ref(release, int(item["team_id"]))
        del item["player_ids"], item["team_id"]
        rows.append(item)
    coverage = records(release.q("SELECT reason, team_matches FROM line_coverage WHERE line = ? AND season = ? ORDER BY team_matches DESC", [line, season]))
    summary = records(release.q("SELECT * FROM line_summary WHERE line = ? AND season = ?", [line, season]))
    weight_rows = records(release.q("SELECT * FROM line_weights WHERE line = ?", [line]))
    model = {field: weight_rows[0].get(field) for field in LINES_MODEL_FIELDS} if weight_rows else None
    weights = [{key: item.get(key) for key in LINES_WEIGHT_FIELDS} for item in weight_rows]
    any_improves = not release.q("SELECT 1 FROM line_weights WHERE signal_improves LIMIT 1").empty
    notice = None
    if model is not None:
        parts = [text for flag, text in ((model.get("signal_score"), LINES_NO_SIGNAL_SCORE), (not model.get("equivalent_to_current_metric"), LINES_EQUIVALENT),
                                         (model.get("signal_improves"), LINES_NO_SIGNAL_IMPROVES)) if flag is False]
        notice = " ".join(parts) or None
    return {
        "release_id": release.release_id, "line": line, "season": season, "metric": metric, "lower_is_better": lower, "sort": "order",
        "minimums": {name: MIN_MATCHES[name] for name in PUBLISHED_LINES}, "coverage": coverage, "summary": summary[0] if summary else None, "rows": rows,
        "weights": weights, "model": model, "notice": notice, "note": lines_note(any_improves),
    }


def team_coaches(release: Release, team_id: int, season: int) -> dict[str, Any]:
    """Las cifras del equipo en la temporada repartidas por entrenador (fase regular): partidos, puntos, goles y xG a favor y en contra. ``without_coach`` son los partidos sin técnico cruzado
    (fichas ausentes: están declarados en ``known_gaps``); ``final_matches`` son los de fase final que dirigió cada uno y no entran en las medias."""
    team = release.team(team_id)
    if team is None:
        raise NotFound(f"no existe el equipo {team_id}")
    _played_season(release, team_id, season)
    rows = release.q(
        "SELECT t.match_id, t.date, t.points, t.gf, t.ga, t.xg, t.xga, t.clean_sheet, c.coach_key, k.name FROM team_match t "
        "LEFT JOIN coach_matches c ON c.match_id = t.match_id AND c.team_id = t.team_id LEFT JOIN coaches k ON k.coach_key = c.coach_key WHERE t.team_id = ? AND t.season = ? ORDER BY t.date",
        [team_id, season],
    )
    finals = release.q("SELECT coach_key, COUNT(*) AS n FROM coach_matches WHERE team_id = ? AND season = ? AND match_id NOT IN (SELECT match_id FROM team_match WHERE season = ?) GROUP BY 1", [team_id, season, season])
    final_count = {row.coach_key: int(row.n) for row in finals.itertuples()}
    entries = []
    for key, group in rows[rows["coach_key"].notna()].groupby("coach_key", sort=False):
        entries.append(
            {
                "coach_key": key, "name": group["name"].iloc[0], "matches": int(len(group)), "points_per_match": float(group["points"].mean()), "gf_per_match": float(group["gf"].mean()), "ga_per_match": float(group["ga"].mean()),
                "xg_per_match": None if group["xg"].isna().all() else float(group["xg"].mean()), "xga_per_match": None if group["xga"].isna().all() else float(group["xga"].mean()),
                "clean_sheet_rate": float(group["clean_sheet"].astype(float).mean()), "first_date": group["date"].min().isoformat(), "last_date": group["date"].max().isoformat(), "final_matches": final_count.get(key, 0),
            }
        )
    entries.sort(key=lambda entry: entry["first_date"])
    return {"release_id": release.release_id, "team": team, "season": season, "coaches": entries, "without_coach": int(rows["coach_key"].isna().sum())}


def team_goalkeepers(release: Release, team_id: int, season: int) -> dict[str, Any]:
    """Los arqueros del equipo en la temporada con sus paradas con y sin penales (``goalkeeper_season``). Solo cuentan los partidos con un único arquero de 90 minutos o más: ``excluded_matches`` son los demás."""
    team = release.team(team_id)
    if team is None:
        raise NotFound(f"no existe el equipo {team_id}")
    _played_season(release, team_id, season)
    frame = release.q("SELECT g.*, p.name FROM goalkeeper_season g LEFT JOIN players p ON p.player_id = g.player_id WHERE g.team_id = ? AND g.season = ? ORDER BY g.minutes DESC", [team_id, season])
    return {"release_id": release.release_id, "team": team, "season": season, "goalkeepers": records(frame)}


def _altitude_splits(grouped: dict[str, list[dict[str, Any]]]) -> dict[str, dict[str, Any]]:
    """Récord del equipo en los partidos de llano y de altura (por la altitud de la sede) de cada torneo y de los dos juntos («Acumulada»); los anulados no cuentan.
    ``unknown`` son los partidos jugados sin altitud de la sede, que no entran en ninguno de los dos."""
    result = {}
    for name, games in [*grouped.items(), ("Acumulada", [game for rows in grouped.values() for game in rows])]:
        played = played_games(games)
        entry: dict[str, Any] = {"unknown": sum(1 for game in played if game["altitude_m"] is None)}
        for band in ("llano", "altura"):
            entry[band] = record([game for game in played if elevation.band(game["altitude_m"]) == band])
        result[name] = entry
    return result


def _context_splits(grouped: dict[str, list[dict[str, Any]]]) -> dict[str, dict[str, Any]]:
    """Récord del equipo por nivel del rival y por importancia del partido para él, en cada torneo y en los dos juntos («Acumulada»), sin los partidos anulados.
    ``unknown_level`` y ``unknown_importance`` son los partidos jugados sin ese dato, que no entran en ningún grupo; las bandas de importancia sin partidos no se listan."""
    result = {}
    for name, games in [*grouped.items(), ("Acumulada", [game for rows in grouped.values() for game in rows])]:
        played = played_games(games)
        level = lambda game: (game["rival"] or {}).get("level")  # noqa: E731
        band = lambda game: (game["importance"] or {}).get("band_name")  # noqa: E731
        by_band = [row for row in split(played, band, BANDS) if row["played"]]
        result[name] = {
            "rival_level": split(played, level, LEVELS), "importance": by_band,
            "unknown_level": sum(1 for game in played if level(game) is None), "unknown_importance": sum(1 for game in played if band(game) is None),
        }
    return result


STYLE_STATS = ("possession", "shots", "shots_on_target", "passes", "accurate_passes", "fouls", "xg")


def team_style(release: Release, team_id: int, season: int, tournament: str) -> dict[str, Any]:
    """Estilo de juego del equipo en bloques consecutivos de ``BLOCK_SIZE`` partidos del torneo (o de la temporada entera, «Acumulada»); ver ``analysis/style.py``.

    ``overall`` son los promedios de todos los partidos jugados y ``blocks`` los de cada bloque, con su figura. Un partido anulado o adjudicado no cuenta."""
    team = release.team(team_id)
    if team is None:
        raise NotFound(f"no existe el equipo {team_id}")
    base = {"release_id": release.release_id, "team": team, "season": season, "tournament": tournament, "block_size": BLOCK_SIZE}
    condition, extra = ("", []) if tournament == "Acumulada" else ("AND tournament = ?", [tournament])
    frame = release.q(
        "SELECT match_id, tournament, round_number, date, status, home_id, away_id, home_score, away_score FROM matches "
        f"WHERE season = ? AND (home_id = ? OR away_id = ?) AND home_score IS NOT NULL AND away_score IS NOT NULL {condition}",
        [season, team_id, team_id, *extra],
    )
    frame = frame[~is_annulled(frame["status"]) & ~is_official_award(frame["status"])]
    if frame.empty:
        return {**base, "overall": None, "blocks": [], "missing_reason": "no_data"}
    ids = [int(value) for value in frame["match_id"]]
    marks = ", ".join("?" for _ in ids)
    stats = {
        (int(row["match_id"]), int(row["team_id"])): {key: _py(row[key]) for key in STYLE_STATS}
        for row in records(release.q(f"SELECT match_id, team_id, {', '.join(STYLE_STATS)} FROM team_match_stats WHERE match_id IN ({marks})", ids))
    }
    ratings = release.q(f"SELECT match_id, player_id, rating, minutesplayed AS minutes FROM player_match WHERE team_id = ? AND match_id IN ({marks})", [team_id, *ids])
    games = []
    for row in frame.itertuples():
        is_home = int(row.home_id) == team_id
        scored, conceded = (int(row.home_score), int(row.away_score)) if is_home else (int(row.away_score), int(row.home_score))
        rival_id = int(row.away_id if is_home else row.home_id)
        own, rival = stats.get((int(row.match_id), team_id)), stats.get((int(row.match_id), rival_id))
        games.append(
            {
                "match_id": int(row.match_id), "date": _iso(row.date), "round_number": _int(row.round_number), "tournament": str(row.tournament), "result": "G" if scored > conceded else "E" if scored == conceded else "P",
                "goals_for": scored, "goals_against": conceded, "own": own if own and rival else None, "rival": rival if own and rival else None,
            }
        )
    chunks = []
    for index, block in enumerate(blocks(games), start=1):
        in_block = {game["match_id"] for game in block}
        star = figure([{"player_id": int(row.player_id), "rating": _py(row.rating), "minutes": _py(row.minutes)} for row in ratings.itertuples() if int(row.match_id) in in_block])
        if star is not None:
            name = release.q("SELECT name, short_name, photo FROM players WHERE player_id = ?", [star["player_id"]])
            star = {**star, "name": _py(name.iloc[0]["name"]) if not name.empty else None, "photo": Release.photo_url(_py(name.iloc[0]["photo"])) if not name.empty else None}
        chunks.append(
            {
                "index": index, "complete": len(block) == BLOCK_SIZE, "first_round": block[0]["round_number"], "last_round": block[-1]["round_number"], "first_date": block[0]["date"], "last_date": block[-1]["date"],
                "tournament": block[0]["tournament"] if len({game["tournament"] for game in block}) == 1 else None, "stats": per_match(block), "figure": star,
            }
        )
    return {**base, "overall": per_match(games), "blocks": chunks, "missing_reason": None}


def team_title_race(release: Release, team_id: int, season: int, tournament: str | None) -> dict[str, Any]:
    team = release.team(team_id)
    if team is None:
        raise NotFound(f"no existe el equipo {team_id}")
    available = [str(name) for name in release.q("SELECT DISTINCT tournament FROM title_probability WHERE season = ?", [season])["tournament"]]
    tournament = tournament or _default_tournament(available)
    if tournament is None or tournament not in available:
        return {"release_id": release.release_id, "season": season, "tournament": tournament, "team": team, "teams": [], "missing_reason": "no_data"}
    frame = release.q("SELECT team_id, k, p_title, points, match_id FROM title_probability WHERE season = ? AND tournament = ? ORDER BY team_id, k", [season, tournament])
    series = []
    for current_id, group in frame.groupby("team_id"):
        ref = release.team(int(current_id)) or {"team_id": int(current_id), "name": str(current_id)}
        points = [{"k": int(row.k), "p_title": float(row.p_title), "points": _int(row.points), "match_id": _int(row.match_id)} for row in group.itertuples()]
        series.append({**{key: ref.get(key) for key in ("team_id", "name", "color", "crest")}, "final_points": points[-1]["points"], "series": points})
    series.sort(key=lambda item: (-(item["series"][-1]["p_title"]), item["team_id"]))
    return {"release_id": release.release_id, "season": season, "tournament": tournament, "team": team, "teams": series}


def team_players(release: Release, team_id: int, season: int) -> dict[str, Any]:
    team = release.team(team_id)
    if team is None:
        raise NotFound(f"no existe el equipo {team_id}")
    frame = release.q(
        "SELECT pm.player_id, p.name, p.short_name, p.position, p.photo, "
        "COUNT(*) FILTER (WHERE pm.minutesplayed > 0) AS matches, SUM(pm.minutesplayed) AS minutes, SUM(pm.goals) AS goals, SUM(pm.assists) AS assists, "
        "AVG(pm.rating) FILTER (WHERE pm.minutesplayed > 0 AND pm.rating IS NOT NULL) AS rating "
        f"FROM player_match pm JOIN players p ON p.player_id = pm.player_id JOIN {PLAYER_MATCHES} m ON m.match_id = pm.match_id "
        "WHERE pm.season = ? AND pm.team_id = ? GROUP BY 1, 2, 3, 4, 5 ORDER BY minutes DESC, pm.player_id",
        [season, team_id],
    )
    shots = {int(row.player_id): row for row in release.q("SELECT player_id, COUNT(*) AS shots, SUM(xg) AS xg FROM shot_events WHERE season = ? AND team_id = ? GROUP BY 1", [season, team_id]).itertuples()}
    players = []
    for row in records(frame):
        shot = shots.get(int(row["player_id"]))
        players.append({**row, "photo": Release.photo_url(row["photo"]), "shots": int(shot.shots) if shot is not None else 0, "xg": float(shot.xg) if shot is not None else 0.0})
    return {"release_id": release.release_id, "team": team, "season": season, "players": players, "missing_reason": None if players else "no_data"}


def match_detail(release: Release, match_id: int) -> dict[str, Any]:
    row = _match_source(release, match_id)
    season, tournament = int(row["season"]), str(row["tournament"])
    shots = release.q("SELECT s.shot_id, s.player_id, p.name AS player_name, s.team_id, s.is_home, s.minute, s.x, s.y, s.xg, s.is_goal, s.situation, s.body_part, s.shot_type, s.goal_mouth_y, s.goal_mouth_z, s.goal_mouth_zone FROM shot_events s LEFT JOIN players p ON p.player_id = s.player_id WHERE s.match_id = ? ORDER BY s.minute", [match_id])
    lineups = {str(item.side): item for item in release.q("SELECT side, formation, defenders_ok FROM lineups WHERE match_id = ?", [match_id]).itertuples()}
    importance = {int(item["team_id"]): item for item in records(release.q("SELECT team_id, band, band_name, lives, threshold_used, matches_before, matches_remaining, points_before, points_needed FROM match_importance WHERE match_id = ?", [match_id]))}
    after = {int(item.team_id): float(item.p_title) for item in release.q("SELECT team_id, p_title FROM title_probability WHERE match_id = ? AND tournament = ?", [match_id, tournament]).itertuples()}
    predicted = records(
        release.q(
            "SELECT p_home, p_draw, p_away, p_title_home_before, p_title_away_before, p_title_home_after, p_title_away_after, as_of, as_of_estimated, model_version FROM match_forecast WHERE match_id = ?",
            [match_id],
        )
    )
    forecast = None
    if predicted:  # lo que decía el modelo antes del partido (sin verlo); un partido sin fila (anulado, de la fase final o sin fecha) no tiene
        item = predicted[0]
        forecast = {**{key: (None if item[key] is None else round(float(item[key]), 4)) for key in ("p_home", "p_draw", "p_away", "p_title_home_before", "p_title_away_before", "p_title_home_after", "p_title_away_after")},
                    "as_of": item["as_of"], "as_of_estimated": bool(item["as_of_estimated"]), "model_version": _py(item["model_version"])}

    def side(name: str) -> dict[str, Any]:
        team_id = int(row["home_id" if name == "home" else "away_id"])
        lineup = lineups.get(name)
        return {
            "team": release.team(team_id),
            "score": _int(row["home_score" if name == "home" else "away_score"]),
            "formation": _py(lineup.formation) if lineup is not None else None,
            "defenders_ok": bool(lineup.defenders_ok) if lineup is not None else None,
            "xg": float(shots.loc[shots["is_home"] == (name == "home"), "xg"].sum()) if not shots.empty else None,
            "importance": importance.get(team_id),
            "p_title_after": after.get(team_id),
        }

    players = release.q("SELECT pm.player_id, p.name, p.photo, pm.team_id, pm.position, pm.minutesplayed, pm.goals, pm.assists, pm.saves, pm.rating FROM player_match pm JOIN players p ON p.player_id = pm.player_id WHERE pm.match_id = ? ORDER BY pm.team_id, pm.minutesplayed DESC", [match_id])
    noted = release.q("SELECT result_note, field_home_score, field_away_score, official_home_score, official_away_score FROM matches WHERE match_id = ?", [match_id])
    overridden = noted.iloc[0] if len(noted) else None
    match = {
        "match_id": match_id, "season": season, "tournament": tournament, "round_number": _int(row["round_number"]), "date": _iso(row["date"]), "status": _py(row["status"]),
        "calendar_status": normalize_calendar_status(row["status"], row["home_score"], row["away_score"]),
        "estadio": _py(row["estadio"]), "ciudad": _py(row["ciudad"]), "arbitro": _py(row["arbitro"]), "altitude_m": _py(row["altitude_m"]), "home": side("home"), "away": side("away"),
        "forecast": forecast,
        "result_note": _py(noted.iloc[0]["result_note"]) if len(noted) else None,  # el motivo y la fuente de un resultado administrativo; nulo si no hay (la fase final tampoco trae)
        # el resultado cambiado por una resolución: lo jugado en cancha (anulado) y el oficial; nulo si no cambió (la fase final tampoco trae). `home.score`/`away.score` siguen siendo el oficial
        "result_override": None if overridden is None else result_override(overridden["field_home_score"], overridden["field_away_score"], overridden["official_home_score"], overridden["official_away_score"]),
    }
    if pd.notna(row["pens_home"]) and pd.notna(row["pens_away"]):  # solo la fase final se define por penales
        match["penalties"] = {"home": int(row["pens_home"]), "away": int(row["pens_away"])}
    return {
        "release_id": release.release_id,
        "match": match,
        "shots": records(shots),
        "players": [{**item, "photo": Release.photo_url(item["photo"])} for item in records(players)],
    }


MATCH_DECIMALS = {OWN_XG_KEY: 2, "expectedGoals": 2, "avgRating": 2, "kilometersCovered": 1}  # en un solo partido los demás conteos son enteros (los dígitos del catálogo son para promedios)
MOMENTUM_WINDOW = 5  # puntos de la media móvil centrada de la curva de impulso, como en el dashboard de Streamlit
LINEUP_SIZE = 11
MIN_STARTERS = 8  # con menos titulares marcados en el origen, la alineación sale de los minutos jugados


FINAL_STAGE_TOURNAMENT = "Fase final"


def _match_source(release: Release, match_id: int) -> pd.Series:
    """El partido de la ficha: de ``matches`` o, si no está, de ``final_matches`` (llaves de fin de año, que no son de ningún torneo corto y no entran en ningún listado ni agregado).
    Las dos salen con las mismas columnas; ``tournament`` de la fase final es «Fase final», ``arbitro`` nulo y ``pens_*`` solo los trae ella."""
    frame = release.q(
        "SELECT m.match_id, m.season, m.tournament, m.round_number, m.date, m.status, m.home_id, m.away_id, m.home_score, m.away_score, m.estadio, m.ciudad, m.arbitro, "
        "CAST(NULL AS INTEGER) AS pens_home, CAST(NULL AS INTEGER) AS pens_away, v.altitud_msnm AS altitude_m "
        "FROM matches m LEFT JOIN venues v ON v.estadio = m.estadio AND v.ciudad = m.ciudad WHERE m.match_id = ?",
        [match_id],
    )
    if frame.empty:
        frame = release.q(
            f"SELECT m.match_id, m.season, '{FINAL_STAGE_TOURNAMENT}' AS tournament, m.round_number, m.date, m.status, m.home_id, m.away_id, m.home_score, m.away_score, m.estadio, m.ciudad, "
            "CAST(NULL AS VARCHAR) AS arbitro, m.pens_home, m.pens_away, v.altitud_msnm AS altitude_m "
            "FROM final_matches m LEFT JOIN venues v ON v.estadio = m.estadio AND v.ciudad = m.ciudad WHERE m.match_id = ?",
            [match_id],
        )
    if frame.empty:
        raise NotFound(f"no existe el partido {match_id}")
    return frame.iloc[0]


def _match_row(release: Release, match_id: int) -> pd.Series:
    return _match_source(release, match_id)


def _match_base(release: Release, row: pd.Series) -> dict[str, Any]:
    return {"release_id": release.release_id, "match_id": int(row["match_id"]), "teams": {"home": _ref(release, row["home_id"]), "away": _ref(release, row["away_id"])}}


def match_stats(release: Release, match_id: int) -> dict[str, Any]:
    """Las estadísticas de equipo de un partido por grupo (las 51 de ``analysis.team_metrics`` que el origen trae), local frente a visita.
    Un porcentaje «aciertos/intentos» trae ambos números; un dato que el partido no trae es ``None``, nunca un 0. ``detailed`` es falso en los
    partidos con solo las estadísticas básicas (córners, tarjetas, tiros): ahí no hay pases, duelos ni defensa."""
    row = _match_row(release, match_id)
    home_id, away_id = int(row["home_id"]), int(row["away_id"])
    base = _match_base(release, row)
    rows = release.q("SELECT team_id, key, value, total FROM team_stat_values WHERE match_id = ?", [match_id])
    if rows.empty:
        return {**base, "available": False, "missing_reason": "no_data", "detailed": False, "groups": []}
    values = {(int(item.team_id), str(item.key)): float(item.value) for item in rows.itertuples()}
    totals = {(int(item.team_id), str(item.key)): float(item.total) for item in rows.itertuples() if pd.notna(item.total)}
    for mine, other in ((home_id, away_id), (away_id, home_id)):  # un equipo sin tiros en un partido con mapa de tiros tiene 0 de xG, no un dato ausente
        if (mine, OWN_XG_KEY) in values and (other, OWN_XG_KEY) not in values:
            values[(other, OWN_XG_KEY)] = 0.0

    def cell(team_id: int, metric: TeamMetric) -> dict[str, Any] | None:
        if metric.kind == "derived":
            made, attempts = values.get((team_id, metric.num)), values.get((team_id, metric.den))
            return {"value": made / attempts * 100, "made": made, "of": attempts} if made is not None and attempts else None
        found = values.get((team_id, metric.key))
        if found is None:
            return None
        if metric.kind == "ratio":
            attempts = totals.get((team_id, metric.key))
            return {"value": found / attempts * 100, "made": found, "of": attempts} if attempts else None
        return {"value": found, "made": None, "of": None}

    groups: dict[str, list[dict[str, Any]]] = {name: [] for name in TEAM_GROUPS}
    for metric in TEAM_METRICS:
        home, away = cell(home_id, metric), cell(away_id, metric)
        if home is None and away is None:
            continue
        groups[metric.group].append({"key": metric.key, "label": metric.label, "unit": metric.unit if metric.unit == "%" else "", "digits": 1 if metric.unit == "%" else MATCH_DECIMALS.get(metric.key, 0), "lower_is_better": metric.lower_is_better, "home": home, "away": away})
    detailed = any(team_key[1] == "passes" for team_key in values)
    return {**base, "available": True, "missing_reason": None, "detailed": detailed, "groups": [{"group": name, "metrics": metrics} for name, metrics in groups.items() if metrics]}


def match_momentum(release: Release, match_id: int) -> dict[str, Any]:
    """Curva de impulso del partido: ``value`` positivo domina el local y negativo la visita; ``smooth`` es la media móvil centrada de 5 puntos.
    ``dominance`` cuenta los puntos de cada lado (y los neutros) para leer la curva sin verla."""
    row = _match_row(release, match_id)
    base = _match_base(release, row)
    frame = release.q("SELECT minute, value FROM match_momentum WHERE match_id = ? ORDER BY minute", [match_id])
    if frame.empty:
        return {**base, "available": False, "missing_reason": "no_data", "points": [], "max_abs": None, "dominance": None}
    frame = frame.assign(smooth=frame["value"].rolling(window=MOMENTUM_WINDOW, min_periods=1, center=True).mean())
    points = [{"minute": float(item.minute), "value": round(float(item.value), 2), "smooth": round(float(item.smooth), 2)} for item in frame.itertuples()]
    dominance = {"home": int((frame["value"] > 0).sum()), "away": int((frame["value"] < 0).sum()), "neutral": int((frame["value"] == 0).sum())}
    return {**base, "available": True, "missing_reason": None, "points": points, "max_abs": float(frame["value"].abs().max()), "dominance": dominance}


def _stint_sort(player: dict[str, Any]) -> tuple[int, int, int]:
    """Titulares primero (por dorsal), luego los que entraron (por minuto y dorsal) y al final los que no se sabe cuándo entraron."""
    shirt = player["shirt_number"] if player["shirt_number"] is not None else 999
    if player["is_starter"] is True:
        return (0, 0, shirt)
    if player["is_starter"] is False and player["minute_in"] is not None:
        return (1, player["minute_in"], shirt)
    return (2, 0, shirt)


def match_stretches(release: Release, match_id: int) -> dict[str, Any]:
    """Los tramos de cada equipo en el partido (entre cambios y rojas) con el XI de cada uno y su impulso relativo al del partido entero (``match_stretches``).

    Es descriptivo, no causal: un tramo corto o con un gol reciente no se compara (``valid`` falso con su ``reason``). ``valid_minutes`` son los minutos de tramos válidos del equipo."""
    row = _match_row(release, match_id)
    base = _match_base(release, row)
    frame = release.q("SELECT * FROM match_stretches WHERE match_id = ? ORDER BY team_id, stretch", [match_id])
    if frame.empty:
        return {**base, "available": False, "missing_reason": "no_data", "sides": []}
    ids = sorted({int(value) for lineup in frame["lineup"] for value in str(lineup).split(",") if value})
    names = {int(item["player_id"]): item for item in records(release.q(f"SELECT player_id, name, short_name FROM players WHERE player_id IN ({','.join('?' * len(ids))})", ids))} if ids else {}
    sides = []
    for team_id, group in frame.groupby("team_id", sort=False):
        stretches = []
        for item in records(group):
            members = [int(value) for value in str(item["lineup"]).split(",") if value]
            item["lineup"] = [{"player_id": value, "name": (names.get(value) or {}).get("name"), "short_name": (names.get(value) or {}).get("short_name")} for value in members]
            stretches.append({key: item[key] for key in ("stretch", "start", "end", "duration", "xi_size", "exact", "team_momentum", "relative", "valid", "reason", "lineup")})
        valid_minutes = float(group.loc[group["valid"].astype(bool), "duration"].sum())
        sides.append({"team": _ref(release, int(team_id)), "side": "home" if bool(group["is_home"].iloc[0]) else "away", "stretches": stretches, "valid_minutes": valid_minutes})
    return {**base, "available": True, "sides": sides}


def match_stints(release: Release, match_id: int) -> dict[str, Any]:
    """Quién jugó en cada equipo, desde qué minuto y hasta cuál (``minute_in`` 0 es titular; ``minute_out`` nulo es hasta el final), para ponerlo junto al impulso.

    ``changes`` agrupa por lado y minuto a los que entran y a los que salen (``approx`` si alguno es estimado); una expulsión no es un cambio y va en ``reds``. ``source`` es
    «sofascore» (minuto exacto de los incidentes de SofaScore; manda donde existen), «dechalaca» (minuto exacto de la ficha) o «estimado» (deducido de los minutos: las entradas pueden errar unos minutos); ``review`` marca lo que la ficha o los incidentes contradicen frente a los minutos de SofaScore."""
    row = _match_row(release, match_id)
    base = _match_base(release, row)
    frame = release.q(
        "SELECT s.player_id, p.name, p.short_name, p.photo, s.team_id, s.shirt_number, s.is_starter, s.minute_in, s.minute_out, s.minutes, s.exit_reason, s.source, s.review, s.yellows, s.reds, pm.position, pm.rating "
        "FROM player_stints s JOIN players p ON p.player_id = s.player_id LEFT JOIN player_match pm ON pm.match_id = s.match_id AND pm.player_id = s.player_id WHERE s.match_id = ?",
        [match_id],
    )
    if frame.empty:
        return {**base, "available": False, "missing_reason": "no_data", "sources": {"sofascore": 0, "dechalaca": 0, "estimado": 0, "review": 0}, "players": {"home": [], "away": []}, "changes": [], "reds": []}
    sides = {int(row["home_id"]): "home", int(row["away_id"]): "away"}
    players: dict[str, list[dict[str, Any]]] = {"home": [], "away": []}
    events: dict[tuple[int, str], dict[str, Any]] = {}
    reds = []
    for item in records(frame):
        side = sides[int(item["team_id"])]
        item["photo"] = Release.photo_url(item["photo"])
        for key in ("shirt_number", "minute_in", "minute_out", "minutes", "yellows", "reds"):  # to_json deja los enteros con nulos como 62.0: aquí son minutos y dorsales enteros
            item[key] = None if item[key] is None else int(item[key])
        players[side].append(item)
        if item["minute_in"] and item["is_starter"] is not True:  # entró de cambio
            event = events.setdefault((item["minute_in"], side), {"minute": item["minute_in"], "side": side, "approx": False, "in": [], "out": []})
            event["in"].append(item["player_id"])
            event["approx"] = event["approx"] or item["source"] == "estimado"
        if item["minute_out"] is not None and item["exit_reason"] == "expulsion":
            reds.append({"minute": item["minute_out"], "side": side, "player_id": item["player_id"]})
        elif item["minute_out"] is not None:  # salió de cambio (en el estimado no se sabe el motivo)
            event = events.setdefault((item["minute_out"], side), {"minute": item["minute_out"], "side": side, "approx": False, "in": [], "out": []})
            event["out"].append(item["player_id"])
            event["approx"] = event["approx"] or item["source"] == "estimado"
    for side in players:
        players[side].sort(key=_stint_sort)
    counts = frame["source"].value_counts()
    return {
        **base, "available": True, "missing_reason": None,
        "sources": {"sofascore": int(counts.get("sofascore", 0)), "dechalaca": int(counts.get("dechalaca", 0)), "estimado": int(counts.get("estimado", 0)), "review": int(frame["review"].sum())},
        "players": players, "changes": sorted(events.values(), key=lambda event: (event["minute"], event["side"])), "reds": sorted(reds, key=lambda red: red["minute"]),
    }


AHEAD_MIN_POINTS = 20  # toques que respaldan una posición media
AHEAD_MIN_MINUTES = 30
AHEAD_MIN_GAP = 3.0  # puntos de x (de 100) que debe sacarle el defensa al siguiente jugador de campo


def flag_ahead_of_role(players: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Marca con ``ahead_of_role`` al defensa declarado que es el punto más adelantado de su equipo (el más largo, ``x`` máximo, entre los de campo): un defensa que
    llega más lejos que todos los demás jugó de atacante como mínimo. Solo cuenta con ``AHEAD_MIN_POINTS`` toques y ``AHEAD_MIN_MINUTES`` minutos, porque el promedio de un
    tramo corto no dice dónde jugó. El arquero no es candidato y un empate en lo más adelantado no marca a nadie. Un medio o un delantero adelantado es lo normal. No cambia el orden."""
    outfield = sorted((item for item in players if item.get("position") != "G" and _has_x(item)), key=lambda item: item["x"], reverse=True)  # sin x (o NaN) no hay dónde jugó
    front = outfield[0] if outfield else None
    flagged = None
    clear_lead = len(outfield) < 2 or front["x"] - outfield[1]["x"] >= AHEAD_MIN_GAP  # un empate o una ventaja de décimas no dice quién fue el más adelantado
    if front is not None and front.get("position") == "D" and clear_lead:
        points, minutes = front.get("points_count"), front.get("minutes")
        if points is not None and minutes is not None and points >= AHEAD_MIN_POINTS and minutes >= AHEAD_MIN_MINUTES:
            flagged = front["player_id"]
    return [{**item, "ahead_of_role": item["player_id"] == flagged} for item in players]


def _has_x(item: dict[str, Any]) -> bool:
    return item.get("x") is not None and item["x"] == item["x"]


def flag_behind_defense(players: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Marca con ``behind_defense`` al delantero declarado cuya posición media queda por detrás de la línea de defensas de su equipo (la media de ``x`` de sus defensas, que
    deben ser al menos dos). Con los mismos toques y minutos que ``flag_ahead_of_role``. Los datos no dicen si fue un falso 9, un mediocentro ofensivo o una posición mal declarada: solo que no jugó
    de delantero. Solo se juzga a los delanteros; un medio o un defensa por detrás de esa línea no se marca."""
    defenders = [item["x"] for item in players if item.get("position") == "D" and _has_x(item)]
    line = sum(defenders) / len(defenders) if len(defenders) >= 2 else None

    def behind(item: dict[str, Any]) -> bool:
        if line is None or item.get("position") != "F" or not _has_x(item):
            return False
        points, minutes = item.get("points_count"), item.get("minutes")
        return points is not None and minutes is not None and points >= AHEAD_MIN_POINTS and minutes >= AHEAD_MIN_MINUTES and item["x"] < line

    return [{**item, "behind_defense": behind(item)} for item in players]


def flag_role_mismatch(players: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Las dos marcas de una posición media que no cuadra con la declarada: ``ahead_of_role`` (un defensa que fue lo más adelantado) y ``behind_defense`` (un delantero por detrás de los defensas)."""
    return flag_behind_defense(flag_ahead_of_role(players))


def match_positions(release: Release, match_id: int) -> dict[str, Any]:
    """Posición media de los jugadores de cada equipo en el partido, en el sentido de ataque de su equipo (``x``: 0 = arco propio, 100 = arco rival).
    Como en el dashboard de Streamlit, se muestran los titulares; con menos de ``MIN_STARTERS`` marcados, los 11 con más minutos."""
    row = _match_row(release, match_id)
    base = _match_base(release, row)
    frame = release.q(
        "SELECT ap.team_id, ap.player_id, p.name, ap.shirt_number, ap.position, ap.average_x AS x, ap.average_y AS y, ap.points_count, ap.is_starter, pm.minutesplayed AS minutes "
        "FROM average_positions ap LEFT JOIN players p ON p.player_id = ap.player_id LEFT JOIN player_match pm ON pm.match_id = ap.match_id AND pm.player_id = ap.player_id "
        "WHERE ap.match_id = ?",
        [match_id],
    )
    sides: dict[str, dict[str, Any]] = {}
    for name, team_id in (("home", int(row["home_id"])), ("away", int(row["away_id"]))):
        team = frame[frame["team_id"] == team_id]
        starters = team[team["is_starter"] == True]  # noqa: E712
        if len(starters) >= MIN_STARTERS:
            chosen, strategy = starters, "titulares"
        elif not team.empty:
            ranked = team.assign(_minutes=team["minutes"].fillna(0)).sort_values(["_minutes", "points_count", "player_id"], ascending=[False, False, True], kind="mergesort")
            chosen, strategy = ranked.head(LINEUP_SIZE).drop(columns="_minutes"), "minutos" if team["minutes"].notna().any() else "todos"
        else:
            chosen, strategy = team, "sin datos"
        chosen = chosen.sort_values(["x", "player_id"], kind="mergesort")
        players = [{**item, "x": round(float(item["x"]), 2), "y": round(float(item["y"]), 2)} for item in records(chosen.drop(columns=["team_id", "is_starter"]))]
        sides[name] = {"strategy": strategy, "players": flag_role_mismatch(players)}
    available = any(side["players"] for side in sides.values())
    return {**base, "available": available, "missing_reason": None if available else "no_data", "home": sides["home"], "away": sides["away"]}


def _player_row(release: Release, player_id: int) -> pd.Series:
    frame = release.q("SELECT * FROM players WHERE player_id = ?", [player_id])
    if frame.empty:
        raise NotFound(f"no existe el jugador {player_id}")
    return frame.iloc[0]


def _sum_or_none(values: list[Any]) -> int | float | None:
    """La suma de lo que tiene dato; ``None`` si ninguno lo tiene (un cero sería inventado)."""
    present = [value for value in values if value is not None]
    return sum(present) if present else None


def _career_stats(seasons_list: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Las temporadas sumadas en una sola fila (``season`` ``None``). El equipo es el de la temporada más reciente (la lista viene de la más nueva a la más vieja)."""
    if not seasons_list:
        return None
    rated = [(item["rating"], item["matches"]) for item in seasons_list if item["rating"] is not None and item["matches"]]
    xg = sum(item["xg"] for item in seasons_list)
    goals = _sum_or_none([item["goals"] for item in seasons_list])
    return {
        "season": None, "team_id": seasons_list[0]["team_id"], "team": seasons_list[0]["team"], "matches": sum(item["matches"] for item in seasons_list),
        "minutes": _sum_or_none([item["minutes"] for item in seasons_list]), "goals": goals, "assists": _sum_or_none([item["assists"] for item in seasons_list]),
        "yellow": _sum_or_none([item["yellow"] for item in seasons_list]), "red": _sum_or_none([item["red"] for item in seasons_list]),
        "rating": sum(value * weight for value, weight in rated) / sum(weight for _, weight in rated) if rated else None,
        "shots": sum(item["shots"] for item in seasons_list), "xg": xg, "goals_minus_xg": (goals or 0) - xg,
        "yellow_cards": _sum_or_none([item["yellow_cards"] for item in seasons_list]), "red_cards": _sum_or_none([item["red_cards"] for item in seasons_list]),
    }


def player_profile(release: Release, player_id: int, season: int | None, career: bool = False) -> dict[str, Any]:
    """Ficha del jugador por temporada. ``career`` suma todas en ``season_stats`` (con ``season`` ``None`` y ``scope`` «career»); ``selected_season`` es ``None`` en ese caso.

    ``yellow_cards`` y ``red_cards`` salen de ``player_stints``: de los incidentes de SofaScore donde los hay (manda) y de las fichas de DeChalaca (~95 % de los partidos) en el resto. Solo se suman las filas con ``yellows`` no nulo
    (nulo si no hay ficha o la pareja es dudosa) y las rojas son la suma de ``reds`` de esas mismas filas (no ``exit_reason``: una roja de minuto desconocido de quien ya había salido en un cambio también cuenta). El jugador que no jugó no tiene fila y su tarjeta no entra aquí (sí está en ``match_incidents``). Si el jugador no tiene ninguna fila con dato en la temporada, ambos son
    ``None``: no se muestra un cero que nadie midió. Un jugador con ficha y sin tarjetas sí tiene 0."""
    player = _player_row(release, player_id)
    stats = release.q(
        "SELECT pm.season, arg_max(pm.team_id, pm.minutesplayed) AS team_id, COUNT(*) FILTER (WHERE pm.minutesplayed > 0) AS matches, SUM(pm.minutesplayed) AS minutes, "
        "SUM(pm.goals) AS goals, SUM(pm.assists) AS assists, SUM(pm.yellowcards) AS yellow, SUM(pm.redcards) AS red, "
        "AVG(pm.rating) FILTER (WHERE pm.minutesplayed > 0 AND pm.rating IS NOT NULL) AS rating "
        f"FROM player_match pm JOIN {PLAYER_MATCHES} m ON m.match_id = pm.match_id WHERE pm.player_id = ? GROUP BY 1 ORDER BY 1 DESC",
        [player_id],
    )
    shots = {int(row.season): row for row in release.q("SELECT season, COUNT(*) AS shots, SUM(xg) AS xg FROM shot_events WHERE player_id = ? GROUP BY 1", [player_id]).itertuples()}
    cards = {
        int(row.season): (int(row.yellow_cards), int(row.red_cards))
        for row in release.q(
            "SELECT season, SUM(yellows) AS yellow_cards, COALESCE(SUM(reds), 0) AS red_cards FROM player_stints WHERE player_id = ? AND yellows IS NOT NULL GROUP BY 1",
            [player_id],
        ).itertuples()
    }
    seasons_list = []
    for row in records(stats):
        shot = shots.get(int(row["season"]))
        xg = float(shot.xg) if shot is not None else 0.0
        yellow_cards, red_cards = cards.get(int(row["season"]), (None, None))
        seasons_list.append(
            {**row, "team": release.team(row["team_id"]), "shots": int(shot.shots) if shot is not None else 0, "xg": xg, "goals_minus_xg": (row["goals"] or 0) - xg, "yellow_cards": yellow_cards, "red_cards": red_cards}
        )
    if career:
        selected, season_stats = None, _career_stats(seasons_list)
    else:
        selected = season if season is not None else (seasons_list[0]["season"] if seasons_list else None)
        season_stats = next((item for item in seasons_list if item["season"] == selected), None)
    return {
        "release_id": release.release_id,
        "player": {"player_id": player_id, "name": _py(player["name"]), "short_name": _py(player["short_name"]), "position": _py(player["position"]), "team": release.team(_int(player["team_id"])), "photo": Release.photo_url(_py(player["photo"]))},
        "seasons": seasons_list,
        "scope": "career" if career else "season",
        "selected_season": selected,
        "season_stats": season_stats,
        "missing_reason": None if season_stats is not None else "no_data_for_season",
    }


def player_shots(release: Release, player_id: int, season: int | None) -> dict[str, Any]:
    _player_row(release, player_id)
    condition, params = ("AND s.season = ?", [player_id, season]) if season is not None else ("", [player_id])
    frame = release.q(
        "SELECT s.match_id, s.season, s.minute, s.x, s.y, s.xg, s.is_goal, s.situation, s.body_part, s.shot_type, s.goal_mouth_y, s.goal_mouth_z, s.goal_mouth_zone, m.date, "
        "CASE WHEN s.team_id = m.home_id THEN m.away_id ELSE m.home_id END AS rival_id "
        f"FROM shot_events s JOIN {PLAYER_MATCHES} m ON m.match_id = s.match_id WHERE s.player_id = ? {condition} ORDER BY m.date, s.minute",
        params,
    )
    shots = [{**row, "rival": (release.team(row["rival_id"]) or {}).get("name")} for row in records(frame)]
    return {"release_id": release.release_id, "player_id": player_id, "season": season, "shots": shots, "missing_reason": None if shots else "no_data"}


def player_heatmap(release: Release, player_id: int, season: int | None) -> dict[str, Any]:
    _player_row(release, player_id)
    condition, params = ("AND season = ?", [player_id, season]) if season is not None else ("", [player_id])
    last = HEATMAP_BINS - 1
    cells = release.q(
        f"SELECT LEAST(CAST(floor(x / {100 // HEATMAP_BINS}) AS INTEGER), {last}) AS ix, LEAST(CAST(floor(y / {100 // HEATMAP_BINS}) AS INTEGER), {last}) AS iy, COUNT(*) AS n "
        f"FROM heatmap_points WHERE player_id = ? {condition} AND x IS NOT NULL AND y IS NOT NULL GROUP BY 1, 2 ORDER BY 1, 2",
        params,
    )
    matches = release.q(f"SELECT COUNT(DISTINCT match_id) AS n FROM heatmap_points WHERE player_id = ? {condition}", params)["n"].iloc[0]
    total = int(cells["n"].sum()) if not cells.empty else 0
    return {
        "release_id": release.release_id, "player_id": player_id, "season": season, "cols": HEATMAP_BINS, "rows": HEATMAP_BINS, "total": total, "matches": int(matches),
        "cells": [{"ix": int(row.ix), "iy": int(row.iy), "n": int(row.n)} for row in cells.itertuples()], "missing_reason": None if total else "no_data",
    }


def _position_games(release: Release, played_as: dict[str, list[tuple[int, int, float, bool]]]) -> dict[str, list[dict[str, Any]]]:
    """Los partidos de cada posición, del más reciente al más antiguo: rival, marcador desde el punto de vista del jugador, minutos y si fue titular.

    El marcador es el JUGADO: si una resolución cambió el resultado en mesa se muestra el de cancha y la fila lleva ``result_override`` (el partido, local primero) para que la web lo marque."""
    match_ids = sorted({match_id for rows in played_as.values() for match_id, *_ in rows})
    info: dict[int, dict[str, Any]] = {}
    if match_ids:
        frame = release.q(
            "SELECT match_id, season, tournament, round_number, date, status, home_id, away_id, home_score, away_score, "
            "field_home_score, field_away_score, official_home_score, official_away_score FROM matches "
            f"WHERE match_id IN ({','.join('?' * len(match_ids))})",
            match_ids,
        )
        info = {int(row["match_id"]): row for row in records(frame)}
    games: dict[str, list[dict[str, Any]]] = {}
    for code, rows in played_as.items():
        items = []
        for match_id, team_id, minutes, starter in rows:
            match = info.get(match_id)
            if match is None:
                continue
            home = _int(match["home_id"]) == team_id
            override = result_override(match["field_home_score"], match["field_away_score"], match["official_home_score"], match["official_away_score"])
            shown_home, shown_away = (override["field"]["home"], override["field"]["away"]) if override else (match["home_score"], match["away_score"])
            goals_for, goals_against = (shown_home, shown_away) if home else (shown_away, shown_home)
            counted = goals_for is not None and goals_against is not None and str(match.get("status") or "").lower() != "annulled"
            items.append({
                "match_id": match_id, "season": _int(match["season"]), "date": _iso(match["date"]), "tournament": match["tournament"], "round_number": _int(match["round_number"]),
                "rival": (release.team(_int(match["away_id"] if home else match["home_id"])) or {}).get("name"), "home": home,
                "goals_for": int(goals_for) if counted else None, "goals_against": int(goals_against) if counted else None,
                "minutes": int(minutes), "starter": starter, "result_override": override,
            })
        items.sort(key=lambda item: (item["date"] or "", item["match_id"]), reverse=True)
        games[code] = items
    return games


def player_positions(release: Release, player_id: int, season: int | None) -> dict[str, Any]:
    """Las posiciones estándar en las que jugó, contadas por partido (estimadas con su posición media; ver ``analysis/positions.py``)."""
    _player_row(release, player_id)
    condition, params = ("AND ap.season = ?", [player_id, season]) if season is not None else ("", [player_id])
    played = release.q(f"SELECT COUNT(*) AS n FROM player_match pm WHERE pm.player_id = ? AND pm.minutesplayed > 0 {condition.replace('ap.', 'pm.')}", params).iloc[0]["n"]
    frame = release.q(
        "SELECT ap.match_id, ap.team_id, ap.is_starter, COALESCE(ap.position, pm.position) AS letter, ap.average_x AS x, ap.average_y AS y, pm.minutesplayed AS minutes "
        "FROM average_positions ap JOIN player_match pm ON pm.match_id = ap.match_id AND pm.player_id = ap.player_id "
        f"WHERE ap.player_id = ? {condition} AND pm.minutesplayed >= {POSITION_MIN_MINUTES} AND ap.average_x IS NOT NULL AND ap.average_y IS NOT NULL",
        params,
    )
    lines: dict[tuple[int, int], list[float]] = {}  # los carriles de los defensas titulares de su equipo, partido a partido
    if not frame.empty:
        match_ids = sorted({int(value) for value in frame["match_id"]})
        defenders = release.q(
            "SELECT match_id, team_id, average_y AS y FROM average_positions "
            f"WHERE is_starter AND position = 'D' AND average_y IS NOT NULL AND match_id IN ({','.join('?' * len(match_ids))})",
            match_ids,
        )
        for row in defenders.itertuples():
            lines.setdefault((int(row.match_id), int(row.team_id)), []).append(float(row.y))
    counts: dict[str, dict[str, float]] = {}
    played_as: dict[str, list[tuple[int, int, float, bool]]] = {}  # por posición: (partido, equipo, minutos, titular)
    for row in frame.itertuples():
        line = lines.get((int(row.match_id), int(row.team_id))) if bool(row.is_starter) else None
        code = standard_position(_py(row.letter), float(row.x), float(row.y), line)
        if code is None:
            continue
        entry = counts.setdefault(code, {"matches": 0, "minutes": 0})
        entry["matches"] += 1
        entry["minutes"] += float(row.minutes)
        played_as.setdefault(code, []).append((int(row.match_id), int(row.team_id), float(row.minutes), bool(row.is_starter)))
    classified = int(sum(entry["matches"] for entry in counts.values()))
    games = _position_games(release, played_as)
    positions = [
        {"code": code, "label": POSITION_LABELS[code], "matches": int(entry["matches"]), "minutes": int(entry["minutes"]), "share": entry["matches"] / classified, "games": games[code]}
        for code, entry in sorted(counts.items(), key=lambda item: (-item[1]["matches"], -item[1]["minutes"], item[0]))
    ]
    return {
        "release_id": release.release_id, "player_id": player_id, "season": season, "appearances": int(played), "classified": classified, "min_minutes": POSITION_MIN_MINUTES,
        "positions": positions, "main": positions[0]["code"] if positions else None, "missing_reason": None if positions else "no_data",
    }


def _clean_sheet_block(block: dict[str, int]) -> dict[str, Any]:
    matches = block["matches"]
    return {**block, "share": block["clean_sheets"] / matches if matches else None, "goals_against_per_match": round(block["goals_against"] / matches, 2) if matches else None}


def player_clean_sheets(release: Release, player_id: int, season: int | None) -> dict[str, Any]:
    """Las vallas invictas del jugador (``analysis/clean_sheets.py``): partidos con ``CLEAN_SHEET_MIN_MINUTES`` o más en que su equipo no recibió gol, y cómo le fue al equipo sin él.

    ``season`` ``None`` es toda su carrera. ``summary`` es del alcance pedido; ``seasons`` trae cada temporada (para la tabla de temporadas) y ``games`` los partidos del alcance, del más
    reciente al más antiguo, con ``stint`` ``with`` (jugó los minutos mínimos), ``partial`` (menos) u ``out`` (no jugó)."""
    player = _player_row(release, player_id)
    minutes = release.q("SELECT pm.match_id, pm.team_id, pm.minutesplayed FROM player_match pm WHERE pm.player_id = ? AND pm.minutesplayed > 0", [player_id])
    base = {"release_id": release.release_id, "player_id": player_id, "season": season, "min_minutes": CLEAN_SHEET_MIN_MINUTES}
    if minutes.empty:
        return {**base, "role": _py(player["position"]), "summary": None, "seasons": [], "games": [], "missing_reason": "no_data"}
    marks = ", ".join("?" for _ in set(minutes["team_id"]))
    matches = release.q(
        "SELECT match_id, season, tournament, round_number, date, status, home_id, away_id, home_score, away_score FROM matches "
        f"WHERE home_id IN ({marks}) OR away_id IN ({marks})",
        [*sorted({int(value) for value in minutes["team_id"]})] * 2,
    )
    matches["date"] = pd.to_datetime(matches["date"])
    games = team_games(matches)
    by_season = {int(key): involvement(minutes, frame) for key, frame in games.groupby("season")}
    kept = {key: frame for key, frame in by_season.items() if not frame.empty}
    seasons_list = [{"season": key, **{name: (_clean_sheet_block(value) if isinstance(value, dict) else value) for name, value in summarize(frame).items()}} for key, frame in sorted(kept.items(), reverse=True)]
    chosen = [frame for key, frame in kept.items() if season is None or key == season]
    if not chosen:
        return {**base, "role": _py(player["position"]), "summary": None, "seasons": seasons_list, "games": [], "missing_reason": "no_data_for_season"}
    scope = pd.concat(chosen, ignore_index=True)
    summary = {name: (_clean_sheet_block(value) if isinstance(value, dict) else value) for name, value in summarize(scope).items()}
    role = release.q("SELECT role FROM player_season WHERE player_id = ? AND season = ?", [player_id, season]) if season is not None else None
    items = []
    for row in records(scope.sort_values(["date", "match_id"], ascending=False)):
        items.append(
            {
                "match_id": int(row["match_id"]), "season": int(row["season"]), "date": _iso(row["date"]), "tournament": row["tournament"], "round_number": _int(row["round_number"]),
                "rival": (release.team(_int(row["rival_id"])) or {}).get("name"), "home": bool(row["is_home"]), "goals_for": int(row["goals_for"]), "goals_against": int(row["goals_against"]),
                "minutes": int(row["minutes"]), "stint": row["stint"], "clean_sheet": bool(row["clean_sheet"]),
            }
        )
    return {**base, "role": _py(role.iloc[0]["role"]) if role is not None and not role.empty else _py(player["position"]), "summary": summary, "seasons": seasons_list, "games": items, "missing_reason": None}


TEAMMATE_MIN_MATCHES = 5  # partidos juntos (20 minutos o más cada uno) para que la pareja cuente en el orden y los colores
TEAMMATE_MIN_APART = 3  # y partidos del equipo con solo uno de los dos para decir «mejor» o «peor»
TEAMMATE_LIMIT = 40
MAX_PEERS = 5  # jugadores a los que se compara; con el propio, seis


def _synergy_verdict(row: dict[str, Any]) -> str:
    """«better» o «worse» solo si el intervalo de la sinergia no cruza el cero y hay partidos suficientes con y sin; «none» si no hay con qué comparar; «unclear» en el resto."""
    low, high = row.get("synergy_low"), row.get("synergy_high")
    if row.get("synergy") is None or low is None or high is None:
        return "none"
    if (_int(row.get("n_with")) or 0) < TEAMMATE_MIN_MATCHES or (_int(row.get("n_one")) or 0) < TEAMMATE_MIN_APART:
        return "unclear"  # con tan pocos partidos el intervalo puede dejar fuera al cero por azar
    return "better" if low > 0 else "worse" if high < 0 else "unclear"


def player_teammates(release: Release, player_id: int, season: int | None, limit: int = TEAMMATE_LIMIT) -> dict[str, Any]:
    """Compañeros de equipo del jugador en una temporada o en toda su carrera (``season`` ``None``), de más a menos minutos juntos (``analysis/teammates.py``): cuánto coinciden,
    cómo le va al equipo con y sin la pareja (puntos sobre lo esperado por el Elo), la sinergia estimada con su intervalo y la zona que comparten. ``pos`` es la posición media
    en la cancha (``x`` 0 = arco propio, 100 = arco rival; ``y`` 0 = derecha del que ataca) en ese mismo alcance."""
    _player_row(release, player_id)
    scope = 0 if season is None else season
    rows = release.q(
        "SELECT pp.*, p.name, p.short_name, p.photo FROM player_pairs pp JOIN players p ON p.player_id = pp.mate_id WHERE pp.player_id = ? AND pp.season = ? ORDER BY pp.minutes_together DESC, pp.n_with DESC, p.name",
        [player_id, scope],
    )
    base = {"release_id": release.release_id, "player_id": player_id, "season": season, "min_matches": TEAMMATE_MIN_MATCHES}
    if rows.empty:
        return {**base, "total": 0, "own": None, "teammates": [], "missing_reason": "no_data"}
    mates = [int(value) for value in rows["mate_id"][:limit]]
    wanted = [player_id, *mates]
    marks = ", ".join("?" for _ in wanted)
    condition, extra = ("AND ap.season = ?", [season]) if season is not None else ("", [])
    where = release.q(
        f"SELECT ap.player_id, AVG(ap.average_x) AS x, AVG(ap.average_y) AS y FROM average_positions ap JOIN player_match pm ON pm.match_id = ap.match_id AND pm.player_id = ap.player_id "
        f"WHERE ap.player_id IN ({marks}) AND pm.minutesplayed >= {TEAMMATE_MIN_MINUTES} AND ap.average_x IS NOT NULL AND ap.average_y IS NOT NULL {condition} GROUP BY ap.player_id",
        [*wanted, *extra],
    )
    position = {int(row.player_id): {"x": round(float(row.x), 1), "y": round(float(row.y), 1)} for row in where.itertuples()}
    teammates = []
    for item in records(rows.head(limit)):
        teammates.append(
            {
                **_player_ref(release, {**item, "player_id": item["mate_id"]}),
                "n_with": _int(item["n_with"]), "n_one": _int(item["n_one"]), "starts_together": _int(item["starts_together"]), "minutes_together": item["minutes_together"],
                "share_of_player": item["share_of_player"], "share_of_mate": item["share_of_mate"], "eligible": (_int(item["n_with"]) or 0) >= TEAMMATE_MIN_MATCHES,
                "pts_with": item["pts_with"], "pts_one": item["pts_one"], "pae_with": item["pae_with"], "pae_one": item["pae_one"], "gd_with": item["gd_with"], "gd_one": item["gd_one"],
                "xgd_with": item["xgd_with"], "xgd_one": item["xgd_one"], "distance_m": item["distance_m"], "lane_gap_m": item["lane_gap_m"], "heat_overlap": item["heat_overlap"],
                "synergy": item["synergy"], "synergy_low": item["synergy_low"], "synergy_high": item["synergy_high"], "verdict": _synergy_verdict(item), "pos": position.get(int(item["mate_id"])),
            }
        )
    return {**base, "total": int(len(rows)), "own": position.get(player_id), "teammates": teammates, "missing_reason": None}


def _peer_grid(release: Release, player_id: int, season: int) -> tuple[np.ndarray, int, int]:
    """Heatmap del jugador en la temporada como vector de ``HEATMAP_BINS²`` cuadros (``iy`` por fila), su total de puntos y sus partidos."""
    heat = player_heatmap(release, player_id, season)
    grid = np.zeros(HEATMAP_BINS * HEATMAP_BINS)
    for cell in heat["cells"]:
        grid[cell["iy"] * HEATMAP_BINS + cell["ix"]] = cell["n"]
    return grid, int(heat["total"]), int(heat["matches"])


def player_peers(release: Release, player_id: int, season: int, vs: list[int] | None) -> dict[str, Any]:
    """El jugador frente a otros de su posición en una temporada: heatmaps (con su similitud y el mapa de diferencia contra el promedio de los demás) y estadísticas por 90 con percentiles.

    ``suggested`` son sus parecidos (``player_similarity``); si ``vs`` no se da, se compara con ellos, y si se da, con esos jugadores (hasta ``MAX_PEERS``). Un jugador sin estadísticas en la
    temporada o de otra posición no se puede comparar y se informa en ``rejected``."""
    _player_row(release, player_id)
    own = release.q("SELECT ps.*, p.name, p.short_name, p.photo FROM player_season ps JOIN players p ON p.player_id = ps.player_id WHERE ps.season = ? AND ps.player_id = ?", [season, player_id])
    base = {"release_id": release.release_id, "player_id": player_id, "season": season, "max_peers": MAX_PEERS}
    if own.empty:
        return {**base, "available": False, "missing_reason": "no_data_for_season", "role": None, "suggested": [], "compared": [], "rejected": [], "stats": None, "difference": []}
    role = _py(own.iloc[0]["role"])
    if role is None:
        return {**base, "available": False, "missing_reason": "no_role", "role": None, "suggested": [], "compared": [], "rejected": [], "stats": None, "difference": []}
    similar = records(
        release.q(
            "SELECT s.rank, s.similarity, s.neighbor_id AS player_id, p.name, p.short_name, p.photo, ps.team_id, ps.role, ps.age, ps.minutes FROM player_similarity s "
            "JOIN players p ON p.player_id = s.neighbor_id JOIN player_season ps ON ps.player_id = s.neighbor_id AND ps.season = s.season WHERE s.season = ? AND s.player_id = ? ORDER BY s.rank",
            [season, player_id],
        )
    )
    suggested = [{**_player_ref(release, item), "rank": int(item["rank"]), "similarity": item["similarity"], "age": item["age"], "minutes": _int(item["minutes"])} for item in similar]
    wanted = [int(item["player_id"]) for item in suggested] if vs is None else list(dict.fromkeys(player_id_ for player_id_ in vs if player_id_ != player_id))
    chosen: list[int] = []
    rejected: list[dict[str, Any]] = []
    for peer in wanted:
        row = release.q("SELECT ps.role, p.name FROM player_season ps JOIN players p ON p.player_id = ps.player_id WHERE ps.season = ? AND ps.player_id = ?", [season, peer])
        if row.empty:
            known = release.q("SELECT name FROM players WHERE player_id = ?", [peer])
            rejected.append({"player_id": peer, "name": None if known.empty else known.iloc[0]["name"], "reason": "no_data_for_season" if not known.empty else "unknown"})
        elif _py(row.iloc[0]["role"]) != role:
            rejected.append({"player_id": peer, "name": row.iloc[0]["name"], "reason": "other_role"})
        elif len(chosen) >= MAX_PEERS:
            rejected.append({"player_id": peer, "name": row.iloc[0]["name"], "reason": "too_many"})
        else:
            chosen.append(peer)
    ids = [player_id, *chosen]
    grids = {identifier: _peer_grid(release, identifier, season) for identifier in ids}
    own_grid, own_total, _ = grids[player_id]
    own_share = own_grid / own_total if own_total else own_grid
    peer_shares = [grids[identifier][0] / grids[identifier][1] for identifier in chosen if grids[identifier][1] > 0]
    difference: list[dict[str, Any]] = []
    if own_total and peer_shares:
        delta = own_share - np.mean(peer_shares, axis=0)
        difference = [{"ix": int(index % HEATMAP_BINS), "iy": int(index // HEATMAP_BINS), "d": round(float(value), 5)} for index, value in enumerate(delta) if abs(value) >= 0.0005]
    by_id = {int(item["player_id"]): item for item in suggested}
    people = records(release.q(f"SELECT p.player_id, p.name, p.short_name, p.photo, ps.team_id, ps.age, ps.minutes FROM players p JOIN player_season ps ON ps.player_id = p.player_id AND ps.season = ? WHERE p.player_id IN ({', '.join('?' for _ in ids)})", [season, *ids]))
    ref = {int(item["player_id"]): item for item in people}
    compared = []
    for identifier in ids:
        grid, total, matches = grids[identifier]
        similarity = 1.0 if identifier == player_id and total else (None if not total or not own_total else float(np.dot(own_grid, grid) / (np.linalg.norm(own_grid) * np.linalg.norm(grid))))
        compared.append(
            {
                **_player_ref(release, ref[identifier]), "is_self": identifier == player_id, "suggested": identifier in by_id, "rank": by_id[identifier]["rank"] if identifier in by_id else None,
                "profile_similarity": by_id[identifier]["similarity"] if identifier in by_id else None, "age": ref[identifier]["age"], "minutes": _int(ref[identifier]["minutes"]),
                "heat": {"cols": HEATMAP_BINS, "rows": HEATMAP_BINS, "total": total, "matches": matches, "cells": [{"ix": int(i % HEATMAP_BINS), "iy": int(i // HEATMAP_BINS), "n": int(n)} for i, n in enumerate(grid) if n > 0]},
                "heat_similarity": None if similarity is None else round(similarity, 4),
            }
        )
    stats = _compare_players(release, season, ids, MAX_PEERS + 1) if chosen else None
    return {**base, "available": True, "missing_reason": None, "role": role, "role_label": ROLES[role], "suggested": suggested, "compared": compared, "rejected": rejected, "stats": stats, "difference": difference}


INDEX_COUNTS = ("goals", "assists", "xg", "shots", "shots_on_target", "key_passes", "dribbles_won", "passes", "tackles", "interceptions", "aerials_won", "saves")
INDEX_RATES = ("pass_pct", "duel_pct")
PLAYER_SORTS = ("name", "age", "matches", "minutes", "rating", *INDEX_COUNTS, *INDEX_RATES)
DEFAULT_MIN_MINUTES = 450  # el mismo mínimo que usan los percentiles
MAX_PAGE = 200
LEADER_MIN_MINUTES = 900  # para la valoración media: con menos minutos un par de partidos buenos la dispara
LEADERS = (  # (clave, etiqueta, columna, solo un rol, mínimo de minutos)
    ("goals", "Goles", "goals", None, 0), ("assists", "Asistencias", "assists", None, 0), ("goal_actions", "Goles + asistencias", "goal_actions", None, 0), ("xg", "xG", "xg", None, 0),
    ("shots_on_target", "Tiros al arco", "shots_on_target", None, 0), ("key_passes", "Pases clave", "key_passes", None, 0), ("rating", "Valoración media", "rating", None, LEADER_MIN_MINUTES),
    ("tackles", "Quites", "tackles", None, 0), ("clearances", "Despejes", "clearances", None, 0),
    ("saves", "Atajadas", "saves", "G", 0), ("clean_sheets", "Vallas invictas", "clean_sheets", "G", 0),
)
DEFENSE_LEADERS = frozenset({"tackles", "clearances", "saves", "clean_sheets"})  # las listas de defensa y portería; el resto es de ataque y juego
PLAYER_COLUMNS = ("player_id", "name", "short_name", "photo", "team_id", "role", "age", "height", "matches", "minutes", "rating")


def _fold(text: Any) -> str:
    """Minúsculas y sin tildes, para buscar «Alvaro» y encontrar «Álvaro»."""
    return "".join(char for char in unicodedata.normalize("NFKD", str(text)) if not unicodedata.combining(char)).casefold()


def _season_players(release: Release, season: int) -> pd.DataFrame:
    return release.q("SELECT ps.*, p.name, p.short_name, p.photo FROM player_season ps JOIN players p ON p.player_id = ps.player_id WHERE ps.season = ?", [season])


def _player_ref(release: Release, row: dict[str, Any]) -> dict[str, Any]:
    team = release.team(_int(row.get("team_id"))) or {}
    return {
        "player_id": int(row["player_id"]), "name": row.get("name"), "short_name": row.get("short_name"), "photo": Release.photo_url(row.get("photo")),
        "team": {key: team.get(key) for key in ("team_id", "name", "color", "crest")} if team else None,
    }


def players_index(
    release: Release, season: int, q: str | None, team_id: int | None, role: str | None, min_minutes: int, age_min: float | None, age_max: float | None,
    ids: list[int] | None, values: str, sort: str, order: str, limit: int, offset: int,
) -> dict[str, Any]:
    """Jugadores de una temporada con filtros (búsqueda, equipo, rol, minutos, edad) y estadísticas por 90 o en total.

    Una estadística que la temporada no registró viene como ``None`` (y su nombre en ``unavailable``): nunca como 0."""
    frame = _season_players(release, season)
    if frame.empty:
        raise NotFound(f"no hay estadísticas de jugadores de {season}")
    stats = pd.DataFrame(index=frame.index)
    for column in INDEX_COUNTS:
        numerator, basis = per90_parts(column)
        stats[column] = frame[column] if values == "totales" else frame[numerator] / frame[basis].where(frame[basis] > 0) * 90
    for column in INDEX_RATES:
        stats[column] = metric_values(frame, METRICS[column])
    table = pd.concat([frame[list(PLAYER_COLUMNS)], stats], axis=1)
    mask = table["minutes"] >= min_minutes
    if ids:
        mask &= table["player_id"].isin(ids)
    if team_id is not None:
        mask &= table["team_id"] == team_id
    if role:
        mask &= table["role"] == role
    if age_min is not None:
        mask &= table["age"] >= age_min
    if age_max is not None:
        mask &= table["age"] <= age_max
    if q and q.strip():
        needle = _fold(q.strip())
        mask &= (table["name"].fillna("") + " " + table["short_name"].fillna("")).map(_fold).str.contains(needle, regex=False)
    table = table[mask].assign(_name=lambda f: f["name"].fillna("").map(_fold))
    ascending = order == "asc"
    table = table.sort_values(["_name"] if sort == "name" else [sort, "_name"], ascending=[ascending] if sort == "name" else [ascending, True], na_position="last", kind="stable")
    page = table.iloc[offset : offset + limit].drop(columns="_name")
    for column in ("matches", "minutes"):
        page[column] = page[column].round().astype("Int64")
    rows = [{**_player_ref(release, row), **{key: row[key] for key in row if key not in ("name", "short_name", "photo", "team_id")}} for row in records(page.round(3))]
    shots = release.q("SELECT expected, missing FROM data_coverage WHERE season = ? AND kind = 'shots'", [season])
    missing = int(shots["missing"].iloc[0]) if not shots.empty else 0
    return {
        "release_id": release.release_id, "season": season, "total": int(len(table)), "limit": limit, "offset": offset,
        "filters": {"q": q, "team_id": team_id, "role": role, "min_minutes": min_minutes, "age_min": age_min, "age_max": age_max, "values": values, "sort": sort, "order": order},
        "unavailable": [column for column in (*INDEX_COUNTS, *INDEX_RATES) if stats[column].isna().all()],
        "note": f"Faltan los tiros de {missing} de {int(shots['expected'].iloc[0])} partidos de {season}: los tiros y el xG de esa temporada están incompletos." if missing else None,
        "rows": rows,
    }


def player_leaders(release: Release, season: int, limit: int) -> dict[str, Any]:
    """Los primeros de cada lista de televisión: goles, asistencias, xG, tiros al arco, pases clave y valoración, y los de defensa y portería (quites, despejes, atajadas y vallas invictas)."""
    frame = _season_players(release, season)
    if frame.empty:
        raise NotFound(f"no hay estadísticas de jugadores de {season}")
    appearances = release.q("SELECT match_id, player_id, team_id, position, minutesplayed FROM player_match WHERE season = ?", [season])
    matches = release.q("SELECT match_id, home_id, away_id, home_score, away_score, status FROM matches WHERE season = ?", [season])
    frame = frame.assign(goal_actions=frame["goals"] + frame["assists"], clean_sheets=frame["player_id"].map(clean_sheets(appearances, matches)).fillna(0))
    categories = []
    for key, label, column, only_role, minimum in LEADERS:
        pool = frame[frame["minutes"] >= minimum] if minimum else frame
        if only_role:
            pool = pool[pool["role"] == only_role]
        pool = pool[pool[column].notna() & (pool[column] > 0)].sort_values([column, "minutes", "name"], ascending=[False, True, True]).head(limit)
        rows = [{**_player_ref(release, row), "value": round(float(row[column]), 2) if column in ("xg", "rating") else int(row[column]), "matches": _int(row["matches"]), "minutes": _int(row["minutes"])} for row in records(pool)]
        categories.append({"key": key, "label": label, "group": "defensa" if key in DEFENSE_LEADERS else "ataque", "kind": "media" if column == "rating" else "total", "min_minutes": minimum or None, "role": only_role, "rows": rows})
    return {"release_id": release.release_id, "season": season, "categories": categories}


def player_scouting(release: Release, player_id: int, season: int | None) -> dict[str, Any]:
    """Perfil de scouting de un jugador en una temporada: cifras por 90 de su rol con el percentil frente a su grupo y los cinco más parecidos."""
    _player_row(release, player_id)
    available = [int(value) for value in release.q("SELECT season FROM player_season WHERE player_id = ? ORDER BY season DESC", [player_id])["season"]]
    base = {"release_id": release.release_id, "player_id": player_id, "seasons": available, "min_minutes": MIN_POOL_MINUTES}
    if not available:
        return {**base, "season": None, "available": False, "missing_reason": "no_data", "groups": [], "similar": []}
    if season is not None and season not in available:
        return {**base, "season": season, "available": False, "missing_reason": "no_data_for_season", "groups": [], "similar": []}
    selected = season if season is not None else available[0]
    row = release.q("SELECT * FROM player_season WHERE season = ? AND player_id = ?", [selected, player_id])
    player = row.iloc[0]
    role = _py(player["role"])
    summary = {"role": role, "role_label": ROLES.get(role), "age": _py(player["age"]), "height": _py(player["height"]), "matches": _int(player["matches"]), "minutes": _int(player["minutes"]), "rating": _py(player["rating"]), "team": _ref(release, player["team_id"])}
    if role not in PROFILES:
        return {**base, "season": selected, "available": False, "missing_reason": "no_role", **summary, "groups": [], "similar": []}
    eligible = float(player["minutes"]) >= MIN_POOL_MINUTES
    percentiles = {item["metric"]: item for item in records(release.q("SELECT metric, value, percentile, pool, rank, mean FROM player_percentiles WHERE season = ? AND player_id = ?", [selected, player_id]))}
    groups: dict[str, list[dict[str, Any]]] = {}
    for key in PROFILES[role]:
        metric = METRICS[key]
        value = _py(metric_values(row, metric).iloc[0])
        if value is None:
            continue
        percentile = percentiles.get(key)
        groups.setdefault(metric.group, []).append(
            {"key": key, "label": metric.label, "unit": metric.unit, "value": round(float(value), 3), "percentile": percentile["percentile"] if percentile else None, "pool": percentile["pool"] if percentile else None, "rank": percentile["rank"] if percentile else None, "pool_mean": round(float(percentile["mean"]), 3) if percentile else None, "lower_is_better": metric.lower_is_better}
        )
    similar = release.q(
        "SELECT s.rank, s.similarity, s.neighbor_id AS player_id, p.name, p.short_name, p.photo, ps.team_id, ps.role, ps.age, ps.minutes "
        "FROM player_similarity s JOIN players p ON p.player_id = s.neighbor_id JOIN player_season ps ON ps.player_id = s.neighbor_id AND ps.season = s.season "
        "WHERE s.season = ? AND s.player_id = ? ORDER BY s.rank",
        [selected, player_id],
    )
    return {
        **base, "season": selected, "available": True, "missing_reason": None, **summary, "eligible": eligible,
        "groups": [{"group": name, "metrics": metrics} for name, metrics in groups.items()],
        "similar": [{**_player_ref(release, item), "rank": int(item["rank"]), "similarity": item["similarity"], "age": item["age"], "minutes": _int(item["minutes"])} for item in records(similar)],
    }


MAX_COMPARED_PLAYERS = 4


def _club_values(frame: dict[str, pd.DataFrame], metric: TeamMetric) -> tuple[pd.Series, pd.Series]:
    """Valor de la métrica por club y número de partidos que la traen. ``frame`` tiene una fila por (partido, club) y una columna por clave."""
    wide, totals = frame["value"], frame["total"]
    club = "club_id"
    empty = (pd.Series(dtype=float), pd.Series(dtype=int))
    if metric.kind == "derived":  # cociente de dos conteos, sumados en los partidos que traen ambos
        if metric.num not in wide or metric.den not in wide:
            return empty
        ok = wide[metric.num].notna() & wide[metric.den].notna()
        top, bottom = wide.loc[ok, metric.num].groupby(level=club).sum(), wide.loc[ok, metric.den].groupby(level=club).sum()
    elif metric.key not in wide:
        return empty
    elif metric.kind == "ratio":  # aciertos totales sobre intentos totales, no el promedio de porcentajes
        ok = wide[metric.key].notna() & (totals[metric.key] > 0)
        top, bottom = wide.loc[ok, metric.key].groupby(level=club).sum(), totals.loc[ok, metric.key].groupby(level=club).sum()
    else:  # promedio por partido (los porcentajes de posesión o de duelos también se promedian)
        grouped = wide.loc[wide[metric.key].notna(), metric.key].groupby(level=club)
        return grouped.mean(), grouped.size()
    values = (top / bottom.where(bottom > 0) * 100).dropna()
    return values, ok[ok].groupby(level=club).size().reindex(values.index)


ClubContext = tuple[str, str]  # (condición, altura de la sede) con que se mide a un club


def _club_stats(rows: pd.DataFrame, context: ClubContext, side: str) -> tuple[dict[str, tuple[pd.Series, pd.Series, pd.Series]], pd.Series]:
    """Las estadísticas de todos los clubes en un contexto: por métrica, (valores, partidos que la traen, puestos), y los partidos con estadísticas de equipo de cada club.

    ``rows`` tiene una fila por (partido, club, clave) con ``club_id``, ``at_home`` (si el club juega de local en ese partido) y ``altitude_m`` (la de la sede)."""
    condition, altitude = context
    subset = rows
    if condition == "local":
        subset = subset[subset["at_home"]]
    elif condition == "visita":
        subset = subset[~subset["at_home"]]
    subset = subset[elevation.mask(subset["altitude_m"], altitude)]
    frame = {"value": subset.pivot(index=["match_id", "club_id"], columns="key", values="value") if not subset.empty else pd.DataFrame(),
             "total": subset.pivot(index=["match_id", "club_id"], columns="key", values="total") if not subset.empty else pd.DataFrame()}
    with_stats = subset[subset["key"] != OWN_XG_KEY]  # el xG propio sale de los tiros: no cuenta como «partido con estadísticas de equipo»
    matches = with_stats.groupby("club_id")["match_id"].nunique() if not with_stats.empty else pd.Series(dtype=int)
    found: dict[str, tuple[pd.Series, pd.Series, pd.Series]] = {}
    for metric in TEAM_METRICS:
        values, counts = _club_values(frame, metric) if not subset.empty else (pd.Series(dtype=float), pd.Series(dtype=int))
        if values.empty:
            continue
        lower = metric.lower_is_better != (side == "contra")  # lo que hacen los rivales: más de una estadística negativa le conviene al club
        found[metric.key] = (values, counts, values.rank(ascending=lower, method="min"))
    return found, matches


def _club_season_rows(release: Release, season: int, tournament: str, side: str) -> pd.DataFrame:
    """Las estadísticas de equipo de una temporada, una fila por (partido, club, clave), con el club que se mide según ``side`` y si jugó de local."""
    rows = release.q(
        "SELECT v.match_id, v.team_id, v.key, v.value, v.total, m.tournament, m.home_id, m.away_id, ven.altitud_msnm AS altitude_m "
        "FROM team_stat_values v JOIN matches m ON m.match_id = v.match_id "
        "LEFT JOIN venues ven ON ven.estadio = m.estadio AND ven.ciudad = m.ciudad "
        "WHERE v.season = ? AND lower(coalesce(m.status, '')) <> 'annulled'",
        [season],
    )
    if tournament != "Acumulada":
        rows = rows[rows["tournament"] == tournament]
    opponent = rows["away_id"].where(rows["team_id"] == rows["home_id"], rows["home_id"])
    club = rows["team_id"] if side == "favor" else opponent
    return rows.assign(club_id=club, at_home=club == rows["home_id"])


def compare_clubs(release: Release, season: int, team_a: int, team_b: int, tournament: str, side: str, context_a: ClubContext, context_b: ClubContext, season_b: int | None = None) -> dict[str, Any]:
    """Dos clubes frente a frente con las estadísticas de equipo de la temporada (promedio por partido, o porcentaje agregado), el puesto de cada uno entre
    los clubes de la liga y el promedio de la liga. ``side`` «favor» es lo que hace el club; «contra», lo que le hacen sus rivales (se invierte qué es mejor).

    Cada club se mide en su propio contexto (condición y altura de la sede): el puesto y el promedio de liga de cada lado son frente a los clubes que jugaron en ese mismo
    contexto, así que se puede comparar, por ejemplo, un club de local con otro de visita en el llano.

    ``season`` es la temporada del club A y ``season_b`` la del B (por omisión, la misma). Con temporadas distintas cada lado se mide frente a la liga de la suya,
    A y B pueden ser el mismo club y la respuesta añade ``seasons``; con la misma, la respuesta es la de siempre."""
    season_a = season
    season_b = season if season_b is None else season_b
    if team_a == team_b and season_a == season_b:
        raise Invalid("elige dos clubes distintos, o el mismo club en dos temporadas")
    for team_id, year in ((team_a, season_a), (team_b, season_b)):
        in_season = {int(value) for value in release.q("SELECT home_id AS t FROM matches WHERE season = ? UNION SELECT away_id FROM matches WHERE season = ?", [year, year])["t"]}
        if not in_season:
            raise NotFound(f"no hay partidos de {year}")
        if team_id not in in_season:
            raise NotFound(f"el equipo {team_id} no jugó la temporada {year}")
    rows = {year: _club_season_rows(release, year, tournament, side) for year in {season_a, season_b}}
    results = {(year, context): _club_stats(rows[year], context, side) for year, context in {(season_a, context_a), (season_b, context_b)}}
    stats_a, matches_a = results[(season_a, context_a)]
    stats_b, matches_b = results[(season_b, context_b)]

    def cell(team_id: int, found: tuple[pd.Series, pd.Series, pd.Series] | None) -> dict[str, Any]:
        if found is None:
            return {"value": None, "n": 0, "rank": None, "n_clubs": 0, "league": None}
        values, counts, ranks = found
        shared = {"n_clubs": int(len(values)), "league": round(float(values.mean()), 4)}
        if team_id not in values.index:
            return {"value": None, "n": 0, "rank": None, **shared}
        return {"value": round(float(values[team_id]), 4), "n": int(counts[team_id]), "rank": int(ranks[team_id]), **shared}

    groups: dict[str, list[dict[str, Any]]] = {name: [] for name in TEAM_GROUPS}
    unavailable: list[str] = []
    for metric in TEAM_METRICS:
        found_a, found_b = stats_a.get(metric.key), stats_b.get(metric.key)
        if found_a is None and found_b is None:
            unavailable.append(metric.label)
            continue
        cell_a, cell_b = cell(team_a, found_a), cell(team_b, found_b)
        leading = cell_a if found_a is not None else cell_b  # los campos de nivel métrica son los del club A (los de siempre)
        lower = metric.lower_is_better != (side == "contra")
        groups[metric.group].append(
            {"key": metric.key, "label": metric.label, "unit": metric.unit, "digits": metric.digits, "lower_is_better": lower, "league": leading["league"], "n_clubs": leading["n_clubs"], "a": cell_a, "b": cell_b}
        )

    def ref(team_id: int) -> dict[str, Any]:
        team = release.team(team_id) or {}
        return {key: team.get(key) for key in ("team_id", "name", "color", "crest")}

    notes = []
    if side == "contra":
        notes.append("Lo que hacen los rivales contra cada club (los tiros que recibe, la posesión que cede…): para el club, menos suele ser mejor; en lo negativo (faltas o tarjetas del rival) es al revés.")
    if context_a != context_b:
        notes.append("Cada club se mide en su contexto (condición y altura de la sede): el puesto (#) y el promedio de liga de cada lado son frente a los clubes que jugaron en ese mismo contexto.")
    if season_a != season_b:
        notes.append(f"Cada lado se mide frente a la liga de su temporada ({season_a} y {season_b}): el puesto (#) y el promedio de liga de cada lado son de esa temporada.")
    body = {
        "release_id": release.release_id, "season": season_a, "tournament": tournament, "condition": context_a[0], "side": side,
        "contexts": {"a": {"condition": context_a[0], "altitude": context_a[1]}, "b": {"condition": context_b[0], "altitude": context_b[1]}},
        "teams": {"a": ref(team_a), "b": ref(team_b)},
        "matches": {"a": int(matches_a.get(team_a, 0)), "b": int(matches_b.get(team_b, 0))},
        "groups": [{"group": name, "metrics": metrics} for name, metrics in groups.items() if metrics],
        "unavailable": unavailable,
        "note": " ".join(notes) or None,
    }
    if season_a != season_b:  # solo entre temporadas: con una sola, la respuesta es la de siempre
        body["seasons"] = {"a": season_a, "b": season_b}
    return body


def compare_players(release: Release, season: int, ids: list[int]) -> dict[str, Any]:
    """De dos a cuatro jugadores de la misma posición y temporada, lado a lado: cifras por 90 del perfil de su posición y el percentil de cada uno."""
    return _compare_players(release, season, ids, MAX_COMPARED_PLAYERS)


def _compare_players(release: Release, season: int, ids: list[int], maximum: int) -> dict[str, Any]:
    if len(set(ids)) != len(ids):
        raise Invalid("un jugador no se puede comparar consigo mismo")
    if not 2 <= len(ids) <= maximum:
        raise Invalid(f"compara de 2 a {maximum} jugadores")
    marks = ", ".join("?" for _ in ids)
    found = release.q(f"SELECT ps.*, p.name, p.short_name, p.photo FROM player_season ps JOIN players p ON p.player_id = ps.player_id WHERE ps.season = ? AND ps.player_id IN ({marks})", [season, *ids])
    absent = [player_id for player_id in ids if player_id not in set(found["player_id"])]
    if absent:
        raise NotFound(f"sin estadísticas en {season}: jugador {', '.join(str(player_id) for player_id in absent)}")
    frame = found.set_index("player_id").loc[ids].reset_index()
    roles = set(frame["role"].dropna())
    if len(roles) != 1 or frame["role"].isna().any():
        raise Invalid("compara jugadores de la misma posición: sus percentiles se calculan frente a su propia posición")
    role = roles.pop()
    percentiles = {(int(row["player_id"]), row["metric"]): row for row in records(release.q(f"SELECT player_id, metric, percentile, pool FROM player_percentiles WHERE season = ? AND player_id IN ({marks})", [season, *ids]))}
    groups: dict[str, list[dict[str, Any]]] = {}
    for key in PROFILES[role]:
        metric = METRICS[key]
        values = metric_values(frame, metric)
        if values.isna().all():
            continue
        cells = []
        for position, player_id in enumerate(ids):
            percentile = percentiles.get((player_id, key))
            value = _py(values.iloc[position])
            cells.append({"player_id": player_id, "value": None if value is None else round(float(value), 3), "percentile": percentile["percentile"] if percentile else None, "pool": percentile["pool"] if percentile else None})
        scored = [(cell["percentile"], cell["player_id"]) for cell in cells if cell["percentile"] is not None]
        raw = [(-cell["value"] if metric.lower_is_better else cell["value"], cell["player_id"]) for cell in cells if cell["value"] is not None]
        ranking = scored if len(scored) >= 2 else raw if len(scored) == 0 else []
        best = max(ranking)[0] if ranking else None
        leaders = [player_id for score, player_id in ranking if score == best] if ranking else []
        groups.setdefault(metric.group, []).append(
            {"key": key, "label": metric.label, "unit": metric.unit, "lower_is_better": metric.lower_is_better, "values": cells, "leader_id": leaders[0] if len(leaders) == 1 else None}
        )
    players = []
    for row in records(frame):
        players.append({**_player_ref(release, row), "role": role, "age": row["age"], "height": row["height"], "matches": _int(row["matches"]), "minutes": _int(row["minutes"]), "rating": row["rating"], "eligible": float(row["minutes"]) >= MIN_POOL_MINUTES})
    return {
        "release_id": release.release_id, "season": season, "role": role, "role_label": ROLES[role], "min_minutes": MIN_POOL_MINUTES, "players": players,
        "groups": [{"group": name, "metrics": metrics} for name, metrics in groups.items()],
        "radar": _players_radar(release, season, role, players),
    }


def _players_radar(release: Release, season: int, role: str, players: list[dict[str, Any]]) -> dict[str, Any]:
    """Radar de cinco ejes (``analysis.player_axes``): los percentiles de todo el grupo de la posición dan el promedio de cada eje; los de los comparados, sus valores."""
    pool_percentiles: dict[int, dict[str, float | None]] = {}
    for row in records(release.q("SELECT player_id, metric, percentile FROM player_percentiles WHERE season = ? AND role = ?", [season, role])):
        pool_percentiles.setdefault(int(row["player_id"]), {})[row["metric"]] = row["percentile"]
    return build_radar(role, ROLES[role], players, pool_percentiles)


def status(release: Release) -> dict[str, Any]:
    cutoff = datetime.now() - timedelta(hours=STALE_AFTER_HOURS)
    overdue = int(release.q("SELECT COUNT(*) AS n FROM matches WHERE date < ? AND home_score IS NULL AND (status IS NULL OR status = 'finished')", [cutoff])["n"].iloc[0])
    coverage = records(release.q("SELECT * FROM data_coverage ORDER BY season DESC, kind"))
    models = []
    for row in records(release.q("SELECT * FROM model_runs")):
        for key in ("params", "metrics"):
            try:
                row[key] = json.loads(row[key]) if isinstance(row[key], str) else row[key]
            except ValueError:
                pass
        models.append(row)
    return {
        "release_id": release.release_id,
        "built_at": release.manifest.get("built_at"),
        "data_as_of": release.manifest.get("data_as_of"),
        "stale": overdue > 0,
        "stale_after_hours": STALE_AFTER_HOURS,
        "overdue_matches": overdue,
        "coverage": coverage,
        # lo que sí se puede recuperar: nunca se pidió, dio error o se cortó por bloqueo (un 404 de SofaScore no es recuperable)
        "actionable": [
            {"season": row["season"], "kind": row["kind"], "pending": row["pending"], "failed": row["failed"], "blocked": row["blocked"]}
            for row in coverage
            if row["pending"] + row["failed"] + row["blocked"] > 0
        ],
        "known_gaps": records(release.q("SELECT * FROM known_gaps")),
        "ledger": release.manifest.get("ledger", {}),
        "models": models,
        "release_log": records(release.q("SELECT * FROM release_log ORDER BY built_at DESC")),
    }


# --- simulador de escenarios --------------------------------------------------------------------------------------------

SIMULATION_RANGE = (500, 20000)
DEFAULT_SIMULATIONS = 3000
MAX_GOALS = 15
RESERVED_ROUNDS = 4  # en un torneo terminado, el simulador arranca cuando faltaban estas fechas
SIMULATION_TOURNAMENTS = ("Apertura", "Clausura")  # los torneos cortos; las llaves de fin de año tienen su propio cálculo (``final_stage``)
_SCENARIO_FRAMES: "weakref.WeakKeyDictionary[Release, pd.DataFrame]" = weakref.WeakKeyDictionary()


def _scenario_matches(release: Release) -> pd.DataFrame:
    """Los partidos de todas las temporadas como los pide ``analysis.scenario`` (``scenario_frame``), calculados una vez por release."""
    cached = _SCENARIO_FRAMES.get(release)
    if cached is None:
        cached = scenario_frame(release.q("SELECT * FROM matches"), release.q("SELECT * FROM venues"))
        _SCENARIO_FRAMES[release] = cached
    return cached


def _elo_settings(release: Release) -> tuple[EloParams, float]:
    """Parámetros del Elo y σ del rating con los que se ajustó el release (``model_runs``)."""
    rows = release.q("SELECT params FROM model_runs WHERE model = 'elo' ORDER BY version DESC LIMIT 1")
    return elo_settings(json.loads(rows["params"].iloc[0]) if not rows.empty else None)


def parse_hypotheses(text: str | None) -> dict[int, tuple[int, int]]:
    """``"15362077:2-1,15362080:0-0"`` -> {partido: (goles local, goles visita)}. Un marcador mal escrito o un partido repetido es un error."""
    result: dict[int, tuple[int, int]] = {}
    for token in (text or "").split(","):
        token = token.strip()
        if not token:
            continue
        match = re.fullmatch(r"(\d{1,12}):(\d{1,2})-(\d{1,2})", token)
        if match is None:
            raise Invalid(f"hipótesis mal escrita: «{token}» (se espera partido:goles-goles, por ejemplo 15362077:2-1)")
        match_id, home, away = int(match.group(1)), int(match.group(2)), int(match.group(3))
        if max(home, away) > MAX_GOALS:
            raise Invalid(f"un marcador de más de {MAX_GOALS} goles no es una hipótesis razonable: «{token}»")
        if match_id in result:
            raise Invalid(f"el partido {match_id} tiene dos hipótesis")
        result[match_id] = (home, away)
    return result


def simulator(release: Release, season: int, tournament: str, round_number: int | None, hypotheses_text: str | None, real: bool, n_sim: int) -> dict[str, Any]:
    """Simula lo que queda de un torneo corto desde el estado tras la fecha ``round_number`` (por omisión, la actual; en un torneo terminado, cuando faltaban cuatro fechas).
    «Tras la fecha F» es lo que se sabía al terminar la fecha F en el calendario (``scenario.tournament_state``): un aplazado de una fecha anterior que todavía no se jugaba
    queda entre los que faltan (con su marcador real) y un partido adelantado ya cuenta.

    ``hypotheses_text`` (``partido:goles-goles`` separados por coma) fija el marcador de partidos que faltan; con ``real`` se fijan todos al marcador que de verdad tuvieron (si se miró el torneo desde una fecha anterior) y las
    hipótesis los modifican: así se pregunta «¿y si ese partido hubiera terminado distinto?». Una hipótesis sobre un partido que ya estaba jugado en esa fecha se ignora y se informa.
    La respuesta compara el escenario con la base (sin hipótesis) usando los mismos números aleatorios."""
    hypotheses = parse_hypotheses(hypotheses_text)
    if tournament not in SIMULATION_TOURNAMENTS:
        raise Invalid("el simulador es de los torneos cortos: Apertura o Clausura")
    if not SIMULATION_RANGE[0] <= n_sim <= SIMULATION_RANGE[1]:
        raise Invalid(f"n debe estar entre {SIMULATION_RANGE[0]} y {SIMULATION_RANGE[1]} simulaciones")
    frame = _scenario_matches(release)
    mine = frame[(frame["season"] == season) & (frame["tour"] == tournament)]
    if mine.empty:
        raise NotFound(f"no hay partidos del {tournament} {season}")
    scored = mine["home_score"].notna() & mine["away_score"].notna()
    last_round = int(mine["round_number"].max())
    complete = bool(scored.all())
    default_round = max(0, last_round - RESERVED_ROUNDS) if complete else int(mine.loc[scored, "round_number"].max()) if scored.any() else 0
    cut = default_round if round_number is None else round_number
    if not 0 <= cut <= last_round:
        raise Invalid(f"la fecha debe estar entre 0 y {last_round}")

    params, sigma = _elo_settings(release)
    state = tournament_state(frame, params, season, tournament, cut)
    by_id = {fixture.match_id: fixture for fixture in state.fixtures}
    ignored = sorted(match_id for match_id in hypotheses if match_id not in by_id)
    applied = {match_id: score for match_id, score in hypotheses.items() if match_id in by_id}
    fixed = {match_id: fixture.real for match_id, fixture in by_id.items() if real and fixture.real is not None}
    fixed.update(applied)
    finals: dict[int, dict[str, int]] = {}
    sanctions: dict[int, int] = {}
    if complete:
        table = release.q(
            "SELECT team_id, pos, pts FROM standings WHERE season = ? AND tournament = ? AND round_number = (SELECT max(round_number) FROM standings WHERE season = ? AND tournament = ?)",
            [season, tournament, season, tournament],
        )
        finals = {int(row.team_id): {"pos": int(row.pos), "pts": int(row.pts)} for row in table.itertuples()}
        sanctions = sanctions_from_table(mine, {team: row["pts"] for team, row in finals.items()})
    result = simulate_scenario(state, params, fixed, n_sim=n_sim, sigma=sigma, sanctions=sanctions)
    order = sorted(range(len(state.teams)), key=lambda i: (-state.points[i], -state.goal_diff[i], state.teams[i]))
    now_position = {state.teams[i]: place + 1 for place, i in enumerate(order)}
    teams = []
    for i, team_id in enumerate(state.teams):
        teams.append(
            {
                "team": _ref(release, team_id), "played": int(state.played[i]), "points": int(state.points[i]), "goal_diff": int(state.goal_diff[i]), "position_now": now_position[team_id],
                "rating": round(float(state.ratings[i]), 1), "p_title": round(float(result.p_title[i]), 4), "p_title_base": round(float(result.p_title_base[i]), 4), "p_podium": round(float(result.p_podium[i]), 4),
                "points_expected": round(float(result.points_mean[i]), 2), "points_low": round(float(result.points_low[i]), 1), "points_high": round(float(result.points_high[i]), 1),
                "position_expected": round(float(result.expected_position[i]), 2), "final": finals.get(team_id), "sanction": sanctions.get(team_id),
            }
        )
    teams.sort(key=lambda row: (-row["p_title"], -row["points_expected"], row["team"]["name"] if row["team"] else ""))
    dates = {int(item.match_id): item.date for item in mine.itertuples()}
    status = {int(item.match_id): item.status for item in mine.itertuples()}
    calendar = {int(item.match_id): normalize_calendar_status(item.status, item.home_score, item.away_score) for item in mine.itertuples()}  # el del partido de verdad, no el de la simulación
    remaining = []
    for fixture, (win, draw, lose) in zip(state.fixtures, result.fixture_probabilities):
        score = fixed.get(fixture.match_id)
        remaining.append(
            {
                "match_id": fixture.match_id, "round": fixture.round_number, "date": _iso(dates.get(fixture.match_id)), "status": _py(status.get(fixture.match_id)),
                "calendar_status": calendar.get(fixture.match_id, "pending"),
                "home": _ref(release, fixture.home_id), "away": _ref(release, fixture.away_id), "p_home": round(win, 4), "p_draw": round(draw, 4), "p_away": round(lose, 4),
                "real": {"home": fixture.real[0], "away": fixture.real[1]} if fixture.real else None,
                "fixed": {"home": score[0], "away": score[1], "source": "hipotesis" if fixture.match_id in applied else "real"} if score else None,
            }
        )
    return {
        "release_id": release.release_id, "season": season, "tournament": tournament, "round": cut,
        "rounds": {"last": last_round, "default": default_round}, "complete": complete, "real": real,
        "model": {"k": params.k, "home": params.home, "altitude": params.altitude, "draw_max": params.draw_max, "sigma": sigma, "n_sim": n_sim},
        "teams": teams, "remaining": remaining, "hypotheses": len(applied), "fixed": len(fixed), "ignored": ignored,
    }


def parse_leg_picks(text: str | None) -> dict[tuple[str, int], tuple[int, int]]:
    """``"semi1.2:1-0,final.1:0-0"`` -> {(llave, partido): (goles local, goles visita)}. Un marcador mal escrito o un partido repetido es un error."""
    result: dict[tuple[str, int], tuple[int, int]] = {}
    for token in (text or "").split(","):
        token = token.strip()
        if not token:
            continue
        match = re.fullmatch(r"([a-z]+[0-9]?)\.([12]):(\d{1,2})-(\d{1,2})", token)
        if match is None:
            raise Invalid(f"hipótesis mal escrita: «{token}» (se espera llave.partido:goles-goles, por ejemplo semi1.2:1-0)")
        key, home, away = (match.group(1), int(match.group(2))), int(match.group(3)), int(match.group(4))
        if max(home, away) > MAX_GOALS:
            raise Invalid(f"un marcador de más de {MAX_GOALS} goles no es una hipótesis razonable: «{token}»")
        if key in result:
            raise Invalid(f"el partido {match.group(2)} de la llave {match.group(1)} tiene dos hipótesis")
        result[key] = (home, away)
    return result


def _home_altitudes(release: Release) -> dict[int, float]:
    """Sede habitual de cada equipo (metros): la mediana de la altitud de sus partidos de local, como en el torneo."""
    frame = release.q("SELECT m.home_id AS team_id, v.altitud_msnm AS metres FROM matches m JOIN venues v ON v.estadio = m.estadio AND v.ciudad = m.ciudad WHERE v.altitud_msnm IS NOT NULL")
    return {int(team): float(value) for team, value in frame.groupby("team_id")["metres"].median().items()}


def final_stage(release: Release, season: int, picks_text: str | None, n_sim: int, upcoming: Any = None) -> dict[str, Any]:
    """Las llaves de fin de año de una temporada: quién clasificó y por qué, cada llave con sus partidos (los de los datos y los que faltan) y la probabilidad de cada equipo
    de llegar a la final y de ser campeón, con ``final_simulation``. ``picks_text`` (``llave.partido:goles-goles``) fija el marcador de un partido; con la temporada terminada
    (o con partidos fijados) la respuesta es un hecho y no una estimación. Si los dos torneos no han terminado todavía, no hay llaves que mostrar."""
    picks = parse_leg_picks(picks_text)
    if not SIMULATION_RANGE[0] <= n_sim <= SIMULATION_RANGE[1]:
        raise Invalid(f"n debe estar entre {SIMULATION_RANGE[0]} y {SIMULATION_RANGE[1]} simulaciones")
    frame = _scenario_matches(release)
    mine = frame[frame["season"] == season]
    if mine.empty:
        raise NotFound(f"no hay partidos de {season}")
    rules = rules_for(season)
    base = {"release_id": release.release_id, "season": season, "rules": {"winner_top": rules.winner_top, "runner_up_playoff": rules.runner_up_playoff, "note": rules.note}}
    finished = {name: bool((group["home_score"].notna() & group["away_score"].notna()).all()) for name, group in mine.groupby("tour")}
    if not (finished.get("Apertura") and finished.get("Clausura")):
        return {**base, "status": "pending", "finished": finished, "ties": [], "teams": [], "qualified": []}

    table = release.q(
        "SELECT tournament, team_id, pos, pts FROM standings WHERE season = ? AND ((tournament = 'Acumulada' AND round_number = 0) OR (tournament <> 'Acumulada' AND round_number = "
        "(SELECT max(round_number) FROM standings x WHERE x.season = standings.season AND x.tournament = standings.tournament))) ORDER BY tournament, pos",
        [season],
    )
    winners = {name: int(table[(table["tournament"] == name) & (table["pos"] == 1)]["team_id"].iloc[0]) for name in ("Apertura", "Clausura")}
    aggregate = table[table["tournament"] == "Acumulada"]
    order = [int(team) for team in aggregate["team_id"]]
    rank = {team: place + 1 for place, team in enumerate(order)}
    points = {int(row.team_id): int(row.pts) for row in aggregate.itertuples()}
    try:
        plan = plan_final_stage(season, winners["Apertura"], winners["Clausura"], order)
    except ValueError as exc:
        return {**base, "status": "no_rule", "detail": str(exc), "ties": [], "teams": [], "qualified": []}

    legs_by_pair: dict[frozenset[int], list[RealLeg]] = {}
    played = release.q("SELECT match_id, home_id, away_id, home_score, away_score, pens_home, pens_away, status, date FROM final_matches WHERE season = ? ORDER BY date, match_id", [season])
    for row in records(played):
        legs_by_pair.setdefault(frozenset({int(row["home_id"]), int(row["away_id"])}), []).append(
            RealLeg(int(row["match_id"]), int(row["home_id"]), int(row["away_id"]), _int(row["home_score"]), _int(row["away_score"]), _int(row["pens_home"]), _int(row["pens_away"]), _iso(row["date"]), _py(row["status"]))
        )
    params, sigma = _elo_settings(release)
    last_round = int(mine[mine["tour"] == "Clausura"]["round_number"].max())
    state = tournament_state(frame, params, season, "Clausura", last_round)
    ratings = {team: float(rating) for team, rating in zip(state.teams, state.ratings)}
    altitudes = _home_altitudes(release)
    result = simulate_final_stage(plan, rank, ratings, altitudes, params, sigma, legs_by_pair, picks, n_sim=n_sim)
    # Lo que decía el modelo antes de cada partido jugado y antes del primero: mismos ratings (los del final del Clausura, que no ven las llaves), sin las hipótesis.
    before = simulate_before_each_match(plan, rank, ratings, altitudes, params, sigma, legs_by_pair, n_sim=n_sim)

    seen = {frozenset({tie.team_a, tie.team_b}) for tie in result.ties if tie.team_a is not None and tie.team_b is not None}
    unassigned = sorted(leg.match_id for pair, legs in legs_by_pair.items() if pair not in seen for leg in legs)
    stage_of = {tie.spec.tie_id: tie.spec.stage for tie in result.ties}

    def team_ref(team_id: int | None) -> dict[str, Any] | None:
        return _ref(release, team_id) if team_id is not None else None

    def slot_text(slot: Any) -> str | None:
        return f"Ganador de la {stage_of[slot.winner_of].lower()}" if slot.winner_of else None

    def shares(probabilities: dict[int, float]) -> list[dict[str, Any]]:
        return [{"team": team_ref(team), "p": round(p, 4)} for team, p in sorted(probabilities.items(), key=lambda item: -item[1])]

    def advance_before(leg: Any) -> list[dict[str, Any]]:  # solo lo jugado de verdad tiene un «antes»; una hipótesis no
        return shares(before.advance[leg.match_id]) if leg.source == "real" and leg.match_id in before.advance else []

    ties = []
    for tie in result.ties:
        legs_before = [advance_before(leg) for leg in tie.legs]
        ties.append(
            {
                "id": tie.spec.tie_id, "stage": tie.spec.stage, "purpose": tie.spec.purpose,
                "a": team_ref(tie.team_a), "b": team_ref(tie.team_b), "a_from": slot_text(tie.spec.a), "b_from": slot_text(tie.spec.b),
                "legs": [
                    {
                        "number": leg.number, "match_id": leg.match_id, "date": leg.date, "status": leg.status, "home": team_ref(leg.home), "away": team_ref(leg.away),
                        "score": {"home": leg.score[0], "away": leg.score[1]} if leg.score else None, "pens": {"home": leg.pens[0], "away": leg.pens[1]} if leg.pens else None,
                        "source": leg.source, "pickable": leg.pickable,
                        "odds": {"p_home": round(leg.odds[0], 4), "p_draw": round(leg.odds[1], 4), "p_away": round(leg.odds[2], 4)} if leg.odds else None,  # en lo jugado, el 1X2 previo
                        "advance_before": legs_before[index],
                    }
                    for index, leg in enumerate(tie.legs)
                ],
                "winner": team_ref(tie.winner), "reason": tie.reason,
                "advance": shares(tie.advance),
                "advance_before_tie": legs_before[0] if legs_before else [],  # antes de la ida: se conserva aunque la llave ya esté decidida
            }
        )
    if upcoming is not None:   # fecha y hora de lo que aún no se juega (partidos programados de SofaScore, fuera del release)
        schedule_legs(ties, upcoming, "liga-1", season)
    listed = [team for team, _ in plan.qualified]
    teams = [
        {
            "team": team_ref(team), "reason": reason, "rank": rank.get(team), "points": points.get(team), "p_final": round(result.finalist.get(team, 0.0), 4),
            "p_champion": round(result.champion.get(team, 0.0), 4), "p_runner_up": round(result.runner_up.get(team, 0.0), 4),
            "p_final_before": round(before.start.finalist.get(team, 0.0), 4), "p_champion_before": round(before.start.champion.get(team, 0.0), 4),  # antes del primer partido jugado
        }
        for team, reason in plan.qualified
    ]
    if plan.outcome == "same_winner":  # los que juegan la llave por el subcampeonato no «clasificaron» a la final del título
        extra = sorted({team for tie in result.ties for team in tie.reach if team not in listed}, key=lambda team: rank.get(team, 99))
        teams += [
            {"team": team_ref(team), "reason": f"{rank.get(team)}.º de la acumulada", "rank": rank.get(team), "points": points.get(team), "p_final": 0.0, "p_champion": 0.0, "p_runner_up": round(result.runner_up.get(team, 0.0), 4),
             "p_final_before": 0.0, "p_champion_before": 0.0}
            for team in extra
        ]
    teams.sort(key=lambda row: (-row["p_champion"], -row["p_runner_up"], row["rank"] or 99))
    decided = [tie for tie in result.ties if tie.winner is not None]
    started = any(leg.score is not None for tie in result.ties for leg in tie.legs)
    state_name = "not_started" if not started and result.ties else "complete" if len(decided) == len(result.ties) else "in_progress"
    champion = next((team for team, p in result.champion.items() if p >= 0.9999), None)
    return {
        **base, "status": "ok", "state": state_name, "outcome": plan.outcome, "finished": finished,
        "winners": {"Apertura": team_ref(winners["Apertura"]), "Clausura": team_ref(winners["Clausura"])},
        "aggregate": [{"team": team_ref(team), "pos": rank[team], "pts": points[team]} for team in order[:6]],
        "qualified": [{"team": team_ref(team), "reason": reason, "rank": rank.get(team), "points": points.get(team)} for team, reason in plan.qualified],
        "champion": team_ref(champion), "ties": ties, "teams": teams,
        "model": {"k": params.k, "home": params.home, "altitude": params.altitude, "draw_max": params.draw_max, "sigma": sigma, "n_sim": n_sim},
        "picks": len(picks) - len(result.ignored), "ignored": [{"tie": key, "leg": number} for key, number in result.ignored], "unassigned": unassigned,
    }


def _title_schedule(release: Release, season: int) -> dict[str, dict[str, list[dict[str, Any]]]]:
    """Los partidos de cada equipo en el Apertura y en el Clausura, por fecha: es lo que permite decir cuál era su siguiente partido en cualquier corte del gráfico.
    El marcador (desde el punto de vista del equipo) solo viene si el partido se jugó y no está anulado. ``effective_round`` es la fecha en que el partido cuenta en la
    curva (``scenario.effective_rounds``: la suya o, si es aplazado, la jornada más cercana a la que se jugó; un anulado, la suya)."""
    from gronestats.analysis.scenario import effective_rounds

    frame = release.q(
        "SELECT match_id, tournament, round_number, date, status, home_id, away_id, home_score, away_score FROM matches "
        "WHERE season = ? AND tournament IN ('Apertura', 'Clausura') ORDER BY tournament, round_number, date, match_id",
        [season],
    )
    scenario = _scenario_matches(release)
    effective: dict[int, int | None] = {}
    for tour in ("Apertura", "Clausura"):
        if not scenario[(scenario["season"] == season) & (scenario["tour"] == tour)].empty:
            effective.update(effective_rounds(scenario, season, tour))
    names: dict[int, str | None] = {}

    def name(team_id: int) -> str | None:
        if team_id not in names:
            names[team_id] = (release.team(team_id) or {}).get("name")
        return names[team_id]

    schedule: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for row in records(frame):
        counted = row["home_score"] is not None and row["away_score"] is not None and str(row.get("status") or "").lower() != "annulled"
        for mine, other, scored, conceded, home in (("home_id", "away_id", "home_score", "away_score", True), ("away_id", "home_id", "away_score", "home_score", False)):
            team_id = _int(row[mine])
            if team_id is None or _int(row[other]) is None:
                continue
            schedule.setdefault(str(row["tournament"]), {}).setdefault(str(team_id), []).append({
                "match_id": int(row["match_id"]), "round": _int(row["round_number"]), "date": _iso(row["date"]), "rival": name(int(row[other])), "home": home,
                "goals_for": int(row[scored]) if counted else None, "goals_against": int(row[conceded]) if counted else None, "status": row.get("status"),
                "calendar_status": normalize_calendar_status(row.get("status"), row["home_score"], row["away_score"]),
                "effective_round": effective.get(int(row["match_id"]), _int(row["round_number"])),
            })
    return schedule


def title_odds_series(release: Release, season: int) -> dict[str, Any]:
    """Probabilidad de campeonar fecha a fecha de cada equipo en el Apertura, el Clausura y la acumulada (tabla ``title_odds``): por torneo, las fechas y, por equipo, la
    probabilidad y los puntos en cada una (por fecha efectiva: un aplazado suma en la jornada más cercana a la que se jugó). En la acumulada las fechas del Apertura van
    primero y ``split`` es la última de ellas. ``complete`` dice si la serie llega al final. ``pending`` (por equipo, alineado con ``rounds``) son sus partidos pendientes en
    cada punto (``scenario.title_pending``): la web los marca con «*». ``schedule`` trae los partidos de cada equipo por torneo (Apertura y Clausura), con su fecha
    efectiva, para mostrar el siguiente partido en cada punto."""
    from gronestats.analysis.scenario import title_pending

    rows = release.q("SELECT tournament, round, team_id, p_title, points FROM title_odds WHERE season = ? ORDER BY tournament, round, team_id", [season])
    if rows.empty:
        raise NotFound(f"no hay probabilidades de campeonar de {season}")
    totals = {str(item.tournament): int(item.last) for item in release.q("SELECT tournament, MAX(round_number) AS last FROM matches WHERE season = ? GROUP BY 1", [season]).itertuples()}
    totals["Acumulada"] = totals.get("Apertura", 0) + totals.get("Clausura", 0)
    frame = _scenario_matches(release)
    finished = {name: bool((group["home_score"].notna() & group["away_score"].notna()).all()) for name, group in frame[frame["season"] == season].groupby("tour")}
    finished["Acumulada"] = finished.get("Apertura", False) and finished.get("Clausura", False)
    pending = release.memo(("title_pending", season), lambda: title_pending(frame, season)) if not frame[frame["season"] == season].empty else {}  # lo caro (~1 s por temporada) solo depende del release
    tournaments = []
    for name in TOURNAMENT_ORDER:
        part = rows[rows["tournament"] == name]
        if part.empty:
            continue
        rounds = sorted(int(value) for value in part["round"].unique())
        teams = []
        for team_id, group in part.groupby("team_id"):
            group = group.sort_values("round")
            if len(group) != len(rounds):  # un equipo que no estuvo en todas las fechas (retirado o llegado después) no tiene serie completa
                continue
            team = _ref(release, team_id) or {}
            owed = pending.get(name, [])
            teams.append({"team": {key: team.get(key) for key in ("team_id", "name", "color", "crest")}, "p": [round(float(value), 4) for value in group["p_title"]], "points": [int(value) for value in group["points"]],
                          "pending": [owed[number].get(int(team_id), 0) if number < len(owed) else 0 for number in rounds]})
        teams.sort(key=lambda row: (-row["p"][-1], -row["points"][-1], row["team"]["name"] or ""))
        tournaments.append({"tournament": name, "rounds": rounds, "last_round": totals.get(name), "complete": finished.get(name, False), "split": totals.get("Apertura") if name == "Acumulada" else None, "teams": teams})
    return {"release_id": release.release_id, "season": season, "tournaments": tournaments, "schedule": _title_schedule(release, season)}


CLUB_RECENCY_SQL = "season * 10 + (10 - CAST(right(liga, 1) AS INTEGER))"  # más reciente primero y, en la misma temporada, la liga de mayor categoría; es única por club porque la llave es (liga, season, club_id)
CLUB_LATEST_SQL = (  # un club, un nombre: el más reciente que exista (nunca depende del orden de las filas)
    f"SELECT club_id, arg_max(name, {CLUB_RECENCY_SQL}) FILTER (WHERE name IS NOT NULL AND name <> '') AS name, "
    f"arg_max(club_key, {CLUB_RECENCY_SQL}) FILTER (WHERE club_key IS NOT NULL) AS club_key, max(CAST(team_id AS BIGINT)) AS team_id FROM club_seasons GROUP BY club_id"
)


def _whole_numbers(frame: pd.DataFrame, *columns: str) -> pd.DataFrame:
    """DuckDB entrega un BIGINT con nulos como decimal (``3.0``): con tipo entero que admite nulos sale ``3`` o ``null``."""
    return frame.astype({column: "Int64" for column in columns})


def movements(release: Release, liga: str, season: int) -> dict[str, Any]:
    """Los movimientos que tocan una liga y temporada, en los grupos de ``MOVEMENT_GROUPS`` (salen al terminar esa temporada, llegan para ella o se van con el torneo en marcha).
    ``fecha`` y ``partidos_afectados`` van como ``null`` cuando el CSV los dejó vacíos. Dentro de cada grupo: por fecha (sin fecha al final), luego por nombre y luego por id y tipo.
    ``name`` y ``club_key`` son los de la fila de ``club_seasons`` de la liga y la temporada DE LA PÁGINA (un club renombrado se llama y se enlaza como se llamaba entonces). Si el club no tiene
    esa fila, ``name`` es el más reciente que se le conozca, el de ``club_registry`` (un club sin ningún partido en los datos) o su ``club_id``, y ``club_key`` es ``null``: la web no enlaza
    a una ficha que no existe. El escudo de un club sin ``team_id`` es el del ``crest_id`` del registro, si lo tiene."""
    if liga not in LIGAS:
        raise Invalid(f"liga desconocida: {liga}; disponibles: {', '.join(LIGAS)}")
    shown = "COALESCE(NULLIF(cs.name, ''), n.name, NULLIF(CAST(reg.nombre AS VARCHAR), ''), CAST(mv.club_id AS VARCHAR))"
    frame = release.q(
        "SELECT mv.club_id, mv.liga, mv.season, mv.tipo, mv.momento, NULLIF(mv.fecha, '') AS fecha, mv.desde_liga, mv.hacia_liga, mv.motivo, NULLIF(mv.partidos_afectados, '') AS partidos_afectados, mv.confianza, "
        f"{shown} AS name, cs.club_key AS club_key, n.club_key AS latest_key, CAST(n.team_id AS BIGINT) AS team_id, TRY_CAST(NULLIF(CAST(reg.crest_id AS VARCHAR), '') AS BIGINT) AS registry_crest FROM club_movements mv "
        "LEFT JOIN club_seasons cs ON cs.club_id = mv.club_id AND cs.liga = ? AND cs.season = ? "
        f"LEFT JOIN ({CLUB_LATEST_SQL}) n ON n.club_id = mv.club_id "
        "LEFT JOIN club_registry reg ON CAST(reg.club_id AS VARCHAR) = CAST(mv.club_id AS VARCHAR) "
        "WHERE (mv.liga = ? AND mv.season = ?) OR (mv.hacia_liga = ? AND mv.season IN (?, ?)) "
        f"ORDER BY NULLIF(mv.fecha, '') NULLS LAST, {shown}, mv.club_id, mv.tipo",
        [liga, season, liga, season, liga, season - 1, season],
    )
    groups: dict[str, list[dict[str, Any]]] = {key: [] for key in MOVEMENT_GROUPS}
    for row in records(_whole_numbers(frame, "team_id", "registry_crest")):
        key = movement_group(row["tipo"], row["liga"], row["season"], row["hacia_liga"], liga, season, row["momento"], row["desde_liga"])
        registry_crest = row.pop("registry_crest")  # solo ayuda a resolver el escudo: no es parte de la respuesta
        if key is not None:
            # el escudo y el color del club, para que la web no adivine rutas ni extensiones: el escudo vale para cualquier liga; el color solo existe en los equipos de Liga 1
            row["crest"] = release.crest(row["team_id"] if row["team_id"] is not None else registry_crest)
            row["color"] = (release.team(row["team_id"]) or {}).get("color")
            groups[key].append(row)
    return {"release_id": release.release_id, "liga": liga, "season": season, "count": sum(len(items) for items in groups.values()), "groups": groups}


def preseason(release: Release, liga: str, season: int) -> dict[str, Any]:
    """La simulación de pretemporada del primer torneo de ``liga`` y ``season`` (tablas opcionales ``preseason_forecast`` y ``preseason_positions``; ``analysis/preseason.py``).
    ``clubs`` va de mejor a peor puesto esperado: escudo, color, de qué liga sale su fuerza (``source``), si su plaza está en disputa, puntos esperados con su rango del 10 al 90 %,
    puesto esperado, probabilidad de terminar primero, en la mitad de arriba y en la de abajo, y ``positions`` (la de cada puesto, del 1.º al último). ``disputed_out`` son los
    clubes con la plaza en disputa que no se simulan. ``params``, ``backtest`` (la retroprueba frente a las referencias ingenuas), ``dispute_sensitivity`` (cuánto cambia la tabla si las plazas en disputa se resuelven al
    revés) y ``sigma_note`` salen del manifiesto. ``NotFound`` si el release
    no trae la simulación (uno anterior a la 1.26.0, o construido sin ella) o no la tiene para esa liga y temporada: la web entonces no muestra la sección."""
    if liga not in LIGAS:
        raise Invalid(f"liga desconocida: {liga}; disponibles: {', '.join(LIGAS)}")
    if "preseason_forecast" not in release.optional:
        raise NotFound("este release no trae la simulación de pretemporada")
    shown = "COALESCE(NULLIF(CAST(f.name AS VARCHAR), ''), n.name, NULLIF(CAST(reg.nombre AS VARCHAR), ''), f.club_id)"
    frame = release.q(
        f"SELECT f.*, {shown} AS shown, TRY_CAST(NULLIF(CAST(reg.crest_id AS VARCHAR), '') AS BIGINT) AS registry_crest FROM preseason_forecast f "
        f"LEFT JOIN ({CLUB_LATEST_SQL}) n ON n.club_id = f.club_id LEFT JOIN club_registry reg ON CAST(reg.club_id AS VARCHAR) = f.club_id "
        "WHERE f.liga = ? AND f.season = ? ORDER BY f.position_mean, f.club_id",
        [liga, season],
    )
    if frame.empty:
        raise NotFound(f"no hay simulación de pretemporada de {liga} {season}")
    places = release.q("SELECT club_id, position, probability FROM preseason_positions WHERE liga = ? AND season = ? ORDER BY club_id, position", [liga, season])
    by_club = {club: [round(float(value), 4) for value in group["probability"]] for club, group in places.groupby("club_id")}
    clubs = []
    for row in records(_whole_numbers(frame, "team_id", "registry_crest")):
        clubs.append(
            {
                "club_id": row["club_id"], "team_id": row["team_id"], "name": row["shown"], "crest": release.crest(row["team_id"] if row["team_id"] is not None else row["registry_crest"]),
                "color": (release.team(row["team_id"]) or {}).get("color"), "source": row["source"], "in_dispute": bool(row["in_dispute"]),
                **{key: round(float(row[key]), 2) for key in ("points_mean", "points_low", "points_high", "position_mean")},
                **{key: round(float(row[key]), 4) for key in ("p_first", "p_top_half", "p_bottom_half")}, "positions": by_club.get(row["club_id"], []),
            }
        )
    first = frame.iloc[0]
    info = release.manifest.get("preseason") or {}
    info = info if info.get("liga") == liga and info.get("season") == season else {}  # el manifiesto describe una sola simulación
    simulated = set(frame["club_id"])
    out = [club for club in info.get("suspended", []) if club not in simulated]
    names = release.q(f"SELECT n.club_id, COALESCE(n.name, NULLIF(CAST(reg.nombre AS VARCHAR), ''), n.club_id) AS name FROM ({CLUB_LATEST_SQL}) n LEFT JOIN club_registry reg ON CAST(reg.club_id AS VARCHAR) = n.club_id") if out else pd.DataFrame(columns=["club_id", "name"])
    known = dict(zip(names["club_id"], names["name"]))
    return {
        "release_id": release.release_id, "liga": liga, "season": season, "tournament": str(first["tournament"]), "n_clubs": int(first["n_clubs"]), "n_sim": int(first["n_sim"]),
        "format": str(first["format"]), "model_version": str(first["model_version"]), "params": info.get("params"), "backtest": info.get("backtest"),
        "dispute_sensitivity": info.get("dispute_sensitivity"), "sigma_note": info.get("sigma_note"),
        "disputed_out": [{"club_id": club, "name": known.get(club, club)} for club in out], "clubs": clubs,
    }


def club_trajectory(release: Release, club_id: str) -> dict[str, Any]:
    """Los años de un club en cada liga y los movimientos entre ellos. ``name`` es el nombre más reciente que se le conozca (cada año conserva el suyo, también si es ``null``) o, si no tiene ninguno, el ``club_id``.
    Acepta el ``club_id`` o, si ningún club tiene ese id, un ``club_key`` (la ficha de Liga 2 y 3 conoce la clave, no el id que unifica ``club_identidad.csv``): se usa el menor ``club_id`` con esa clave.
    Un club de ``club_registry`` sin ninguna fila en ``club_seasons`` (aún sin partidos en los datos) tiene trayectoria sin temporadas, con su nombre del registro y sus movimientos."""
    query = "SELECT liga, season, club_id, club_key, CAST(team_id AS BIGINT) AS team_id, name, n_matches, first_date, last_date FROM club_seasons WHERE club_id = ? ORDER BY season, liga"
    seasons = release.q(query, [club_id])
    registered: str | None = None
    if seasons.empty:
        by_key = release.q("SELECT min(club_id) AS club_id FROM club_seasons WHERE CAST(club_key AS VARCHAR) = ?", [club_id])
        if not by_key.empty and pd.notna(by_key.iloc[0]["club_id"]):
            club_id = str(by_key.iloc[0]["club_id"])
            seasons = release.q(query, [club_id])
        else:
            registry = release.q("SELECT NULLIF(CAST(nombre AS VARCHAR), '') AS nombre FROM club_registry WHERE CAST(club_id AS VARCHAR) = ?", [club_id])
            if registry.empty:
                raise NotFound(f"no existe el club {club_id}")
            registered = registry.iloc[0]["nombre"] if pd.notna(registry.iloc[0]["nombre"]) else club_id
    moves = release.q(
        "SELECT liga, season, tipo, momento, NULLIF(fecha, '') AS fecha, desde_liga, hacia_liga, motivo, NULLIF(partidos_afectados, '') AS partidos_afectados FROM club_movements WHERE club_id = ? "
        "ORDER BY season, CASE momento WHEN 'antes_del_torneo' THEN 0 WHEN 'a_mitad_de_torneo' THEN 1 ELSE 2 END, NULLIF(fecha, '') NULLS LAST, tipo", [club_id],
    )
    named = seasons[seasons["name"].notna() & (seasons["name"] != "")]
    latest = named[named["season"] == named["season"].max()].sort_values(["liga", "name"]) if len(named) else named  # misma regla que ``CLUB_LATEST_SQL``
    name = str(latest.iloc[0]["name"]) if len(latest) else registered or club_id
    return {"release_id": release.release_id, "club_id": club_id, "name": name, "seasons": records(_whole_numbers(seasons, "team_id")), "movements": records(moves)}
