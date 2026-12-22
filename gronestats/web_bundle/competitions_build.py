"""Constructor del bundle de competiciones (Liga 2 y Liga 3): lee los parquets `curated` de dechalaca y escribe un release inmutable.

Solo lee archivos locales: nunca pide páginas de dechalaca. Las correcciones manuales viven en los CSV de apoyo versionados
(``competiciones_*.csv``), no en el código.

Esta primera parte cubre la identidad (``club_key``, ``match_id``, ``slug``) y las tablas de partido, goles, alineaciones, tarjetas y técnicos.
"""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Iterable

import pandas as pd

from gronestats.analysis.standings import tournament_table
from gronestats.scrapers.dechalaca.normalize import canonical_club, load_club_aliases

from .competitions_schema import COLUMN_TYPES, LIGA_NAMES, LIGAS, OPTIONAL_SOURCE_COLUMNS, PALETTE, PHASE_NAMES, PLAYER_ID_CONFIDENCES
from .competitions_structure import GapRule, Group, MatchAction, assign_groups, slugify, where
from .match_notes import NOTES_FILE, attach_competition_notes, load_match_notes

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


def _pens(value: object) -> int | None:
    """Los penales de un lado del curado como entero, o None si no hay dato (nulo o vacío)."""
    return None if _blank(value) else int(float(value))


def with_penalty_columns(matches: pd.DataFrame) -> pd.DataFrame:
    """`matches` del curado con `penales_local` y `penales_visitante` (``Int64``, nulas si el origen no las trae: temporada sin reprocesar). Devuelve una copia si falta alguna; si no, la misma."""
    missing = [column for column in OPTIONAL_SOURCE_COLUMNS["matches"] if column not in matches.columns]
    if not missing:
        return matches
    return matches.assign(**{column: pd.array([pd.NA] * len(matches), dtype="Int64") for column in missing})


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


