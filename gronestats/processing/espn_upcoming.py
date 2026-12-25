"""Partidos programados de Liga 1 desde el API público de ESPN: una segunda fuente, sin navegador ni clave.

ESPN publica un JSON por día (``site.api.espn.com/apis/site/v2/sports/soccer/per.1/scoreboard?dates=AAAAMMDD``) con los partidos de la liga, incluidos los de los play-offs con el rival aún
«TBD» (la final antes de saber quién pasa la semifinal). Es el mismo API que lee ``soccerdata.ESPN`` (documentado en football-docs). Cubre solo Liga 1: su ``per.2`` está congelado en 2011 y no
tiene Liga 3; para Liga 2 y 3 sigue ``sofascore_upcoming``.

ESPN marca ``timeValid: false`` cuando la hora es un valor provisional (la final a 8 y 13 de diciembre dice 20:00 UTC con detalle «TBD»): se guarda como ``time_valid`` y la API muestra solo
la fecha, con «hora por confirmar». Los ids de equipo son los de SofaScore (los del bundle de Liga 1), cruzados por nombre; un equipo «TBD» queda sin id.

Salida: ``gronestats/data/upcoming/fixtures_espn.parquet`` con las columnas de ``fixtures.parquet`` más ``time_valid`` y ``source``. La API (``gronestats.api.upcoming``) combina las dos fuentes;
si un partido está en las dos, manda SofaScore.

Uso:
    py -3.11 -m gronestats.processing.espn_upcoming            # los próximos 45 días de Liga 1
    py -3.11 -m gronestats.processing.espn_upcoming --dry-run  # las URL, sin llamar ni escribir
"""

from __future__ import annotations

import argparse
import os
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import pandas as pd

from gronestats.scrapers.dechalaca.mapping import norm_team

BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer"
LEAGUES = {"liga-1": "per.1"}   # ESPN no tiene Liga 3 y su Liga 2 (per.2) está congelada en 2011
LIMA = timezone(timedelta(hours=-5))
STATUS = {
    "STATUS_SCHEDULED": "notstarted", "STATUS_IN_PROGRESS": "inprogress", "STATUS_HALFTIME": "inprogress", "STATUS_FIRST_HALF": "inprogress", "STATUS_SECOND_HALF": "inprogress",
    "STATUS_EXTRA_TIME": "inprogress", "STATUS_POSTPONED": "postponed", "STATUS_DELAYED": "postponed", "STATUS_CANCELED": "canceled", "STATUS_FULL_TIME": "finished",
    "STATUS_FINAL": "finished", "STATUS_FINAL_PEN": "finished", "STATUS_FINAL_AET": "finished",
}
OPEN = ("notstarted", "inprogress", "postponed")
COLUMNS = ["liga", "season", "source_match_id", "kickoff_utc", "status", "home_id", "home_name", "away_id", "away_name", "round", "round_name", "tournament_name", "venue", "fetched_at",
           "time_valid", "source"]
# nombres de ESPN que no coinciden con los del bundle de Liga 1 (se completa con lo que la primera corrida deje sin resolver)
ESPN_ALIASES: dict[str, str] = {}


def _kickoff(raw: str) -> str:
    return datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(timezone.utc).isoformat()


def _team(side: dict[str, Any], name_ids: dict[str, int]) -> tuple[int | None, str]:
    team = side.get("team") or {}
    name = str(team.get("displayName") or "")
    if name.upper().startswith("TBD"):
        return None, name
    key = norm_team(ESPN_ALIASES.get(name, name))
    return name_ids.get(key), name


def parse_event(event: dict[str, Any], liga: str, name_ids: dict[str, int], *, fetched_at: str) -> dict[str, Any]:
    """Una fila de ``fixtures_espn.parquet`` a partir de un evento del scoreboard."""
    competition = (event.get("competitions") or [{}])[0]
    sides = {side.get("homeAway"): side for side in competition.get("competitors") or []}
    home_id, home_name = _team(sides.get("home", {}), name_ids)
    away_id, away_name = _team(sides.get("away", {}), name_ids)
    state = ((competition.get("status") or {}).get("type") or {}).get("name", "")
    leg = (competition.get("leg") or {}).get("value")
    return {
        "liga": liga, "season": int((event.get("season") or {}).get("year") or datetime.fromisoformat(event["date"].replace("Z", "+00:00")).year), "source_match_id": int(event["id"]),
        "kickoff_utc": _kickoff(event.get("date") or competition["date"]), "status": STATUS.get(state, "notstarted"), "home_id": home_id, "home_name": home_name, "away_id": away_id,
        "away_name": away_name, "round": int(leg) if leg is not None else None, "round_name": (competition.get("series") or {}).get("title"), "tournament_name": competition.get("altGameNote"),
        "venue": (competition.get("venue") or {}).get("fullName"), "fetched_at": fetched_at, "time_valid": bool(competition.get("timeValid", True)), "source": "espn",
    }


