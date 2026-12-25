"""Resultados de Liga 2 y Liga 3 desde SofaScore: listado de la temporada, incidentes y alineaciones de los partidos terminados.

Hermano de ``sofascore_upcoming`` y ``sofascore_team_ids``: mismo transporte (``sofascore_session.get_json``, Chrome abierto en
www.sofascore.com) y mismas protecciones (``BlockGuard``: un 404 es dato ausente y cualquier otro error corta todo; un bloqueo no deja
datos a medias). Es reanudable: cada intento queda en ``scrape_ledger.jsonl`` y un partido con ``ok`` no se vuelve a pedir.

Para cada torneo:
  1. ``/unique-tournament/{id}/seasons`` -> id de la temporada del año pedido (``select_seasons``).
  2. ``events/last/{página}`` hasta agotar el listado -> ``events.parquet`` (se reemplaza el de esa liga y temporada).
  3. Para cada evento ``finished`` (y desde ``--since``) sin ``ok`` en el libro: ``/event/{id}/incidents`` y después ``/event/{id}/lineups``.
     Primero todos los incidentes y luego todas las alineaciones; un bloqueo corta ahí mismo.

Uso:
    py -3.11 -m gronestats.processing.sofascore_results --tournament liga-2=10297 --tournament liga-3=29030 --year 2026
    py -3.11 -m gronestats.processing.sofascore_results --since 2026-12-01 --limit 20 --batch-size 10 --pause 10
    py -3.11 -m gronestats.processing.sofascore_results --dry-run             # solo imprime las URL

Salida, en ``<data-dir>/<Liga 2 Peru|Liga 3 Peru>/<temporada>/sofascore/``:
  - ``events.parquet``: una fila por evento de la temporada (``EVENT_COLUMNS``), escritura atómica. El marcador es el del juego sin penales, que van
    aparte en ``home_pens`` y ``away_pens``. En SofaScore ``current`` trae los penales sumados: el marcador es ``display`` si existe y, si no, ``current``
    menos ``penalties`` (con una defensa: si alguna resta da negativo, ``current`` ya era el marcador). Detalle en ``_scores``.
  - ``incidents.jsonl``: ``{"match_id", "incidents": [...]}`` por partido terminado (``sofascore_batches.parse_incidents``). Si un partido se repite
    (``--retry-empty``), vale la última línea: ``last_incidents``.
  - ``lineups.jsonl``: ``{"match_id", "confirmed", "home", "away"}`` por partido terminado, con la plantilla completa (``parse_squads``).
  - ``scrape_ledger.jsonl``: una línea por intento (``mode`` incidents o lineups, ``match_id``, ``status``).
Códigos de salida: 0 bien, 1 ninguna liga con temporada y listado utilizables, 2 bloqueo (o fallos seguidos sin progreso).
"""

from __future__ import annotations

import argparse
import os
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable

import pandas as pd

from gronestats.processing.sofascore_batches import (
    PROGRESS_STATUSES,
    BlockGuard,
    JsonlStore,
    Ledger,
    ScrapeBlocked,
    error_code,
    list_season_events,
    make_incidents_processor,
    run_batches,
)
from gronestats.processing.sofascore_team_ids import select_seasons
from gronestats.processing.sofascore_upcoming import API, kickoff_iso, round_name, write_atomic

DEFAULT_TOURNAMENTS = {"liga-2": 10297, "liga-3": 29030}
LEAGUE_FOLDERS = {"liga-2": "Liga 2 Peru", "liga-3": "Liga 3 Peru"}
MODES = ("incidents", "lineups")          # el orden en que se piden: todos los incidentes y luego todas las alineaciones

EVENT_COLUMNS = [
    "source_match_id", "kickoff_utc", "status", "home_id", "home_name", "away_id", "away_name", "home_score", "away_score",
    "home_pens", "away_pens", "round", "round_name", "tournament_name", "venue", "fetched_at",
]
INT_COLUMNS = ["source_match_id", "home_id", "away_id", "home_score", "away_score", "home_pens", "away_pens", "round"]


