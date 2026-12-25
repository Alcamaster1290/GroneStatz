"""Constructor del release de servicio entre temporadas.

Junta los bundles publicados de cada temporada (``<temporada>/dashboard/current``) con las salidas de análisis ya generadas
(xG, importancia, probabilidad de título, formaciones) y las tablas de referencia, y escribe ``releases/<id>/`` con un
``manifest.json``. Después copia el release a ``current/``. No recalcula análisis: eso es la fase ``build-analytics`` del plan siguiente.

    py -3.11 -m gronestats.web_bundle.build --out "gronestats/data/Liga 1 Peru/web"
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
import re
import shutil
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Iterable

import pandas as pd

from gronestats.analysis.club_movements import (
    build_club_seasons, empty_movements_table, empty_registry, load_identity, load_movements, load_registry, public_movements, public_registry, validate_movements,
)
from gronestats.analysis.match_status import is_annulled, is_official_award
from gronestats.analysis.player_scouting import build_player_season, compute_percentiles, compute_similarity
from gronestats.analysis.match_forecast import build_title_tables as build_title_tables_for_season
from gronestats.analysis import preseason
from gronestats.analysis.nationality import ESTIMATE_NOTE as NATIONALITY_NOTE, nationality_coverage, nationality_errors, nationality_table
from gronestats.analysis.scenario import elo_settings, sanctions_from_table, scenario_frame, title_odds
from gronestats.analysis.standings import ADJUSTMENTS_FILE, load_adjustments, season_tables, tournament_table
from gronestats.analysis.incident_stints import effective_minute, from_incidents, team_incidents
from gronestats.analysis.stints import reconcile, repair
from gronestats.scrapers.dechalaca.mapping import bundle_aliases, load_aliases, match_to_bundle, norm_team
from gronestats.analysis.coach_matches import coach_matches_table, coaches_table
from gronestats.analysis.goalkeepers import goalkeeper_season_table
from gronestats.analysis.stretches import league_stretches
from gronestats.analysis.lines import build_lines, line_summary, permutation_pvalues
from gronestats.analysis.season_level import season_levels
from gronestats.analysis.team_tables import team_match_table, team_season_table
from gronestats.analysis.team_metrics import ALWAYS_ZERO, BY_KEY, DETAIL_KEY, MIN_PRESENCE, OWN_XG_KEY, SOURCE_KEYS
from gronestats.analysis.teammates import heat_grids, pair_pieces, pair_table, team_results, xg_difference
from gronestats.analysis.title_race import parse_match_dates, tournament_of
from gronestats.web_bundle.match_notes import NOTES_FILE, attach_liga1_notes, load_match_notes
from gronestats.web_bundle.player_rows import load_country_rows, load_player_rows
from gronestats.web_bundle.schema import SCHEMA_VERSION, TABLES, TOURNAMENTS
from gronestats.web_bundle.validate import validate_bundle
from gronestats.web_bundle.venue_fixes import apply_corrections, load_corrections

VENUE_CORRECTIONS_FILE = "correcciones_sede.csv"  # en la carpeta de referencia, junto a la altitud de las sedes
STINT_ALIASES_FILE = "dechalaca_alias_equipos.csv"  # cómo escribe DeChalaca a cada club; en la carpeta de referencia
REGISTRY_FILE = "clubes_registro.csv"  # clubes sin plantilla (recién llegados de la Copa Perú); junto a movimientos_clubes.csv
STINTS_REPORT_FILE = "stints_pendientes.csv"  # lo que no cruzó al emparejar las fichas con el bundle: junto al release, nunca se adivina
NOTES_REPORT_FILE = "resultados_sin_motivo.csv"  # anulados, adjudicados y 3-0 administrativos sin fila en partidos_motivos.csv: junto al release; informan, no detienen la publicación
DEFAULT_SEASONS = (2022, 2023, 2024, 2025, 2026)
KEEP_RELEASES_IN_LOG = 5
INT_COLUMNS = {"season", "round_number", "match_id", "home_id", "away_id", "home_score", "away_score", "team_id", "opp_id", "player_id", "neighbor_id", "shot_id", "minute", "k", "round", "pens_home", "pens_away", "mate_id", "n_with", "n_one", "starts_together", "n_matches", "field_home_score", "field_away_score", "official_home_score", "official_away_score"}
DECIMAL_COLUMNS = {("match_momentum", "minute")}  # el minuto del impulso es decimal (45,5 y 90,5 son los descuentos), no un entero como en los tiros


def _season_table(data_dir: Path, season: int, name: str, columns: list[str] | None = None) -> pd.DataFrame:
    path = data_dir / str(season) / "dashboard" / "current" / f"{name}.parquet"
    return pd.read_parquet(path, columns=columns) if path.exists() else pd.DataFrame(columns=columns or [])


def _ids(frame: pd.DataFrame, column: str) -> set[int]:
    if column not in frame.columns or frame.empty:
        return set()
    return {int(value) for value in pd.to_numeric(frame[column], errors="coerce").dropna()}


def _typed(frame: pd.DataFrame, name: str) -> pd.DataFrame:
    """Columnas en el orden del esquema y los ids como enteros que admiten nulos."""
    frame = frame[list(TABLES[name].columns)].copy()
    for column in frame.columns:
        if column in INT_COLUMNS and (name, column) not in DECIMAL_COLUMNS:
            frame[column] = pd.to_numeric(frame[column], errors="coerce").astype("Int64")
    return frame.reset_index(drop=True)


def build_matches(data_dir: Path, seasons: Iterable[int]) -> pd.DataFrame:
    frames = []
    for season in seasons:
        matches = _season_table(data_dir, season, "matches")
        if matches.empty:
            continue
        matches = matches.assign(season=season)
        matches["tournament"] = matches["tournament"].map(tournament_of)  # la final, los playoffs y la promoción no son torneos cortos
        matches = matches.dropna(subset=["tournament"])
        matches["date"] = parse_match_dates(matches["fecha"])
        if "status" not in matches.columns:
            matches["status"] = pd.NA
        matches["result_note"] = pd.NA  # el motivo y la fuente del resultado administrativo: lo llena build_web_bundle con partidos_motivos.csv
        for column in ("field_home_score", "field_away_score", "official_home_score", "official_away_score"):
            matches[column] = pd.NA  # el resultado en mesa (cancha y oficial), nulo salvo en los partidos con fila `cancha`/`oficial` en partidos_motivos.csv
        frames.append(matches)
    result = _typed(pd.concat(frames, ignore_index=True), "matches")
    for column in ("status", "estadio", "ciudad", "arbitro", "result_note"):
        result[column] = result[column].astype("string")
    return result.sort_values(["season", "date", "match_id"]).reset_index(drop=True)


def _regular_score(text: object) -> tuple[int, int] | None:
    """«3 - 3» -> (3, 3); lo que no sea un marcador (nulo, «x») no es nada."""
    match = re.fullmatch(r"\s*(\d+)\s*-\s*(\d+)\s*", str(text)) if text is not None and not pd.isna(text) else None
    return (int(match.group(1)), int(match.group(2))) if match else None


def build_final_matches(data_dir: Path, seasons: Iterable[int]) -> pd.DataFrame:
    """Los partidos «Grand Final» de cada temporada. En la fuente, un partido que se definió por penales trae el marcador con los penales sumados (7-8) y, en
    ``resultado_final``, el del tiempo reglamentario (3 - 3): la diferencia son los penales de cada uno. Sin ``resultado_final`` el marcador se toma tal cual."""
    frames = []
    for season in seasons:
        raw = _season_table(data_dir, season, "matches")
        if raw.empty:
            continue
        names = raw["tournament"].astype(str)
        # hasta 2025 la fuente las llama «Grand Final»; en 2026 «Playoffs» (sin los de ascenso y descenso)
        raw = raw[(names.str.contains("grand final", case=False) | names.str.contains(r"play[- ]?offs?", case=False)) & ~names.str.contains("relegation|promotion", case=False)].copy()
        if raw.empty:
            continue
        raw["season"] = season
        raw["date"] = parse_match_dates(raw["fecha"])
        if "status" not in raw.columns:
            raw["status"] = pd.NA
        regular = raw["resultado_final"].map(_regular_score) if "resultado_final" in raw.columns else pd.Series([None] * len(raw), index=raw.index)
        for column, side, position in (("home_score", "home", 0), ("away_score", "away", 1)):
            total = pd.to_numeric(raw[column], errors="coerce")
            normal = regular.map(lambda pair, position=position: pair[position] if pair else None)
            penalties = total - pd.to_numeric(normal, errors="coerce")
            raw[f"pens_{side}"] = penalties.where(penalties > 0)
            raw[column] = pd.to_numeric(normal, errors="coerce").where(normal.notna(), total)
        both = raw["pens_home"].notna() | raw["pens_away"].notna()  # una tanda tiene siempre los dos lados (4 contra 0 también cuenta)
        raw.loc[both, ["pens_home", "pens_away"]] = raw.loc[both, ["pens_home", "pens_away"]].fillna(0)
        frames.append(raw)
    columns = list(TABLES["final_matches"].columns)
    if not frames:
        return _typed(pd.DataFrame(columns=columns), "final_matches").astype({"status": "string", "estadio": "string", "ciudad": "string"})
    result = _typed(pd.concat(frames, ignore_index=True), "final_matches")
    for column in ("status", "estadio", "ciudad"):
        result[column] = result[column].astype("string")
    return result.sort_values(["season", "date", "match_id"]).reset_index(drop=True)


def with_final_matches(matches: pd.DataFrame, final_matches: pd.DataFrame) -> pd.DataFrame:
    """Los partidos de liga más los de la fase final, con las columnas de ``matches``, para las tablas de detalle por partido (impulso, posiciones, estadísticas de equipo
    y minutos). Lo agregado (tablas de posiciones, probabilidades, cobertura) sigue usando solo ``matches``: una llave no es un torneo corto. Sin torneo en la fuente, «Fase final»."""
    if final_matches.empty:
        return matches
    finals = final_matches[~final_matches["match_id"].isin(matches["match_id"])].assign(  # sin nota ni resultado en mesa: los llena build_web_bundle solo en los partidos de liga
        tournament="Fase final", arbitro=pd.NA, result_note=pd.NA, field_home_score=pd.NA, field_away_score=pd.NA, official_home_score=pd.NA, official_away_score=pd.NA
    )
    finals = _typed(finals, "matches")
    for column in ("status", "estadio", "ciudad", "arbitro", "result_note"):
        finals[column] = finals[column].astype("string")
    return pd.concat([matches, finals], ignore_index=True)


def align_lineup_teams(lineups: pd.DataFrame, matches: pd.DataFrame) -> pd.DataFrame:
    """Pone en cada formación el equipo de su partido según el lado. El endpoint de alineaciones numera los clubes distinto que los partidos (Universitario figura
    como 3227 en 2022-2025 y como 2305 en ``matches``) y con ese id la consulta por equipo no hallaba la formación. Un partido que no está en ``matches`` conserva su id."""
    sides = matches[["season", "match_id", "home_id", "away_id"]].drop_duplicates(["season", "match_id"])
    joined = lineups.merge(sides, on=["season", "match_id"], how="left")
    team = joined["home_id"].where(joined["side"] == "home", joined["away_id"])
    return lineups.assign(team_id=team.where(team.notna(), joined["team_id"]).astype(lineups["team_id"].dtype)).reset_index(drop=True)


def without_orphan_lineups(lineups: pd.DataFrame, matches: pd.DataFrame) -> pd.DataFrame:
    """Quita las formaciones de partidos que el release no publica (p. ej. los play-offs de descenso de 2022): sin su partido no hay cómo alinear el club y traerían el id de la fuente."""
    known = matches[["season", "match_id"]].drop_duplicates().assign(_known=True)
    kept = lineups.merge(known, on=["season", "match_id"], how="left")
    return lineups[kept["_known"].notna().to_numpy()].reset_index(drop=True)


TEAM_COLORS_FILE = ("master_data", "BD Alkagrone 2025.xlsx")  # el Excel base, junto a las carpetas de liga: su hoja «Equipos» asigna el color de cada club
HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")


def _base_excel_colors(colors_file: Path | None) -> dict[int, str]:
    """El color de cada club en la hoja «Equipos» del Excel base, en minúsculas. Un valor que no es ``#rrggbb`` se ignora."""
    if colors_file is None or not colors_file.exists():
        return {}
    sheet = pd.read_excel(colors_file, sheet_name="Equipos", usecols=["ID_Equipo", "Color"])
    colors: dict[int, str] = {}
    for row in sheet.itertuples(index=False):
        if pd.notna(row.ID_Equipo) and isinstance(row.Color, str) and HEX_COLOR.match(row.Color.strip()):
            colors[int(row.ID_Equipo)] = row.Color.strip().lower()
    return colors


