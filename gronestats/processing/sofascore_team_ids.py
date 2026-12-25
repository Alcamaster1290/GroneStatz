"""Ids de equipo de SofaScore para los clubes de Liga 2 y 3 (el bundle de competiciones viene de DeChalaca y no los trae).

Sirve para que ``sofascore_team_crests`` pueda bajar sus escudos: produce el CSV ``club_key,team_id`` que ese módulo recibe con ``--ids-csv``.
Usa el mismo transporte que las fotos de jugadores (``sofascore_session.get_json``: Chrome abierto en www.sofascore.com) y las mismas protecciones
(``BlockGuard``: un 404 es dato ausente y cualquier otro error corta todo; un bloqueo no deja datos a medias).

Dos pasos, porque el id del torneo de Liga 2 y de Liga 3 no se conoce de antemano ni se adivina:

1. Descubrir los torneos de Perú (la categoría de Liga 1, id 406 en ScraperFC) y elegir los ids a ojo:
       py -3.11 -m gronestats.processing.sofascore_team_ids --discover
2. Recoger los equipos de sus temporadas y cruzarlos con los clubes del bundle de competiciones:
       py -3.11 -m gronestats.processing.sofascore_team_ids --tournament liga-2=<id> --tournament liga-3=<id>
   (``--dry-run`` solo imprime las URL que pediría; ``--years`` limita las temporadas; ``--offline`` rehace el cruce desde lo ya recogido, sin red.)

Salidas en ``--out-dir`` (por defecto ``gronestats/images/``):
  - ``sofascore_team_ids.csv``: ``club_key,team_id,club,sofascore_name,liga``. Solo nombres idénticos al normalizarlos (sin tildes, mayúsculas ni signos):
    es lo que ``--ids-csv`` de los escudos debe recibir.
  - ``sofascore_team_ids_por_revisar.csv``: nombres solo parecidos (``Stein`` frente a ``Carlos Stein``) con su parecido. Nunca se aplican solos: se revisan a mano y,
    los correctos, se copian a ``sofascore_team_ids.csv``.
  - ``sofascore_teams_raw.csv``: lo recogido de SofaScore (liga, temporada, id, nombre), para repetir el cruce con ``--offline`` sin volver a la red.
Los clubes del bundle sin pareja y los equipos de SofaScore sin club se imprimen al final.
"""

from __future__ import annotations

import argparse
import difflib
import os
import re
from pathlib import Path
from typing import Any, Callable

import pandas as pd

from gronestats.processing.sofascore_batches import BlockGuard, ScrapeBlocked, list_season_events
from gronestats.scrapers.dechalaca.mapping import norm_team

API = "https://api.sofascore.com/api/v1"
ANCHOR_TOURNAMENT_ID = 406        # Liga 1 de Perú (``ScraperFC.sofascore.comps``): su categoría trae el resto de torneos del país
DEFAULT_YEARS = {"liga-2": "2023-2026", "liga-3": "2025-2026"}   # las temporadas que cubre el bundle de competiciones
REVIEW_RATIO = 0.8                # parecido mínimo para proponer un cruce a revisión
RAW_COLUMNS = ["liga", "season", "team_id", "name", "short_name"]


def discover_tournaments(guard: BlockGuard, *, anchor_id: int = ANCHOR_TOURNAMENT_ID) -> list[dict[str, Any]]:
    """Los torneos de la categoría (país) del torneo ancla: ``[{id, name, slug}]``."""
    info = guard(f"{API}/unique-tournament/{anchor_id}")
    if guard.tripped:
        raise ScrapeBlocked(guard.reason)
    category = ((info.get("uniqueTournament") or {}).get("category") or {}) if isinstance(info, dict) else {}
    if not category.get("id"):
        raise ValueError(f"no se pudo leer la categoría del torneo {anchor_id}")
    listing = guard(f"{API}/category/{category['id']}/unique-tournaments")
    if guard.tripped:
        raise ScrapeBlocked(guard.reason)
    found: list[dict[str, Any]] = []
    for group in (listing.get("groups") or []) if isinstance(listing, dict) else []:
        for tournament in group.get("uniqueTournaments") or []:
            found.append({"id": tournament.get("id"), "name": tournament.get("name"), "slug": tournament.get("slug")})
    return found


def parse_years(text: str) -> set[int]:
    """``2023-2026`` o ``2024,2026`` -> conjunto de años."""
    years: set[int] = set()
    for token in text.split(","):
        token = token.strip()
        if "-" in token:
            start, end = token.split("-", 1)
            years.update(range(int(start), int(end) + 1))
        elif token:
            years.add(int(token))
    return years


def select_seasons(seasons: list[dict[str, Any]], *, years: set[int]) -> dict[int, int]:
    """{año: id de temporada} de las temporadas cuyo ``year`` o nombre contiene uno de los años pedidos (Perú juega el año natural)."""
    chosen: dict[int, int] = {}
    for season in seasons:
        text = f"{season.get('year', '')} {season.get('name', '')}"
        for year in sorted(years):
            if re.search(rf"(?<!\d){year}(?!\d)", text):
                chosen.setdefault(year, season["id"])
                break
    return chosen


