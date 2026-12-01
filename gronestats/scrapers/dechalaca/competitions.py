from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path

from gronestats.data_layout import SourceDataLayout, repository_root, season_layout

LEAGUES = {"1": "Liga 1 Peru", "2": "Liga 2 Peru", "3": "Liga 3 Peru"}
BASE = "https://dechalaca.com/fichas/"

# Los slugs del sitio no siguen un patrón único: `liga1-2026-apertura`, `liga-1-2023-clausura`, `liga1-2025`
# (sin fase), `liga1-fase-1-2021-` (año en medio), `liga-1-apertura-2020`, `liga3-definiciones` (sin año).
_LEAGUE_RE = re.compile(r"^liga-?(?P<n>[123])(?=-|$)", re.IGNORECASE)
_YEAR_RE = re.compile(r"(?<!\d)(20\d{2})(?!\d)")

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

    def layout(self, repo_root: Path | None = None) -> SourceDataLayout:
        return season_layout(self.season, league=self.league, repo_root=repo_root).dechalaca


def classify_slug(slug: str) -> tuple[str, int | None, str] | None:
    """(liga, temporada o None, fase) de un slug del índice general; None si no es de Liga 1, 2 o 3."""
    s = slug.strip("/").lower()
    m = _LEAGUE_RE.match(s)
    if not m:
        return None
    rest = s[m.end():]
    year = _YEAR_RE.search(rest)
    season = int(year.group(1)) if year else None
    phase = re.sub(r"-+", "-", _YEAR_RE.sub("", rest)).strip("-")
    return LEAGUES[m.group("n")], season, phase or "general"


def liga3_2025() -> Competition:
    """La competición con la que nació el scraper: Liga 3 2025 solo con Alianza Lima B y Universitario B.

    Ya no se usa para descargar (la liga completa sale del catálogo); queda como ejemplo con filtro de equipos para las pruebas."""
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
    """La competición pedida, tal como la trae el catálogo revisado (el versionado si no se pasa otro)."""
    path = catalog or CATALOG_PATH
    if not path.exists():
        raise LookupError(f"No hay catálogo en {path}: corre `discover` y revisa el catálogo antes de descargar {league} {season}.")
    for comp in load_catalog(path):
        if (comp.league, comp.season) == (league, season):
            return comp
    raise LookupError(f"{league} {season} no está en el catálogo {path}.")