def _as_int(value: Any) -> int | None:
    """``7``, ``7.0`` o ``"7"`` -> 7; nulo, ``NaN`` o algo que no es un número -> ``None``."""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return int(number) if number == number and abs(number) != float("inf") else None


def _scores(event: dict[str, Any]) -> tuple[int | None, int | None, int | None, int | None]:
    """``(goles local, goles visita, penales local, penales visita)``: el marcador del juego (tiempo extra incluido) y, aparte, la tanda.

    En Liga 1 ``current`` trae los penales sumados (7-8) y el marcador sin penales sale de ``display`` (3-3). Por eso:
      1. ``display`` en los dos lados: es el marcador. Los penales son ``penalties`` si vienen en los dos lados; si no, ``current - display`` por lado
         cuando alguno es mayor que 0 y ninguno negativo (si no, nulos: un partido sin tanda tiene ``display == current``).
      2. Sin ``display`` y con ``penalties`` en los dos lados: se restan de ``current`` (7-8 con tanda 3-4 -> 4-4). Una tanda no siempre sigue a un empate
         del partido (vuelta 2-1 y tanda 4-3: ``current`` 6-4), así que no se exige empate; la única defensa es que ninguna resta dé negativo, y entonces
         ``current`` ya era el marcador (1-1 con tanda 5-4 se queda en 1-1).
      3. Sin penales: ``current`` tal cual y penales nulos. Un lado sin ``penalties`` (y sin ``display``) queda nulo (no se inventa un 0) y no se resta nada."""
    home, away = event.get("homeScore") or {}, event.get("awayScore") or {}
    goals = (_as_int(home.get("current")), _as_int(away.get("current")))
    shown = (_as_int(home.get("display")), _as_int(away.get("display")))
    pens = (_as_int(home.get("penalties")), _as_int(away.get("penalties")))
    if None not in shown:
        if None in pens:
            extra = tuple(None if goal is None else goal - score for goal, score in zip(goals, shown))
            pens = extra if None not in extra and min(extra) >= 0 and max(extra) > 0 else (None, None)
        return (*shown, *pens)
    if None not in goals and None not in pens:
        net = (goals[0] - pens[0], goals[1] - pens[1])
        if min(net) >= 0:
            return (*net, *pens)
    return (*goals, *pens)


def event_row(event: dict[str, Any], *, fetched_at: str) -> dict[str, Any]:
    """Una fila de ``EVENT_COLUMNS`` a partir de un evento del listado de SofaScore."""
    home, away = event.get("homeTeam") or {}, event.get("awayTeam") or {}
    round_info = event.get("roundInfo") or None
    venue = event.get("venue") or {}
    home_score, away_score, home_pens, away_pens = _scores(event)
    return {
        "source_match_id": event.get("id"),
        "kickoff_utc": kickoff_iso(event.get("startTimestamp")),
        "status": (event.get("status") or {}).get("type"),
        "home_id": home.get("id"),
        "home_name": home.get("name"),
        "away_id": away.get("id"),
        "away_name": away.get("name"),
        "home_score": home_score,
        "away_score": away_score,
        "home_pens": home_pens,
        "away_pens": away_pens,
        "round": (round_info or {}).get("round"),
        "round_name": round_name(round_info),
        "tournament_name": (event.get("tournament") or {}).get("name"),
        "venue": venue.get("name") or (venue.get("stadium") or {}).get("name") or None,
        "fetched_at": fetched_at,
    }


def events_frame(events: list[dict[str, Any]], *, fetched_at: str) -> pd.DataFrame:
    """Una fila por evento (si se repite, vale la última), ordenada por fecha: ``Int64`` para ids, marcador y ronda; ``string`` para el resto."""
    frame = pd.DataFrame([event_row(event, fetched_at=fetched_at) for event in events], columns=EVENT_COLUMNS)
    for column in EVENT_COLUMNS:
        frame[column] = pd.to_numeric(frame[column], errors="coerce").astype("Int64") if column in INT_COLUMNS else frame[column].astype("string")
    frame = frame.drop_duplicates("source_match_id", keep="last").sort_values(["kickoff_utc", "source_match_id"], na_position="last")
    return frame.reset_index(drop=True)


