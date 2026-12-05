"""Partidos programados de SofaScore (los que aún no se juegan y los que se están jugando) para Liga 1, 2 y 3.

Hermano de ``sofascore_team_ids``: mismo transporte (``sofascore_session.get_json``, Chrome abierto en www.sofascore.com) y mismas
protecciones (``BlockGuard``: un 404 es dato ausente y cualquier otro error corta todo; un bloqueo no escribe nada a medias).

Para cada torneo:
  1. ``/unique-tournament/{id}/seasons`` -> id de la temporada del año pedido (``select_seasons``).
  2. ``/unique-tournament/{id}/season/{sid}/events/next/{página}`` desde la 0 hasta ``hasNextPage`` falso o un 404 (= no hay más).
  3. ``/unique-tournament/{id}/season/{sid}/events/last/0`` para los partidos en juego y los terminados en las últimas ``RECENT_HOURS``
     horas (por si la hora cambió o el partido ya empezó). Lo más antiguo de esa página se descarta.

Uso:
    py -3.11 -m gronestats.processing.sofascore_upcoming                      # Liga 1, 2 y 3 del año actual
    py -3.11 -m gronestats.processing.sofascore_upcoming --tournament liga-1=406 --year 2026
    py -3.11 -m gronestats.processing.sofascore_upcoming --dry-run            # solo imprime las URL

Salida: ``gronestats/data/upcoming/fixtures.parquet`` (escritura atómica), una fila por partido con ``COLUMNS``. Al recoger solo algunas
ligas se conservan las demás: se reemplazan solo las filas de cada (liga, temporada) recogida.
"""

from __future__ import annotations

import argparse
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import pandas as pd

from gronestats.processing.sofascore_batches import BlockGuard, ScrapeBlocked
from gronestats.processing.sofascore_team_ids import select_seasons

API = "https://api.sofascore.com/api/v1"
DEFAULT_TOURNAMENTS = {"liga-1": 406, "liga-2": 10297, "liga-3": 29030}
RECENT_HOURS = 36            # de ``events/last/0`` solo se guardan los partidos en juego o iniciados en estas últimas horas
MAX_NEXT_PAGES = 20
LIMA = timezone(timedelta(hours=-5))
CUP_ROUNDS = {1: "Final", 2: "Semifinal", 4: "Cuartos de final", 8: "Octavos de final", 16: "Dieciseisavos de final"}

COLUMNS = [
    "liga", "season", "source_match_id", "kickoff_utc", "status", "home_id", "home_name", "away_id", "away_name",
    "round", "round_name", "tournament_name", "venue", "fetched_at",
]
INT_COLUMNS = ["season", "source_match_id", "home_id", "away_id", "round"]


def kickoff_iso(timestamp: Any) -> str | None:
    """``startTimestamp`` (segundos Unix) -> ISO 8601 en UTC con zona: ``2026-12-04T20:00:00+00:00``."""
    if timestamp is None or pd.isna(timestamp):
        return None
    return datetime.fromtimestamp(int(timestamp), tz=timezone.utc).isoformat()


def lima_text(kickoff_utc: str) -> str:
    """ISO UTC -> ``AAAA-MM-DD HH:MM`` en hora de Lima (UTC-5, sin horario de verano)."""
    return datetime.fromisoformat(kickoff_utc).astimezone(LIMA).strftime("%Y-%m-%d %H:%M")


def round_name(round_info: dict[str, Any] | None) -> str | None:
    """``cupRoundType`` traducido (1 final, 2 semifinal, 4 cuartos...) si existe; si no, ``roundInfo.name``; si no, nulo."""
    if not round_info:
        return None
    cup = round_info.get("cupRoundType")
    if cup is not None and int(cup) in CUP_ROUNDS:
        return CUP_ROUNDS[int(cup)]
    return round_info.get("name") or None


def event_row(event: dict[str, Any], *, liga: str, season: int, fetched_at: str) -> dict[str, Any]:
    """Una fila de ``COLUMNS`` a partir de un evento del listado de SofaScore."""
    home, away = event.get("homeTeam") or {}, event.get("awayTeam") or {}
    round_info = event.get("roundInfo") or None
    venue = event.get("venue") or {}
    return {
        "liga": liga,
        "season": season,
        "source_match_id": event.get("id"),
        "kickoff_utc": kickoff_iso(event.get("startTimestamp")),
        "status": (event.get("status") or {}).get("type"),
        "home_id": home.get("id"),
        "home_name": home.get("name"),
        "away_id": away.get("id"),
        "away_name": away.get("name"),
        "round": (round_info or {}).get("round"),
        "round_name": round_name(round_info),
        "tournament_name": (event.get("tournament") or {}).get("name"),
        "venue": venue.get("name") or (venue.get("stadium") or {}).get("name") or None,
        "fetched_at": fetched_at,
    }


