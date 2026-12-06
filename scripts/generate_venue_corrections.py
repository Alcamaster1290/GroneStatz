"""Genera ``correcciones_sede.csv``: los partidos cuyo maestro trae la sede del equipo visitante (ver ``gronestats/web_bundle/venue_fixes.py``).

    py -3.11 scripts/generate_venue_corrections.py            # escribe docs/recursos-dashboard/datos-de-apoyo/correcciones_sede.csv
    py -3.11 scripts/generate_venue_corrections.py --check    # solo lista lo que corregiría

El archivo se revisa a mano y se versiona; el constructor del bundle lo aplica por ``match_id``. Los cruces de ``UNKNOWN_BY_NAME`` quedan sin sede en vez de adivinarla.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from gronestats.web_bundle.build import DEFAULT_SEASONS, VENUE_CORRECTIONS_FILE, build_matches, build_teams
from gronestats.web_bundle.venue_fixes import correction_rows

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "gronestats" / "data" / "Liga 1 Peru"
REFERENCE_DIR = ROOT / "docs" / "recursos-dashboard" / "datos-de-apoyo"
# Juan Pablo II no puede ser local en su estadio frente a los tres grandes: la sede real de esos partidos puede ser otra y no se adivina.
UNKNOWN_BY_NAME = {"Juan Pablo II College": ("Universitario", "Alianza Lima", "Sporting Cristal")}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="no escribe el archivo")
    args = parser.parse_args()

    matches = build_matches(DATA_DIR, DEFAULT_SEASONS)
    teams = build_teams(DATA_DIR, DEFAULT_SEASONS, REFERENCE_DIR)
    ids = {str(row.name): int(row.team_id) for row in teams.drop_duplicates("name").itertuples()}
    names = {team_id: name for name, team_id in ids.items()}
    unknown = [(ids[home], ids[away]) for home, rivals in UNKNOWN_BY_NAME.items() for away in rivals if home in ids and away in ids]
    corrections = correction_rows(matches, unknown)
    corrections["home"] = corrections["home"].map(lambda team_id: names.get(int(team_id), team_id))
    corrections["away"] = corrections["away"].map(lambda team_id: names.get(int(team_id), team_id))

    with pd.option_context("display.width", 250, "display.max_columns", 20, "display.max_colwidth", 40):
        print(corrections.drop(columns=["ciudad_fuente"]).to_string())
    print(f"\n{len(corrections)} partidos; por temporada: {corrections.groupby('season').size().to_dict()}")
    if not args.check:
        path = REFERENCE_DIR / VENUE_CORRECTIONS_FILE
        corrections.to_csv(path, index=False, encoding="utf-8-sig")
        print("escrito", path)


if __name__ == "__main__":
    main()
