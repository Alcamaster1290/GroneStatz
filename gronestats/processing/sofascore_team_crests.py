"""Escudos de los clubes de Liga 1, 2 y 3 desde SofaScore, con el mismo transporte que las fotos de jugadores.

Reutiliza lo de ``sofascore_batches`` (modo ``player-images``): la sesión de Chrome de ``sofascore_session.get_image``
(pide ``/api/v1/...`` desde www.sofascore.com, porque api.sofascore.com directo da 403), ``BlockGuard`` (un 404 es dato
ausente; cualquier otro error corta todas las llamadas), ``run_batches`` (tandas, pausa y registro) y ``Ledger``.

De dónde sale el id de SofaScore de cada club (nunca se adivina por parecido):
  - Liga 1: el bundle web (``gronestats/data/Liga 1 Peru/web/current/teams.parquet``).
  - Liga 2 y 3: el bundle de competiciones (``club_key`` y nombre, datos de DeChalaca, sin ids de SofaScore), cruzado por
    nombre exacto normalizado con el bundle de Liga 1 y con la tabla revisada a mano ``dechalaca_alias_equipos.csv``;
    ``--ids-csv`` (``club_key,team_id``) agrega ids confirmados a mano y manda sobre lo demás.

Salidas (la misma convención que las fotos: ``gronestats/images/players/{player_id}.{ext}``):
  - ``gronestats/images/teams/{team_id}.png`` (o ``.webp``): el escudo; la API ya lo sirve en ``/assets/teams/``.
  - ``gronestats/images/scrape_ledger.jsonl``: una línea por intento, modo ``team_crests`` (``match_id`` = id del equipo).
  - ``gronestats/images/teams_escudos.csv``: una fila por club y liga con id, archivo y estado
    (ok, 404, sin id, error, bloqueado o pendiente si un bloqueo cortó antes de llegar a él).

Uso (con la sesión visible de Chrome, como ``player-images``):
    py -3.11 -m gronestats.processing.sofascore_team_crests --dry-run     # plan, sin red y sin escribir nada
    py -3.11 -m gronestats.processing.sofascore_team_crests               # baja lo que falta
Es reanudable: lo que ya tiene archivo o quedó como 404 en el registro no se vuelve a pedir (``--retry-empty`` repite los 404).
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import time
from pathlib import Path
from typing import Any, Callable, Iterable

import pandas as pd

from gronestats.processing.sofascore_batches import (
    PROGRESS_STATUSES,
    BlockGuard,
    Ledger,
    error_code,
    image_extension,
    run_batches,
)
from gronestats.scrapers.dechalaca.mapping import bundle_aliases, load_aliases, norm_team

TEAM_IMAGE_URL = "https://api.sofascore.com/api/v1/team/{team_id}/image"  # mismo patrón que PLAYER_IMAGE_URL
LEDGER_MODE = "team_crests"
CREST_FORMATS = ("png", "webp")   # SofaScore sirve WebP para parte de los escudos; un JPEG o una página de error no es un escudo
CLUB_COLUMNS = ["liga", "club_key", "club", "team_id", "fuente"]
REGISTRY_COLUMNS = [*CLUB_COLUMNS, "archivo", "estado", "nota"]
LEAGUES = ("liga-1", "liga-2", "liga-3")
# estado del registro (Ledger) -> estado del CSV
LEDGER_TO_STATE = {"vacio": "404", "error": "error", "bloqueado": "bloqueado"}


def crest_url(team_id: int) -> str:
    return TEAM_IMAGE_URL.format(team_id=int(team_id))


def load_manual_ids(path: Path | None) -> dict[str, int]:
    """``club_key,team_id`` confirmados a mano (otras columnas se ignoran); las filas sin id no cuentan."""
    if path is None or not Path(path).exists():
        return {}
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        return {row["club_key"].strip(): int(row["team_id"]) for row in csv.DictReader(handle) if (row.get("team_id") or "").strip() and (row.get("club_key") or "").strip()}


def collect_clubs(
    liga1_teams: pd.DataFrame,
    competition_teams: pd.DataFrame,
    group_teams: pd.DataFrame,
    *,
    aliases: dict[str, int],
    manual_ids: dict[str, int] | None = None,
) -> pd.DataFrame:
    """Una fila por club y liga: ``liga, club_key, club, team_id (Int64, nulo si no hay), fuente``.

    Liga 1 trae el id de SofaScore en el bundle. En Liga 2 y 3 el id solo se asigna por ``manual_ids`` (por ``club_key``)
    o por nombre normalizado idéntico al del bundle de Liga 1 o al de ``aliases`` (claves ya normalizadas con ``norm_team``).
    """
    manual = manual_ids or {}
    rows: list[dict[str, Any]] = []
    for row in liga1_teams.sort_values("team_id").to_dict("records"):
        rows.append({"liga": "liga-1", "club_key": str(int(row["team_id"])), "club": row["name"], "team_id": int(row["team_id"]), "fuente": "bundle Liga 1"})

    bundle = bundle_aliases(liga1_teams)
    names = dict(zip(competition_teams["club_key"], competition_teams["name"]))
    pairs = group_teams[["liga", "club_key"]].drop_duplicates()
    for liga, club_key in sorted(pairs.itertuples(index=False), key=lambda pair: (pair[0], norm_team(names.get(pair[1], pair[1])))):
        name = names.get(club_key, club_key)
        key = norm_team(name)
        if club_key in manual:
            team_id, source = manual[club_key], "manual"
        elif key in bundle:
            team_id, source = bundle[key], "bundle Liga 1"
        elif key in aliases:
            team_id, source = aliases[key], "alias"
        else:
            team_id, source = None, ""
        rows.append({"liga": liga, "club_key": club_key, "club": name, "team_id": team_id, "fuente": source})

    frame = pd.DataFrame(rows, columns=CLUB_COLUMNS)
    frame["team_id"] = frame["team_id"].astype("Int64")
    return frame


def _existing_files(images_dir: Path) -> dict[int, str]:
    """``{team_id: nombre de archivo}`` de lo que ya hay en la carpeta (como ``Release._stems`` de la API)."""
    if not images_dir.exists():
        return {}
    return {int(path.stem): path.name for path in images_dir.iterdir() if path.is_file() and path.stem.isdigit()}


def _unique_ids(ids: Iterable[Any]) -> list[int]:
    return list(dict.fromkeys(int(item) for item in ids if item is not None and not pd.isna(item)))


def pending_crests(team_ids: Iterable[Any], images_dir: Path, ledger: Ledger, *, retry_empty: bool = False) -> list[int]:
    """Ids sin archivo y sin resultado final en el registro (ok, o 404 salvo ``retry_empty``), una vez cada uno y en orden."""
    have = set(_existing_files(images_dir))
    done = {team_id for team_id, status in ledger.last_status(LEDGER_MODE).items() if status == "ok" or (status == "vacio" and not retry_empty)}
    return [team_id for team_id in _unique_ids(team_ids) if team_id not in have | done]


def make_crest_processor(*, url_for: Callable[[int], str], guard: BlockGuard, images_dir: Path) -> Callable[[int], dict[str, Any]]:
    """Una llamada por equipo. Solo guarda un PNG o WebP de verdad (por sus bytes, con su extensión); un 404 queda como 'vacio' y no guarda nada."""

    def process(team_id: int) -> dict[str, Any]:
        response = guard(url_for(team_id))
        if guard.tripped:
            return {"status": "bloqueado"}
        if error_code(response) is not None:
            return {"status": "vacio", "note": "SofaScore no tiene escudo de este equipo (404)"}
        data = response.get("data") if isinstance(response, dict) else None
        kind = image_extension(bytes(data)) if isinstance(data, (bytes, bytearray)) else None
        if kind not in CREST_FORMATS:
            return {"status": "error", "note": f"la respuesta no es PNG ni WebP ({kind or 'no es una imagen'})"}
        images_dir.mkdir(parents=True, exist_ok=True)
        target = images_dir / f"{team_id}.{kind}"
        partial = target.with_name(target.name + ".part")
        partial.write_bytes(data)
        partial.replace(target)
        return {"status": "ok", "bytes": len(data), "format": kind}

    return process


def _last_entries(ledger: Ledger) -> dict[int, dict[str, Any]]:
    last: dict[int, dict[str, Any]] = {}
    for entry in ledger.entries():
        if entry.get("mode") == LEDGER_MODE and entry.get("match_id") is not None:
            last[int(entry["match_id"])] = entry
    return last


def registry_frame(clubs: pd.DataFrame, images_dir: Path, ledger: Ledger, *, relative_to: Path) -> pd.DataFrame:
    """El registro por club: el archivo (relativo a ``relative_to``) si existe y, si no, el último resultado del registro."""
    files = _existing_files(images_dir)
    last = _last_entries(ledger)
    folder = Path(os.path.relpath(images_dir, relative_to)).as_posix()
    rows = []
    for club in clubs.to_dict("records"):
        team_id = club["team_id"]
        path, note = "", ""
        if team_id is None or pd.isna(team_id):
            state = "sin id"
        elif int(team_id) in files:
            state, path = "ok", f"{folder}/{files[int(team_id)]}"
        else:
            entry = last.get(int(team_id), {})
            state = LEDGER_TO_STATE.get(str(entry.get("status")), "pendiente")
            note = str(entry.get("note") or "") if state != "pendiente" else ""
        rows.append({**club, "archivo": path, "estado": state, "nota": note})
    frame = pd.DataFrame(rows, columns=REGISTRY_COLUMNS)
    frame["team_id"] = frame["team_id"].astype("Int64")
    return frame


def write_registry(frame: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".part")
    frame.to_csv(partial, index=False, encoding="utf-8-sig")
    partial.replace(path)


def download_crests(
    clubs: pd.DataFrame,
    *,
    images_dir: Path,
    ledger: Ledger,
    registry_path: Path,
    transport: Callable[[str], dict],
    batch_size: int,
    pause_seconds: float,
    retry_empty: bool = False,
    limit: int | None = None,
    max_failures: int = 3,
    sleep: Callable[[float], None] = time.sleep,
    log: Callable[[str], None] = print,
) -> dict[str, Any]:
    """Baja los escudos que faltan por tandas y, pase lo que pase, reescribe el registro CSV."""
    pending = pending_crests(clubs["team_id"], images_dir, ledger, retry_empty=retry_empty)
    if limit:
        pending = pending[:limit]
    guard = BlockGuard(transport)
    process = make_crest_processor(url_for=crest_url, guard=guard, images_dir=images_dir)
    try:
        return run_batches(
            pending, process, mode=LEDGER_MODE, guard=guard, ledger=ledger, batch_size=batch_size, pause_seconds=pause_seconds,
            max_consecutive_failures=max_failures, progress_statuses=PROGRESS_STATUSES | {"vacio"}, sleep=sleep, log=log,
        )
    finally:
        write_registry(registry_frame(clubs, images_dir, ledger, relative_to=registry_path.parent), registry_path)


def load_clubs(args: argparse.Namespace) -> pd.DataFrame:
    liga1 = pd.read_parquet(args.liga1_teams)
    competitions = Path(args.competitions_dir)
    teams_path, groups_path = competitions / "teams.parquet", competitions / "group_teams.parquet"
    if teams_path.exists() and groups_path.exists():
        comp_teams, groups = pd.read_parquet(teams_path), pd.read_parquet(groups_path)
    else:
        print(f"aviso: no está el bundle de competiciones en {competitions}: solo Liga 1.")
        comp_teams, groups = pd.DataFrame(columns=["club_key", "name"]), pd.DataFrame(columns=["liga", "club_key"])
    clubs = collect_clubs(liga1, comp_teams, groups, aliases=load_aliases(Path(args.aliases)), manual_ids=load_manual_ids(args.ids_csv))
    wanted = [token.strip() for token in args.ligas.split(",") if token.strip()]
    return clubs[clubs["liga"].isin(wanted)].reset_index(drop=True)


def build_parser() -> argparse.ArgumentParser:
    root = Path(__file__).resolve().parents[2]
    images = root / "gronestats" / "images"
    parser = argparse.ArgumentParser(description="Escudos de Liga 1, 2 y 3 desde SofaScore (mismo transporte y protecciones que las fotos de jugadores).")
    parser.add_argument("--ligas", default=",".join(LEAGUES), help="Ligas a considerar, separadas por coma (liga-1,liga-2,liga-3).")
    parser.add_argument("--liga1-teams", type=Path, default=root / "gronestats" / "data" / "Liga 1 Peru" / "web" / "current" / "teams.parquet")
    parser.add_argument("--competitions-dir", type=Path, default=root / "gronestats" / "data" / "competiciones" / "web" / "current")
    parser.add_argument("--aliases", type=Path, default=root / "docs" / "recursos-dashboard" / "datos-de-apoyo" / "dechalaca_alias_equipos.csv", help="Tabla dechalaca_nombre,team_id revisada a mano (solo lectura).")
    parser.add_argument("--ids-csv", type=Path, default=None, help="CSV club_key,team_id con ids de SofaScore confirmados a mano para Liga 2 y 3.")
    parser.add_argument("--images-dir", type=Path, default=images / "teams")
    parser.add_argument("--ledger", type=Path, default=images / "scrape_ledger.jsonl")
    parser.add_argument("--registry", type=Path, default=images / "teams_escudos.csv")
    parser.add_argument("--batch-size", type=int, default=20, help="Escudos por tanda.")
    parser.add_argument("--pause", type=float, default=10.0, help="Segundos entre tandas.")
    parser.add_argument("--min-interval", type=float, default=0.6, help="Segundos mínimos entre llamadas.")
    parser.add_argument("--limit", type=int, default=None, help="Máximo de escudos en esta ejecución.")
    parser.add_argument("--retry-empty", action="store_true", help="Vuelve a pedir los que dieron 404.")
    parser.add_argument("--max-failures", type=int, default=3, help="Corta tras N escudos seguidos sin progreso (un bloqueo corta siempre).")
    parser.add_argument("--dry-run", action="store_true", help="Lista lo que bajaría, sin llamar a SofaScore y sin escribir nada.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    clubs = load_clubs(args)
    ledger = Ledger(args.ledger)
    for liga, group in clubs.groupby("liga", sort=True):
        with_id = int(group["team_id"].notna().sum())
        print(f"{liga}: {len(group)} clubes, {with_id} con id, {len(group) - with_id} sin id")
        missing = group.loc[group["team_id"].isna(), "club"].tolist()
        if missing:
            print(f"  sin id: {', '.join(missing)}")
    pending = pending_crests(clubs["team_id"], args.images_dir, ledger, retry_empty=args.retry_empty)
    if args.limit:
        pending = pending[: args.limit]
    print(f"{len(pending)} escudos por bajar a {args.images_dir}, tandas de {args.batch_size}, pausa de {args.pause:g} s, intervalo mínimo {args.min_interval:g} s.")
    if args.dry_run or not pending:
        names = clubs.dropna(subset=["team_id"]).drop_duplicates("team_id").set_index("team_id")["club"]
        for team_id in pending:
            print(f"  {crest_url(team_id)}  ({names.get(team_id, '')})")
        if not args.dry_run:
            write_registry(registry_frame(clubs, args.images_dir, ledger, relative_to=args.registry.parent), args.registry)
        return 0

    # Las constantes de sofascore_session se leen al importarlo: fijarlas antes (igual que player-images).
    os.environ.setdefault("GRONESTATS_SOFASCORE_ATTEMPTS", "2")
    os.environ["GRONESTATS_SOFASCORE_MIN_INTERVAL"] = str(args.min_interval)
    from gronestats.processing import sofascore_session

    summary = download_crests(
        clubs, images_dir=args.images_dir, ledger=ledger, registry_path=args.registry, transport=sofascore_session.get_image,
        batch_size=args.batch_size, pause_seconds=args.pause, retry_empty=args.retry_empty, limit=args.limit, max_failures=args.max_failures,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"registro: {args.registry}")
    return 2 if summary["stop_reason"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