def harvest_teams(guard: BlockGuard, liga: str, tournament_id: int, *, years: set[int]) -> pd.DataFrame:
    """Los equipos que aparecen en los partidos de cada temporada pedida: ``liga, season, team_id, name, short_name``."""
    response = guard(f"{API}/unique-tournament/{tournament_id}/seasons")
    if guard.tripped:
        raise ScrapeBlocked(guard.reason)
    seasons = select_seasons((response.get("seasons") or []) if isinstance(response, dict) else [], years=years)
    rows: list[dict[str, Any]] = []
    for year, season_id in sorted(seasons.items()):
        events = list_season_events(guard, lambda page, season_id=season_id: f"{API}/unique-tournament/{tournament_id}/season/{season_id}/events/last/{page}")
        seen: dict[int, dict[str, Any]] = {}
        for event in events:
            for side in ("homeTeam", "awayTeam"):
                team = event.get(side) or {}
                if team.get("id") is not None:
                    seen.setdefault(int(team["id"]), team)
        rows.extend({"liga": liga, "season": year, "team_id": team_id, "name": team.get("name"), "short_name": team.get("shortName")} for team_id, team in seen.items())
    return pd.DataFrame(rows, columns=RAW_COLUMNS)


def match_clubs(clubs: pd.DataFrame, teams: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, list[str], list[str]]:
    """Cruza los clubes del bundle (``club_key, name``) con los equipos de SofaScore.

    Devuelve ``(confirmados, por_revisar, clubes_sin_pareja, equipos_sin_club)``. Confirmado = nombre (o nombre corto) idéntico al normalizar y un solo club con ese nombre; por revisar =
    parecido >= ``REVIEW_RATIO`` sin ser idéntico. Un id de SofaScore nunca se asigna a dos clubes, ni un club recibe dos ids.
    """
    by_id: dict[int, set[str]] = {}
    for row in teams.to_dict("records"):
        keys = {norm_team(row.get("name")), norm_team(row.get("short_name"))} - {""}
        by_id.setdefault(int(row["team_id"]), set()).update(keys)
    display = teams.drop_duplicates("team_id").set_index("team_id")["name"].to_dict()
    liga_of = teams.drop_duplicates("team_id").set_index("team_id")["liga"].to_dict()

    club_keys = {row["club_key"]: norm_team(row["name"]) for row in clubs.to_dict("records")}
    club_names = dict(zip(clubs["club_key"], clubs["name"]))
    claimed_clubs: dict[str, int] = {}
    claimed_ids: dict[int, str] = {}
    confirmed: list[dict[str, Any]] = []

    for club_key, club_norm in club_keys.items():
        owners = [team_id for team_id in by_id if norm_team(display[team_id]) == club_norm]
        if not owners:   # nombre completo distinto: se acepta el nombre corto solo si es idéntico al del club
            owners = [team_id for team_id, names in by_id.items() if club_norm in names]
        if len(owners) == 1 and owners[0] not in claimed_ids:
            claimed_clubs[club_key], claimed_ids[owners[0]] = owners[0], club_key
            confirmed.append({"club_key": club_key, "team_id": owners[0], "club": club_names[club_key], "sofascore_name": display[owners[0]], "liga": liga_of[owners[0]]})

    review: list[dict[str, Any]] = []
    for club_key, club_norm in club_keys.items():
        if club_key in claimed_clubs:
            continue
        best: tuple[float, int] | None = None
        for team_id, names in by_id.items():
            if team_id in claimed_ids:
                continue
            ratio = max([difflib.SequenceMatcher(None, club_norm, n).ratio() for n in names] + [(0.9 if (club_norm in n or n in club_norm) and min(len(n), len(club_norm)) >= 4 else 0.0) for n in names])
            if ratio >= REVIEW_RATIO and (best is None or ratio > best[0]):
                best = (ratio, team_id)
        if best:
            review.append({"club_key": club_key, "team_id": best[1], "club": club_names[club_key], "sofascore_name": display[best[1]], "parecido": round(best[0], 2), "liga": liga_of[best[1]]})

    proposed = {row["team_id"] for row in review}
    unmatched_clubs = [key for key in club_keys if key not in claimed_clubs and key not in {row["club_key"] for row in review}]
    unmatched_teams = [display[team_id] for team_id in by_id if team_id not in claimed_ids and team_id not in proposed]
    out_columns = ["club_key", "team_id", "club", "sofascore_name", "liga"]
    return (
        pd.DataFrame(confirmed, columns=out_columns),
        pd.DataFrame(review, columns=[*out_columns, "parecido"]),
        unmatched_clubs,
        unmatched_teams,
    )


def load_competition_clubs(competitions_dir: Path) -> pd.DataFrame:
    """Los clubes de Liga 2 y 3 del bundle de competiciones: ``club_key, name``."""
    teams = pd.read_parquet(Path(competitions_dir) / "teams.parquet")
    groups = pd.read_parquet(Path(competitions_dir) / "group_teams.parquet")
    keys = set(groups.loc[groups["liga"].isin(["liga-2", "liga-3"]), "club_key"])
    return teams[teams["club_key"].isin(keys)][["club_key", "name"]].drop_duplicates("club_key").reset_index(drop=True)


