"""Consultas del bundle de competiciones (Liga 2 y Liga 3) y su router ``/v1/competiciones``.

Cada consulta es una función ``(release, ...)`` que levanta ``queries.NotFound`` (404) o ``queries.Invalid`` (422), como las de Liga 1 (``queries.py``,
que no se toca). La nota de DeChalaca es de 0 a 20. Las fechas son solo día (la fuente no trae hora).
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from fastapi import APIRouter, HTTPException

from gronestats.api.competitions_store import CompetitionRelease, CompetitionStore
from gronestats.api.queries import Invalid, NotFound
from gronestats.web_bundle.competitions_schema import LIGA_NAMES

UNAVAILABLE = "competiciones no disponibles"


class Liga(str, Enum):
    liga_2 = "liga-2"
    liga_3 = "liga-3"


def _num(value: Any) -> int | None:
    return None if value is None or value != value else int(value)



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

    return api