def apply_match_actions(sources: list[Source], actions: Iterable[MatchAction]) -> tuple[list[Source], list[str], dict[str, int]]:
    """Aplica las acciones de `competiciones_partidos.csv` a los parquets ya leídos, antes de construir nada.

    * `mover` a otra liga o temporada: el partido pasa con sus goles, alineaciones, tarjetas y filas de calidad a la fuente destino, así que su `match_id`
      se calcula con la liga y la temporada destino y no queda ninguna fila en el origen (no se cuenta dos veces ni deja huérfanos). Un `mover` dentro de la
      misma temporada no transfiere nada: solo fija el grupo (`load_match_exceptions`).
    * `excluir`: el partido y todo lo suyo se descartan.
    * `fechar`: un partido que la fuente trae sin fecha recibe la `fecha` de la acción y su `match_key` se recalcula (`fecha|local|visitante`); no toca el marcador ni pisa una fecha existente.
    * `agregar`: un partido jugado que la fuente no trae entra a la temporada con su fecha y marcador, sin ficha (sin goles ni alineaciones). Si ya existe uno con esa clave, es un error.
    Una acción cuyo origen no está entre las temporadas cargadas no se aplica. Devuelve las fuentes nuevas, los errores y `{moved, excluded}`."""
    by_key = {(s.liga, s.season): replace(s, matches=s.matches.copy(), goals=s.goals.copy(), lineups=s.lineups.copy(), cards=s.cards.copy(), quality=s.quality.copy()) for s in sources}
    errors: list[str] = []
    counts = {"moved": 0, "excluded": 0, "added": 0, "dated": 0}
    for action in actions:
        origin = by_key.get((action.liga, action.season))
        if origin is None:
            continue
        what = f"el partido {action.match_key} de {LIGA_NAMES[action.liga]} {action.season}"
        if action.action == "agregar":
            if (origin.matches["match_key"] == action.match_key).any():
                errors.append(f"no se puede agregar {what}: ya existe en esa temporada (quitar la fila de competiciones_partidos.csv)")
                continue
            row = {column: None for column in origin.matches.columns}
            row.update({
                "match_uid": f"manual-{action.match_key}", "match_id": f"manual-{action.match_key}", "fase": action.phase, "fecha": action.date, "fecha_iso": action.date, "local": action.home,
                "visitante": action.away, "goles_local": action.home_goals, "goles_visitante": action.away_goals, "url": "", "walkover": bool(action.walkover), "dia_semana_ok": None, "match_key": action.match_key,
            })
            origin.matches = pd.concat([origin.matches, pd.DataFrame([row]).astype(origin.matches.dtypes.to_dict(), errors="ignore")], ignore_index=True)
            counts["added"] += 1
            continue
        if action.action == "fechar":
            at = origin.matches["match_key"] == action.match_key
            if not at.any():
                errors.append(f"no se puede fechar {what}: no existe en esa temporada")
                continue
            if not origin.matches.loc[at, "fecha_iso"].map(lambda value: value is None or (isinstance(value, float) and value != value) or str(value).strip() in ("", "<NA>", "nan")).all():
                errors.append(f"no se puede fechar {what}: ya tiene fecha (quitar la fila de competiciones_partidos.csv)")
                continue
            new_key = f"{action.date}{action.match_key[action.match_key.index('|'):]}"
            if (origin.matches["match_key"] == new_key).any():
                errors.append(f"no se puede fechar {what}: ya existe otro partido con la clave {new_key}")
                continue
            origin.matches.loc[at, ["fecha", "fecha_iso", "match_key"]] = [action.date, action.date, new_key]
            counts["dated"] += 1
            continue
        uids = set(origin.matches.loc[origin.matches["match_key"] == action.match_key, "match_uid"])
        if not uids:
            errors.append(f"no se puede {action.action} {what}: no existe en esa temporada")
            continue
        destination = by_key.get((action.dest_liga, action.dest_season))
        if action.action == "mover":
            if destination is origin:
                continue
            if destination is None:
                errors.append(f"no se puede mover {what}: el destino ({LIGA_NAMES[action.dest_liga]} {action.dest_season}) no tiene datos cargados")
                continue
            if uids & set(destination.matches["match_uid"]):
                errors.append(f"no se puede mover {what}: el destino ya tiene un partido con la misma ficha")
                continue
        for name in ("matches", "goals", "lineups", "cards", "quality"):
            frame = getattr(origin, name)
            taken = frame["match_uid"].isin(uids)
            if action.action == "mover":
                setattr(destination, name, pd.concat([getattr(destination, name), frame[taken]], ignore_index=True))
            setattr(origin, name, frame[~taken].reset_index(drop=True))
        counts["moved" if action.action == "mover" else "excluded"] += 1
    return list(by_key.values()), errors, counts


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

    `phase` y `group_key` de `matches` quedan nulos: los asigna la estructura (`assign_groups`). Un `match_key` repetido o una colisión de `match_id` abortan. Los penales del curado
    (`penales_local` y `penales_visitante`, opcionales) pasan a `home_pens` y `away_pens` con la orientación local-visitante del partido; sin esas columnas quedan nulos."""
    match_rows, goal_rows, lineup_rows, card_rows, coach_rows, coach_match_rows = [], [], [], [], [], []
    notes: list[str] = []
    uid_to_id: dict[tuple[str, int, str], int] = {}
    owners: dict[int, tuple[str, int, str]] = {}
    for source in sorted(sources, key=lambda s: (s.liga, s.season)):
        alias = aliases.get(source.liga, {})
        matches = with_penalty_columns(source.matches).copy()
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
                "home_score": row.goles_local, "away_score": row.goles_visitante, "home_pens": _pens(row.penales_local), "away_pens": _pens(row.penales_visitante),
                "walkover": bool(row.walkover), "has_sheet": row.match_uid in has_sheet,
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
        # `seq`: el lugar de la fila en la lista de su club (el orden de la ficha sigue la cancha: arquero, defensas, medios, delanteros). Se cuenta sobre la fuente en su orden original,
        # con los titulares y los suplentes juntos y por club canónico (dos grafías de un club en un partido son una sola lista), antes de `link` (que solo descarta partidos enteros
        # y conserva el orden) y de `dedupe_lineups` (que quita filas: el hueco que deja es la fila repetida, no se renumera).
        sheet = source.lineups.assign(club_key=source.lineups["equipo"].map(lambda name: club_key(canonical_club(name, alias))))
        sheet["seq"] = sheet.groupby(["match_uid", "club_key"], sort=False).cumcount()
        lineups, repeated = dedupe_lineups(link(sheet))
        if repeated:
            notes.append(f"{where(source.liga, source.season)}: {repeated} alineaciones repetidas (misma persona, club y partido); se deja la del dorsal habitual del jugador")
        for row in lineups.itertuples():
            played = bool(row.es_titular) or not pd.isna(row.min_entra)
            lineup_rows.append({
                "match_id": int(row.match_id), "club_key": row.club_key, "player_key": row.player_key,
                "player": row.jugador_display if not _blank(row.jugador_display) else row.jugador, "shirt": row.dorsal, "starter": bool(row.es_titular), "played": played,
                "minute_in": row.min_entra, "minute_out": row.min_sale, "minutes": _minutes(bool(row.es_titular), row.min_entra, row.min_sale, played), "rating": row.nota, "seq": row.seq,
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


_LINEUP_KEY = ["match_id", "club_key", "player_key"]


def dedupe_lineups(lineups: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Deja una sola fila por (partido, club, jugador) y dice cuántas quitó.

    Un mismo nombre dos veces en la misma alineación es un error de la ficha (o dos homónimos de un mismo club, que no se pueden distinguir). Se conserva la fila con el dorsal habitual del
    jugador en el club, calculado con los partidos sin duplicado: la otra suele ser un dorsal que no usa nunca más. Sin historia de dorsal, la primera. La identidad de un jugador es club más
    `player_key`: el mismo nombre en dos clubes son dos personas y nunca se mezcla."""
    repeated = lineups.duplicated(_LINEUP_KEY, keep=False)
    if not repeated.any():
        return lineups, 0
    usual = lineups[~repeated].dropna(subset=["dorsal"]).groupby(["club_key", "player_key"])["dorsal"].agg(lambda shirts: shirts.mode().iloc[0])
    ranked = lineups.assign(
        _usual=[0 if usual.get((club, key)) == shirt else 1 for club, key, shirt in zip(lineups["club_key"], lineups["player_key"], lineups["dorsal"])], _order=range(len(lineups)),
    )
    kept = ranked.sort_values(_LINEUP_KEY + ["_usual", "_order"], kind="stable").drop_duplicates(_LINEUP_KEY).sort_values("_order").drop(columns=["_usual", "_order"])
    return kept, len(lineups) - len(kept)