def build_teams(data_dir: Path, seasons: Iterable[int], reference_dir: Path, colors_file: Path | None = None) -> pd.DataFrame:
    sources = (("name", "short_name"), ("full_name", "full_name"), ("color", "team_colors"), ("level", "competitiveness_level"), ("stadium", "stadium_name_city"), ("department", "department"), ("region", "region"))
    teams: dict[int, dict] = {}
    for season in sorted(seasons):
        for row in _season_table(data_dir, season, "teams").itertuples(index=False):
            current = teams.setdefault(int(row.team_id), {})
            for target, source in sources:
                value = getattr(row, source, None)
                if value is not None and not pd.isna(value):
                    current[target] = value  # una temporada posterior corrige a la anterior; un nulo no borra un valor
    reference = reference_dir / "nivel_competitividad_faltante.csv"
    if reference.exists():
        for row in pd.read_csv(reference, encoding="utf-8-sig").itertuples():
            teams.setdefault(int(row.team_id), {}).setdefault("level", row.nivel_asignado)  # solo completa: no pisa un nivel que sí trae una temporada
    for team_id, color in _base_excel_colors(colors_file).items():
        if team_id in teams:
            teams[team_id]["color"] = color  # el Excel base manda sobre lo que traiga cada temporada, y no agrega clubes
    rows = [{"team_id": team_id, **{column: values.get(column) for column in TABLES["teams"].columns if column != "team_id"}} for team_id, values in teams.items()]
    for row in rows:
        row["name"] = row["name"] or str(row["team_id"])
    return _typed(pd.DataFrame(rows), "teams").sort_values("team_id").reset_index(drop=True)


def build_players(data_dir: Path, seasons: Iterable[int], images_dir: Path | None) -> pd.DataFrame:
    players: dict[int, dict] = {}
    for season in sorted(seasons):
        for row in _season_table(data_dir, season, "players").itertuples(index=False):
            players[int(row.player_id)] = {"name": row.name, "short_name": row.short_name, "position": row.position, "team_id": row.team_id}
    for season in sorted(seasons):  # jugadores que solo aparecen en un partido (no en la tabla de jugadores)
        seen = _season_table(data_dir, season, "player_match", ["player_id", "name", "team_id", "position"]).drop_duplicates("player_id", keep="last")
        for row in seen.itertuples(index=False):
            players.setdefault(int(row.player_id), {"name": row.name, "short_name": row.name, "position": row.position, "team_id": row.team_id})
    photos = {int(path.stem): path.name for path in images_dir.iterdir() if path.is_file() and path.stem.isdigit()} if images_dir is not None and images_dir.exists() else {}
    rows = [{"player_id": player_id, **values, "photo": photos.get(player_id)} for player_id, values in players.items()]
    return _typed(pd.DataFrame(rows), "players").sort_values("player_id").reset_index(drop=True)


ZERO_WHEN_PLAYED = ("goals", "assists", "saves")


def fill_omitted_zeros(player_match: pd.DataFrame) -> pd.DataFrame:
    """SofaScore omite las estadísticas en cero de quien jugó: ahí un nulo es 0 (los goles suman unos 20 menos que el marcador por
    temporada, los autogoles). Las tarjetas no se rellenan: vienen nulas en todas las filas y eso es un dato ausente, no un cero."""
    result = player_match.copy()
    played = pd.to_numeric(result["minutesplayed"], errors="coerce") > 0
    for column in ZERO_WHEN_PLAYED:
        values = pd.to_numeric(result[column], errors="coerce")
        result[column] = values.where(~(played & values.isna()), 0)
    return result


def _concat_seasons(data_dir: Path, seasons: Iterable[int], name: str, columns: list[str]) -> pd.DataFrame:
    frames = []
    for season in seasons:
        frame = _season_table(data_dir, season, name, columns)
        if not frame.empty:
            frames.append(frame.assign(season=season))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=[*columns, "season"])


def build_standings(matches: pd.DataFrame, adjustments: pd.DataFrame) -> pd.DataFrame:
    """Tabla de cada torneo tras cada fecha (partidos con ronda ≤ N ya jugados) y la acumulada final (``round_number`` 0).

    Los ajustes oficiales (sanciones, adjudicados sin goles) se aplican solo a la última fecha de cada torneo y a la acumulada.
    """
    frames = []
    base = matches.assign(tour=matches["tournament"])
    for season in sorted(int(value) for value in matches["season"].unique()):
        season_matches = base[base["season"] == season]
        for tournament in TOURNAMENTS:
            rounds = sorted(int(value) for value in season_matches.loc[season_matches["tour"] == tournament, "round_number"].dropna().unique())
            for round_number in rounds:
                subset = season_matches[(season_matches["tour"] == tournament) & (season_matches["round_number"] <= round_number)]
                table = tournament_table(subset, adjustments if round_number == rounds[-1] else None, season=season, tournament=tournament)
                frames.append(table.assign(season=season, tournament=tournament, round_number=round_number))
        frames.append(season_tables(season_matches, season, adjustments)["Acumulada"].assign(season=season, tournament="Acumulada", round_number=0))
    return _typed(pd.concat(frames, ignore_index=True), "standings")


def build_venues(reference_dir: Path) -> pd.DataFrame:
    table = pd.read_csv(reference_dir / "altitud_estadios_medida.csv", encoding="utf-8-sig")
    table = table.rename(columns={"ciudad_en_el_maestro": "ciudad", "precision_ubicacion": "precision", "fuente_altitud": "fuente"})
    return table[list(TABLES["venues"].columns)].drop_duplicates(["estadio", "ciudad"]).reset_index(drop=True)


