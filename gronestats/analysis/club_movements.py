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


MOVEMENT_GROUPS = ("ascendieron", "descendieron", "llegaron_por_ascenso", "llegaron_por_descenso", "salieron_en_torneo", "repuestos")


@dataclass(frozen=True)
class Findings:
    errors: list[str]  # bloquean la publicación del release
    gaps: list[dict[str, object]]  # filas de ``known_gaps``: avisan, no bloquean


def load_movements(path: Path) -> pd.DataFrame:
    """El CSV a mano, todo como texto salvo la temporada."""
    frame = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    missing = [column for column in CSV_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"{Path(path).name}: faltan columnas {missing}")
    frame = frame[list(CSV_COLUMNS)].copy()
    frame["temporada"] = pd.to_numeric(frame["temporada"], errors="raise").astype(int)
    return frame


def empty_movements_table() -> pd.DataFrame:
    return pd.DataFrame(columns=MOVEMENT_TABLE_COLUMNS)


def public_movements(movements: pd.DataFrame) -> pd.DataFrame:
    """Lo que publica el bundle: solo confianza alta o media, con ``season`` y sin las fuentes (viven en el CSV)."""
    shown = movements[movements["confianza"].isin(PUBLIC_CONFIDENCE)].rename(columns={"temporada": "season"})
    return shown[list(MOVEMENT_TABLE_COLUMNS)].reset_index(drop=True)


def movement_group(tipo: str, row_liga: str, row_season: int, hacia_liga: str, liga: str, season: int) -> str | None:
    """En qué grupo de la página de ``liga`` y ``season`` cae un movimiento (``None`` si no la toca)."""
    if row_liga == liga and row_season == season:
        if tipo == "ascenso":
            return "ascendieron"
        if tipo in ("descenso", "descenso_administrativo"):
            return "descendieron"
        if tipo in MID_TOURNAMENT:
            return "salieron_en_torneo"
    if hacia_liga == liga:
        if tipo in ENTRY_TYPES and row_season == season:
            return "repuestos"
        if tipo == "ascenso" and row_season == season - 1:
            return "llegaron_por_ascenso"
        if tipo in ("descenso", "descenso_administrativo") and row_season == season - 1:
            return "llegaron_por_descenso"
    return None


def _where(row: pd.Series) -> str:
    return f"{row['club_id']} · {row['liga']} {row['temporada']} · {row['tipo']}"


def _presence(seasons: pd.DataFrame) -> dict[tuple[str, int], set[str]]:
    return {(liga, int(season)): set(group["club_id"]) for (liga, season), group in seasons.groupby(["liga", "season"])}


def _row_errors(movements: pd.DataFrame, club_ids: set[str]) -> list[str]:
    errors: list[str] = []
    allowed = {"tipo": MOVEMENT_TYPES, "liga": LIGAS, "momento": MOMENTS, "desde_liga": DESTINOS, "hacia_liga": DESTINOS, "confianza": CONFIDENCE}
    for _, row in movements.iterrows():
        for column, values in allowed.items():
            if row[column] not in values:
                errors.append(f"{_where(row)}: {column} «{row[column]}» no es válido ({', '.join(values)})")
        for column in ("motivo", "fuentes"):
            if not str(row[column]).strip():
                errors.append(f"{_where(row)}: falta {column}")
        if row["club_id"] not in club_ids:
            errors.append(f"{_where(row)}: el club no existe en club_seasons")
    for _, row in movements[movements.duplicated(["club_id", "liga", "temporada", "tipo"], keep="first")].iterrows():
        errors.append(f"{_where(row)}: fila repetida")
    return errors


def _destination_errors(movements: pd.DataFrame, present: dict[tuple[str, int], set[str]]) -> list[str]:
    errors: list[str] = []
    for _, row in movements[movements["tipo"].isin(LEVEL_TYPES) & movements["hacia_liga"].isin(LIGAS)].iterrows():
        target = present.get((row["hacia_liga"], int(row["temporada"]) + 1))
        if target is not None and row["club_id"] not in target:
            errors.append(f"{_where(row)}: no aparece en {row['hacia_liga']} {int(row['temporada']) + 1}")
    return errors