def parse_squads(payload: object) -> dict[str, Any] | None:
    """De ``/event/{id}/lineups`` la plantilla completa (titulares y suplentes) de cada lado, con los minutos si SofaScore los trae.

    Registro: ``{"confirmed", "home": {"team_id", "formation", "players": [...]}, "away": {...}}`` y cada jugador
    ``{"player_id", "name", "short_name", "position", "shirt", "substitute", "minutes_played"}``; ``minutes_played`` sale de
    ``statistics.minutesPlayed`` y queda en ``None`` si no existe. Un elemento sin id de jugador se descarta. Devuelve ``None`` si la
    respuesta no trae los dos lados o ninguno tiene jugadores."""
    if not isinstance(payload, dict) or not isinstance(payload.get("home"), dict) or not isinstance(payload.get("away"), dict):
        return None
    record: dict[str, Any] = {"confirmed": bool(payload.get("confirmed"))}
    for side in ("home", "away"):
        team = payload[side]
        players, team_ids = [], []
        for item in team.get("players") or []:
            player = item.get("player") if isinstance(item, dict) else None
            if not isinstance(player, dict) or player.get("id") is None:
                continue
            statistics = item.get("statistics")
            players.append(
                {
                    "player_id": player["id"],
                    "name": player.get("name") or player.get("shortName"),
                    "short_name": player.get("shortName"),
                    "position": item.get("position"),
                    "shirt": _as_int(item.get("shirtNumber", item.get("jerseyNumber"))),
                    "substitute": bool(item.get("substitute")),
                    "minutes_played": _as_int(statistics.get("minutesPlayed")) if isinstance(statistics, dict) else None,
                }
            )
            team_ids.append(item.get("teamId"))
        record[side] = {"team_id": next((team_id for team_id in team_ids if team_id is not None), None), "formation": team.get("formation"), "players": players}
    if not record["home"]["players"] and not record["away"]["players"]:
        return None
    return record


def make_squads_processor(*, url_for: Callable[[int], str], guard: BlockGuard, sink: Callable[[dict[str, Any]], None]) -> Callable[[int], dict[str, Any]]:
    """Una llamada por partido. Un 404 o una respuesta sin jugadores deja el partido como 'vacio' y no guarda nada.

    No sirve ``sofascore_batches.make_lineups_processor``: solo guarda los titulares y aquí hace falta la plantilla completa."""

    def process(match_id: int) -> dict[str, Any]:
        response = guard(url_for(match_id))
        if guard.tripped:
            return {"status": "bloqueado"}
        if error_code(response) is not None:
            return {"status": "vacio", "note": "SofaScore no trae alineaciones de este partido (404)"}
        record = parse_squads(response)
        if record is None:
            return {"status": "vacio", "note": "la respuesta no trae alineaciones"}
        sink({"match_id": match_id, **record})
        return {"status": "ok", "formations": [record["home"]["formation"], record["away"]["formation"]], "players": [len(record["home"]["players"]), len(record["away"]["players"])]}

    return process


def last_incidents(path: Path) -> dict[int, list[dict[str, Any]]]:
    """``{match_id: incidentes}`` de ``incidents.jsonl``: si un partido aparece varias veces vale su última línea. ``{}`` si el archivo no existe."""
    return {int(record["match_id"]): record["incidents"] for record in JsonlStore(path).records()}


def finished_ids(frame: pd.DataFrame, since: date | None) -> list[int]:
    """Los partidos terminados (desde ``since``, fecha UTC, si se da) del más antiguo al más reciente: es el orden en que se piden."""
    done = frame[frame["status"] == "finished"]
    if since is not None:
        done = done[pd.to_datetime(done["kickoff_utc"], utc=True, format="ISO8601", errors="coerce") >= pd.Timestamp(since, tz="UTC")]
    return [int(match_id) for match_id in done["source_match_id"].dropna()]


