from __future__ import annotations

from pathlib import Path

from gronestats.data_layout import season_layout, SeasonDataLayout

LEAGUE = "Liga 3 Peru"
SEASON = 2025

# fase -> URL base del índice. Los enlaces de partido cuelgan de esta URL + "/<slug>".
PHASES: dict[str, str] = {
    "fase-regional": "https://dechalaca.com/fichas/liga3-2025-fase-regional",
    "fase-final": "https://dechalaca.com/fichas/liga3-2025-fase-final",
    "definiciones": "https://dechalaca.com/fichas/liga3-definiciones",
}

# Subcadenas (en minúscula) que identifican equipos objetivo en el texto del anchor.
# Los slugs reales se derivan del índice; estas cadenas filtran por nombre visible.
TARGET_TEAMS: tuple[str, ...] = ("alianza lima b", "universitario b")

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) GroneStats-research"
REQUEST_DELAY_SECONDS = 1.5


def layout(repo_root: Path | None = None) -> SeasonDataLayout:
    return season_layout(SEASON, league=LEAGUE, repo_root=repo_root)
