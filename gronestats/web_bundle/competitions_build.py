"""Constructor del bundle de competiciones (Liga 2 y Liga 3): lee los parquets `curated` de dechalaca y escribe un release inmutable.

Solo lee archivos locales: nunca pide páginas de dechalaca. Las correcciones manuales viven en los CSV de apoyo versionados
(``competiciones_*.csv``), no en el código.

Esta primera parte cubre la identidad (``club_key``, ``match_id``, ``slug``) y las tablas de partido, goles, alineaciones, tarjetas y técnicos.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

import pandas as pd

from gronestats.analysis.standings import tournament_table
from gronestats.scrapers.dechalaca.normalize import canonical_club, load_club_aliases

from .competitions_schema import COLUMN_TYPES, LIGAS, PALETTE, PHASE_NAMES
from .competitions_structure import GapRule, Group, assign_groups, slugify

SOURCE_TABLES = ("matches", "goals", "lineups", "cards", "coaches")


# --- tipos ---------------------------------------------------------------

def _typed(frame: pd.DataFrame, name: str) -> pd.DataFrame:
    """Columnas en el orden del esquema y con su dtype fijo aunque la tabla esté vacía (DuckDB infiere NULL si no)."""
    out: dict[str, pd.Series] = {}
    for column, kind in COLUMN_TYPES[name].items():
        series = frame[column] if column in frame.columns else pd.Series([pd.NA] * len(frame), index=frame.index, dtype="object")
        if kind == "Int64":
            series = series.astype("Int64") if pd.api.types.is_integer_dtype(series) else pd.to_numeric(series, errors="coerce").astype("float64").round().astype("Int64")
        elif kind == "boolean":
            series = series.astype("boolean")
        elif kind == "float64":
            series = pd.to_numeric(series, errors="coerce").astype("float64")
        else:
            series = series.astype("string")
        out[column] = series.reset_index(drop=True)
    return pd.DataFrame(out)


# --- identidad -----------------------------------------------------------

def club_key(name: object) -> str:
    """Nombre canónico plegado con guiones; global entre ligas y temporadas."""
    return slugify(name)


def club_color(key: str) -> str:
    return PALETTE[int(hashlib.sha1(key.encode("utf-8")).hexdigest(), 16) % len(PALETTE)]


def match_id_of(liga: str, season: int, match_key: str) -> int:
    """Id interno (para unir tablas) estable por liga, temporada y `match_key`. No aparece en las URLs."""
    return int(hashlib.sha1(f"{liga}|{season}|{match_key}".encode("utf-8")).hexdigest()[:12], 16)


def club_aliases(alias_path: Path | None) -> dict[str, dict[str, str]]:
    """Alias de club por slug de liga."""
    return {liga: load_club_aliases(alias_path, folder) for liga, folder in LIGAS.items()}


def _blank(value: object) -> bool:
    return value is None or bool(pd.isna(value)) or str(value).strip() == ""


# --- origen --------------------------------------------------------------

@dataclass
class Source:
    liga: str
    season: int
    matches: pd.DataFrame
    goals: pd.DataFrame
    lineups: pd.DataFrame
    cards: pd.DataFrame
    coaches: pd.DataFrame
    quality: pd.DataFrame


def curated_dir(data_root: Path, liga: str, season: int) -> Path:
    return Path(data_root) / LIGAS[liga] / str(season) / "dechalaca" / "curated"


def load_source(data_root: Path, liga: str, season: int) -> Source | None:
    """Los parquets `curated` de una temporada, o None si la carpeta no existe."""
    directory = curated_dir(data_root, liga, season)
    if not (directory / "matches.parquet").exists():
        return None
    frames = {name: pd.read_parquet(directory / f"{name}.parquet") for name in SOURCE_TABLES}
    quality_path = directory / "quality_report.csv"
    quality = pd.read_csv(quality_path, encoding="utf-8-sig") if quality_path.exists() else pd.DataFrame(columns=["severity", "check", "match_uid", "detail"])
    return Source(liga, season, quality=quality, **frames)


# --- tablas de partido ---------------------------------------------------

@dataclass
class MatchTables:
    tables: dict[str, pd.DataFrame]
    raw: pd.DataFrame                  # un partido por fila con `liga, season, fase, match_key, local, visitante` (clubes canónicos) y `match_id`
    uid_to_id: dict[tuple[str, int, str], int]
    notes: list[str] = field(default_factory=list)


def _canonical(frame: pd.DataFrame, column: str, aliases: dict[str, str]) -> pd.Series:
    return frame[column].map(lambda name: "" if _blank(name) else str(canonical_club(str(name).strip(), aliases)))


def _unique_slugs(frame: pd.DataFrame) -> pd.Series:
    """`AAAA-MM-DD-local-visitante` (`sin-fecha` si falta la fecha); sufijo -2, -3 si se repite dentro de (liga, temporada)."""
    base = [f"{date if not _blank(date) else 'sin-fecha'}-{home}-{away}" for date, home, away in zip(frame["date"], frame["home_key"], frame["away_key"])]
    seen: dict[tuple[str, int, str], int] = {}
    slugs = []
    ordered = frame.assign(_base=base).sort_values(["liga", "season", "match_key"], kind="stable")
    result: dict[int, str] = {}
    for index, row in ordered.iterrows():
        key = (row["liga"], int(row["season"]), row["_base"])
        seen[key] = seen.get(key, 0) + 1
        result[index] = row["_base"] if seen[key] == 1 else f"{row['_base']}-{seen[key]}"
    slugs = [result[i] for i in frame.index]
    return pd.Series(slugs, index=frame.index)


def _minutes(starter: bool, minute_in: float, minute_out: float, played: bool) -> float:
    if not played:
        return float("nan")
    end = 90.0 if pd.isna(minute_out) else minute_out
    return max(end - (0.0 if starter or pd.isna(minute_in) else minute_in), 0.0)


def build_match_tables(sources: Iterable[Source], aliases: dict[str, dict[str, str]]) -> MatchTables:
    """`matches`, `goals`, `lineups`, `cards`, `coaches`, `coach_matches` y `teams` (de los clubes que juegan) de las temporadas dadas.

    `phase` y `group_key` de `matches` quedan nulos: los asigna la estructura (`assign_groups`). Un `match_key` repetido o una colisión de `match_id` abortan."""
    match_rows, goal_rows, lineup_rows, card_rows, coach_rows, coach_match_rows = [], [], [], [], [], []
    notes: list[str] = []
    uid_to_id: dict[tuple[str, int, str], int] = {}
    owners: dict[int, tuple[str, int, str]] = {}
    for source in sorted(sources, key=lambda s: (s.liga, s.season)):
        alias = aliases.get(source.liga, {})
        matches = source.matches.copy()
        matches["local"], matches["visitante"] = _canonical(matches, "local", alias), _canonical(matches, "visitante", alias)
        matches["match_key"] = matches["match_key"].astype("string").fillna("")
        for key, count in matches["match_key"].value_counts().items():
            if count > 1:
                raise ValueError(f"{source.liga} {source.season}: match_key repetido ({key!r}, {count} partidos)")
        for uid, key in zip(matches["match_uid"], matches["match_key"]):
            match_id = match_id_of(source.liga, source.season, key)
            owner = owners.setdefault(match_id, (source.liga, source.season, key))
            if owner != (source.liga, source.season, key):
                raise ValueError(f"colisión de match_id {match_id}: {owner} y {(source.liga, source.season, key)}")
            uid_to_id[(source.liga, source.season, uid)] = match_id
        has_sheet = set(source.lineups["match_uid"])
        for row in matches.itertuples():
            weekday_ok = row.dia_semana_ok
            date = None if _blank(row.fecha_iso) else str(row.fecha_iso)
            match_rows.append({
                "match_id": uid_to_id[(source.liga, source.season, row.match_uid)], "liga": source.liga, "season": source.season, "phase": None, "group_key": None,
                "match_key": row.match_key, "date": date, "home_key": club_key(row.local), "away_key": club_key(row.visitante),
                "home_score": row.goles_local, "away_score": row.goles_visitante, "walkover": bool(row.walkover), "has_sheet": row.match_uid in has_sheet,
                "date_ok": date is not None and not (not _blank(weekday_ok) and not bool(weekday_ok)), "venue": None if _blank(row.estadio) else row.estadio,
                "referee": None if _blank(row.arbitro) else row.arbitro, "source_id": row.match_id, "source_url": row.url,
                "fase": row.fase, "local": row.local, "visitante": row.visitante, "match_uid": row.match_uid,
            })
            for side, club in (("local", row.local), ("visitante", row.visitante)):
                key, display = getattr(row, f"dt_{side}_key"), getattr(row, f"dt_{side}_display")
                if not _blank(key):
                    coach_rows.append({"coach_key": str(key).strip(), "name": None if _blank(display) else str(display).strip()})
                    coach_match_rows.append({"match_id": uid_to_id[(source.liga, source.season, row.match_uid)], "club_key": club_key(club), "coach_key": str(key).strip()})

        def link(frame: pd.DataFrame) -> pd.DataFrame:
            known = frame["match_uid"].map(lambda uid: uid_to_id.get((source.liga, source.season, uid)))
            return frame.assign(match_id=known)[known.notna()].reset_index(drop=True)

        goals = link(source.goals)
        goals = goals.assign(minute_num=pd.to_numeric(goals["minuto"], errors="coerce"), order_idx=range(len(goals)))
        for match_id, group in goals.sort_values(["match_id", "minute_num", "order_idx"], na_position="last", kind="stable").groupby("match_id", sort=False):
            for seq, row in enumerate(group.itertuples(), start=1):
                credited = str(canonical_club(row.equipo, alias))
                scorer = row.equipo_jugador if not _blank(row.equipo_jugador) else row.equipo
                goal_rows.append({
                    "match_id": int(match_id), "seq": seq, "club_key": club_key(credited), "scorer_club_key": club_key(canonical_club(scorer, alias)), "player_key": row.player_key,
                    "player": row.jugador_display if not _blank(row.jugador_display) else row.jugador, "minute": row.minute_num, "own_goal": bool(row.es_autogol),
                })
        lineups = link(source.lineups)
        lineups = lineups.assign(club_key=lineups["equipo"].map(lambda name: club_key(canonical_club(name, alias))))
        repeated = int(lineups.duplicated(["match_id", "club_key", "player_key"]).sum())
        if repeated:
            notes.append(f"{source.liga} {source.season}: {repeated} alineaciones repetidas (misma persona, club y partido); se deja la primera")
            lineups = lineups.drop_duplicates(["match_id", "club_key", "player_key"])
        for row in lineups.itertuples():
            played = bool(row.es_titular) or not pd.isna(row.min_entra)
            lineup_rows.append({
                "match_id": int(row.match_id), "club_key": row.club_key, "player_key": row.player_key,
                "player": row.jugador_display if not _blank(row.jugador_display) else row.jugador, "shirt": row.dorsal, "starter": bool(row.es_titular), "played": played,
                "minute_in": row.min_entra, "minute_out": row.min_sale, "minutes": _minutes(bool(row.es_titular), row.min_entra, row.min_sale, played), "rating": row.nota,
            })
        cards = link(source.cards)
        cards = cards.assign(minute_num=pd.to_numeric(cards["minuto"], errors="coerce"), order_idx=range(len(cards)))
        for match_id, group in cards.sort_values(["match_id", "minute_num", "order_idx"], na_position="last", kind="stable").groupby("match_id", sort=False):
            for seq, row in enumerate(group.itertuples(), start=1):
                card_rows.append({
                    "match_id": int(match_id), "seq": seq, "club_key": club_key(canonical_club(row.equipo, alias)), "player_key": row.player_key,
                    "player": row.jugador_display if not _blank(row.jugador_display) else row.jugador, "kind": row.tipo, "minute": row.minute_num,
                })

    raw = pd.DataFrame(match_rows)
    if len(raw):
        raw["slug"] = _unique_slugs(raw)
    matches_table = _typed(raw.sort_values(["liga", "season", "match_key"], kind="stable") if len(raw) else raw, "matches")
    coaches = pd.DataFrame(coach_rows)
    if len(coaches):
        named = coaches.dropna(subset=["name"])
        counts = named.groupby(["coach_key", "name"]).size().reset_index(name="n").sort_values(["coach_key", "n", "name"], ascending=[True, False, True])
        coaches = counts.drop_duplicates("coach_key")[["coach_key", "name"]].merge(coaches[["coach_key"]].drop_duplicates(), on="coach_key", how="outer").sort_values("coach_key")
    coach_matches = pd.DataFrame(coach_match_rows).drop_duplicates(["match_id", "club_key"]) if coach_match_rows else pd.DataFrame(coach_match_rows)
    names = {club_key(n): n for n in dict.fromkeys([*raw.get("local", []), *raw.get("visitante", [])])} if len(raw) else {}
    tables = {
        "matches": matches_table,
        "goals": _typed(pd.DataFrame(goal_rows), "goals"),
        "lineups": _typed(pd.DataFrame(lineup_rows), "lineups"),
        "cards": _typed(pd.DataFrame(card_rows), "cards"),
        "coaches": _typed(coaches, "coaches"),
        "coach_matches": _typed(coach_matches.sort_values(["match_id", "club_key"]) if len(coach_matches) else coach_matches, "coach_matches"),
        "teams": build_teams(names.values()),
    }
    return MatchTables(tables, raw.drop(columns=["slug"], errors="ignore"), uid_to_id, notes)


def build_teams(names: Iterable[str]) -> pd.DataFrame:
    """Un club por `club_key` (el primer nombre que llegó), con su color estable."""
    by_key: dict[str, str] = {}
    for name in names:
        by_key.setdefault(club_key(name), str(name))
    rows = [{"club_key": key, "name": by_key[key], "color": club_color(key)} for key in sorted(by_key)]
    return _typed(pd.DataFrame(rows), "teams")


# --- fases, grupos y posiciones -----------------------------------------

def phase_name(phase: str) -> tuple[str, bool]:
    """Nombre visible de una fase y si hubo que humanizar un slug desconocido (el constructor avisa)."""
    if phase in PHASE_NAMES:
        return PHASE_NAMES[phase], False
    text = phase.replace("-", " ").strip()
    return (text[:1].upper() + text[1:]), True


def assign_matches(built: MatchTables, groups: Iterable[Group], exceptions: dict[tuple[str, int, str], tuple[str, str]]) -> tuple[pd.DataFrame, tuple[str, ...]]:
    """`matches` con `phase` y `group_key` asignados por la estructura; los partidos que no caben quedan con ambos nulos y sus errores se devuelven."""
    matches = built.tables["matches"].copy()
    if built.raw.empty:
        return matches, ()
    assignment = assign_groups(built.raw.rename(columns={"season": "season"}), list(groups), exceptions)
    placed = assignment.matches.set_index("match_id")[["phase", "group_key"]]
    matches["phase"] = matches["match_id"].map(placed["phase"]).astype("string")
    matches["group_key"] = matches["match_id"].map(placed["group_key"]).astype("string")
    return matches, assignment.errors


@dataclass
class StructureTables:
    phases: pd.DataFrame
    groups: pd.DataFrame
    group_teams: pd.DataFrame
    standings: pd.DataFrame
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _group_standings(group: Group, games: pd.DataFrame, adjustments: pd.DataFrame, errors: list[str]) -> pd.DataFrame:
    """La tabla de un grupo con `tournament_table` (ids enteros efímeros por orden de `club_key`)."""
    keys = sorted(group.club_keys)
    ids = {key: number for number, key in enumerate(keys, start=1)}
    scored = games.dropna(subset=["home_score", "away_score"])
    int_matches = pd.DataFrame({
        "home_id": scored["home_key"].map(ids).astype(int), "away_id": scored["away_key"].map(ids).astype(int),
        "home_score": scored["home_score"].astype(int), "away_score": scored["away_score"].astype(int),
    })
    mine = adjustments[(adjustments["liga"] == group.liga) & (adjustments["season"] == group.season) & (adjustments["phase"] == group.phase) & (adjustments["group_key"] == group.key)]
    counters = ("pj", "pg", "pe", "pp", "gf", "gc")
    rows = [{"season": 0, "tournament": "g", "team_id": number, "team": key, **{c: 0 for c in counters}, "points": 0, "motivo": "", "fuente": ""} for key, number in ids.items()]   # los clubes sin partidos salen con ceros
    for row in mine.itertuples():
        key = club_key(row.club)
        if key not in ids:
            errors.append(f"{group.liga} {group.season} {group.phase} «{group.name}»: ajuste sobre un club ajeno al grupo ({row.club})")
            continue
        rows.append({"season": 0, "tournament": "g", "team_id": ids[key], "team": key, **{c: int(getattr(row, c)) for c in counters}, "points": int(row.puntos), "motivo": row.motivo, "fuente": row.fuente})
    table = tournament_table(int_matches, pd.DataFrame(rows), season=0, tournament="g")
    names = {number: key for key, number in ids.items()}
    out = table.assign(club_key=table["team_id"].map(names)).drop(columns="team_id")
    notes: dict[str, list[str]] = {}
    points: dict[str, int] = {}
    for row in mine.itertuples():
        key = club_key(row.club)
        if key in ids:
            points[key] = points.get(key, 0) + int(row.puntos)
            notes.setdefault(key, []).append(row.motivo)
    out["adj_pts"] = out["club_key"].map(points)
    out["adj_note"] = out["club_key"].map(lambda key: "; ".join(notes[key]) if key in notes else None)
    for column, value in (("liga", group.liga), ("season", group.season), ("phase", group.phase), ("group_key", group.key)):
        out[column] = value
    return out


def build_structure_tables(matches: pd.DataFrame, groups: Iterable[Group], adjustments: pd.DataFrame) -> StructureTables:
    """`phases`, `groups`, `group_teams` y `standings` (solo de los grupos `tabla`) a partir de los partidos ya asignados."""
    groups = list(groups)
    errors: list[str] = []
    warnings: list[str] = []
    placed = matches.dropna(subset=["phase", "group_key"])
    phase_rows, group_rows, team_rows, standing_frames = [], [], [], []
    firsts: dict[tuple[str, int, str], int] = {}
    for position, group in enumerate(groups):
        firsts.setdefault((group.liga, group.season, group.phase), position)
    for (liga, season, phase), first in sorted(firsts.items(), key=lambda item: item[1]):
        mine = placed[(placed["liga"] == liga) & (placed["season"] == season) & (placed["phase"] == phase)]
        dates = mine["date"].dropna()
        name, guessed = phase_name(phase)
        if guessed:
            warnings.append(f"{liga} {season}: fase {phase!r} sin nombre conocido; se muestra «{name}»")
        phase_rows.append({"liga": liga, "season": season, "phase": phase, "name": name, "n_matches": len(mine),
                           "first_date": dates.min() if len(dates) else None, "last_date": dates.max() if len(dates) else None, "_first": first})
    phases = pd.DataFrame(phase_rows)
    if len(phases):
        phases["_sort"] = phases["first_date"].fillna("9999-99-99")
        phases = phases.sort_values(["liga", "season", "_sort", "_first"], kind="stable")
        phases["ordinal"] = phases.groupby(["liga", "season"]).cumcount() + 1
    ordinals: dict[tuple[str, int, str], int] = {}
    for group in groups:
        key = (group.liga, group.season, group.phase)
        ordinals[key] = ordinals.get(key, 0) + 1
        games = placed[(placed["liga"] == group.liga) & (placed["season"] == group.season) & (placed["phase"] == group.phase) & (placed["group_key"] == group.key)]
        group_rows.append({
            "liga": group.liga, "season": group.season, "phase": group.phase, "group_key": group.key, "name": group.name, "kind": group.kind, "legs": group.legs,
            "ordinal": ordinals[key], "n_clubs": len(group.clubs), "n_matches": len(games), "n_expected": group.n_expected,
        })
        team_rows.extend({"liga": group.liga, "season": group.season, "phase": group.phase, "group_key": group.key, "club_key": club_key(club)} for club in group.clubs)
        if group.kind == "tabla":
            standing_frames.append(_group_standings(group, games, adjustments, errors))
    standings = pd.concat(standing_frames, ignore_index=True) if standing_frames else pd.DataFrame()
    return StructureTables(
        _typed(phases, "phases"), _typed(pd.DataFrame(group_rows), "groups"), _typed(pd.DataFrame(team_rows), "group_teams"), _typed(standings, "standings"), errors, warnings,
    )


# --- huecos conocidos ----------------------------------------------------

UNEXPLAINED = "sin_explicar"


def quality_frame(sources: Iterable[Source], uid_to_id: dict[tuple[str, int, str], int]) -> pd.DataFrame:
    """Las filas de `quality_report.csv` de todas las temporadas, con `match_id` (nulo si la ficha no está en el bundle)."""
    frames = []
    for source in sources:
        quality = source.quality
        if quality.empty:
            continue
        ids = quality["match_uid"].map(lambda uid: uid_to_id.get((source.liga, source.season, uid)))
        frames.append(pd.DataFrame({"liga": source.liga, "season": source.season, "severity": quality["severity"], "match_id": ids, "check": quality["check"], "detail": quality["detail"]}))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["liga", "season", "severity", "match_id", "check", "detail"])


def _pair_rule(rules: list[GapRule], group: Group, home: str, away: str) -> GapRule | None:
    """La regla `pareja` más específica (más campos fijados) que cubre a la pareja; a igualdad, la primera del archivo."""
    best: tuple[int, GapRule] | None = None
    for rule in rules:
        if rule.tipo != "pareja" or rule.liga != group.liga or rule.season != group.season:
            continue
        if rule.phase and rule.phase != group.phase or rule.group_key and rule.group_key != group.key:
            continue
        names = {home, away}
        if rule.club and club_key(rule.club) not in names or rule.rival and club_key(rule.rival) not in names:
            continue
        weight = sum(bool(x) for x in (rule.phase, rule.group_key, rule.club, rule.rival))
        if best is None or weight > best[0]:
            best = (weight, rule)
    return best[1] if best else None


def _match_rule(rules: list[GapRule], liga: str, season: int, match_key: str) -> GapRule | None:
    return next((r for r in rules if r.tipo == "partido" and r.liga == liga and r.season == season and r.match_key == match_key), None)


def _gap(group: object, kind: str, rule: GapRule | None, scope: str, home: object = None, away: object = None, match_id: object = None, fallback: str = "") -> dict:
    liga, season, phase, key = group
    return {
        "liga": liga, "season": season, "phase": phase, "group_key": key, "kind": kind, "category": rule.category if rule else UNEXPLAINED, "home_key": home, "away_key": away,
        "match_id": match_id, "scope": scope, "reason": rule.reason if rule else fallback, "source": rule.evidence if rule else None,
    }


def build_known_gaps(groups: Iterable[Group], matches: pd.DataFrame, rules: list[GapRule], quality: pd.DataFrame) -> pd.DataFrame:
    """Los huecos del bundle: parejas esperadas sin partido, fichas sin hoja y errores de calidad abiertos (los avisos `warn` no son huecos).

    * Parejas esperadas: un grupo con 2 vueltas espera cada pareja ordenada (local, visitante); con 1 vuelta, cada pareja sin orden. Una pareja repetida
      más veces de las que prevé el formato no es hueco: la validación la señala como error.
    * Motivo: la regla más específica de `competiciones_huecos.csv`; sin regla, `sin_explicar`."""
    rows: list[dict] = []
    placed = matches.dropna(subset=["phase", "group_key"])
    for group in groups:
        mine = placed[(placed["liga"] == group.liga) & (placed["season"] == group.season) & (placed["phase"] == group.phase) & (placed["group_key"] == group.key)]
        played = {(r.home_key, r.away_key) for r in mine.itertuples()}
        keys = [club_key(c) for c in group.clubs]
        ident = (group.liga, group.season, group.phase, group.key)
        for i, a in enumerate(keys):
            for b in keys[i + 1:]:
                pairs = [(a, b), (b, a)] if group.legs == 2 else [(a, b)]
                for home, away in pairs:
                    present = (home, away) in played if group.legs == 2 else bool({(a, b), (b, a)} & played)
                    if not present:
                        rows.append(_gap(ident, "partido_faltante", _pair_rule(rules, group, home, away), "pareja", home, away))
    for row in placed[~placed["has_sheet"].astype(bool) & ~placed["walkover"].astype(bool)].itertuples():
        rule = _match_rule(rules, row.liga, int(row.season), row.match_key)
        rows.append(_gap((row.liga, row.season, row.phase, row.group_key), "hoja_faltante", rule, "partido", row.home_key, row.away_key, row.match_id, "la ficha no trae hoja de alineaciones"))
    by_id = matches.set_index("match_id")
    for row in quality[quality["severity"] == "error"].itertuples():
        known = not pd.isna(row.match_id) and int(row.match_id) in by_id.index
        match = by_id.loc[int(row.match_id)] if known else None
        rule = _match_rule(rules, row.liga, int(row.season), match["match_key"]) if known else None
        ident = (row.liga, row.season, match["phase"] if known else None, match["group_key"] if known else None)
        rows.append(_gap(ident, "error_calidad", rule, "partido", match["home_key"] if known else None, match["away_key"] if known else None,
                         int(row.match_id) if known else None, f"{row.check}: {row.detail}"))
    return _typed(pd.DataFrame(rows), "known_gaps")
