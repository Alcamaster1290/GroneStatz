from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path

from gronestats.data_layout import SeasonDataLayout, repository_root, season_layout

LEAGUES = {"1": "Liga 1 Peru", "2": "Liga 2 Peru", "3": "Liga 3 Peru"}
BASE = "https://dechalaca.com/fichas/"

# `liga1-2026-apertura`, `liga-1-2026-definición`, `liga3-definiciones` (esta sin año)
_SLUG_RE = re.compile(r"^liga-?(?P<n>[123])(?:-(?P<season>20\d{2}))?-(?P<phase>.+)$", re.IGNORECASE)

CATALOG_PATH = repository_root() / "docs" / "recursos-dashboard" / "datos-de-apoyo" / "dechalaca_catalogo.csv"


@dataclass(frozen=True)
class Phase:
    key: str
    url: str


@dataclass(frozen=True)
class Competition:
    league: str
    season: int
    phases: tuple[Phase, ...]
    teams: tuple[str, ...] | None = None   # None = todos los equipos; si no, subcadenas en minúscula

    def layout(self, repo_root: Path | None = None) -> SeasonDataLayout:
        return season_layout(self.season, league=self.league, repo_root=repo_root)


def classify_slug(slug: str) -> tuple[str, int | None, str] | None:
    """(liga, temporada o None, fase) de un slug del índice general; None si no es de Liga 1, 2 o 3."""
    m = _SLUG_RE.match(slug.strip("/"))
    if not m:
        return None
    season = int(m.group("season")) if m.group("season") else None
    return LEAGUES[m.group("n")], season, m.group("phase").lower()


def liga3_2025() -> Competition:
    """La competición con la que nació el scraper: Alianza Lima B y Universitario B."""
    return Competition(
        league="Liga 3 Peru",
        season=2025,
        phases=(
            Phase("fase-regional", BASE + "liga3-2025-fase-regional"),
            Phase("fase-final", BASE + "liga3-2025-fase-final"),
            Phase("definiciones", BASE + "liga3-definiciones"),
        ),
        teams=("alianza lima b", "universitario b"),
    )


def load_catalog(path: Path) -> list[Competition]:
    """Competiciones desde el catálogo revisado: `league,season,phase,url,teams` (equipos separados por `|`)."""
    phases: dict[tuple[str, int], list[Phase]] = {}
    teams: dict[tuple[str, int], tuple[str, ...] | None] = {}
    with path.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            key = (row["league"], int(row["season"]))
            phases.setdefault(key, []).append(Phase(row["phase"], row["url"]))
            raw = (row.get("teams") or "").strip()
            teams[key] = tuple(t.strip().lower() for t in raw.split("|")) if raw else None
    return [Competition(league, season, tuple(items), teams[(league, season)]) for (league, season), items in phases.items()]


def select(league: str, season: int, catalog: Path | None) -> Competition:
    """La competición pedida: Liga 3 2025 viene incorporada; el resto sale del catálogo revisado."""
    if catalog is None and (league, season) == (liga3_2025().league, liga3_2025().season):
        return liga3_2025()
    path = catalog or CATALOG_PATH
    if not path.exists():
        raise LookupError(f"No hay catálogo en {path}: corre `discover` y revisa el catálogo antes de descargar {league} {season}.")
    for comp in load_catalog(path):
        if (comp.league, comp.season) == (league, season):
            return comp
    raise LookupError(f"{league} {season} no está en el catálogo {path}.")