def _mid_tournament_errors(movements: pd.DataFrame, seasons: pd.DataFrame) -> list[str]:
    bounds: dict[tuple[str, int], tuple[str | None, str | None]] = {}
    for (liga, season), group in seasons.groupby(["liga", "season"]):
        firsts = [value for value in group["first_date"] if isinstance(value, str)]
        lasts = [value for value in group["last_date"] if isinstance(value, str)]
        bounds[(liga, int(season))] = (min(firsts) if firsts else None, max(lasts) if lasts else None)
    errors: list[str] = []
    for _, row in movements[movements["tipo"].isin(MID_TOURNAMENT)].iterrows():
        if row["momento"] == "fin_de_temporada":
            errors.append(f"{_where(row)}: un {row['tipo']} no ocurre al fin de la temporada")
        if row["momento"] == "a_mitad_de_torneo" and not str(row["partidos_afectados"]).strip():
            errors.append(f"{_where(row)}: a mitad de torneo debe citar los partidos afectados")
        first, last = bounds.get((row["liga"], int(row["temporada"])), (None, None))
        if row["fecha"] and ((first and row["fecha"] < first) or (last and row["fecha"] > last)):
            errors.append(f"{_where(row)}: la fecha {row['fecha']} cae fuera de la temporada ({first} a {last})")
    return errors


def _reference_errors(movements: pd.DataFrame, known_refs: set[str]) -> list[str]:
    errors: list[str] = []
    for _, row in movements.iterrows():
        for ref in (part.strip() for part in str(row["partidos_afectados"]).split(";") if part.strip()):
            if ref not in known_refs:
                errors.append(f"{_where(row)}: el partido «{ref}» no existe")
    return errors


def _gap(season: int, kind: str, scope: str, reason: str) -> dict[str, object]:
    return {"season": season, "kind": kind, "scope": scope, "reason": reason, "source": ""}


def _unexplained(present: dict[tuple[str, int], set[str]], movements: pd.DataFrame) -> list[dict[str, object]]:
    def exit_explained(club: str, liga: str, season: int) -> bool:
        mask = (movements["club_id"] == club) & (movements["desde_liga"] == liga) & (movements["temporada"] == season) & movements["tipo"].isin(EXIT_TYPES)
        return bool(mask.any())

    def entry_explained(club: str, liga: str, season: int) -> bool:
        by_level = movements["tipo"].isin(LEVEL_TYPES) & (movements["temporada"] == season - 1)
        by_entry = movements["tipo"].isin(ENTRY_TYPES) & (movements["temporada"] == season)
        return bool(((movements["club_id"] == club) & (movements["hacia_liga"] == liga) & (by_level | by_entry)).any())

    gaps: list[dict[str, object]] = []
    for liga in LIGAS:
        years = sorted(season for (name, season) in present if name == liga)
        for before, after in zip(years, years[1:]):
            if after != before + 1:
                continue
            for club in sorted(present[(liga, before)] - present[(liga, after)]):
                if not exit_explained(club, liga, before):
                    gaps.append(_gap(after, "movimiento_sin_explicar", f"{liga}:{club}", f"salió de {liga} tras {before} y ningún movimiento lo explica"))
            for club in sorted(present[(liga, after)] - present[(liga, before)]):
                if not entry_explained(club, liga, after):
                    gaps.append(_gap(after, "movimiento_sin_explicar", f"{liga}:{club}", f"entró a {liga} en {after} y ningún movimiento lo explica"))
    return gaps


def validate_movements(seasons: pd.DataFrame, movements: pd.DataFrame, known_refs: set[str] | None = None) -> Findings:
    """Cruza los movimientos con las plantillas. Errores (bloquean): valores inválidos, destino que no se cumple, retiros sin partidos o fuera de fecha, partidos que no existen.
    Huecos (avisan): entradas y salidas sin movimiento, y movimientos de confianza baja."""
    present = _presence(seasons)
    errors = _row_errors(movements, set(seasons["club_id"])) + _destination_errors(movements, present) + _mid_tournament_errors(movements, seasons)
    if known_refs is not None:
        errors += _reference_errors(movements, known_refs)
    gaps = _unexplained(present, movements)
    for _, row in movements[movements["confianza"] == "baja"].iterrows():
        gaps.append(_gap(int(row["temporada"]), "movimiento_baja_confianza", f"{row['liga']}:{row['club_id']}", f"{row['tipo']} sin confirmar: {row['motivo']}"))
    return Findings(errors, gaps)
