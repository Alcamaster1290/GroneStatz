"""Consultas del bundle de competiciones (Liga 2 y Liga 3) y su router ``/v1/competiciones``.

Cada consulta es una función ``(release, ...)`` que levanta ``queries.NotFound`` (404) o ``queries.Invalid`` (422), como las de Liga 1 (``queries.py``,
que no se toca). La nota de DeChalaca es de 0 a 20. Las fechas son solo día (la fuente no trae hora).
"""

from __future__ import annotations

from enum import Enum
from typing import Any

import pandas as pd

from fastapi import APIRouter, HTTPException

from gronestats.api.competitions_store import CompetitionRelease, CompetitionStore
from gronestats.api.queries import Invalid, NotFound
from gronestats.web_bundle.competitions_schema import LIGA_NAMES

UNAVAILABLE = "competiciones no disponibles"
TABLE_NOTE = "orden por puntos, diferencia de gol y goles a favor; no incluye sanciones ni desempates oficiales salvo los ajustes marcados"
UNDEFINED_SERIES = "definición no registrada en el origen"


class Liga(str, Enum):
    liga_2 = "liga-2"
    liga_3 = "liga-3"


def _num(value: Any) -> int | None:
    return None if value is None or value != value else int(value)


def _py(value: Any) -> Any:
    """Un valor de pandas como valor JSON: los nulos pasan a ``None`` y los numpy a Python."""
    if value is None or value is pd.NA or (isinstance(value, float) and value != value):
        return None
    return value.item() if hasattr(value, "item") else value


def _require_season(release: CompetitionRelease, liga: str, season: int) -> pd.Series:
    found = release.q("SELECT * FROM competitions WHERE liga = ? AND season = ?", [liga, season])
    if found.empty:
        raise NotFound(f"no hay datos de {LIGA_NAMES.get(liga, liga)} {season}")
    return found.iloc[0]


def _match_row(release: CompetitionRelease, row: Any) -> dict[str, Any]:
    """Un partido como lo lista la API (sin detalle de ficha)."""
    return {
        "slug": row.slug, "date": _py(row.date), "phase": row.phase, "group": row.group_key, "home": release.club(row.home_key), "away": release.club(row.away_key),
        "home_score": _py(row.home_score), "away_score": _py(row.away_score), "walkover": bool(row.walkover), "has_sheet": bool(row.has_sheet),
    }


def _series(release: CompetitionRelease, group: Any, clubs: list[str], matches: list[Any]) -> dict[str, Any]:
    """Global de una serie: goles por club, si está completa y quién lidera. Si está completa y empata no se inventa un ganador (D9)."""
    goals = {club: 0 for club in clubs}
    scored = 0
    for match in matches:
        if pd.isna(match.home_score) or pd.isna(match.away_score):
            continue
        scored += 1
        goals[match.home_key] = goals.get(match.home_key, 0) + int(match.home_score)
        goals[match.away_key] = goals.get(match.away_key, 0) + int(match.away_score)
    complete = len(matches) == int(group.n_expected) and scored == len(matches)
    ranked = sorted(goals.values(), reverse=True)
    leader = None
    if complete and len(ranked) >= 2 and ranked[0] != ranked[1]:
        leader = release.club(max(goals, key=goals.__getitem__))
    return {
        "aggregate": [{"club": release.club(club), "goals": total} for club, total in goals.items()], "complete": complete, "leader": leader,
        "definition": UNDEFINED_SERIES if complete and leader is None else None,
    }


def index(release: CompetitionRelease) -> dict[str, Any]:
    """Ligas y temporadas disponibles, de la más reciente a la más antigua."""
    manifest = release.manifest
    source = manifest.get("source") or {}
    competitions = release.q("SELECT * FROM competitions ORDER BY liga, season DESC")
    phases = release.q("SELECT liga, season, phase, name FROM phases ORDER BY liga, season, ordinal")
    expected = release.q("SELECT liga, season, SUM(n_expected) AS n_expected FROM groups GROUP BY liga, season")
    expected_of = {(row.liga, int(row.season)): _num(row.n_expected) for row in expected.itertuples()}
    ligas = []
    for liga in LIGA_NAMES:
        seasons = []
        for row in competitions[competitions["liga"] == liga].itertuples():
            season = int(row.season)
            mine = phases[(phases["liga"] == liga) & (phases["season"] == season)]
            seasons.append({
                "season": season, "n_matches": _num(row.n_matches), "n_clubs": _num(row.n_clubs), "n_with_sheet": _num(row.n_with_sheet),
                "n_expected": expected_of.get((liga, season)), "data_as_of": row.data_as_of,
                "phases": [{"phase": p.phase, "name": p.name} for p in mine.itertuples()],
            })
        if seasons:
            ligas.append({"liga": liga, "nombre": LIGA_NAMES[liga], "temporadas": seasons})
    return {
        "release_id": release.release_id, "schema_version": manifest.get("schema_version"), "draft": release.draft, "data_as_of": manifest.get("data_as_of"),
        "fuente": {"nombre": source.get("name", "DeChalaca"), "url": source.get("url", "https://dechalaca.com")}, "ligas": ligas,
    }


