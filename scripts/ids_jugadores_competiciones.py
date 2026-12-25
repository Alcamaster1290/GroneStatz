"""Ids de SofaScore de los jugadores de Liga 2 y 3 deducidos de lo que ya está en local (sin red): ver ``gronestats/analysis/competition_player_ids.py``.

    py -3.11 scripts/ids_jugadores_competiciones.py                       # Liga 2 y 3, 2026 → docs/recursos-dashboard/datos-de-apoyo/competiciones_jugadores_ids.csv
    py -3.11 scripts/ids_jugadores_competiciones.py --liga liga-3 --out C:/ruta/otro.csv
    py -3.11 scripts/ids_jugadores_competiciones.py --plantillas C:/ruta/plantillas

Escribe el CSV (``liga, season, club_key, player_key, player, sofascore_player_id, evidence, incidents, confidence``) y las ids por línea de ``--ids-out`` (para ``sofascore_batches player-images --match-ids``).
La evidencia sale de los incidentes de SofaScore y, si existen, de las plantillas de los clubes (``--plantillas``; las baja ``scripts/descargar_plantillas_competiciones.py``). Una carpeta que no
existe o está vacía se ignora: todo funciona solo con incidentes. Las plantillas son las ACTUALES de SofaScore: úsalas con la temporada vigente.
Si el CSV ya existe, se conservan sus filas de las otras ligas y temporadas; las de cada (liga, temporada) de esta corrida se reemplazan. Las filas salen ordenadas por liga, temporada, club y jugador.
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

from gronestats.analysis.competition_player_ids import (  # noqa: E402
    collect_evidence, collect_squad_evidence, liga1_agreement, map_events, our_players_by_club, read_squads, resolve, squad_agreement,
)
from gronestats.scrapers.dechalaca.normalize import person_key  # noqa: E402

FOLDERS = {"liga-2": "Liga 2 Peru", "liga-3": "Liga 3 Peru"}
DATA = ROOT / "gronestats" / "data"
COMPETITIONS = DATA / "competiciones" / "web" / "current"
LIGA1 = DATA / "Liga 1 Peru" / "web" / "current"
DEFAULT_OUT = ROOT / "docs" / "recursos-dashboard" / "datos-de-apoyo" / "competiciones_jugadores_ids.csv"
DEFAULT_SQUADS = DATA / "competiciones" / "raw" / "plantillas"
MIN_MINUTES = 450
ACCEPTED_COLUMNS = ["club_key", "player_key", "player", "sofascore_player_id", "evidence", "incidents", "confidence"]
COLUMNS = ["liga", "season", *ACCEPTED_COLUMNS]
SORT = ["liga", "season", "club_key", "player_key"]


def deduce(liga: str, season: int, squads: dict[str, list[dict]], liga1: pd.DataFrame) -> pd.DataFrame:
    """Los ids de una liga y temporada (columnas ``COLUMNS``), e imprime su informe: cobertura, descartes, contraste con Liga 1 y, con plantillas, el acuerdo con los incidentes."""
    sofascore = DATA / FOLDERS[liga] / str(season) / "sofascore"
    events = pd.read_parquet(sofascore / "events.parquet")
    incidents = [json.loads(line) for line in (sofascore / "incidents.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    teams = pd.read_parquet(COMPETITIONS / "teams.parquet").dropna(subset=["team_id"])
    club_of_team = {int(row.team_id): row.club_key for row in teams.itertuples()}
    matches = pd.read_parquet(COMPETITIONS / "matches.parquet")
    matches = matches[(matches["liga"] == liga) & (matches["season"] == season)]
    ids = set(matches["match_id"])
    goals, cards, lineups = (pd.read_parquet(COMPETITIONS / f"{name}.parquet") for name in ("goals", "cards", "lineups"))
    goals, cards, lineups = goals[goals["match_id"].isin(ids)], cards[cards["match_id"].isin(ids)], lineups[lineups["match_id"].isin(ids)]

    event_map = map_events(events, matches, club_of_team)
    evidence, stats = collect_evidence(event_map, incidents, goals, cards, lineups)
    squad_items, squad_stats = collect_squad_evidence(squads, our_players_by_club(lineups))
    accepted, conflicts = resolve(evidence + squad_items)
    table = pd.DataFrame(accepted, columns=ACCEPTED_COLUMNS)
    table.insert(0, "season", season)
    table.insert(0, "liga", liga)

    minutes = lineups[lineups["played"].fillna(False).astype(bool)].groupby(["club_key", "player_key"])["minutes"].sum()
    regulars = set(minutes[minutes >= MIN_MINUTES].index)
    have = {(row.club_key, row.player_key) for row in table.itertuples()}
    high = {(row.club_key, row.player_key) for row in table[table["confidence"] == "alta"].itertuples()}
    agreement = liga1_agreement(table, liga1, person_key)

    print(f"{liga} {season}: eventos {len(events)} (unidos a un partido nuestro: {len(event_map)}), partidos con incidentes {len(incidents)}")
    if squads:
        clubs = set(lineups["club_key"])
        print(f"plantillas: {len(clubs & set(squads))} de {len(clubs)} clubes de la liga tienen plantilla")
    print("evidencias por método:", {key: value for key, value in sorted({**stats, **squad_stats}.items())})
    print(f"ids aceptados: {len(table)} jugador-club | alta {len(high)}, media {int((table['confidence'] == 'media').sum())}")
    print(f"jugadores con ≥{MIN_MINUTES} min: {len(regulars)} | con id: {len(regulars & have)} ({100 * len(regulars & have) / max(len(regulars), 1):.0f} %) | con id de confianza alta: "
          f"{len(regulars & high)} | media: {len(regulars & have) - len(regulars & high)}")
    print("descartado:", {kind: (len(items) if isinstance(items, list) else items) for kind, items in conflicts.items()})
    print(f"contraste con Liga 1 (mismo nombre, clave única): {agreement}")
    if squad_items:
        by_incidents, _ = resolve(evidence)   # la referencia independiente: lo que dicen solo los incidentes
        versus = squad_agreement(squad_items, by_incidents)
        print(f"plantilla contra incidentes: comparables {versus['comparables']} | coinciden {versus['coinciden']} | no coinciden {versus['no coinciden']}")
        print("  por nivel:", versus["por nivel"])
        for miss in versus["desacuerdos"]:
            print(f"  desacuerdo: {miss['club_key']} {miss['player_key']}: plantilla {miss['squad_id']} contra incidentes {miss['incident_id']} ({miss['level']}; incidentes {miss['incident_confidence']})")
    return table


def write_csv(table: pd.DataFrame, path: Path, replaced: set[tuple[str, int]]) -> pd.DataFrame:
    """Escribe ``table`` en ``path`` conservando las filas que ya hubiera de otras (liga, temporada) que las de ``replaced``, ordenado de forma determinista. Devuelve lo escrito."""
    rows = table[COLUMNS].astype(str)
    if path.exists():
        old = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")   # sin NaN: un jugador «na» sigue siendo «na»
        stale = old["liga"].str.cat(old["season"], sep="|").isin({f"{liga}|{season}" for liga, season in replaced})
        rows = pd.concat([old[COLUMNS][~stale], rows], ignore_index=True)
    rows = rows.sort_values(SORT, kind="stable").reset_index(drop=True)
    rows.to_csv(path, index=False, encoding="utf-8-sig")
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ids de SofaScore de los jugadores de Liga 2 y 3, deducidos de los incidentes locales y de las plantillas de los clubes.")
    parser.add_argument("--liga", choices=[*sorted(FOLDERS), "todas"], default="todas")
    parser.add_argument("--season", type=int, default=2026)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--plantillas", type=Path, default=DEFAULT_SQUADS, help="Carpeta con <club_key>.json (descargar_plantillas_competiciones.py); si no existe o está vacía, solo se usan los incidentes.")
    parser.add_argument("--ids-out", type=Path, default=None, help="Un id por línea (solo los aceptados; con --min-confidence).")
    parser.add_argument("--min-confidence", choices=("alta", "media"), default="media", help="Qué ids van a --ids-out.")
    args = parser.parse_args(argv)

    squads, warnings = read_squads(args.plantillas)
    if squads:
        print(f"plantillas leídas: {len(squads)} de {args.plantillas} | avisos: {warnings}")
    else:
        print(f"no hay plantillas utilizables en {args.plantillas}: solo se usan los incidentes | avisos: {warnings}")
    liga1 = pd.read_parquet(LIGA1 / "players.parquet", columns=["player_id", "name"])
    ligas = sorted(FOLDERS) if args.liga == "todas" else [args.liga]
    tables = []
    for liga in ligas:
        tables.append(deduce(liga, args.season, squads, liga1))
        print()
    table = pd.concat(tables, ignore_index=True)
    write_csv(table, args.out, {(liga, args.season) for liga in ligas})
    print("CSV:", args.out)
    if args.ids_out is not None:
        wanted = table if args.min_confidence == "media" else table[table["confidence"] == "alta"]
        args.ids_out.write_text("\n".join(str(i) for i in sorted(set(wanted["sofascore_player_id"].astype(int)))) + "\n", encoding="utf-8")
        print(f"ids a descargar ({args.min_confidence} o mejor):", wanted["sofascore_player_id"].nunique(), "→", args.ids_out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