def pending_ids(match_ids: list[int], ledger: Ledger, mode: str, *, retry_empty: bool = False) -> list[int]:
    """Los que no tienen ``ok`` en el libro para ese modo; un ``vacio`` solo se repite con ``retry_empty``."""
    last = ledger.last_status(mode)
    return [match_id for match_id in match_ids if last.get(match_id) != "ok" and not (last.get(match_id) == "vacio" and not retry_empty)]


def print_summary(liga: str, year: int, frame: pd.DataFrame, ledger: Ledger, since: date | None) -> None:
    """Una línea por liga: eventos, terminados, los que ya tienen incidentes y alineaciones y los que la próxima corrida pediría (``pendientes``)."""
    finished = set(finished_ids(frame, None))
    with_data = {mode: {match_id for match_id, status in ledger.last_status(mode).items() if status == "ok"} & finished for mode in MODES}
    in_scope = finished_ids(frame, since)
    pending = set().union(*(pending_ids(in_scope, ledger, mode) for mode in MODES))
    print(f"{liga} {year}: {len(frame)} eventos, {len(finished)} terminados, {len(with_data['incidents'])} con incidentes, {len(with_data['lineups'])} con alineaciones, {len(pending)} pendientes")


def build_parser() -> argparse.ArgumentParser:
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Resultados de Liga 2 y 3 desde SofaScore: listado, incidentes y alineaciones de los partidos terminados (mismo transporte que las fotos de jugadores).")
    parser.add_argument("--tournament", action="append", default=[], metavar="LIGA=ID",
                        help="Torneo, p. ej. liga-2=10297 (repetible; liga-2 o liga-3). Por defecto liga-2=10297 y liga-3=29030.")
    parser.add_argument("--year", type=int, default=None, help="Temporada (año natural). Por defecto el año actual.")
    parser.add_argument("--since", type=date.fromisoformat, default=None, metavar="AAAA-MM-DD",
                        help="Solo pide incidentes y alineaciones de los partidos desde esa fecha (UTC, no la de Lima); el listado se baja siempre entero.")
    parser.add_argument("--data-dir", type=Path, default=root / "gronestats" / "data", help="Raíz de los datos: <data-dir>/<Liga 2 Peru|Liga 3 Peru>/<temporada>/sofascore/.")
    parser.add_argument("--limit", type=int, default=None, help="Máximo de partidos por liga y por tipo de dato en esta ejecución (los más antiguos primero).")
    parser.add_argument("--batch-size", type=int, default=20, help="Partidos por tanda.")
    parser.add_argument("--pause", type=float, default=10.0, help="Segundos entre tandas.")
    parser.add_argument("--min-interval", type=float, default=0.6, help="Segundos mínimos entre llamadas.")
    parser.add_argument("--retry-empty", action="store_true", help="Reintenta los partidos que ya quedaron como 'vacio' en el libro.")
    parser.add_argument("--dry-run", action="store_true", help="Imprime las URL que pediría, sin llamar a SofaScore y sin escribir nada.")
    return parser


def collect_events(guard: BlockGuard, tournament_id: int, year: int) -> list[dict[str, Any]] | None:
    """Todos los eventos de la temporada ``year``; ``None`` si el torneo no tiene esa temporada. Un bloqueo levanta ``ScrapeBlocked``."""
    response = guard(f"{API}/unique-tournament/{tournament_id}/seasons")
    if guard.tripped:
        raise ScrapeBlocked(guard.reason)
    seasons = select_seasons((response.get("seasons") or []) if isinstance(response, dict) else [], years={year})
    if year not in seasons:
        return None
    return list_season_events(guard, lambda page: f"{API}/unique-tournament/{tournament_id}/season/{seasons[year]}/events/last/{page}")