def build_parser() -> argparse.ArgumentParser:
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Ids de equipo de SofaScore para Liga 2 y 3 (mismo transporte que las fotos de jugadores).")
    parser.add_argument("--discover", action="store_true", help="Lista los torneos de Perú con su id y termina.")
    parser.add_argument("--tournament", action="append", default=[], metavar="LIGA=ID", help="Id del torneo, p. ej. liga-2=1234 (repetible).")
    parser.add_argument("--years", default=None, help="Temporadas (2023-2026 o 2024,2026). Por defecto las del bundle: liga-2 2023-2026, liga-3 2025-2026.")
    parser.add_argument("--competitions-dir", type=Path, default=root / "gronestats" / "data" / "competiciones" / "web" / "current")
    parser.add_argument("--out-dir", type=Path, default=root / "gronestats" / "images")
    parser.add_argument("--min-interval", type=float, default=0.6, help="Segundos mínimos entre llamadas.")
    parser.add_argument("--offline", action="store_true", help="Rehace el cruce desde sofascore_teams_raw.csv, sin red.")
    parser.add_argument("--dry-run", action="store_true", help="Imprime las URL que pediría, sin llamar a SofaScore y sin escribir nada.")
    return parser


def _write_matches(raw: pd.DataFrame, args: argparse.Namespace) -> None:
    clubs = load_competition_clubs(args.competitions_dir)
    confirmed, review, unmatched_clubs, unmatched_teams = match_clubs(clubs, raw)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    confirmed.to_csv(out / "sofascore_team_ids.csv", index=False, encoding="utf-8-sig")
    review.to_csv(out / "sofascore_team_ids_por_revisar.csv", index=False, encoding="utf-8-sig")
    print(f"{len(clubs)} clubes de Liga 2 y 3 en el bundle: {len(confirmed)} con id confirmado, {len(review)} por revisar, {len(unmatched_clubs)} sin pareja.")
    if len(review):
        print("  por revisar (parecidos, no se aplican solos):")
        for row in review.itertuples():
            print(f"    {row.club_key}: «{row.club}» ~ «{row.sofascore_name}» ({row.team_id}, parecido {row.parecido})")
    if unmatched_clubs:
        print(f"  clubes sin pareja en SofaScore: {', '.join(unmatched_clubs)}")
    if unmatched_teams:
        print(f"  equipos de SofaScore sin club en el bundle: {', '.join(sorted(set(unmatched_teams)))}")
    print(f"salidas en {out}")


def main(argv: list[str] | None = None, *, transport: Callable[[str], dict] | None = None) -> int:
    args = build_parser().parse_args(argv)
    out = Path(args.out_dir)

    if args.offline:
        _write_matches(pd.read_csv(out / "sofascore_teams_raw.csv"), args)
        return 0

    tournaments: dict[str, int] = {}
    for item in args.tournament:
        liga, _, value = item.partition("=")
        tournaments[liga.strip()] = int(value)
    if not args.discover and not tournaments:
        print("falta --discover o al menos un --tournament liga-2=<id>")
        return 1

    if args.dry_run:
        if args.discover:
            print(f"{API}/unique-tournament/{ANCHOR_TOURNAMENT_ID}\n{API}/category/<categoría de Perú>/unique-tournaments")
        for liga, tournament_id in tournaments.items():
            print(f"{API}/unique-tournament/{tournament_id}/seasons\n{API}/unique-tournament/{tournament_id}/season/<temporada {args.years or DEFAULT_YEARS.get(liga, '')}>/events/last/<página>")
        return 0

    if transport is None:
        # Las constantes de sofascore_session se leen al importarlo: fijarlas antes (igual que player-images).
        os.environ.setdefault("GRONESTATS_SOFASCORE_ATTEMPTS", "2")
        os.environ["GRONESTATS_SOFASCORE_MIN_INTERVAL"] = str(args.min_interval)
        from gronestats.processing import sofascore_session

        transport = sofascore_session.get_json
    guard = BlockGuard(transport)

    try:
        if args.discover:
            print("Torneos de Perú en SofaScore (elige los de Liga 2 y Liga 3):")
            for tournament in discover_tournaments(guard):
                print(f"  {tournament['id']:>8}  {tournament['name']}  ({tournament['slug']})")
            return 0
        frames = [harvest_teams(guard, liga, tournament_id, years=parse_years(args.years or DEFAULT_YEARS.get(liga, "2023-2026"))) for liga, tournament_id in tournaments.items()]
    except ScrapeBlocked as err:
        print(f"bloqueado por SofaScore, no se escribió nada: {err}")
        return 2

    raw = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=RAW_COLUMNS)
    if raw.empty:
        print("SofaScore no devolvió equipos: revisa el id del torneo y los años.")
        return 1
    out.mkdir(parents=True, exist_ok=True)
    raw.to_csv(out / "sofascore_teams_raw.csv", index=False, encoding="utf-8-sig")
    _write_matches(raw, args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