def build_teams(names: Iterable[str]) -> pd.DataFrame:
    """Un club por `club_key` (el primer nombre que llegó), con su color estable."""
    by_key: dict[str, str] = {}
    for name in names:
        by_key.setdefault(club_key(name), str(name))
    rows = [{"club_key": key, "name": by_key[key], "color": club_color(key)} for key in sorted(by_key)]
    return _typed(pd.DataFrame(rows), "teams")


def load_club_ids(path: Path) -> dict[str, int]:
    """``club_key -> id de equipo de SofaScore`` de `competiciones_escudos.csv` (``club_key,team_id,...``); sin archivo, ninguno.

    Un id en dos clubes es un error: el escudo sería de otro. La excepción es una filial «B» de un club de Liga 1, que usa el escudo del principal: su fila lo declara en `filial_de`."""
    path = Path(path)
    if not path.exists():
        return {}
    ids: dict[str, int] = {}
    owner: dict[int, str] = {}
    branches: set[str] = set()
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            key, raw = (row.get("club_key") or "").strip(), (row.get("team_id") or "").strip()
            if not key or not raw:
                continue
            team_id = int(raw)
            is_branch = bool((row.get("filial_de") or "").strip())
            if team_id in owner and owner[team_id] != key and not (is_branch or owner[team_id] in branches):
                raise ValueError(f"{path.name}: id de SofaScore repetido ({team_id} en {owner[team_id]} y {key})")
            ids[key] = team_id
            owner.setdefault(team_id, key)
            if is_branch:
                branches.add(key)
    return ids