def collect(get: Callable[[str], dict], liga: str, *, start: date, days: int, name_ids: dict[str, int], fetched_at: str) -> tuple[list[dict[str, Any]], set[str]]:
    """Los partidos sin jugar o en juego de ``days`` días desde ``start`` (una llamada por día) y los nombres de club que no se pudieron cruzar con el bundle."""
    slug = LEAGUES[liga]
    rows: list[dict[str, Any]] = []
    unresolved: set[str] = set()
    for offset in range(days):
        day = (start + timedelta(days=offset)).strftime("%Y%m%d")
        response = get(f"{BASE}/{slug}/scoreboard?dates={day}")
        for event in (response.get("events") or []) if isinstance(response, dict) else []:
            row = parse_event(event, liga, name_ids, fetched_at=fetched_at)
            if row["status"] not in OPEN:
                continue
            rows.append(row)
            unresolved.update(name for name, team_id in ((row["home_name"], row["home_id"]), (row["away_name"], row["away_id"])) if team_id is None and not name.upper().startswith("TBD"))
    return rows, unresolved


def _frame(rows: list[dict[str, Any]]) -> pd.DataFrame:
    frame = pd.DataFrame(rows, columns=COLUMNS)
    for column in ("season", "source_match_id", "home_id", "away_id", "round"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce").astype("Int64")
    frame["time_valid"] = frame["time_valid"].astype("boolean")
    for column in ("liga", "kickoff_utc", "status", "home_name", "away_name", "round_name", "tournament_name", "venue", "fetched_at", "source"):
        frame[column] = frame[column].astype("string")
    return frame


def write_rows(path: Path, rows: list[dict[str, Any]], *, liga: str, season: int) -> None:
    """Escribe ``rows`` en ``path`` reemplazando lo que había de esa liga y temporada y conservando lo demás; de forma atómica."""
    path = Path(path)
    new = _frame(rows)
    if path.exists():
        old = pd.read_parquet(path)
        old = old[~((old["liga"] == liga) & (old["season"] == season))]
        new = pd.concat([_frame(old.to_dict("records")), new], ignore_index=True) if len(old) else new
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    new.to_parquet(temporary, index=False)
    os.replace(temporary, path)


def _name_ids(liga1_teams: Path) -> dict[str, int]:
    teams = pd.read_parquet(liga1_teams)
    return {norm_team(row["name"]): int(row["team_id"]) for row in teams.to_dict("records")}


def _http_get(url: str) -> dict:
    import requests

    for attempt in range(3):
        response = requests.get(url, timeout=30, headers={"User-Agent": "GroneStats-research"})
        if response.status_code == 200:
            return response.json()
        time.sleep(1.5 * (attempt + 1))
    return {}


def build_parser() -> argparse.ArgumentParser:
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Partidos programados de Liga 1 desde el API público de ESPN.")
    parser.add_argument("--days", type=int, default=45, help="Días por delante a recorrer, desde hoy (hora de Lima).")
    parser.add_argument("--start", default=None, help="Primer día AAAA-MM-DD (por defecto hoy en Lima).")
    parser.add_argument("--liga1-teams", type=Path, default=root / "gronestats" / "data" / "Liga 1 Peru" / "web" / "current" / "teams.parquet")
    parser.add_argument("--out", type=Path, default=root / "gronestats" / "data" / "upcoming" / "fixtures_espn.parquet")
    parser.add_argument("--dry-run", action="store_true", help="Imprime las URL sin llamar ni escribir.")
    return parser


def main(argv: list[str] | None = None, *, get: Callable[[str], dict] | None = None) -> int:
    args = build_parser().parse_args(argv)
    start = date.fromisoformat(args.start) if args.start else datetime.now(LIMA).date()
    if args.dry_run:
        for liga, slug in LEAGUES.items():
            for offset in range(args.days):
                print(f"{BASE}/{slug}/scoreboard?dates={(start + timedelta(days=offset)).strftime('%Y%m%d')}")
        return 0
    fetch = get or _http_get
    name_ids = _name_ids(args.liga1_teams)
    fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for liga in LEAGUES:
        rows, unresolved = collect(fetch, liga, start=start, days=args.days, name_ids=name_ids, fetched_at=fetched_at)
        write_rows(args.out, rows, liga=liga, season=start.year)
        print(f"{liga} {start.year}: {len(rows)} partidos sin jugar o en juego en {args.days} días desde {start}")
        for row in sorted(rows, key=lambda item: item["kickoff_utc"])[:8]:
            local = datetime.fromisoformat(row["kickoff_utc"]).astimezone(LIMA).strftime("%Y-%m-%d %H:%M")
            print(f"    {local} (Lima){'' if row['time_valid'] else ' hora provisional'}  {row['home_name']} vs {row['away_name']}  [{row['round_name'] or ''} {row['round'] or ''}]")
        if unresolved:
            print(f"  nombres de ESPN sin cruzar con el bundle (agregarlos a ESPN_ALIASES): {', '.join(sorted(unresolved))}")
    print(f"salida: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
