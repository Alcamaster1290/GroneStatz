from __future__ import annotations

import csv
from pathlib import Path

from bs4 import BeautifulSoup

from .competitions import BASE, classify_slug

LIGAS_CON_CATALOGO = ("Liga 1 Peru", "Liga 2 Peru", "Liga 3 Peru")


def parse_menu(html: str) -> list[dict]:
    """Competiciones de Liga 1, 2 y 3 que enlaza el menú de fichas (está en el índice general y en cada fase)."""
    soup = BeautifulSoup(html, "lxml")
    found: dict[str, dict] = {}
    for a in soup.find_all("a", href=True):
        href = a["href"].rstrip("/")
        if not href.startswith(BASE.rstrip("/") + "/"):
            continue
        slug = href[len(BASE):]
        if "/" in slug:  # una ficha o una página de un índice, no una competición
            continue
        parsed = classify_slug(slug)
        if parsed is None:
            continue
        league, season, phase = parsed
        found.setdefault(slug.lower(), {"slug": slug, "league": league, "season": season, "phase": phase, "url": href})
    return sorted(found.values(), key=lambda r: (r["league"], r["season"] or 0, r["phase"]))


def candidate_catalog(rows: list[dict], *, min_season: int = 2020) -> tuple[list[dict], list[dict]]:
    """(filas del catálogo, filas por revisar). Revisar = sin año en el slug (p. ej. `liga2-definiciones`)."""
    keep = [r for r in rows if r["league"] in LIGAS_CON_CATALOGO and r["season"] and r["season"] >= min_season]
    review = [r for r in rows if r["league"] in LIGAS_CON_CATALOGO and not r["season"]]
    return keep, review


def write_catalog(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["league", "season", "phase", "url", "teams"])
        for r in rows:
            w.writerow([r["league"], r["season"], r["phase"], r["url"], ""])