def load_crest_ids(path: Path) -> dict[str, int]:
    """``club_key -> id del escudo`` de la columna `crest_id` de `competiciones_escudos.csv`, solo de los clubes que la llenan (una filial «B» usa el escudo de su club principal)."""
    path = Path(path)
    if not path.exists():
        return {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return {row["club_key"].strip(): int(row["crest_id"]) for row in csv.DictReader(handle) if (row.get("club_key") or "").strip() and (row.get("crest_id") or "").strip()}


def attach_team_ids(teams: pd.DataFrame, ids: dict[str, int], crest_ids: dict[str, int] | None = None) -> pd.DataFrame:
    """`teams` con `team_id` (el id de SofaScore del club, el de sus partidos) y `crest_id` (el del escudo si es otro): Int64, nulos si no se conocen. Las claves ajenas al bundle se ignoran."""
    out = teams.copy()
    out["team_id"] = out["club_key"].map(ids)
    out["crest_id"] = out["club_key"].map(crest_ids or {})
    return _typed(out, "teams")


PLAYER_IDS_FILE = "competiciones_jugadores_ids.csv"   # lo genera ``scripts/ids_jugadores_competiciones.py``; ``gronestats/analysis/competition_player_ids.py`` explica cómo se infiere cada id
PLAYER_ID_COLUMNS = ("liga", "season", "club_key", "player_key", "sofascore_player_id", "confidence")
PLAYER_ID_KEY = ["liga", "season", "club_key", "player_key"]
MAX_ID_ERRORS = 5   # las filas malas que se citan una por una; el resto se resume


def load_player_ids(path: Path) -> tuple[pd.DataFrame, list[str]]:
    """``player_ids`` de `competiciones_jugadores_ids.csv` (utf-8 con BOM) y los problemas del archivo; sin archivo, la tabla vacía y ningún problema.

    Una fila mala (liga desconocida, temporada o id que no son enteros, id no positivo, clave en blanco, confianza distinta de `alta`/`media` o clave repetida: se conserva la primera) se deja fuera y
    se informa con su línea. Es un error en estricto y un aviso en borrador, como el resto de los CSV de apoyo: el release nunca lleva una fila que el validador rechazaría."""
    path = Path(path)
    if not path.exists():
        return _typed(pd.DataFrame(), "player_ids"), []
    errors: list[str] = []
    rows: list[dict] = []
    first_line: dict[tuple, int] = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = [column for column in PLAYER_ID_COLUMNS if column not in (reader.fieldnames or [])]
        if missing:
            return _typed(pd.DataFrame(), "player_ids"), [f"{path.name}: faltan las columnas {missing}"]
        for line, row in enumerate(reader, start=2):
            cell = {column: (row.get(column) or "").strip() for column in PLAYER_ID_COLUMNS}
            problem = None
            if cell["liga"] not in LIGAS:
                problem = f"liga {cell['liga']!r} desconocida (usar {', '.join(LIGAS)})"
            elif not (cell["season"].isascii() and cell["season"].isdigit()):
                problem = f"season {cell['season']!r} no es un año entero"
            elif not cell["club_key"] or not cell["player_key"]:
                problem = "club_key o player_key en blanco"
            elif not (cell["sofascore_player_id"].isascii() and cell["sofascore_player_id"].isdigit()) or int(cell["sofascore_player_id"]) <= 0:
                problem = f"sofascore_player_id {cell['sofascore_player_id']!r} no es un entero positivo"
            elif cell["confidence"] not in PLAYER_ID_CONFIDENCES:
                problem = f"confidence {cell['confidence']!r} no es {' ni '.join(PLAYER_ID_CONFIDENCES)}"
            else:
                key = (cell["liga"], int(cell["season"]), cell["club_key"], cell["player_key"])
                if key in first_line:
                    problem = f"repite la clave (liga, season, club_key, player_key) de la línea {first_line[key]}"
                else:
                    first_line[key] = line
                    rows.append({"liga": key[0], "season": key[1], "club_key": key[2], "player_key": key[3], "player_id": int(cell["sofascore_player_id"]), "confidence": cell["confidence"]})
            if problem:
                errors.append(f"{path.name}: línea {line}: {problem}")
    if len(errors) > MAX_ID_ERRORS:
        errors = [*errors[:MAX_ID_ERRORS], f"{path.name}: y {len(errors) - MAX_ID_ERRORS} más con problemas parecidos"]
    frame = pd.DataFrame(rows, columns=list(COLUMN_TYPES["player_ids"]))
    return _typed(frame.sort_values(PLAYER_ID_KEY, kind="stable").reset_index(drop=True), "player_ids"), errors


def build_player_ids(ids: pd.DataFrame, lineups: pd.DataFrame, matches: pd.DataFrame) -> tuple[pd.DataFrame, dict[tuple[str, int], int]]:
    """La tabla `player_ids` y cuántas filas se dejaron fuera por (liga, temporada): las que no tienen alineación en el paquete.

    «Alineación» es una fila de `lineups` para (liga, temporada, club, jugador), con `matches` para saber la liga y la temporada de cada partido; jugara o no (el id se infirió de la lista de la
    ficha y la API solo enseña la foto de quien tiene partidos). Una fila sin ella no tiene a qué colgarse (otra temporada, otro club, un jugador que la ficha no trae): el validador la rechazaría."""
    owner = lineups[["match_id", "club_key", "player_key"]].merge(matches[["match_id", "liga", "season"]], on="match_id")
    present = set(zip(owner["liga"], owner["season"].astype(int), owner["club_key"], owner["player_key"]))
    aligned = pd.Series([(liga, int(season), club, key) in present for liga, season, club, key in zip(ids["liga"], ids["season"], ids["club_key"], ids["player_key"])], index=ids.index, dtype=bool)
    left_out = ids[~aligned]
    counts: dict[tuple[str, int], int] = {}
    for liga, season in zip(left_out["liga"], left_out["season"]):
        counts[(liga, int(season))] = counts.get((liga, int(season)), 0) + 1
    return _typed(ids[aligned].reset_index(drop=True), "player_ids"), counts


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
            errors.append(f"{where(group.liga, group.season, group.phase, group.name)}: ajuste sobre un club ajeno al grupo ({row.club})")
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
            warnings.append(f"{where(liga, season)}: la fase «{phase}» no tiene nombre conocido; se muestra «{name}»")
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


WALKOVER_CATEGORIES = ("retiro", "descalificacion")   # un club retirado o descalificado pierde por W.O. 3-0 los partidos que le faltaban


def _is_out(rules: list[GapRule], group: Group, key: str) -> bool:
    """¿El club está retirado o descalificado en este grupo? (alguna regla `pareja` suya de retiro o descalificación cubre el grupo)"""
    for rule in rules:
        if rule.tipo != "pareja" or rule.liga != group.liga or rule.season != group.season or rule.category not in WALKOVER_CATEGORIES or not rule.club:
            continue
        if rule.phase and rule.phase != group.phase or rule.group_key and rule.group_key != group.key:
            continue
        if club_key(rule.club) == key:
            return True
    return False


def add_walkovers(matches: pd.DataFrame, groups: Iterable[Group], rules: list[GapRule]) -> pd.DataFrame:
    """Suma a `matches` los partidos que un club retirado o descalificado no jugó, como victoria del rival por W.O. 3-0 (sin ficha, sin fecha, `walkover`).

    Es la regla de las tablas oficiales: la tabla cuenta esos partidos como 3-0. Solo valen las reglas de retiro y descalificación (`competiciones_huecos.csv`); si los dos clubes de una
    pareja están fuera, nadie gana y no se inventa el partido. Un partido ya agregado no deja de ser hueco por su cuenta: como ahora existe, `build_known_gaps` ya no lo reporta."""
    placed = matches.dropna(subset=["phase", "group_key"])
    added: list[dict] = []
    taken = set(zip(matches["liga"], matches["season"], matches["slug"]))
    for group in groups:
        mine = placed[(placed["liga"] == group.liga) & (placed["season"] == group.season) & (placed["phase"] == group.phase) & (placed["group_key"] == group.key)]
        played = {(r.home_key, r.away_key) for r in mine.itertuples()}
        keys = [club_key(c) for c in group.clubs]
        for i, a in enumerate(keys):
            for b in keys[i + 1:]:
                pairs = [(a, b), (b, a)] if group.legs == 2 else [(a, b)]
                for home, away in pairs:
                    present = (home, away) in played if group.legs == 2 else bool({(a, b), (b, a)} & played)
                    if present:
                        continue
                    rule = _pair_rule(rules, group, home, away)
                    out_home, out_away = (_is_out(rules, group, home), _is_out(rules, group, away)) if rule is not None and rule.category in WALKOVER_CATEGORIES else (False, False)
                    if out_home == out_away:   # nadie fuera (otra causa del hueco) o los dos fuera (sin ganador)
                        continue
                    key = f"w.o.|{group.phase}|{group.key}|{home}|{away}"
                    slug = f"w-o-{home}-{away}"
                    if (group.liga, group.season, slug) in taken:
                        slug = f"{slug}-{group.key}"
                    taken.add((group.liga, group.season, slug))
                    added.append({
                        "match_id": match_id_of(group.liga, group.season, key), "slug": slug, "liga": group.liga, "season": group.season, "phase": group.phase, "group_key": group.key, "match_key": key,
                        "home_key": home, "away_key": away, "home_score": 0 if out_home else 3, "away_score": 3 if out_home else 0, "walkover": True, "has_sheet": False,
                    })
    if not added:
        return matches
    new = pd.DataFrame(added).reindex(columns=list(matches.columns))
    return cb_concat(matches, new)


def cb_concat(matches: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame:
    """Pega las filas nuevas respetando los tipos del esquema de `matches`."""
    return _typed(pd.concat([matches, new.astype(object)], ignore_index=True), "matches")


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
    gaps = _typed(pd.DataFrame(rows), "known_gaps")
    return gaps.drop_duplicates(ignore_index=True)   # el quality_report de origen repite filas idénticas: un hueco por (tipo, categoría, ámbito, partido, pareja, fase, grupo, motivo)


# --- ensamblado, publicación y CLI ---------------------------------------

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_ROOT = REPO_ROOT / "gronestats" / "data"
SUPPORT_DIR = REPO_ROOT / "docs" / "recursos-dashboard" / "datos-de-apoyo"
OUT_DIR = DATA_ROOT / "competiciones" / "web"
SUPPORT_FILES = (
    "competiciones_estructura.csv", "competiciones_partidos.csv", "competiciones_ajustes_tabla.csv", "competiciones_huecos.csv", "dechalaca_alias_clubes.csv", "competiciones_escudos.csv",
    "movimientos_clubes.csv", "club_identidad.csv", "movimientos_excepciones.csv", "clubes_registro.csv",   # el cruce de movimientos con las series (known_gaps) depende de ellos
    NOTES_FILE,   # partidos_motivos.csv: el motivo y la fuente de cada walkover (matches.result_note)
    PLAYER_IDS_FILE,   # el id de cada jugador para su foto (player_ids)
)
SOURCE = {"name": "DeChalaca", "url": "https://dechalaca.com"}
KEEP_RELEASES_IN_LOG = 20


@dataclass
class Assembly:
    """Todo lo que se publicaría, sin haber escrito nada: sirve para los informes y para decidir si el release pasa."""
    tables: dict[str, pd.DataFrame]
    problems: list[str]            # error en estricto; aviso en borrador
    warnings: list[str]
    contrast: list[str]
    unverified: dict[str, int]
    inputs: dict[str, str]
    seasons: dict[str, list[int]]
    data_as_of: str | None
    match_actions: dict[str, int] = field(default_factory=lambda: {"moved": 0, "excluded": 0, "added": 0, "dated": 0})
    undocumented_results: list[str] = field(default_factory=list)   # walkovers sin fila en partidos_motivos.csv (``liga temporada slug``): se informan, no detienen el release


def parse_seasons(text: str) -> dict[str, tuple[int, ...]]:
    """`liga-2=2023-2026,liga-3=2025-2026` (o un año suelto: `liga-2=2024`)."""
    out: dict[str, tuple[int, ...]] = {}
    for token in filter(None, (t.strip() for t in text.split(","))):
        liga, _, span = token.partition("=")
        if liga not in LIGAS:
            raise ValueError(f"liga desconocida: {liga!r} (usar {', '.join(LIGAS)})")
        first, _, last = span.partition("-")
        out[liga] = tuple(range(int(first), int(last or first) + 1))
    return out


def _digest(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()[:8]


def assemble_competitions(data_root: Path, support_dir: Path, *, seasons: dict[str, Iterable[int]] | None = None) -> Assembly:
    """Lee los `curated` y los CSV de apoyo y arma las 14 tablas de datos (falta `release_log`, que escribe la publicación)."""
    from . import competitions_sofascore
    from .competitions_schema import DEFAULT_SEASONS, LIGA_NAMES
    from .competitions_structure import contrast as structure_contrast, load_adjustments, load_gap_rules, load_match_actions, load_match_exceptions, load_structure

    data_root, support_dir = Path(data_root), Path(support_dir)
    wanted = {liga: tuple(years) for liga, years in (seasons or DEFAULT_SEASONS).items()}
    alias_path = support_dir / "dechalaca_alias_clubes.csv"
    problems: list[str] = []
    warnings: list[str] = []
    sources: list[Source] = []
    inputs = {name: _digest(support_dir / name) for name in SUPPORT_FILES if (support_dir / name).exists()}
    for liga, years in wanted.items():
        for year in years:
            source = load_source(data_root, liga, year)
            if source is None:
                problems.append(f"{where(liga, year)}: faltan los datos descargados (parquets curated en {curated_dir(data_root, liga, year)})")
                continue
            sources.append(source)
            for table in (*SOURCE_TABLES, "quality_report"):
                file = curated_dir(data_root, liga, year) / (f"{table}.parquet" if table != "quality_report" else "quality_report.csv")
                if file.exists():
                    inputs[f"{LIGAS[liga]}/{year}/{file.name}"] = _digest(file)
    actions, action_errors = load_match_actions(support_dir / "competiciones_partidos.csv")
    sources, moves_errors, counts = apply_match_actions(sources, actions)
    problems.extend([*action_errors, *moves_errors])
    sources, sofascore_notes, sofascore_inputs = competitions_sofascore.add_sofascore_matches(sources, data_root, support_dir)   # lo que SofaScore trae y DeChalaca aún no; sin carpeta `sofascore/`, nada
    warnings.extend(sofascore_notes)
    inputs.update(sofascore_inputs)
    built = build_match_tables(sources, club_aliases(alias_path))
    warnings.extend(built.notes)

    structure = load_structure(support_dir / "competiciones_estructura.csv", alias_path)
    chosen = {(liga, year) for liga, years in wanted.items() for year in years}
    groups = [g for g in structure.groups if (g.liga, g.season) in chosen]
    problems.extend(structure.errors)
    exceptions = load_match_exceptions(support_dir / "competiciones_partidos.csv")
    matches, errors = assign_matches(built, groups, exceptions)
    problems.extend(errors)
    gap_rules = load_gap_rules(support_dir / "competiciones_huecos.csv", alias_path)
    matches = add_walkovers(matches, groups, gap_rules)   # los retirados y descalificados pierden por W.O. 3-0: son partidos de la tabla, no huecos
    adjustments = load_adjustments(support_dir / "competiciones_ajustes_tabla.csv", alias_path)
    if len(adjustments):
        adjustments = adjustments[[(a.liga, a.season) in chosen for a in adjustments.itertuples()]]

    unassigned = matches["phase"].isna() | matches["group_key"].isna()
    dropped: set[int] = set()
    if unassigned.any():
        warnings.append(f"{int(unassigned.sum())} partidos no caben en ningún grupo y se omiten del borrador")
        dropped = {int(i) for i in matches.loc[unassigned, "match_id"]}
        matches = matches[~unassigned].reset_index(drop=True)
    notes, note_errors = load_match_notes(support_dir / NOTES_FILE, required=True)   # el motivo y la fuente de cada walkover (partidos_motivos.csv); sin el archivo, o con un partido que no existe aquí o no es un walkover, es error
    matches, link_errors, undocumented = attach_competition_notes(matches, notes, chosen)
    problems.extend([*note_errors, *link_errors])
    parts = build_structure_tables(matches, groups, adjustments)
    problems.extend(parts.errors)
    warnings.extend(parts.warnings)

    children = {name: built.tables[name][~built.tables[name]["match_id"].isin(dropped)].reset_index(drop=True) for name in ("goals", "lineups", "cards", "coach_matches")}
    raw_names = [*built.raw.get("local", []), *built.raw.get("visitante", [])]
    names = {club_key(n): n for n in [*raw_names, *(c for g in groups for c in g.clubs)]}
    quality = quality_frame(sources, built.uid_to_id)
    gaps = build_known_gaps(groups, matches, gap_rules, quality)

    competition_rows = []
    for liga, year in sorted({(m.liga, int(m.season)) for m in matches.itertuples()} | {(g.liga, g.season) for g in groups}):
        mine = matches[(matches["liga"] == liga) & (matches["season"] == year)]
        clubs = {club_key(c) for g in groups if (g.liga, g.season) == (liga, year) for c in g.clubs}
        competition_rows.append({
            "liga": liga, "season": year, "name": f"{LIGA_NAMES[liga]} {year}", "n_clubs": len(clubs), "n_matches": len(mine), "n_with_sheet": int(mine["has_sheet"].sum()),
            "data_as_of": mine["date"].dropna().max() if mine["date"].notna().any() else None,
        })
    coaches = built.tables["coaches"]
    player_ids, id_errors = load_player_ids(support_dir / PLAYER_IDS_FILE)   # sin el CSV, la tabla sale vacía y el release es válido
    problems.extend(id_errors)
    player_ids, left_out = build_player_ids(player_ids, children["lineups"], matches)
    warnings.extend(f"{where(liga, season)}: ids de jugador sin alineación en el paquete, dejados fuera: {count} ({PLAYER_IDS_FILE})" for (liga, season), count in sorted(left_out.items()))
    tables = {
        "competitions": _typed(pd.DataFrame(competition_rows), "competitions"),
        "phases": parts.phases,
        "groups": parts.groups,
        "group_teams": parts.group_teams,
        "teams": attach_team_ids(build_teams(names.values()), load_club_ids(support_dir / "competiciones_escudos.csv"), load_crest_ids(support_dir / "competiciones_escudos.csv")),
        "matches": matches.sort_values(["liga", "season", "match_key"], kind="stable").reset_index(drop=True),
        "goals": children["goals"].sort_values(["match_id", "seq"], kind="stable").reset_index(drop=True),
        "lineups": children["lineups"].sort_values(["match_id", "club_key", "player_key"], kind="stable").reset_index(drop=True),
        "cards": children["cards"].sort_values(["match_id", "seq"], kind="stable").reset_index(drop=True),
        "coaches": coaches[coaches["coach_key"].isin(set(children["coach_matches"]["coach_key"]))].sort_values("coach_key").reset_index(drop=True),
        "coach_matches": children["coach_matches"],
        "standings": parts.standings.sort_values(["liga", "season", "phase", "group_key", "pos"], kind="stable").reset_index(drop=True),
        "known_gaps": gaps,
        "player_ids": player_ids,
    }
    from gronestats.analysis.club_movements import movement_crosscheck_gaps   # ascensos de movimientos_clubes.csv contra el ganador de cada final: huecos que avisan, nunca bloquean
    crosscheck = movement_crosscheck_gaps(tables, support_dir)
    if crosscheck:
        tables["known_gaps"] = _typed(pd.concat([gaps, pd.DataFrame(crosscheck)], ignore_index=True), "known_gaps")
    flat = matches.assign(local=matches["home_key"], visitante=matches["away_key"])
    contrast = structure_contrast(groups, flat)
    adjustment_flags = adjustments["fuente"].str.casefold().str.startswith("sin verificar") if len(adjustments) else pd.Series(dtype=bool)
    unverified = {"structure": sum(g.unverified for g in groups), "adjustments": int(adjustment_flags.sum())}
    present = {liga: sorted({s.season for s in sources if s.liga == liga}) for liga in wanted if any(s.liga == liga for s in sources)}
    dates = matches["date"].dropna()
    return Assembly(tables, list(dict.fromkeys(problems)), list(dict.fromkeys(warnings)), contrast, unverified, inputs, present, str(dates.max()) if len(dates) else None, counts, undocumented)


def gap_report(assembly: Assembly) -> list[str]:
    """Líneas del informe de huecos: conteo por temporada y categoría, y cada hueco sin explicar."""
    gaps = assembly.tables["known_gaps"]
    lines = ["Huecos por temporada, tipo y categoría:"]
    for (liga, season, kind, category), n in gaps.groupby(["liga", "season", "kind", "category"]).size().items():
        lines.append(f"  {liga} {season}  {kind:17s} {category:24s} {n:>4}")
    unexplained = gaps[gaps["category"] == UNEXPLAINED]
    lines.append(f"Sin explicar: {len(unexplained)}")
    for row in unexplained.itertuples():
        who = "" if pd.isna(row.home_key) else f"{row.home_key} - {row.away_key}"
        lines.append(f"  {row.liga} {row.season} {row.phase} {row.group_key}  {row.kind}  {who}  {row.reason if not pd.isna(row.reason) else ''}")
    lines.append(f"Resultados de oficio (walkover) sin motivo documentado: {len(assembly.undocumented_results)}   (partidos_motivos.csv; no detienen el release)")
    lines.extend(f"  {item}" for item in assembly.undocumented_results)
    return lines


def write_release(assembly: Assembly, out_dir: Path, *, release_id: str | None = None, draft: bool = False) -> Path:
    """Escribe `releases/<id>/`, lo valida y lo copia a `current`. Ante un error no toca `current` y borra el release a medio escribir."""
    from datetime import datetime

    from .build import _publish_current
    from .competitions_schema import COMPETITIONS_SCHEMA_VERSION
    from .competitions_validate import check_competitions

    out_dir = Path(out_dir)
    if assembly.problems and not draft:
        raise ValueError("el release estricto no puede publicarse: " + "; ".join(assembly.problems))
    release_id = release_id or datetime.now().strftime("%Y%m%d_%H%M%S")
    release = out_dir / "releases" / release_id
    if release.exists():
        raise ValueError(f"el release {release_id!r} ya existe en {release}: los releases son inmutables, usar otro --release-id")
    built_at = datetime.now().isoformat(timespec="seconds")
    previous = out_dir / "current" / "release_log.parquet"
    log = pd.read_parquet(previous) if previous.exists() else pd.DataFrame(columns=list(COLUMN_TYPES["release_log"]))
    entry = pd.DataFrame([{"release_id": release_id, "built_at": built_at, "matches": len(assembly.tables["matches"]), "data_as_of": assembly.data_as_of}])
    combined = pd.concat([_typed(log, "release_log"), _typed(entry, "release_log")], ignore_index=True).tail(KEEP_RELEASES_IN_LOG)
    tables = {**assembly.tables, "release_log": _typed(combined, "release_log")}
    release.mkdir(parents=True)
    try:
        for name, frame in tables.items():
            frame.to_parquet(release / f"{name}.parquet", index=False)
        manifest = {
            "release_id": release_id, "schema_version": COMPETITIONS_SCHEMA_VERSION, "built_at": built_at, "data_as_of": assembly.data_as_of, "draft": draft,
            "seasons": assembly.seasons, "tables": {name: int(len(frame)) for name, frame in tables.items()}, "inputs": assembly.inputs,
            "gaps": {str(k): int(v) for k, v in tables["known_gaps"]["category"].value_counts().sort_index().items()}, "unverified": assembly.unverified, "match_actions": assembly.match_actions,
            "result_notes": {"with_note": int(tables["matches"].get("result_note", pd.Series(dtype="string")).notna().sum()), "undocumented": len(assembly.undocumented_results)},   # si falta la columna lo dice el validador
            "result_overrides": int(tables["matches"].get("official_home_score", pd.Series(dtype="Int64")).notna().sum()),   # partidos cuyo resultado cambió una resolución (cancha y oficial)
            "warnings": [], "source": SOURCE,
        }
        (release / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        report = check_competitions(release, strict=not draft)
        if report.errors:
            raise ValueError("el release no cumple el esquema: " + "; ".join(report.errors))
        manifest["warnings"] = [*assembly.problems, *assembly.warnings, *report.warnings] if draft else list(assembly.warnings)
        (release / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        shutil.rmtree(release, ignore_errors=True)
        raise
    _publish_current(release, out_dir)
    return release


def build_competitions_bundle(data_root: Path, support_dir: Path, out_dir: Path, *, seasons: dict[str, Iterable[int]] | None = None, release_id: str | None = None, draft: bool = False) -> Path:
    """Ensambla y publica. Estricto por defecto: cualquier problema o error de contenido aborta y `current` no cambia."""
    return write_release(assemble_competitions(data_root, support_dir, seasons=seasons), out_dir, release_id=release_id, draft=draft)


def main(argv: list[str] | None = None) -> int:
    import argparse
    import sys

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # seguro con la consola de Windows aunque falte PYTHONIOENCODING=utf-8
    parser = argparse.ArgumentParser(description="Construye el release de Liga 2 y Liga 3 (estricto por defecto; --draft publica un borrador con avisos).")
    parser.add_argument("--draft", action="store_true", help="Borrador: lo de contenido pasa a avisos y el manifest lleva draft=true.")
    parser.add_argument("--seasons", default="liga-2=2023-2026,liga-3=2025-2026")
    parser.add_argument("--report-gaps", action="store_true", help="Imprime los huecos por temporada y categoría.")
    parser.add_argument("--contrast", action="store_true", help="Imprime el contraste de los grupos con el calendario.")
    parser.add_argument("--data-root", type=Path, default=DATA_ROOT)
    parser.add_argument("--support-dir", type=Path, default=SUPPORT_DIR)
    parser.add_argument("--out", type=Path, default=OUT_DIR)
    parser.add_argument("--release-id", default=None)
    args = parser.parse_args(argv)
    assembly = assemble_competitions(args.data_root, args.support_dir, seasons=parse_seasons(args.seasons))
    if args.report_gaps:
        print("\n".join(gap_report(assembly)))
    if args.contrast:
        print(f"Contraste con el calendario: {len(assembly.contrast)} avisos")
        print("\n".join(f"  {line}" for line in assembly.contrast))
    try:
        release = write_release(assembly, args.out, release_id=args.release_id, draft=args.draft)
    except ValueError as error:
        print(f"ERROR: {error}")
        return 1
    manifest = json.loads((release / "manifest.json").read_text(encoding="utf-8"))
    print(f"release {manifest['release_id']} ({'borrador' if args.draft else 'estricto'}; datos hasta {manifest['data_as_of']}) en {release}")
    for name, rows in manifest["tables"].items():
        print(f"  {name:14s} {rows:>8,}")
    print(f"Avisos: {len(manifest['warnings'])}")
    for warning in manifest["warnings"]:
        print(f"  - {warning}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