def fetch_details(guard: BlockGuard, match_ids: list[int], folder: Path, args: argparse.Namespace) -> str | None:
    """Incidentes y luego alineaciones de ``match_ids`` por tandas. Devuelve por qué se cortó (bloqueo, fallos seguidos) o ``None``."""
    ledger = Ledger(folder / "scrape_ledger.jsonl")
    processors = {
        "incidents": make_incidents_processor(url_for=lambda match_id: f"{API}/event/{match_id}/incidents", guard=guard, sink=JsonlStore(folder / "incidents.jsonl").append),
        "lineups": make_squads_processor(url_for=lambda match_id: f"{API}/event/{match_id}/lineups", guard=guard, sink=JsonlStore(folder / "lineups.jsonl").append),
    }
    for mode in MODES:
        pending = pending_ids(match_ids, ledger, mode, retry_empty=args.retry_empty)
        if args.limit:
            pending = pending[: args.limit]
        print(f"{mode} {args.year}: {len(pending)} partidos pendientes, tandas de {args.batch_size}, pausa de {args.pause:g} s, intervalo mínimo {args.min_interval:g} s.")
        summary = run_batches(
            pending, processors[mode], mode=mode, guard=guard, ledger=ledger, batch_size=args.batch_size, pause_seconds=args.pause,
            progress_statuses=PROGRESS_STATUSES | {"vacio"},   # un 404 es dato ausente en origen; un bloqueo real corta por el guard
        )
        if summary["stop_reason"]:
            return summary["stop_reason"]
    return None


def main(argv: list[str] | None = None, *, transport: Callable[[str], dict] | None = None, now: datetime | None = None) -> int:
    args = build_parser().parse_args(argv)
    now = now or datetime.now(timezone.utc)
    args.year = args.year or now.year

    tournaments: dict[str, int] = {}
    for item in args.tournament:
        liga, _, value = item.partition("=")
        if liga.strip() not in LEAGUE_FOLDERS or not value.strip().isdigit():
            print(f"--tournament {item!r}: se espera liga-2=<id> o liga-3=<id>")
            return 1
        tournaments[liga.strip()] = int(value)
    tournaments = tournaments or dict(DEFAULT_TOURNAMENTS)

    if args.dry_run:
        for liga, tournament_id in tournaments.items():
            base = f"{API}/unique-tournament/{tournament_id}"
            print(f"# {liga}\n{base}/seasons\n{base}/season/<temporada {args.year}>/events/last/<página>\n{API}/event/<partido terminado>/incidents\n{API}/event/<partido terminado>/lineups")
        return 0

    if transport is None:
        # Las constantes de sofascore_session se leen al importarlo: fijarlas antes (igual que sofascore_upcoming).
        os.environ.setdefault("GRONESTATS_SOFASCORE_ATTEMPTS", "2")
        os.environ["GRONESTATS_SOFASCORE_MIN_INTERVAL"] = str(args.min_interval)
        from gronestats.processing import sofascore_session

        transport = sofascore_session.get_json
    guard = BlockGuard(transport)
    fetched_at = now.astimezone(timezone.utc).isoformat(timespec="seconds")

    done = 0
    for liga, tournament_id in tournaments.items():
        folder = args.data_dir / LEAGUE_FOLDERS[liga] / str(args.year) / "sofascore"
        try:
            events = collect_events(guard, tournament_id, args.year)
        except ScrapeBlocked as err:
            print(f"bloqueado por SofaScore, no se escribió nada de {liga}: {err}")
            return 2
        except ValueError as err:   # listado vacío o desmedido: no se puede dar por bueno
            print(f"{liga}: {err}; no se toca lo guardado de esa liga.")
            continue
        if events is None:
            print(f"{liga}: SofaScore no tiene temporada {args.year} para el torneo {tournament_id}; no se toca lo guardado de esa liga.")
            continue
        frame = events_frame(events, fetched_at=fetched_at)
        write_atomic(frame, folder / "events.parquet")
        stop_reason = fetch_details(guard, finished_ids(frame, args.since), folder, args)
        print_summary(liga, args.year, frame, Ledger(folder / "scrape_ledger.jsonl"), args.since)
        if stop_reason:
            print(f"se corta la ingesta: {stop_reason}. Lo guardado se conserva y la próxima corrida sigue donde quedó.")
            return 2
        done += 1

    if not done:
        print("ninguna liga tenía temporada y listado utilizables: no se escribió nada.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