def typed(frame: pd.DataFrame) -> pd.DataFrame:
    """Columnas exactas de ``COLUMNS`` con sus dtypes: ``Int64`` para ids, temporada y ronda; ``string`` para el resto."""
    frame = frame.reindex(columns=COLUMNS).copy()
    for column in COLUMNS:
        if column in INT_COLUMNS:
            frame[column] = pd.to_numeric(frame[column], errors="coerce").astype("Int64")
        else:
            frame[column] = frame[column].astype("string")
    return frame.reset_index(drop=True)


def _next_events(guard: BlockGuard, tournament_id: int, season_id: int) -> list[dict[str, Any]]:
    """Las páginas ``events/next``: un 404 (también en la página 0) es «no hay más»; un bloqueo levanta ``ScrapeBlocked``."""
    events: list[dict[str, Any]] = []
    for page in range(MAX_NEXT_PAGES):
        response = guard(f"{API}/unique-tournament/{tournament_id}/season/{season_id}/events/next/{page}")
        if guard.tripped:
            raise ScrapeBlocked(guard.reason)
        if not isinstance(response, dict) or "events" not in response:
            return events
        events.extend(response["events"])
        if not response.get("hasNextPage"):
            return events
    raise ValueError(f"events/next supera {MAX_NEXT_PAGES} páginas: no se esperaba")


def collect_league(guard: BlockGuard, liga: str, tournament_id: int, *, year: int, now: datetime) -> tuple[pd.DataFrame, int | None]:
    """Los partidos futuros, en juego y recién terminados de la temporada ``year``. Devuelve ``(filas, año)``; año nulo si no hay esa temporada."""
    response = guard(f"{API}/unique-tournament/{tournament_id}/seasons")
    if guard.tripped:
        raise ScrapeBlocked(guard.reason)
    seasons = select_seasons((response.get("seasons") or []) if isinstance(response, dict) else [], years={year})
    if year not in seasons:
        return typed(pd.DataFrame(columns=COLUMNS)), None
    season_id = seasons[year]

    upcoming = _next_events(guard, tournament_id, season_id)
    last = guard(f"{API}/unique-tournament/{tournament_id}/season/{season_id}/events/last/0")
    if guard.tripped:
        raise ScrapeBlocked(guard.reason)
    cutoff = (now - timedelta(hours=RECENT_HOURS)).timestamp()
    recent = [
        event for event in ((last.get("events") or []) if isinstance(last, dict) else [])
        if (event.get("status") or {}).get("type") == "inprogress" or (event.get("startTimestamp") or 0) >= cutoff
    ]

    fetched_at = now.astimezone(timezone.utc).isoformat(timespec="seconds")
    rows = [event_row(event, liga=liga, season=year, fetched_at=fetched_at) for event in [*upcoming, *recent]]
    frame = typed(pd.DataFrame(rows, columns=COLUMNS))
    # ``last/0`` se pidió después: su versión de un partido repetido es la más reciente.
    frame = frame.drop_duplicates("source_match_id", keep="last").sort_values(["kickoff_utc", "source_match_id"], na_position="last")
    return frame.reset_index(drop=True), year


def merge_fixtures(old: pd.DataFrame, new: pd.DataFrame, *, replaced: set[tuple[str, int]]) -> pd.DataFrame:
    """Quita de ``old`` las filas de cada (liga, temporada) de ``replaced`` y añade ``new``: el resto de ligas se conserva."""
    old = typed(old)
    keys = list(zip(old["liga"].astype(object), old["season"].astype(object)))
    keep = [(liga, None if pd.isna(season) else int(season)) not in replaced for liga, season in keys]
    parts = [frame for frame in (old[keep], typed(new)) if not frame.empty]
    merged = pd.concat(parts, ignore_index=True) if parts else typed(pd.DataFrame(columns=COLUMNS))
    return typed(merged.sort_values(["liga", "kickoff_utc", "source_match_id"], na_position="last"))


def write_atomic(frame: pd.DataFrame, out: Path) -> None:
    """Escribe ``<out>.tmp`` y lo renombra encima de ``out``: nunca queda un parquet a medias."""
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    try:
        frame.to_parquet(tmp, index=False)
        os.replace(tmp, out)
    finally:
        if tmp.exists():
            tmp.unlink()


