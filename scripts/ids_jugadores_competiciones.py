"""Ids de SofaScore de los jugadores de Liga 2 y 3 deducidos de los incidentes locales (sin red): ver ``gronestats/analysis/competition_player_ids.py``.

    py -3.11 scripts/ids_jugadores_competiciones.py                       # Liga 2, 2026 → docs/recursos-dashboard/datos-de-apoyo/competiciones_jugadores_ids.csv
    py -3.11 scripts/ids_jugadores_competiciones.py --liga liga-3 --out C:/ruta/otro.csv

Escribe el CSV (``liga, season, club_key, player_key, player, sofascore_player_id, evidence, incidents, confidence``) y las ids por línea de ``--ids-out`` (para ``sofascore_batches player-images --match-ids``).
No hace peticiones: lee ``gronestats/data/<Liga> Peru/<año>/sofascore/{events.parquet,incidents.jsonl}``, el paquete de competiciones y el de Liga 1.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gronestats.analysis.competition_player_ids import collect_evidence, liga1_agreement, map_events, resolve  # noqa: E402
from gronestats.scrapers.dechalaca.normalize import person_key  # noqa: E402

FOLDERS = {"liga-2": "Liga 2 Peru", "liga-3": "Liga 3 Peru"}
COMPETITIONS = ROOT / "gronestats" / "data" / "competiciones" / "web" / "current"
LIGA1 = ROOT / "gronestats" / "data" / "Liga 1 Peru" / "web" / "current"
DEFAULT_OUT = ROOT / "docs" / "recursos-dashboard" / "datos-de-apoyo" / "competiciones_jugadores_ids.csv"
MIN_MINUTES = 450


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ids de SofaScore de los jugadores de Liga 2 y 3, deducidos de los incidentes locales.")
    parser.add_argument("--liga", choices=sorted(FOLDERS), default="liga-2")
    parser.add_argument("--season", type=int, default=2026)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--ids-out", type=Path, default=None, help="Un id por línea (solo los aceptados; con --min-confidence).")
    parser.add_argument("--min-confidence", choices=("alta", "media"), default="media", help="Qué ids van a --ids-out.")
    args = parser.parse_args(argv)

    sofascore = ROOT / "gronestats" / "data" / FOLDERS[args.liga] / str(args.season) / "sofascore"
    events = pd.read_parquet(sofascore / "events.parquet")
    incidents = [json.loads(line) for line in (sofascore / "incidents.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    teams = pd.read_parquet(COMPETITIONS / "teams.parquet").dropna(subset=["team_id"])
    club_of_team = {int(row.team_id): row.club_key for row in teams.itertuples()}
    matches = pd.read_parquet(COMPETITIONS / "matches.parquet")
    matches = matches[(matches["liga"] == args.liga) & (matches["season"] == args.season)]
    ids = set(matches["match_id"])
    goals, cards, lineups = (pd.read_parquet(COMPETITIONS / f"{name}.parquet") for name in ("goals", "cards", "lineups"))
    goals, cards, lineups = goals[goals["match_id"].isin(ids)], cards[cards["match_id"].isin(ids)], lineups[lineups["match_id"].isin(ids)]

    event_map = map_events(events, matches, club_of_team)
    evidence, stats = collect_evidence(event_map, incidents, goals, cards, lineups)
    accepted, conflicts = resolve(evidence)
    table = pd.DataFrame(accepted)
    table.insert(0, "season", args.season)
    table.insert(0, "liga", args.liga)

    minutes = lineups[lineups["played"].fillna(False).astype(bool)].groupby(["club_key", "player_key"])["minutes"].sum()
    regulars = set(minutes[minutes >= MIN_MINUTES].index)
    have = {(row.club_key, row.player_key) for row in table.itertuples()}
    liga1 = pd.read_parquet(LIGA1 / "players.parquet", columns=["player_id", "name"])
    agreement = liga1_agreement(table, liga1, person_key)

    print(f"{args.liga} {args.season}: eventos {len(events)} (unidos a un partido nuestro: {len(event_map)}), partidos con incidentes {len(incidents)}")
    print("evidencias por método:", {key: value for key, value in sorted(stats.items())})
    print(f"ids aceptados: {len(table)} jugador-club | alta {int((table['confidence'] == 'alta').sum())}, media {int((table['confidence'] == 'media').sum())}")
    print(f"jugadores con ≥{MIN_MINUTES} min: {len(regulars)} | con id: {len(regulars & have)} ({100 * len(regulars & have) / max(len(regulars), 1):.0f} %) | con id de confianza alta: "
          f"{len(regulars & {(r.club_key, r.player_key) for r in table[table['confidence'] == 'alta'].itertuples()})}")
    print("descartado:", {kind: (len(items) if isinstance(items, list) else items) for kind, items in conflicts.items()})
    print(f"contraste con Liga 1 (mismo nombre, clave única): {agreement}")
    table.to_csv(args.out, index=False, encoding="utf-8-sig")
    print("CSV:", args.out)
    if args.ids_out is not None:
        wanted = table if args.min_confidence == "media" else table[table["confidence"] == "alta"]
        args.ids_out.write_text("\n".join(str(i) for i in sorted(set(wanted["sofascore_player_id"].astype(int)))) + "\n", encoding="utf-8")
        print(f"ids a descargar ({args.min_confidence} o mejor):", wanted["sofascore_player_id"].nunique(), "→", args.ids_out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
