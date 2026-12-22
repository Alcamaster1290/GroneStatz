"""Descarga las plantillas de SofaScore (`/team/{id}/players`) de los clubes de Liga 2 y Liga 3 de una temporada.

Cada respuesta trae, por jugador, su id, nombre, país, fecha de nacimiento, posición y dorsal: sirve para deducir los ids de las fotos (`ids_jugadores_competiciones.py`) y, más adelante,
para la edad y la nacionalidad que Liga 2 y 3 no tienen. Se guarda completa en `gronestats/data/competiciones/raw/plantillas/<club>.json` (git ignora `raw/`), un archivo por club;
un club con archivo no se vuelve a pedir (`--force` lo repite) y un 404 también se guarda: SofaScore no tiene plantilla de ese club.

La lanza Alvaro (abre la ventana de Chrome del scraper, que no se cierra): este código nunca se ejecuta contra SofaScore desde las sesiones de Claude. Se detiene a la primera señal de
bloqueo. Con `--dry-run` solo imprime lo que pediría.

    py -3.11 scripts/descargar_plantillas_competiciones.py --dry-run
    py -3.11 scripts/descargar_plantillas_competiciones.py
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Iterable

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
API = "https://api.sofascore.com/api/v1"
BUNDLE = REPO / "gronestats" / "data" / "competiciones" / "web" / "current"
OUT = REPO / "gronestats" / "data" / "competiciones" / "raw" / "plantillas"

Club = tuple[str, str, int]   # (liga, club_key, id de equipo de SofaScore)


def clubs_of(bundle: Path, ligas: Iterable[str], season: int) -> tuple[list[Club], list[tuple[str, str]]]:
    """Los clubes que jugaron la temporada en cada liga, con su id de equipo; y los que no lo tienen (no se pueden pedir)."""
    teams = pd.read_parquet(bundle / "teams.parquet", columns=["club_key", "team_id"]).set_index("club_key")["team_id"]
    matches = pd.read_parquet(bundle / "matches.parquet", columns=["liga", "season", "home_key", "away_key"])
    found: list[Club] = []
    missing: list[tuple[str, str]] = []
    for liga in ligas:
        played = matches[(matches["liga"] == liga) & (matches["season"] == season)]
        for club in sorted(set(played["home_key"]) | set(played["away_key"])):
            team_id = teams.get(club)
            if team_id is None or pd.isna(team_id):
                missing.append((liga, club))
            else:
                found.append((liga, club, int(team_id)))
    return found, missing


def pending(clubs: Iterable[Club], out: Path, *, force: bool = False) -> list[Club]:
    """Los clubes sin archivo en ``out`` (todos con ``force``)."""
    return [club for club in clubs if force or not (out / f"{club[1]}.json").exists()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--ligas", nargs="+", default=["liga-2", "liga-3"])
    parser.add_argument("--season", type=int, default=2026)
    parser.add_argument("--bundle", type=Path, default=BUNDLE)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--force", action="store_true", help="vuelve a pedir también los clubes que ya tienen archivo")
    parser.add_argument("--dry-run", action="store_true", help="solo imprime lo que pediría")
    args = parser.parse_args(argv)

    clubs, missing = clubs_of(args.bundle, args.ligas, args.season)
    todo = pending(clubs, args.out, force=args.force)
    for liga, club in missing:
        print(f"sin id de equipo, no se pide: {liga} {club}")
    print(f"clubes {args.season}: {len(clubs)} con id | ya descargados: {len(clubs) - len(todo)} | por pedir: {len(todo)} -> {args.out}")
    if args.dry_run or not todo:
        for liga, club, team_id in todo:
            print(f"  GET {API}/team/{team_id}/players   ({liga} {club})")
        return 0

    sys.path.insert(0, str(REPO))
    os.environ.setdefault("GRONESTATS_SOFASCORE_ATTEMPTS", "2")
    os.environ.setdefault("GRONESTATS_SOFASCORE_MIN_INTERVAL", "1.5")
    from gronestats.processing import sofascore_session
    from gronestats.processing.sofascore_batches import BlockGuard

    args.out.mkdir(parents=True, exist_ok=True)
    guard = BlockGuard(sofascore_session.get_json)
    for index, (liga, club, team_id) in enumerate(todo, 1):
        data = guard(f"{API}/team/{team_id}/players")
        if guard.tripped:
            print(f"bloqueo: {guard.reason}. No se pide nada más; lo bajado hasta aquí queda en {args.out} y al repetir el comando se sigue por donde iba.")
            return 1
        (args.out / f"{club}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        players = (data or {}).get("players") or []
        print(f"[{index}/{len(todo)}] {liga} {club} (equipo {team_id}): {len(players)} jugadores" + ("" if players else "  <- sin plantilla en SofaScore"))
    print(f"llamadas: {guard.calls}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