def print_summary(frame: pd.DataFrame, *, limit: int = 5) -> None:
    """Por liga: futuros, en juego, terminados recientes y los próximos ``limit`` con fecha y hora de Lima."""
    for (liga, season), group in frame.groupby(["liga", "season"], sort=True):
        status = group["status"].fillna("")
        others = int((~status.isin(["notstarted", "inprogress", "finished"])).sum())
        extra = f", {others} otros (aplazados, cancelados...)" if others else ""
        print(f"{liga} {season}: {int((status == 'notstarted').sum())} futuros, {int((status == 'inprogress').sum())} en juego, "
              f"{int((status == 'finished').sum())} terminados recientes{extra}")
        upcoming = group[status == "notstarted"].dropna(subset=["kickoff_utc"]).sort_values("kickoff_utc").head(limit)
        for row in upcoming.itertuples():
            label = f" ({row.round_name})" if not pd.isna(row.round_name) else ""
            print(f"    {lima_text(row.kickoff_utc)} (Lima)  {row.home_name} vs {row.away_name}{label}")


def build_parser() -> argparse.ArgumentParser:
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Partidos programados de SofaScore para Liga 1, 2 y 3 (mismo transporte que las fotos de jugadores).")
    parser.add_argument("--tournament", action="append", default=[], metavar="LIGA=ID",
                        help="Torneo, p. ej. liga-1=406 (repetible). Por defecto liga-1=406, liga-2=10297 y liga-3=29030.")
    parser.add_argument("--year", type=int, default=None, help="Temporada (año natural). Por defecto el año actual.")
    parser.add_argument("--out", type=Path, default=root / "gronestats" / "data" / "upcoming" / "fixtures.parquet")
    parser.add_argument("--min-interval", type=float, default=0.6, help="Segundos mínimos entre llamadas.")
    parser.add_argument("--dry-run", action="store_true", help="Imprime las URL que pediría, sin llamar a SofaScore y sin escribir nada.")
    return parser


def main(argv: list[str] | None = None, *, transport: Callable[[str], dict] | None = None, now: datetime | None = None) -> int:
    args = build_parser().parse_args(argv)
    now = now or datetime.now(timezone.utc)
    year = args.year or now.year

    tournaments: dict[str, int] = {}
    for item in args.tournament:
        liga, _, value = item.partition("=")
        tournaments[liga.strip()] = int(value)
    tournaments = tournaments or dict(DEFAULT_TOURNAMENTS)

    if args.dry_run:
        for liga, tournament_id in tournaments.items():
            base = f"{API}/unique-tournament/{tournament_id}"
            print(f"# {liga}\n{base}/seasons\n{base}/season/<temporada {year}>/events/next/<página>\n{base}/season/<temporada {year}>/events/last/0")
        return 0

    if transport is None:
        # Las constantes de sofascore_session se leen al importarlo: fijarlas antes (igual que player-images y sofascore_team_ids).
        os.environ.setdefault("GRONESTATS_SOFASCORE_ATTEMPTS", "2")
        os.environ["GRONESTATS_SOFASCORE_MIN_INTERVAL"] = str(args.min_interval)
        from gronestats.processing import sofascore_session

        transport = sofascore_session.get_json
    guard = BlockGuard(transport)

    frames: list[pd.DataFrame] = []
    replaced: set[tuple[str, int]] = set()
    try:
        for liga, tournament_id in tournaments.items():
            frame, season = collect_league(guard, liga, tournament_id, year=year, now=now)
            if season is None:
                print(f"{liga}: SofaScore no tiene temporada {year} para el torneo {tournament_id}; no se toca lo guardado de esa liga.")
                continue
            frames.append(frame)
            replaced.add((liga, season))
    except ScrapeBlocked as err:
        print(f"bloqueado por SofaScore, no se escribió nada: {err}")
        return 2

    if not replaced:
        print("ninguna liga tenía temporada para ese año: no se escribió nada.")
        return 1
    new = typed(pd.concat(frames, ignore_index=True)) if frames else typed(pd.DataFrame(columns=COLUMNS))
    out = Path(args.out)
    old = pd.read_parquet(out) if out.exists() else pd.DataFrame(columns=COLUMNS)
    merged = merge_fixtures(old, new, replaced=replaced)
    write_atomic(merged, out)
    print_summary(new)
    print(f"{len(new)} partidos recogidos; {len(merged)} en total en {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