def _file_version(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()[:8]


def build_model_runs(analytics_dir: Path) -> pd.DataFrame:
    rows = []
    xg_metrics = analytics_dir / "xg-prototipo" / "xg_validacion.csv"
    if xg_metrics.exists():
        table = pd.read_csv(xg_metrics)
        seasons = [int(season) for season in table["season"]] if "season" in table.columns else []
        rows.append({"model": "xg", "version": _file_version(xg_metrics), "trained_on": f"dejando una temporada fuera: {seasons}", "params": json.dumps({"l2": 1.0}), "metrics": table.to_json(orient="records")})
    elo = analytics_dir / "title-race" / "parametros_elo.json"
    if elo.exists():
        data = json.loads(elo.read_text(encoding="utf-8"))
        rows.append(
            {"model": "elo", "version": _file_version(elo), "trained_on": f"temporadas {data.get('fit_seasons')}", "params": json.dumps({**data.get("params", {}), "sigma": data.get("sigma"), "n_sim": data.get("n_sim")}),
             "metrics": json.dumps({"perdida_ajuste": data.get("perdida_ajuste"), "fuera_de_muestra": data.get("fuera_de_muestra")}, default=str)}
        )
    return pd.DataFrame(rows, columns=list(TABLES["model_runs"].columns))


LEDGER_MODE = {"detail": "details", "shots": "shotmap", "heatmaps": "heatmaps", "lineups": "lineups", "momentum": "momentum", "team_stats": "team_stats", "average_positions": "average_positions", "incidents": "incidents"}
GAP_STATE = {"vacio": "missing_from_source", "error": "failed", "bloqueado": "blocked"}  # sin registro (o cualquier otro estado): pending


def read_ledger(data_dir: Path, season: int) -> dict[tuple[str, object], str]:
    """Último estado de cada (modo, partido) en el registro de scrapeo de la temporada; vacío si no hay registro."""
    path = data_dir / str(season) / "raw" / "scrape_ledger.jsonl"
    last: dict[tuple[str, object], str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                entry = json.loads(line)
                last[(str(entry.get("mode")), entry.get("match_id"))] = str(entry.get("status"))
    return last


def build_team_cards(data_dir: Path, seasons: Iterable[int], matches: pd.DataFrame) -> pd.DataFrame:
    """Amarillas y rojas por equipo y partido (``Team Stats``, periodo ALL). SofaScore omite las rojas cuando no hubo ninguna, así que
    en un partido con estadísticas de equipo una clave ausente es 0; un partido sin estadísticas de equipo no tiene fila."""
    rows = []
    teams = {int(row.match_id): (int(row.home_id), int(row.away_id)) for row in matches.itertuples()}
    for season in seasons:
        stats = _season_table(data_dir, season, "team_stats", ["MATCH_ID", "KEY", "PERIOD", "HOMEVALUE", "AWAYVALUE"])
        if stats.empty:
            continue
        stats = stats[stats["PERIOD"].astype(str).str.upper() == "ALL"].assign(MATCH_ID=lambda f: pd.to_numeric(f["MATCH_ID"], errors="coerce"))
        by_key = {key: stats[stats["KEY"] == key].drop_duplicates("MATCH_ID").set_index("MATCH_ID") for key in ("yellowCards", "redCards")}

        def value(key: str, match_id: int, side: str) -> int:
            frame = by_key[key]
            if match_id not in frame.index:
                return 0
            number = pd.to_numeric(frame.at[match_id, f"{side}VALUE"], errors="coerce")
            return 0 if pd.isna(number) else int(number)

        for match_id in sorted(int(value) for value in stats["MATCH_ID"].dropna().unique()):
            if match_id not in teams:
                continue
            for side, team_id in zip(("HOME", "AWAY"), teams[match_id]):
                rows.append({"season": season, "match_id": match_id, "team_id": team_id, "yellow": value("yellowCards", match_id, side), "red": value("redCards", match_id, side)})
    return pd.DataFrame(rows, columns=list(TABLES["team_cards"].columns))


TEAM_STAT_KEYS = {
    "ballPossession": "possession", "totalShotsOnGoal": "shots", "shotsOnGoal": "shots_on_target", "totalShotsInsideBox": "shots_inside_box", "cornerKicks": "corners",
    "goalkeeperSaves": "saves", "fouls": "fouls", "passes": "passes", "accuratePasses": "accurate_passes", "totalTackle": "tackles", "interceptionWon": "interceptions", "expectedGoals": "xg_provider",
}


def build_team_match_stats(data_dir: Path, seasons: Iterable[int], matches: pd.DataFrame, shot_events: pd.DataFrame) -> pd.DataFrame:
    """Una fila por equipo y partido con las estadísticas de equipo de SofaScore (periodo ALL) y el xG propio.

    SofaScore repite algunas claves en varios grupos (con el mismo valor): se deja una. Una clave ausente es un dato ausente (nulo), no un cero.
    """
    columns = list(TABLES["team_match_stats"].columns)
    teams = {int(row.match_id): (int(row.home_id), int(row.away_id)) for row in matches.itertuples()}
    own_xg = shot_events.groupby(["season", "match_id", "team_id"])["xg"].sum()
    rows = []
    for season in seasons:
        stats = _season_table(data_dir, season, "team_stats", ["MATCH_ID", "KEY", "PERIOD", "HOMEVALUE", "AWAYVALUE"])
        if stats.empty:
            continue
        stats = stats[(stats["PERIOD"].astype(str).str.upper() == "ALL") & stats["KEY"].isin(TEAM_STAT_KEYS)].copy()
        stats["MATCH_ID"] = pd.to_numeric(stats["MATCH_ID"], errors="coerce")
        stats = stats.dropna(subset=["MATCH_ID"]).drop_duplicates(["MATCH_ID", "KEY"])
        wide = {side: stats.pivot(index="MATCH_ID", columns="KEY", values=f"{side}VALUE").apply(pd.to_numeric, errors="coerce") for side in ("HOME", "AWAY")}
        for match_id in sorted(int(value) for value in stats["MATCH_ID"].unique()):
            if match_id not in teams:
                continue
            for side, team_id in zip(("HOME", "AWAY"), teams[match_id]):
                row: dict = {"season": season, "match_id": match_id, "team_id": team_id}
                for key, column in TEAM_STAT_KEYS.items():
                    row[column] = wide[side].at[match_id, key] if key in wide[side].columns else float("nan")
                row["xg"] = float(own_xg.get((season, match_id, team_id), float("nan")))
                rows.append(row)
    return pd.DataFrame(rows, columns=columns)


def build_team_stat_values(data_dir: Path, seasons: Iterable[int], matches: pd.DataFrame, shot_events: pd.DataFrame) -> pd.DataFrame:
    """Estadísticas de equipo por partido (formato largo) con las reglas de ``analysis.team_metrics``: SofaScore omite los ceros de evento, así que en
    un partido con detalle una clave que la temporada registra y falta vale 0; en uno sin detalle falta el dato. Más el xG propio de cada equipo."""
    columns = list(TABLES["team_stat_values"].columns)
    teams = {int(row.match_id): (int(row.home_id), int(row.away_id)) for row in matches.itertuples()}
    frames = []
    for season in seasons:
        stats = _season_table(data_dir, season, "team_stats", ["MATCH_ID", "KEY", "PERIOD", "HOMEVALUE", "AWAYVALUE", "HOMETOTAL", "AWAYTOTAL"])
        if not stats.empty:
            stats = stats[(stats["PERIOD"].astype(str).str.upper() == "ALL") & stats["KEY"].isin(SOURCE_KEYS)].copy()
            stats["MATCH_ID"] = pd.to_numeric(stats["MATCH_ID"], errors="coerce")
            stats = stats.dropna(subset=["MATCH_ID"]).drop_duplicates(["MATCH_ID", "KEY"])
        if not stats.empty:
            stats["MATCH_ID"] = stats["MATCH_ID"].astype(int)
            detailed = set(stats.loc[stats["KEY"] == DETAIL_KEY, "MATCH_ID"])
            present = {key: set(group["MATCH_ID"]) for key, group in stats.groupby("KEY")}
            for side, index in (("HOME", 0), ("AWAY", 1)):
                wide = stats.pivot(index="MATCH_ID", columns="KEY", values=f"{side}VALUE").apply(pd.to_numeric, errors="coerce")
                totals = stats.pivot(index="MATCH_ID", columns="KEY", values=f"{side}TOTAL").apply(pd.to_numeric, errors="coerce")
                for key in wide.columns:
                    metric = BY_KEY[key]
                    if not metric.omitted_zero:
                        continue
                    if key in ALWAYS_ZERO:
                        rows = wide.index.to_series().notna()
                    elif detailed and (metric.rare or len(present[key] & detailed) / len(detailed) >= MIN_PRESENCE):
                        rows = wide.index.isin(detailed)
                    else:
                        continue  # la temporada no registró esta clave: no hay dato, no un cero
                    wide.loc[rows, key] = wide.loc[rows, key].fillna(0)
                long = wide.reset_index().melt(id_vars="MATCH_ID", var_name="key", value_name="value").dropna(subset=["value"])
                long = long.merge(totals.reset_index().melt(id_vars="MATCH_ID", var_name="key", value_name="total"), on=["MATCH_ID", "key"], how="left")
                long["team_id"] = long["MATCH_ID"].map(lambda match: teams[match][index] if match in teams else float("nan"))
                frames.append(long.dropna(subset=["team_id"]).rename(columns={"MATCH_ID": "match_id"}).assign(season=season))
        own = shot_events[shot_events["season"] == season].groupby(["match_id", "team_id"], as_index=False)["xg"].sum()
        if not own.empty:
            frames.append(own.rename(columns={"xg": "value"}).assign(key=OWN_XG_KEY, total=float("nan"), season=season))
    if not frames:
        return pd.DataFrame(columns=columns)
    return pd.concat(frames, ignore_index=True)[columns]


def build_match_momentum(data_dir: Path, seasons: Iterable[int], matches: pd.DataFrame) -> pd.DataFrame:
    """Impulso por minuto de cada partido del release. Un minuto negativo es un punto inválido del origen (hay uno en 2025) y no se publica;
    si un minuto se repite se promedia, como hace el dashboard de Streamlit."""
    frame = _concat_seasons(data_dir, seasons, "match_momentum", ["match_id", "minute", "value"])
    frame["minute"] = pd.to_numeric(frame["minute"], errors="coerce").round(1)
    frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
    frame = frame[frame["minute"].notna() & frame["value"].notna() & (frame["minute"] >= 0) & frame["match_id"].isin(matches["match_id"])]
    return frame.groupby(["season", "match_id", "minute"], as_index=False)["value"].mean()[list(TABLES["match_momentum"].columns)]


def build_average_positions(data_dir: Path, seasons: Iterable[int], matches: pd.DataFrame) -> pd.DataFrame:
    """Posición media de cada jugador por partido. Sin coordenadas no hay punto que dibujar; si un jugador se repite en un partido, queda la fila con más toques."""
    frame = _concat_seasons(data_dir, seasons, "average_positions", ["match_id", "player_id", "team_id", "shirt_number", "position", "average_x", "average_y", "points_count", "is_starter"])
    for column in ("average_x", "average_y", "points_count", "shirt_number"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame = frame[frame["average_x"].notna() & frame["average_y"].notna() & frame["player_id"].notna() & frame["team_id"].notna() & frame["match_id"].isin(matches["match_id"])]
    frame = frame.sort_values("points_count", ascending=False, na_position="last", kind="mergesort").drop_duplicates(["season", "match_id", "player_id"])
    frame["is_starter"] = frame["is_starter"].astype("boolean")
    return frame.sort_values(["season", "match_id", "team_id", "player_id"]).reset_index(drop=True)


def _dechalaca_tables(data_dir: Path, season: int) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame] | None:
    """Las fichas curadas de DeChalaca de una temporada (partidos, alineaciones y tarjetas), o ``None`` si todavía no se descargaron."""
    folder = data_dir / str(season) / "dechalaca" / "curated"
    if not (folder / "matches.parquet").exists() or not (folder / "lineups.parquet").exists():
        return None
    cards = pd.read_parquet(folder / "cards.parquet") if (folder / "cards.parquet").exists() else pd.DataFrame(columns=["match_uid", "equipo", "jugador", "tipo", "minuto"])
    return pd.read_parquet(folder / "matches.parquet"), pd.read_parquet(folder / "lineups.parquet"), cards


def read_incidents(data_dir: Path, season: int) -> dict[int, list[dict]]:
    """Incidentes de SofaScore de la temporada (``raw/incidents.jsonl``, un registro por partido): ``match_id`` -> incidentes. Si un partido tiene varias líneas vale la última;
    una línea ilegible o sin lista de incidentes se ignora (la cobertura es parcial: el archivo crece mientras se descarga)."""
    path = data_dir / str(season) / "raw" / "incidents.jsonl"
    found: dict[int, list[dict]] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
                match_id, items = int(entry["match_id"]), entry["incidents"]
            except (ValueError, KeyError, TypeError):
                continue
            if isinstance(items, list) and items:
                found[match_id] = [item for item in items if isinstance(item, dict)]
            else:
                found.pop(match_id, None)  # la última línea manda, aunque venga vacía
    return found


def build_match_incidents(data_dir: Path, seasons: Iterable[int], matches: pd.DataFrame) -> pd.DataFrame:
    """Tarjetas, cambios y goles de cada partido con incidentes, en el orden de la fuente (``seq``). ``team_id`` sale de ``is_home`` con el local y el visitante del partido; las
    tarjetas sin jugador (cuerpo técnico, minuto negativo) se conservan con ``player_id`` nulo. Un partido que no está en ``matches`` no se publica."""
    sides = {int(row.match_id): (int(row.home_id), int(row.away_id)) for row in matches.itertuples()}
    rows = []
    for season in seasons:
        for match_id, items in read_incidents(data_dir, season).items():
            if match_id not in sides:
                continue
            for seq, item in enumerate(items):
                home = item.get("is_home")
                known = isinstance(home, bool)
                rows.append({
                    "season": season, "match_id": match_id, "seq": seq, "type": item.get("type"), "class": item.get("class"), "minute": item.get("minute"), "added_time": item.get("added_time"),
                    "effective_minute": effective_minute(item), "is_home": home if known else None, "team_id": sides[match_id][0 if home else 1] if known else None,
                    "player_id": item.get("player_id"), "player_in_id": item.get("player_in_id"), "player_out_id": item.get("player_out_id"), "assist_id": item.get("assist_id"),
                    "is_staff": item.get("type") == "card" and item.get("player_id") is None,
                })
    frame = pd.DataFrame(rows, columns=list(TABLES["match_incidents"].columns))
    for column in ("minute", "added_time", "effective_minute", "player_id", "player_in_id", "player_out_id", "assist_id", "seq"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce").astype("Int64")
    frame["is_home"] = frame["is_home"].astype("boolean")
    frame["is_staff"] = frame["is_staff"].astype(bool)
    for column in ("type", "class"):
        frame[column] = frame[column].astype("string")
    frame["team_id"] = pd.to_numeric(frame["team_id"], errors="coerce")
    frame["season"] = frame["season"].astype("int64")
    frame["match_id"] = frame["match_id"].astype("int64")
    return _typed(frame, "match_incidents").sort_values(["season", "match_id", "seq"]).reset_index(drop=True)


def _with_reds(frame: pd.DataFrame) -> pd.DataFrame:
    """``reds`` de las filas de la ficha o del estimado, con el mismo criterio que ``yellows``: nulo si ``yellows`` es nulo (sin ficha, pareja dudosa o fila degradada) y, con ficha, 1 si salió expulsado."""
    reds = (frame["exit_reason"] == "expulsion").fillna(False).astype(int).astype("Int64").where(frame["yellows"].notna(), pd.NA)
    return frame.assign(reds=reds.astype("Int64"))


def build_player_stints(
    data_dir: Path, seasons: Iterable[int], reference_dir: Path, matches: pd.DataFrame, teams: pd.DataFrame, players: pd.DataFrame, player_match: pd.DataFrame, average_positions: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Minutos de entrada y salida de cada jugador que jugó. Manda SofaScore: el equipo y partido con incidentes (``raw/incidents.jsonl``) usa ``analysis/incident_stints.py`` (por ``player_id``).
    Los demás: exactos con las fichas de DeChalaca (partido por `match_to_bundle`, jugador por dorsal) y estimados con los minutos
    de SofaScore donde no hay ficha o el jugador no cruzó (ver ``analysis/stints.py``). Devuelve ``(player_stints, pendientes)``; lo que no cruza se informa, no se adivina."""
    aliases = {**bundle_aliases(teams), **load_aliases(reference_dir / STINT_ALIASES_FILE)}
    played = player_match[player_match["minutesplayed"].fillna(0) > 0][["season", "match_id", "player_id", "team_id", "minutesplayed"]]
    shirts = average_positions[["season", "match_id", "player_id", "shirt_number", "is_starter"]]
    sofa = played.merge(shirts, on=["season", "match_id", "player_id"], how="left").merge(players[["player_id", "name"]], on="player_id", how="left")
    pieces: list[pd.DataFrame] = []
    pending: list[dict] = []
    for season in seasons:
        sheets = _dechalaca_tables(data_dir, season)
        incidents = read_incidents(data_dir, season)  # SofaScore manda: el equipo y partido con incidentes no usa la ficha ni el estimado (salvo quien los incidentes no explican)
        sides = {int(row.match_id): (int(row.home_id), int(row.away_id)) for row in matches[matches["season"] == season].itertuples()}
        sheet_groups: dict[tuple[int, int], pd.DataFrame] = {}
        red_groups: dict[tuple[int, int], pd.DataFrame] = {}
        yellow_groups: dict[tuple[int, int], pd.DataFrame] = {}
        if sheets is not None:
            d_matches, d_lineups, d_cards = sheets
            ficha = d_matches.rename(columns={"match_uid": "slug"})[["slug", "fecha", "local", "visitante", "dt_local", "dt_visitante"]]
            rows, unmatched = match_to_bundle(ficha, matches[matches["season"] == season], aliases)
            for item in unmatched:
                pending.append({"season": season, "kind": "ficha", "match_id": None, "team_id": None, "detalle": f"{item.get('local')} - {item.get('visitante')} ({item.get('fecha')})", "motivo": item["motivo"]})
            slug_to_match = {row["slug"]: row["match_id"] for row in rows}

            def locate(frame: pd.DataFrame) -> pd.DataFrame:
                located = frame.assign(match_sofa=frame["match_uid"].map(slug_to_match), team_sofa=frame["equipo"].map(lambda name: aliases.get(norm_team(name))))
                located = located.dropna(subset=["match_sofa", "team_sofa"])
                return located.astype({"match_sofa": int, "team_sofa": int})

            sheet_groups = {key: group for key, group in locate(d_lineups).groupby(["match_sofa", "team_sofa"])}
            reds = d_cards[d_cards["tipo"].astype(str).str.lower() == "roja"]
            red_groups = {key: group for key, group in locate(reds).groupby(["match_sofa", "team_sofa"])} if not reds.empty else {}
            yellow_cards = d_cards[d_cards["tipo"].astype(str).str.lower() == "amarilla"]
            yellow_groups = {key: group for key, group in locate(yellow_cards).groupby(["match_sofa", "team_sofa"])} if not yellow_cards.empty else {}
        for (match_id, team_id), group in sofa[sofa["season"] == season].groupby(["match_id", "team_id"]):
            key = (int(match_id), int(team_id))
            if key[0] in incidents and key[0] in sides and key[1] in sides[key[0]]:
                frame, notes = from_incidents(group, team_incidents(incidents[key[0]], key[1] == sides[key[0]][0]))
                pieces.append(frame.assign(season=season, match_id=key[0], team_id=key[1]))
                pending.extend({"season": season, "kind": "incidente", "match_id": key[0], "team_id": key[1], "detalle": f"jugador {note['player_id']}", "motivo": note["motivo"]} for note in notes)
                continue
            frame, unpaired = reconcile(group, sheet_groups.get(key), red_groups.get(key), yellow_groups.get(key, pd.DataFrame(columns=["jugador"])) if key in sheet_groups else None)
            frame, fixes = repair(frame)  # las filas que la ficha contradice por más de 30 minutos: intercambio, salida omitida, roja inconsistente o degradada
            pending.extend({"season": season, "kind": "corregida", "match_id": key[0], "team_id": key[1], "detalle": f"jugador {fix['player_id']}", "motivo": fix["motivo"]} for fix in fixes)
            pieces.append(_with_reds(frame).assign(season=season, match_id=key[0], team_id=key[1]))
            pending.extend({"season": season, "kind": "jugador", "match_id": key[0], "team_id": key[1], "detalle": f"{item['jugador']} (dorsal {item['dorsal']})", "motivo": item["motivo"]} for item in unpaired)
    columns = list(TABLES["player_stints"].columns)
    stints = pd.concat(pieces, ignore_index=True)[columns] if pieces else pd.DataFrame(columns=columns)
    stints = stints.sort_values(["season", "match_id", "team_id", "player_id"]).reset_index(drop=True)
    report = pd.DataFrame(pending, columns=["season", "kind", "match_id", "team_id", "detalle", "motivo"])
    return stints, report


def build_match_stretches(matches: pd.DataFrame, stints: pd.DataFrame, momentum: pd.DataFrame, incidents: pd.DataFrame) -> pd.DataFrame:
    """Los tramos de cada equipo en cada partido con stints (``analysis.stretches``), con el XI serializado como ids separados por coma para el parquet."""
    frame = league_stretches(matches, stints, momentum, incidents)
    if frame.empty:
        return pd.DataFrame(columns=list(TABLES["match_stretches"].columns))
    frame = frame.assign(lineup=frame["lineup"].map(lambda ids: ",".join(str(int(value)) for value in ids)))
    return frame[list(TABLES["match_stretches"].columns)]


def build_title_odds(matches: pd.DataFrame, venues: pd.DataFrame, standings: pd.DataFrame, analytics_dir: Path, seasons: Iterable[int]) -> pd.DataFrame:
    """Probabilidad de campeonar fecha a fecha de cada torneo y de la acumulada (``analysis.scenario.title_odds``: lo que se sabía al terminar cada fecha en el calendario;
    un aplazado cuenta desde el día en que se jugó), con los parámetros del Elo del release. Las sanciones
    oficiales de un torneo terminado (la tabla oficial menos los puntos de los partidos) se aplican en su última fecha, como en las tablas."""
    path = analytics_dir / "title-race" / "parametros_elo.json"
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    params, sigma = elo_settings({**saved.get("params", {}), "sigma": saved.get("sigma")})
    frame = scenario_frame(matches, venues)
    frames = []
    for season in seasons:
        mine = frame[frame["season"] == season]
        if mine.empty:
            continue
        sanctions: dict[str, dict[int, int]] = {}
        for tournament in ("Apertura", "Clausura", "Acumulada"):
            table = standings[(standings["season"] == season) & (standings["tournament"] == tournament)]
            group = mine if tournament == "Acumulada" else mine[mine["tour"] == tournament]
            if table.empty or group.empty or not (group["home_score"].notna() & group["away_score"].notna()).all():
                continue
            final = table[table["round_number"] == table["round_number"].max()]
            sanctions[tournament] = sanctions_from_table(group, {int(row.team_id): int(row.pts) for row in final.itertuples()})
        frames.append(title_odds(frame, params, season, sigma=sigma, n_sim=int(saved.get("n_sim") or 3000), sanctions=sanctions))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=list(TABLES["title_odds"].columns))


FORECAST_SEED = 7  # fija: dos builds de los mismos datos dan la misma tabla (la misma semilla que ``title_odds``)


def build_match_forecast(matches: pd.DataFrame, venues: pd.DataFrame, analytics_dir: Path, seasons: Iterable[int]) -> pd.DataFrame:
    """Predicción previa de cada partido de los torneos cortos (``analysis.match_forecast``), con los mismos parámetros del Elo, σ y número de simulaciones que ``title_odds``."""
    return build_title_tables(matches, venues, analytics_dir, seasons)["match_forecast"]


def build_title_tables(matches: pd.DataFrame, venues: pd.DataFrame, analytics_dir: Path, seasons: Iterable[int]) -> dict[str, pd.DataFrame]:
    """``match_forecast``, ``title_probability`` y ``match_importance`` de los torneos cortos (``analysis.match_forecast.build_title_tables``): los tres salen de los mismos
    estados estrictos (lo jugado antes de la hora de cada partido; dos partidos a la misma hora no se ven), con los parámetros del Elo, σ, número de simulaciones y semilla
    del release. Desde el 2026-12-19 ``title_probability`` y ``match_importance`` se calculan aquí y ya no se leen de los parquet publicados a mano en ``title-race/``."""
    path = analytics_dir / "title-race" / "parametros_elo.json"
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    params, sigma = elo_settings({**saved.get("params", {}), "sigma": saved.get("sigma")})
    frame = scenario_frame(matches, venues)
    parts = [
        build_title_tables_for_season(frame, params, season, sigma=sigma, n_sim=int(saved.get("n_sim") or 3000), seed=FORECAST_SEED)
        for season in seasons if not frame[frame["season"] == season].empty
    ]
    result = {}
    for name, attribute in (("match_forecast", "forecast"), ("title_probability", "probability"), ("match_importance", "importance")):
        frames = [getattr(part, attribute) for part in parts if not getattr(part, attribute).empty]
        result[name] = _typed(pd.concat(frames, ignore_index=True), name) if frames else pd.DataFrame(columns=list(TABLES[name].columns))
    return result


def match_forecast_errors(forecast: pd.DataFrame, matches: pd.DataFrame, tolerance: float = 1e-6) -> list[str]:
    """Lo que la predicción previa tiene que cumplir para publicarse: una fila por cada partido jugado que cuenta (con marcador y no anulado), un 1X2 que suma 1, probabilidades de
    título entre 0 y 1, y las de un mismo corte (los partidos que comparten ``as_of``) que no pasan de 1 entre equipos distintos."""
    errors: list[str] = []
    counted = matches[matches["home_score"].notna() & matches["away_score"].notna() & ~is_annulled(matches["status"])]
    missing = sorted(set(int(value) for value in counted["match_id"]) - set(int(value) for value in forecast["match_id"]))
    if missing:
        errors.append(f"{len(missing)} partidos jugados sin fila en match_forecast: {missing[:10]}")
    sums = forecast[["p_home", "p_draw", "p_away"]].sum(axis=1)
    bad = forecast.loc[(sums - 1).abs() > tolerance, "match_id"]
    if len(bad):
        errors.append(f"el 1X2 no suma 1 en {len(bad)} partidos: {sorted(int(value) for value in bad)[:10]}")
    titles = ["p_title_home_before", "p_title_away_before", "p_title_home_after", "p_title_away_after"]
    outside = forecast.loc[forecast[titles].apply(lambda column: column.notna() & ~column.between(-tolerance, 1 + tolerance)).any(axis=1), "match_id"]
    if len(outside):
        errors.append(f"probabilidad de título fuera de [0, 1] en {len(outside)} partidos: {sorted(int(value) for value in outside)[:10]}")
    sides = pd.concat(
        [forecast[["season", "tournament", "as_of", key, value]].set_axis(["season", "tournament", "as_of", "team_id", "p"], axis=1) for key, value in (("home_id", "p_title_home_before"), ("away_id", "p_title_away_before"))],
        ignore_index=True,
    ).drop_duplicates(["season", "tournament", "as_of", "team_id"])
    over = sides.groupby(["season", "tournament", "as_of"])["p"].sum()
    over = over[over > 1 + tolerance]
    if len(over):
        errors.append(f"la probabilidad de título de un mismo corte suma más de 1 en {len(over)} cortes: {[str(key) for key in over.index[:5]]}")
    return errors


def build_player_pairs(matches: pd.DataFrame, venues: pd.DataFrame, tables: dict[str, pd.DataFrame], analytics_dir: Path) -> pd.DataFrame:
    """Parejas de compañeros de equipo (``analysis.teammates``): minutos juntos, resultados con y sin sobre lo que el Elo esperaba, sinergia y zona compartida. Usa el Elo del release."""
    path = analytics_dir / "title-race" / "parametros_elo.json"
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    params, _ = elo_settings({**saved.get("params", {}), "sigma": saved.get("sigma")})
    columns = list(TABLES["player_pairs"].columns)
    results = team_results(scenario_frame(matches, venues), params)
    if results.empty:
        return pd.DataFrame(columns=columns)
    shots = tables["shot_events"]
    results = results.merge(xg_difference(shots[["season", "match_id", "team_id", "xg"]].dropna(subset=["xg"])), on=["season", "match_id", "team_id"], how="left")
    positions = tables["average_positions"][["season", "match_id", "player_id", "average_x", "average_y", "is_starter"]].rename(columns={"average_x": "x", "average_y": "y"})
    played = tables["player_match"][["season", "match_id", "team_id", "player_id", "minutesplayed"]].rename(columns={"minutesplayed": "minutes"})
    played = played.assign(minutes=pd.to_numeric(played["minutes"], errors="coerce").fillna(0).astype(float))
    played = played.merge(positions[["season", "match_id", "player_id", "is_starter"]].drop_duplicates(["season", "match_id", "player_id"]), on=["season", "match_id", "player_id"], how="left")
    played["started"] = played["is_starter"].where(played["is_starter"].notna(), played["minutes"] >= 46).astype(bool)  # sin titularidad en la fuente: titular si jugó casi todo el partido
    pieces = pair_pieces(played.drop(columns="is_starter"), results, positions[["season", "match_id", "player_id", "x", "y"]])
    table = pair_table(pieces, heat_grids(tables["heatmap_points"][["season", "player_id", "x", "y"]]))
    return table[columns] if not table.empty else pd.DataFrame(columns=columns)


def build_player_scouting(data_dir: Path, seasons: Iterable[int], shots: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Totales por jugador y temporada, percentiles por rol y jugadores parecidos. ``shots`` trae los tiros de todas las temporadas con ``xg_source``.
    Cuenta todos los partidos del jugador en la temporada, también los de la fase final: un gol de semifinal es un gol de la temporada, y los minutos y los tiros
    de esos partidos entran con él (si no, los goles por 90 saldrían inflados). Lo que sí es solo de liga son las tablas del equipo y de posiciones."""
    frames = []
    for season in seasons:
        rows = load_player_rows(data_dir, season)
        if not rows.empty:
            frames.append(build_player_season(rows, shots[shots["season"] == season], season))
    if not frames:
        return {name: pd.DataFrame(columns=list(TABLES[name].columns)) for name in ("player_season", "player_percentiles", "player_similarity")}
    player_season = pd.concat(frames, ignore_index=True)
    return {
        "player_season": _typed(player_season, "player_season"),
        "player_percentiles": _typed(compute_percentiles(player_season), "player_percentiles"),
        "player_similarity": _typed(compute_similarity(player_season), "player_similarity"),
    }


def build_coverage(data_dir: Path, seasons: Iterable[int], matches: pd.DataFrame, tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Por temporada y tipo de dato: partidos esperados (jugados, sin marcador fijado ni anulados), los que tienen ese dato y, de los
    que faltan, cuántos SofaScore no tiene (404), cuántos nunca se pidieron, cuántos dieron error y cuántos se cortaron por bloqueo."""
    rows = []
    for season in seasons:
        ledger = read_ledger(data_dir, season)
        season_matches = matches[matches["season"] == season]
        normal = season_matches[season_matches["home_score"].notna() & season_matches["away_score"].notna() & ~is_official_award(season_matches["status"]) & ~is_annulled(season_matches["status"])]
        expected = _ids(normal, "match_id")
        sources = {
            "detail": _ids(tables["player_match"][tables["player_match"]["season"] == season], "match_id"),
            "shots": _ids(tables["shot_events"][tables["shot_events"]["season"] == season], "match_id"),
            "heatmaps": _ids(tables["heatmap_points"][tables["heatmap_points"]["season"] == season], "match_id"),
            "lineups": _ids(tables["lineups"][tables["lineups"]["season"] == season], "match_id"),
            "momentum": _ids(_season_table(data_dir, season, "match_momentum", ["match_id"]), "match_id"),
            "team_stats": _ids(_season_table(data_dir, season, "team_stats", ["MATCH_ID"]), "MATCH_ID"),
            "average_positions": _ids(_season_table(data_dir, season, "average_positions", ["match_id"]), "match_id"),
        }
        for kind, present_ids in sources.items():
            missing_ids = expected - present_ids
            states = Counter(GAP_STATE.get(ledger.get((LEDGER_MODE[kind], match_id)), "pending") for match_id in missing_ids)
            rows.append(
                {"season": season, "kind": kind, "expected": len(expected), "present": len(expected & present_ids), "missing": len(missing_ids),
                 "missing_from_source": states["missing_from_source"], "pending": states["pending"], "failed": states["failed"], "blocked": states["blocked"]}
            )
    return pd.DataFrame(rows)


def ledger_summary(data_dir: Path, seasons: Iterable[int]) -> dict[str, dict[str, dict[str, int]]]:
    """Estado actual de cada intento de scrapeo por temporada: modo -> estado -> partidos (el último intento de cada partido manda)."""
    summary: dict[str, dict[str, dict[str, int]]] = {}
    for season in seasons:
        last = read_ledger(data_dir, season)
        if not last:
            continue
        modes = {mode for mode, _ in last}
        summary[str(season)] = {mode: dict(Counter(status for (m, _), status in last.items() if m == mode)) for mode in sorted(modes)}
    return summary


BLOCKED_SHOT_TYPES = {"block", "blocked-off-line"}


def _goal_mouth_pair(value: object) -> tuple[float, float]:
    """``goal_mouth_coordinates`` llega como texto de un dict (``"{'x': 0, 'y': 52.1, 'z': 9.5}"``): devuelve (y, z) o nulos."""
    nulls = (float("nan"), float("nan"))
    if not isinstance(value, str):
        return nulls
    try:
        payload = ast.literal_eval(value.strip())
        y, z = float(payload["y"]), float(payload["z"])
    except (ValueError, SyntaxError, KeyError, TypeError):
        return nulls
    return nulls if math.isnan(y) or math.isnan(z) else (y, z)


def normalize_goal_mouth(frame: pd.DataFrame) -> pd.DataFrame:
    """Columnas ``goal_mouth_y``, ``goal_mouth_z`` y ``goal_mouth_zone`` a partir de ``shot_type``, ``goal_mouth_location`` y ``goal_mouth_coordinates``.

    ``y`` (centro 50, arco entre 45,4 y 54,6, mayor = izquierda vista de frente) y ``z`` (altura, travesaño en 35,5) conservan la escala de SofaScore.
    En los tiros bloqueados la coordenada es un valor por defecto (z = 19 en el 95 %), no una ubicación: se anula y la zona queda ``blocked``.
    La zona es la etiqueta de SofaScore en minúsculas (``high-left``, ``low-centre``, ``close-right``...); nula si el dato no existe.
    """
    index = frame.index
    shot_type = frame["shot_type"].astype("string").str.strip().str.lower() if "shot_type" in frame.columns else pd.Series(pd.NA, index=index, dtype="string")
    raw = frame["goal_mouth_coordinates"] if "goal_mouth_coordinates" in frame.columns else pd.Series(None, index=index, dtype="object")
    location = frame["goal_mouth_location"] if "goal_mouth_location" in frame.columns else pd.Series(None, index=index, dtype="object")
    pairs = [_goal_mouth_pair(value) for value in raw]
    out = pd.DataFrame({"goal_mouth_y": [pair[0] for pair in pairs], "goal_mouth_z": [pair[1] for pair in pairs]}, index=index, dtype="float64")
    zone = location.astype("string").str.strip().str.lower().replace("", pd.NA)
    blocked = shot_type.isin(BLOCKED_SHOT_TYPES).fillna(False).astype(bool)
    out.loc[blocked, ["goal_mouth_y", "goal_mouth_z"]] = float("nan")
    out["goal_mouth_zone"] = zone.mask(blocked, "blocked").astype("object")
    return out


def with_goal_mouth(data_dir: Path, seasons: Iterable[int], xg_shots: pd.DataFrame) -> pd.DataFrame:
    """Añade la ubicación en la portería a los tiros del xG, cruzando con el curado de cada temporada por (season, match_id, shot_id).

    El xG no la usa (sería xGOT): solo se muestra. Sin curado de la temporada, las columnas quedan nulas."""
    pieces = []
    for season in seasons:
        curated = _season_table(data_dir, season, "shot_events")
        if curated.empty or not {"match_id", "shot_id"} <= set(curated.columns):
            continue
        keep = curated[[column for column in ("match_id", "shot_id", "shot_type", "goal_mouth_location", "goal_mouth_coordinates") if column in curated.columns]]
        pieces.append(keep.assign(season=season))
    keys = ["season", "match_id", "shot_id"]
    if not pieces:
        return xg_shots.assign(goal_mouth_y=float("nan"), goal_mouth_z=float("nan"), goal_mouth_zone=None)
    curated = pd.concat(pieces, ignore_index=True).drop_duplicates(keys).rename(columns={"shot_type": "curated_shot_type"})
    merged = xg_shots.merge(curated, on=keys, how="left")
    merged["shot_type"] = merged["shot_type"].where(merged["shot_type"].notna(), merged.get("curated_shot_type"))
    merged = pd.concat([merged, normalize_goal_mouth(merged)], axis=1)
    return merged.drop(columns=[column for column in ("curated_shot_type", "goal_mouth_location", "goal_mouth_coordinates") if column in merged.columns])


def _publish_current(release: Path, out_dir: Path) -> None:
    temporary, current = out_dir / "current.tmp", out_dir / "current"
    if temporary.exists():
        shutil.rmtree(temporary)
    shutil.copytree(release, temporary)
    if current.exists():
        shutil.rmtree(current)
    temporary.rename(current)


def _append_rows(base: pd.DataFrame, extra: pd.DataFrame) -> pd.DataFrame:
    """``base`` y luego ``extra``. Una tabla vacía no se concatena: con tipos distintos cambia el resultado y pandas avisa (FutureWarning)."""
    parts = [frame for frame in (base, extra) if len(frame)]
    if len(parts) > 1:
        return pd.concat(parts, ignore_index=True)
    return parts[0].reset_index(drop=True) if parts else base.reset_index(drop=True)


def build_club_tables(
    matches: pd.DataFrame, final_matches: pd.DataFrame, teams: pd.DataFrame, competitions_dir: Path | None, movements_path: Path, identity_path: Path | None = None,
    registry: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """``club_seasons``, ``club_movements`` (solo confianza alta o media) y los huecos que deja el validador. Sin ``movimientos_clubes.csv`` las tablas de movimientos van vacías y nada se valida;
    con él, una regla rota (errores) detiene el release. ``identity_path`` (``club_identidad.csv``: ``club_key``, ``club_id``, ``nota``), si existe, une bajo un mismo ``club_id`` a los clubes de Liga 2 y 3
    que cambiaron de nombre y de identificador entre años."""
    columns = ["season", "match_id", "home_id", "away_id", "date"]
    liga1 = _append_rows(matches[columns], final_matches[columns]).drop_duplicates("match_id")
    comp: dict[str, pd.DataFrame] = {}
    if competitions_dir is not None and (Path(competitions_dir) / "group_teams.parquet").exists():
        comp = {name: pd.read_parquet(Path(competitions_dir) / f"{name}.parquet") for name in ("matches", "teams", "group_teams")}
    identity = load_identity(Path(identity_path)) if identity_path is not None and Path(identity_path).exists() else None
    seasons = build_club_seasons(liga1, teams, comp.get("matches"), comp.get("teams"), comp.get("group_teams"), identity)
    no_gaps = pd.DataFrame(columns=list(TABLES["known_gaps"].columns))
    if not Path(movements_path).exists():
        return seasons, empty_movements_table(), no_gaps
    movements = load_movements(Path(movements_path))
    refs = {str(value) for value in liga1["match_id"]} | ({str(value) for value in comp["matches"]["slug"]} if "matches" in comp else set())
    findings = validate_movements(seasons, movements, refs, None if registry is None else registry["club_id"])  # ``registry``: los clubes de clubes_registro.csv, que aún no tienen plantilla
    if findings.errors:
        raise ValueError("movimientos_clubes.csv no cumple las reglas:\n" + "\n".join(findings.errors))
    return seasons, public_movements(movements), pd.DataFrame(findings.gaps, columns=list(TABLES["known_gaps"].columns))


def build_preseason(
    matches: pd.DataFrame, venues: pd.DataFrame, standings: pd.DataFrame, club_seasons: pd.DataFrame, club_movements: pd.DataFrame, competitions_dir: Path | None, analytics_dir: Path,
    season: int, final_matches: pd.DataFrame | None = None,
) -> tuple[dict[str, pd.DataFrame], dict]:
    """La simulación de pretemporada del Apertura de ``season`` (``analysis.preseason``: Elo del release, solo con lo jugado antes; ascendidos según su paso por la Liga 2 del
    paquete de competiciones) y lo que va al manifiesto: los parámetros ajustados, los suspendidos y la retroprueba de los Aperturas anteriores (cada uno simulado solo con
    lo previo) frente a las referencias ingenuas. Una regla rota (``preseason_errors``) detiene el release."""
    params = preseason.load_elo_params(analytics_dir / "title-race" / "parametros_elo.json")
    competition = Path(competitions_dir) / "matches.parquet" if competitions_dir is not None else None
    history = preseason.make_history(matches, venues, club_seasons, pd.read_parquet(competition) if competition is not None and competition.exists() else None, final_matches)
    result = preseason.build_preseason_forecast(history, params, standings, club_movements, season, names=preseason.club_names(club_seasons))
    problems = preseason.preseason_errors(result.forecast, result.positions, played=preseason.played_tournaments(matches))
    if problems:
        raise ValueError("la simulación de pretemporada no cumple las reglas:\n" + "\n".join(problems))
    targets = preseason.training_seasons(history, season)[1:]  # cada uno se ajusta con los anteriores: el primero solo sirve de entrenamiento
    info = {
        "liga": "liga-1", "season": season, "tournament": preseason.FIRST_TOURNAMENT, "format": preseason.FORMAT, "model_version": preseason.MODEL_VERSION,
        "n_sim": preseason.DEFAULT_N_SIM, "seed": preseason.SEED, "params": result.params.__dict__, "suspended": result.suspended, "dispute_sensitivity": result.dispute,
        "elo_params": params.__dict__, "elo_params_note": preseason.ELO_PARAMS_NOTE, "sigma_note": preseason.SIGMA_NOTE,
        "backtest": preseason.backtest_summary(preseason.backtest(history, params, standings, targets)) if targets else None,
    }
    forecast = result.forecast.astype({"team_id": "Int64", "in_dispute": "bool", "name": "string", "season": "int64", "n_clubs": "int64", "n_sim": "int64"})
    return {"preseason_forecast": forecast, "preseason_positions": result.positions.astype({"season": "int64", "position": "int64"})}, info


def build_player_nationality(data_dir: Path, seasons: Iterable[int], player_match: pd.DataFrame) -> tuple[pd.DataFrame | None, dict]:
    """La tabla opcional ``player_nationality`` (``analysis.nationality``) con el país de cada fila del staging de las temporadas del release, y lo que va al manifiesto:
    temporadas leídas y faltantes (sin staging o sin la columna del país), la cobertura de los jugadores con minutos de ``player_match`` y la nota de que ``is_foreign`` es una
    estimación. Sin ningún staging con país, la tabla es ``None`` y el release sale sin ella (no es error). Una regla rota (``nationality_errors``) detiene el release."""
    frames, read, missing = [], [], []
    for season in seasons:
        rows = load_country_rows(data_dir, season)
        (missing if rows is None else read).append(int(season))
        if rows is not None:
            frames.append(rows)
    table = nationality_table(pd.concat(frames, ignore_index=True)) if frames else None
    if table is not None:
        problems = nationality_errors(table)
        if problems:
            raise ValueError("player_nationality no cumple las reglas:\n" + "\n".join(problems))
    info = {"published": table is not None, "seasons_read": read, "seasons_missing": missing, **nationality_coverage(table, player_match), "note": NATIONALITY_NOTE}
    return table, info


def default_preseason_season(matches: pd.DataFrame) -> int | None:
    """La temporada que se simula por omisión: la siguiente a la última con datos, SOLO si esa última está terminada (todos sus partidos de Liga 1, sin anulados, con marcador).
    Con una temporada en curso (por ejemplo, el Apertura 2027 a medias) es ``None`` y el release sale sin simulación: simular 2028 a mitad de año no tiene sentido, y un torneo a
    medias no sirve de base. Para forzar otra, ``--preseason-season``."""
    if matches.empty:
        return None
    last = int(matches["season"].max())
    mine = matches[(matches["season"] == last) & ~is_annulled(matches["status"])]
    return last + 1 if (mine["home_score"].notna() & mine["away_score"].notna()).all() else None


def build_web_bundle(data_dir: Path, analytics_dir: Path, reference_dir: Path, out_dir: Path, *, seasons: Iterable[int] = DEFAULT_SEASONS, images_dir: Path | None = None, release_id: str | None = None,
                     competitions_dir: Path | None = None, preseason_season: int | str | None = None) -> Path:
    """Escribe ``out_dir/releases/<id>/``, lo valida y lo copia a ``out_dir/current``. Devuelve la carpeta del release. Con ``preseason_season`` suma las tablas opcionales de la
    simulación de pretemporada de esa temporada (``build_preseason``); con ``"auto"``, la de ``default_preseason_season`` (si no hay, avisa y sale sin ellas); sin él, sin ellas. La tabla opcional ``player_nationality`` va siempre que
    algún staging de ``seasons`` traiga el país de los jugadores (``build_player_nationality``); si ninguno lo trae, avisa y sale sin ella."""
    data_dir, analytics_dir, reference_dir, out_dir = Path(data_dir), Path(analytics_dir), Path(reference_dir), Path(out_dir)
    seasons = tuple(seasons)
    release_id = release_id or datetime.now().strftime("%Y%m%d_%H%M%S")
    release = out_dir / "releases" / release_id
    release.mkdir(parents=True, exist_ok=True)

    matches = apply_corrections(build_matches(data_dir, seasons), load_corrections(reference_dir / VENUE_CORRECTIONS_FILE))  # sede de los partidos que el maestro trae con la del visitante
    notes, note_errors = load_match_notes(analytics_dir / NOTES_FILE, required=True)  # el motivo y la fuente de cada resultado administrativo; sin el archivo, o con un partido que no existe aquí o no es administrativo, el release no sale
    matches, note_links, undocumented = attach_liga1_notes(matches, notes, seasons)
    if note_errors or note_links:
        raise ValueError("partidos_motivos.csv no cumple las reglas:\n" + "\n".join([*note_errors, *note_links]))
    adjustments = load_adjustments(data_dir / ADJUSTMENTS_FILE)
    xg_shots = pd.read_parquet(analytics_dir / "xg-prototipo" / "xg_tiros.parquet").rename(columns={"time": "minute"})
    xg_shots = xg_shots[xg_shots["season"].isin(seasons)].assign(is_home=lambda f: f["is_home"].astype(bool), is_goal=lambda f: f["is_goal"].astype(bool))
    xg_shots = with_goal_mouth(data_dir, seasons, xg_shots)  # ubicación en la portería: solo para mostrar, el xG no la usa
    lineups = pd.read_parquet(analytics_dir / "formaciones" / "formaciones_equipo_partido.parquet")
    known_gaps_path = data_dir / "known_gaps.csv"
    known_gaps = pd.read_csv(known_gaps_path, encoding="utf-8-sig") if known_gaps_path.exists() else pd.DataFrame(columns=list(TABLES["known_gaps"].columns))

    tables: dict[str, pd.DataFrame] = {
        "matches": matches,
        "teams": build_teams(data_dir, seasons, reference_dir, data_dir.parent.joinpath(*TEAM_COLORS_FILE)),
        "players": build_players(data_dir, seasons, images_dir),
        "player_match": _typed(fill_omitted_zeros(_concat_seasons(data_dir, seasons, "player_match", ["match_id", "player_id", "team_id", "position", "minutesplayed", "goals", "assists", "yellowcards", "redcards", "saves", "rating"])), "player_match"),
        "shot_events": _typed(xg_shots, "shot_events"),
        "heatmap_points": _typed(_concat_seasons(data_dir, seasons, "heatmap_points", ["match_id", "player_id", "team_id", "x", "y"]), "heatmap_points"),
        "lineups": _typed(lineups[lineups["season"].isin(seasons)], "lineups"),
        "standings": build_standings(matches, adjustments),
        "venues": build_venues(reference_dir),
        "model_runs": build_model_runs(analytics_dir),
        "known_gaps": _typed(known_gaps, "known_gaps"),
    }
    final_matches = build_final_matches(data_dir, seasons)
    detailed = with_final_matches(matches, final_matches)  # el detalle por partido también cubre la fase final
    tables["lineups"] = _typed(without_orphan_lineups(align_lineup_teams(tables["lineups"], detailed), detailed), "lineups")
    tables["data_coverage"] = _typed(build_coverage(data_dir, seasons, matches, tables), "data_coverage")
    tables["team_cards"] = _typed(build_team_cards(data_dir, seasons, detailed), "team_cards")
    tables["team_match_stats"] = _typed(build_team_match_stats(data_dir, seasons, detailed, tables["shot_events"]), "team_match_stats")
    tables["team_stat_values"] = _typed(build_team_stat_values(data_dir, seasons, detailed, tables["shot_events"]), "team_stat_values")
    fichas = {season: pd.read_parquet(data_dir / str(season) / "dechalaca" / "curated" / "matches.parquet") for season in seasons if (data_dir / str(season) / "dechalaca" / "curated" / "matches.parquet").exists()}
    coach_rows, coach_gaps = coach_matches_table(fichas, detailed, tables["teams"], team_aliases=load_aliases(reference_dir / STINT_ALIASES_FILE))
    tables["coach_matches"], tables["coaches"] = _typed(coach_rows, "coach_matches"), _typed(coaches_table(coach_rows), "coaches")
    tables["known_gaps"] = _typed(pd.concat([tables["known_gaps"], coach_gaps], ignore_index=True), "known_gaps")
    tables["goalkeeper_season"] = _typed(goalkeeper_season_table(tables["player_match"], tables["shot_events"], detailed), "goalkeeper_season")  # con la fase final, como player_season: es del arquero, no del equipo
    tables["team_level"] = _typed(season_levels(tables["standings"], matches), "team_level")
    tables["team_match"] = _typed(team_match_table(matches, tables["shot_events"], tables["team_match_stats"]), "team_match")
    tables["team_season"] = _typed(team_season_table(tables["team_match"]), "team_season")
    tables.update(build_player_scouting(data_dir, seasons, xg_shots))
    tables["title_odds"] = _typed(build_title_odds(matches, tables["venues"], tables["standings"], analytics_dir, seasons), "title_odds")
    tables.update(build_title_tables(matches, tables["venues"], analytics_dir, seasons))  # match_forecast, title_probability y match_importance: los mismos estados estrictos
    forecast_problems = match_forecast_errors(tables["match_forecast"], matches)
    if forecast_problems:
        raise ValueError("match_forecast no cumple las reglas:\n" + "\n".join(forecast_problems))
    tables["final_matches"] = final_matches
    registry_path = analytics_dir / REGISTRY_FILE
    registry = load_registry(registry_path) if registry_path.exists() else empty_registry()
    club_seasons, club_movements, movement_gaps = build_club_tables(
        matches, final_matches, tables["teams"], competitions_dir, analytics_dir / "movimientos_clubes.csv", analytics_dir / "club_identidad.csv", registry if registry_path.exists() else None,
    )
    tables["club_seasons"], tables["club_movements"] = _typed(club_seasons, "club_seasons"), _typed(club_movements, "club_movements")
    tables["club_registry"] = _typed(public_registry(registry), "club_registry").astype("string")  # texto aunque venga vacía: una columna toda nula se escribe como entero
    tables["known_gaps"] = _typed(_append_rows(tables["known_gaps"], movement_gaps), "known_gaps")
    preseason_info = None
    if preseason_season == "auto":
        preseason_season = default_preseason_season(matches)
        if preseason_season is None:
            print("AVISO: la última temporada con datos no está terminada; el release sale sin la simulación de pretemporada (usa --preseason-season para forzarla).", file=sys.stderr)
    if preseason_season is not None:
        preseason_tables, preseason_info = build_preseason(matches, tables["venues"], tables["standings"], tables["club_seasons"], tables["club_movements"], competitions_dir, analytics_dir, preseason_season, tables["final_matches"])
        tables.update(preseason_tables)
    nationality, nationality_info = build_player_nationality(data_dir, seasons, tables["player_match"])
    if nationality is None:
        print(f"AVISO: ninguna temporada trae el país de los jugadores en su staging ({nationality_info['seasons_missing']}); el release sale sin player_nationality.", file=sys.stderr)
    else:
        tables["player_nationality"] = nationality
    tables["match_momentum"] = _typed(build_match_momentum(data_dir, seasons, detailed), "match_momentum")
    tables["average_positions"] = _typed(build_average_positions(data_dir, seasons, detailed), "average_positions")
    tables["player_pairs"] = _typed(build_player_pairs(matches, tables["venues"], tables, analytics_dir), "player_pairs")
    tables["match_incidents"] = build_match_incidents(data_dir, seasons, detailed)
    tables["player_stints"], stints_report = build_player_stints(data_dir, seasons, reference_dir, detailed, tables["teams"], tables["players"], tables["player_match"], tables["average_positions"])
    line_table, line_coverage, line_weights = build_lines(tables["player_stints"], tables["player_match"], tables["average_positions"], tables["lineups"], tables["team_match"],
                                                          incidents=tables["match_incidents"], shots=tables["shot_events"], with_weights=True)
    tables["line_combos"], tables["line_coverage"] = _typed(line_table, "line_combos"), _typed(line_coverage, "line_coverage")
    tables["line_weights"] = _typed(line_weights, "line_weights")  # pesos del puntaje de las líneas y su validación (analysis/line_score.py)
    perm = permutation_pvalues(tables["player_stints"], tables["player_match"], tables["average_positions"], tables["lineups"], tables["team_match"], line_table, n_perm=2000)  # 2000: error de Monte Carlo de ±0,005 con p ≈ 0,05
    tables["line_summary"] = _typed(line_summary(line_table, p_perm=perm), "line_summary")
    tables["match_stretches"] = _typed(build_match_stretches(detailed, tables["player_stints"], tables["match_momentum"], tables["match_incidents"]), "match_stretches")

    played =matches[matches["home_score"].notna() & matches["away_score"].notna() & ~is_official_award(matches["status"]) & ~is_annulled(matches["status"])]
    final_played = tables["final_matches"][tables["final_matches"]["home_score"].notna() & tables["final_matches"]["away_score"].notna() & ~is_annulled(tables["final_matches"]["status"])]
    data_as_of = max(played["date"].max(), final_played["date"].max(), key=lambda day: pd.Timestamp.min if pd.isna(day) else day)  # un partido de fase final jugado también mueve la fecha de corte; no cuenta como partido del release
    built_at = datetime.now().isoformat(timespec="seconds")
    previous = out_dir / "current" / "release_log.parquet"
    log = pd.read_parquet(previous) if previous.exists() else pd.DataFrame(columns=list(TABLES["release_log"].columns))
    entry = pd.DataFrame([{"release_id": release_id, "built_at": built_at, "matches": int(len(played)), "data_as_of": None if pd.isna(data_as_of) else data_as_of.isoformat()}])
    tables["release_log"] = pd.concat([log, entry], ignore_index=True).tail(KEEP_RELEASES_IN_LOG)

    for name, frame in tables.items():
        frame.to_parquet(release / f"{name}.parquet", index=False)
    models = {row.model: row.version for row in tables["model_runs"].itertuples()}
    manifest = {
        "release_id": release_id,
        "schema_version": SCHEMA_VERSION,
        "built_at": built_at,
        "data_as_of": None if pd.isna(data_as_of) else data_as_of.isoformat(),
        "seasons": list(seasons),
        "tables": {name: int(len(frame)) for name, frame in tables.items()},
        "models": models,
        "ledger": ledger_summary(data_dir, seasons),
        "result_notes": {"with_note": int(matches["result_note"].notna().sum()), "undocumented": len(undocumented)},  # resultados administrativos con y sin motivo guardado (partidos_motivos.csv)
        "result_overrides": int(matches["official_home_score"].notna().sum()),  # partidos cuyo resultado cambió una resolución (cancha y oficial), con las cuatro columnas de marcador llenas
        "preseason": preseason_info,  # la simulación de pretemporada: parámetros, suspendidos, plazas en disputa al revés, notas y retroprueba (``build_preseason``); ``None`` si el release no la trae
        "nationality": nationality_info,  # player_nationality: si va, temporadas leídas y faltantes, jugadores con minutos con y sin dato, extranjeros y la nota de la estimación (``build_player_nationality``)
        "stints": {  # calidad de los minutos: cuántas filas son exactas, cuántas estimadas, cuántas se marcan para revisar y cuántos jugadores o fichas no cruzaron
            "exactas": int((tables["player_stints"]["source"] == "dechalaca").sum()), "estimadas": int((tables["player_stints"]["source"] == "estimado").sum()),
            "sofascore": int((tables["player_stints"]["source"] == "sofascore").sum()), "partidos_con_incidentes": int(tables["match_incidents"]["match_id"].nunique()),
            "revisar": int(tables["player_stints"]["review"].sum()), "corregidas": int((stints_report["kind"] == "corregida").sum()), "pendientes": int((~stints_report["kind"].isin(["corregida", "incidente"])).sum()),
            "notas_incidentes": int((stints_report["kind"] == "incidente").sum()),
        },
    }
    stints_report.to_csv(release / STINTS_REPORT_FILE, index=False, encoding="utf-8-sig")
    matches.loc[matches["match_id"].isin(undocumented), ["season", "match_id", "status", "home_id", "away_id", "home_score", "away_score"]].to_csv(release / NOTES_REPORT_FILE, index=False, encoding="utf-8-sig")
    (release / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    errors = validate_bundle(release)
    if errors:
        raise ValueError("el release no cumple el esquema: " + "; ".join(errors))
    _publish_current(release, out_dir)
    return release


def main(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Construye el release de servicio (entre temporadas) para la API y la web.")
    parser.add_argument("--league", default="Liga 1 Peru")
    parser.add_argument("--data-dir", type=Path, default=None, help="Carpeta de la liga (por defecto gronestats/data/<liga>).")
    parser.add_argument("--analytics-dir", type=Path, default=root.parent / "docs" / "recursos-dashboard" / "datos-de-apoyo", help="Salidas de análisis y tablas de referencia.")
    parser.add_argument("--images-dir", type=Path, default=root / "images" / "players")
    parser.add_argument("--out", type=Path, default=None, help="Por defecto <data-dir>/web.")
    parser.add_argument("--seasons", default=",".join(str(season) for season in DEFAULT_SEASONS))
    parser.add_argument("--competitions-dir", type=Path, default=root / "data" / "competiciones" / "web" / "current", help="Release de competiciones (plantillas de Liga 2 y 3).")
    parser.add_argument("--preseason-season", type=int, default=None, help="Temporada cuyo Apertura se simula antes de empezar (por omisión, la siguiente a la última con datos si esa está terminada; si no, ninguna).")
    parser.add_argument("--sin-pretemporada", action="store_true", help="El release sale sin la simulación de pretemporada (tablas opcionales).")
    args = parser.parse_args(argv)
    competitions = Path(args.competitions_dir)
    if not competitions.exists() or not (competitions / "group_teams.parquet").exists():  # build_club_tables lo ignora en silencio: aquí se dice
        reason = "no existe" if not competitions.exists() else "no tiene group_teams.parquet"
        print(f"AVISO: --competitions-dir {competitions} {reason}; el release sale sin las plantillas de Liga 2 y 3 (club_seasons solo trae Liga 1).", file=sys.stderr)
    data_dir = args.data_dir or root / "data" / args.league
    out = args.out or data_dir / "web"
    seasons = [int(token) for token in args.seasons.split(",")]
    preseason_season = None if args.sin_pretemporada else (args.preseason_season or "auto")
    release = build_web_bundle(data_dir, args.analytics_dir, args.analytics_dir, out, seasons=seasons, images_dir=args.images_dir, competitions_dir=args.competitions_dir, preseason_season=preseason_season)
    manifest = json.loads((release / "manifest.json").read_text(encoding="utf-8"))
    print(f"release {manifest['release_id']} (datos hasta {manifest['data_as_of']}) en {release}")
    for name, rows in manifest["tables"].items():
        print(f"  {name:18s} {rows:>9,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