def season_view(release: CompetitionRelease, liga: str, season: int) -> dict[str, Any]:
    """Una temporada: sus fases y, en cada una, los grupos con su tabla (``tabla``) o su serie."""
    competition = _require_season(release, liga, season)
    args = [liga, season]
    phases = release.q("SELECT * FROM phases WHERE liga = ? AND season = ? ORDER BY ordinal", args)
    groups = release.q("SELECT * FROM groups WHERE liga = ? AND season = ? ORDER BY ordinal", args)
    standings = release.q("SELECT * FROM standings WHERE liga = ? AND season = ? ORDER BY phase, group_key, pos", args)
    members = release.q("SELECT * FROM group_teams WHERE liga = ? AND season = ? ORDER BY club_key", args)
    matches = release.q("SELECT * FROM matches WHERE liga = ? AND season = ? ORDER BY date NULLS LAST, slug", args)
    gaps = release.q("SELECT phase, group_key, COUNT(*) AS n FROM known_gaps WHERE liga = ? AND season = ? GROUP BY phase, group_key", args)
    gap_count = {(row.phase, row.group_key): int(row.n) for row in gaps.itertuples()}
    out_phases = []
    for phase in phases.itertuples():
        out_groups = []
        for group in groups[groups["phase"] == phase.phase].itertuples():
            base = {
                "group": group.group_key, "name": group.name, "kind": group.kind, "legs": _py(group.legs), "n_expected": _py(group.n_expected), "n_matches": _py(group.n_matches),
                "gaps": gap_count.get((group.phase, group.group_key), 0),
            }
            if group.kind == "tabla":
                table = standings[(standings["phase"] == group.phase) & (standings["group_key"] == group.group_key)]
                base["table"] = [
                    {"pos": _py(r.pos), "club": release.club(r.club_key), "pj": _py(r.pj), "pg": _py(r.pg), "pe": _py(r.pe), "pp": _py(r.pp), "gf": _py(r.gf), "gc": _py(r.gc),
                     "dg": _py(r.dg), "pts": _py(r.pts), "adj_pts": _py(r.adj_pts), "adj_note": _py(r.adj_note)}
                    for r in table.itertuples()
                ]
            else:
                clubs = list(members[(members["phase"] == group.phase) & (members["group_key"] == group.group_key)]["club_key"])
                mine = list(matches[(matches["phase"] == group.phase) & (matches["group_key"] == group.group_key)].itertuples())
                base["clubs"] = [release.club(club) for club in clubs]
                base["matches"] = [_match_row(release, m) for m in mine]
                base.update(_series(release, group, clubs, mine))
            out_groups.append(base)
        out_phases.append({"phase": phase.phase, "name": phase.name, "ordinal": _py(phase.ordinal), "groups": out_groups})
    return {"liga": liga, "season": season, "name": competition["name"], "data_as_of": _py(competition["data_as_of"]), "note": TABLE_NOTE, "phases": out_phases}


def router(store: CompetitionStore) -> APIRouter:
    api = APIRouter(prefix="/v1/competiciones")

    def current() -> CompetitionRelease:
        release = store.release
        if release is None:
            raise HTTPException(status_code=404, detail=UNAVAILABLE)
        return release

    def run(function, *args: Any) -> dict[str, Any]:
        release = current()
        try:
            return function(release, *args)
        except NotFound as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except Invalid as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @api.get("")
    def competitions_index() -> dict[str, Any]:
        return run(index)

    @api.get("/{liga}/{temporada}")
    def competitions_season(liga: Liga, temporada: int) -> dict[str, Any]:
        return run(season_view, liga.value, temporada)

    return api
