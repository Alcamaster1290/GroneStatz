"""API de solo lectura sobre el release de servicio.

Cada respuesta de ``/v1`` es inmutable dentro de un release: lleva ``ETag`` por release y ``Cache-Control`` para que un caché
(Cloudflare) absorba la lectura, y responde 304 si el cliente ya la tiene. ``POST /internal/reload`` (solo desde localhost)
abre el release que apunta ``current``; si no cumple el esquema, sigue sirviendo el anterior.
"""

from __future__ import annotations

import hashlib
import logging
import os
import threading
from enum import Enum
from pathlib import Path
from typing import Any, Callable

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from gronestats.api import competitions, player_tables, queries
from gronestats.api.competitions_store import CompetitionStore
from gronestats.analysis.team_tables import DEFAULT_METRICS, METRIC_NAMES
from gronestats.api.upcoming import Upcoming
from gronestats.api.store import Release, ReleaseError, Store
from gronestats.web_bundle.schema import SCHEMA_VERSION

LOG = logging.getLogger(__name__)
LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient"}
CACHE_CONTROL = "public, max-age=60, stale-while-revalidate=600"
COMPETITIONS_PREFIX = "/v1/competiciones"


class Tournament(str, Enum):
    apertura = "Apertura"
    clausura = "Clausura"
    acumulada = "Acumulada"


class PublishedLine(str, Enum):
    centrales = "centrales"  # dupla de centrales con 4 atrás
    medios = "medios"  # dupla de mediocampistas dentro de un mediocampo de 3 o 4 titulares M
    trios = "trios"  # trío de mediocampistas dentro de ese bloque
    delanteros = "delanteros"  # dupla con exactamente 2 delanteros titulares


class Condition(str, Enum):
    general = "general"
    local = "local"
    visita = "visita"


class Altitude(str, Enum):
    todas = "todas"
    llano = "llano"  # sede por debajo de LLANO_MAX_M (gronestats.analysis.altitude)
    altura = "altura"  # sede en ALTURA_MIN_M o más


class Values(str, Enum):
    promedio = "promedio"
    total = "total"


class Order(str, Enum):
    desc = "desc"
    asc = "asc"


class PlayerValues(str, Enum):
    totales = "totales"
    por90 = "por90"


class Side(str, Enum):
    favor = "favor"  # lo que hace el club
    contra = "contra"  # lo que le hacen sus rivales


class MatchState(str, Enum):
    all = "all"
    played = "played"
    pending = "pending"


class MatchResult(str, Enum):
    win = "win"
    draw = "draw"
    loss = "loss"


MatchSort = Enum("MatchSort", {key: key for key in queries.MATCH_SORTS}, type=str)


class Role(str, Enum):
    G = "G"
    D = "D"
    M = "M"
    F = "F"


SortKey = Enum("SortKey", {key: key for key in queries.LEAGUE_SORTS}, type=str)
PlayerSort = Enum("PlayerSort", {key: key for key in queries.PLAYER_SORTS}, type=str)
MAX_IDS = 50


ALL_SEASONS = "todas"


def _season_or_career(value: str | None) -> int | None:
    """El año pedido, o ``None`` para toda la carrera (sin parámetro o «todas»). Cualquier otro texto es un 422, como lo era con ``season: int``."""
    if value is None or value.strip().lower() == ALL_SEASONS:
        return None
    try:
        return int(value)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="season debe ser un año o «todas»") from exc


def _warm_up(release: Release) -> None:
    """Calcula de antemano lo caro que solo depende del release (``title-odds``, ~1 s por temporada): la primera visita a una temporada de Liga 1 no espera segundos. Un fallo en una temporada
    no debe tumbar el servicio ni dejar sin calentar a las demás: se registra y sigue; la petición real volverá a calcularlo (y a fallar a la vista) como siempre."""
    for item in queries.seasons(release)["seasons"]:
        season = int(item["season"])
        try:
            queries.title_odds_series(release, season)
        except queries.NotFound:  # una temporada sin probabilidades: no hay nada que precalentar
            continue
        except Exception:  # noqa: BLE001 - un hilo de fondo no puede morir por una temporada
            LOG.exception("no se pudo precalentar title-odds de %s", season)


def create_app(bundle_dir: Path | None = None, images_dir: Path | None = None, competitions_dir: Path | None = None, warm: bool = False) -> FastAPI:
    """``warm``: precalienta en segundo plano lo caro del release (al arrancar y en cada ``/internal/reload``). Lo pide el arranque real (``__main__``); las pruebas y los usos sueltos no lanzan hilos."""
    root = Path(__file__).resolve().parents[1]
    bundle_dir = Path(bundle_dir or os.getenv("GRONESTATS_WEB_BUNDLE") or root / "data" / "Liga 1 Peru" / "web")
    images_dir = Path(images_dir or os.getenv("GRONESTATS_IMAGES_DIR") or root / "images")
    competitions_dir = Path(competitions_dir or os.getenv("GRONESTATS_COMPETITIONS_BUNDLE") or root / "data" / "competiciones" / "web")
    allow_draft = os.getenv("GRONESTATS_COMPETITIONS_ALLOW_DRAFT", "").strip().lower() in {"1", "true", "yes", "si"}
    store = Store(bundle_dir, images_dir)
    upcoming = Upcoming(Path(os.getenv("GRONESTATS_UPCOMING_FIXTURES") or root / "data" / "upcoming" / "fixtures.parquet"))
    competitions_store = CompetitionStore(competitions_dir, allow_draft, images_dir)
    app = FastAPI(title="GroneStats API", version=SCHEMA_VERSION)
    app.state.store = store
    app.state.competitions_store = competitions_store
    app.state.upcoming = upcoming

    def start_warm_up() -> None:
        app.state.warmup = threading.Thread(target=_warm_up, args=(store.release,), name="warm-up", daemon=True) if warm else None
        if app.state.warmup is not None:
            app.state.warmup.start()

    start_warm_up()

    def run(function: Callable[..., dict[str, Any]], *args: Any) -> dict[str, Any]:
        try:
            return function(store.release, *args)
        except queries.NotFound as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except queries.Invalid as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.middleware("http")
    async def immutable_per_release(request: Request, call_next):
        if request.method != "GET" or not request.url.path.startswith("/v1/"):
            return await call_next(request)
        path = request.url.path
        if path == COMPETITIONS_PREFIX or path.startswith(COMPETITIONS_PREFIX + "/"):   # D1: cada bundle invalida solo su caché
            release = competitions_store.release
            if release is None:
                return await call_next(request)
            release_id = release.release_id
        elif path == "/v1/movimientos" and competitions_store.release is not None:   # sus escudos de filial salen del paquete de competiciones: la caché vale por los dos releases
            release_id = f"{store.release.release_id}+{competitions_store.release.release_id}"
        else:
            release_id = store.release.release_id
        etag = f'W/"{release_id}:{upcoming.version}:{hashlib.sha1(str(request.url).encode()).hexdigest()[:16]}"'   # los partidos programados cambian sin release nuevo
        headers = {"ETag": etag, "Cache-Control": CACHE_CONTROL}
        if request.headers.get("if-none-match") == etag:
            return Response(status_code=304, headers=headers)
        response = await call_next(request)
        if response.status_code == 200:
            response.headers.update(headers)
        return response

    @app.get("/v1/release")
    def release() -> dict[str, Any]:
        return queries.release_info(store.release)

    @app.get("/v1/status")
    def status() -> dict[str, Any]:
        return queries.status(store.release)

    @app.get("/v1/seasons")
    def seasons() -> dict[str, Any]:
        return queries.seasons(store.release)

    @app.get("/v1/teams")
    def teams(season: int | None = None) -> dict[str, Any]:
        return queries.teams(store.release, season)

    @app.get("/v1/seasons/{season}/standings")
    def standings(season: int, tournament: Tournament | None = None, round: int | None = Query(default=None, ge=0)) -> dict[str, Any]:
        return run(queries.standings, season, tournament.value if tournament else None, round)

    @app.get("/v1/seasons/{season}/matches")
    def matches_catalog(
        season: int,
        tournament: Tournament | None = None,
        round: int | None = Query(default=None, ge=1, le=60),
        team_id: int | None = None,
        opponent_id: int | None = None,
        condition: Condition = Condition.general,
        result: MatchResult | None = None,
        state: MatchState = MatchState.all,
        q: str | None = Query(default=None, max_length=80),
        date_from: str | None = Query(default=None, max_length=10),
        date_to: str | None = Query(default=None, max_length=10),
        sort: MatchSort = MatchSort.date,  # type: ignore[assignment]
        order: Order = Order.desc,
        limit: int = Query(default=40, ge=1, le=queries.MATCH_PAGE),
        offset: int = Query(default=0, ge=0),
        altitude: Altitude = Query(default=Altitude.todas, description="partidos de llano o de altura según la altitud de la sede"),
    ) -> dict[str, Any]:
        return run(
            queries.matches_catalog, season, tournament.value if tournament else None, round, team_id, opponent_id, condition.value, result.value if result else None, state.value, q, date_from,
            date_to, sort.value, order.value, limit, offset, altitude.value,
        )

    @app.get("/v1/seasons/{season}/points-race")
    def points_race(season: int, tournament: Tournament = Tournament.acumulada) -> dict[str, Any]:
        return run(queries.points_race, season, tournament.value)

    @app.get("/v1/seasons/{season}/league-table")
    def league_table(
        season: int,
        tournament: Tournament | None = None,
        round: int | None = Query(default=None, ge=0),
        condition: Condition = Condition.general,
        values: Values = Values.promedio,
        sort: SortKey = SortKey.pts,  # type: ignore[assignment]
        order: Order = Order.desc,
        altitude: Altitude = Query(default=Altitude.todas, description="solo los partidos de llano o de altura según la altitud de la sede (sin sanciones)"),
    ) -> dict[str, Any]:
        return run(queries.league_table, season, tournament.value if tournament else None, round, condition.value, values.value, sort.value, order.value, altitude.value)

    @app.get("/v1/pretemporada")
    def preseason(liga: str = Query(max_length=10), season: int = Query(ge=1900, le=2100)) -> dict[str, Any]:
        """Simulación de la tabla final del primer torneo de una temporada que aún no empieza; 404 si el release no la trae."""
        return run(queries.preseason, liga, season)

    @app.get("/v1/movimientos")
    def movements(liga: str = Query(max_length=10), season: int = Query(ge=1900, le=2100)) -> dict[str, Any]:
        page = run(queries.movements, liga, season)
        comp = competitions_store.release
        if comp is not None:   # una filial («B») lleva el escudo de su club principal, que solo conoce el paquete de competiciones (su id de SofaScore, el de sus partidos, puede no tener imagen)
            for items in page["groups"].values():
                for item in items:
                    # `club_key` es el de la edición de la página (null si el club aún no juega en esa liga y entonces la web no enlaza); para el escudo vale su última clave conocida
                    item["crest"] = comp.reserve_crest(item.get("club_key") or item.get("latest_key")) or item["crest"]
        for items in page["groups"].values():
            for item in items:
                item.pop("latest_key", None)   # solo ayuda a resolver el escudo: no es parte de la respuesta
        return page

    @app.get("/v1/clubs/{club_id}/trayectoria")
    def club_trajectory(club_id: str) -> dict[str, Any]:
        return run(queries.club_trajectory, club_id)

    @app.get("/v1/seasons/{season}/altitude")
    def altitude_report(season: int, tournament: Tournament = Tournament.acumulada) -> dict[str, Any]:
        return run(queries.altitude_report, season, tournament.value)

    @app.get("/v1/seasons/{season}/players")
    def players(
        season: int,
        q: str | None = Query(default=None, max_length=80),
        team_id: int | None = None,
        role: Role | None = None,
        min_minutes: int = Query(default=queries.DEFAULT_MIN_MINUTES, ge=0, le=5000),
        age_min: float | None = Query(default=None, ge=14, le=60),
        age_max: float | None = Query(default=None, ge=14, le=60),
        ids: str | None = Query(default=None, max_length=400, description="ids de jugador separados por coma (lista corta)"),
        values: PlayerValues = PlayerValues.totales,
        sort: PlayerSort = PlayerSort.goals,  # type: ignore[assignment]
        order: Order = Order.desc,
        limit: int = Query(default=50, ge=1, le=queries.MAX_PAGE),
        offset: int = Query(default=0, ge=0),
    ) -> dict[str, Any]:
        try:
            wanted = [int(token) for token in ids.split(",") if token.strip()] if ids else None
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="ids debe ser una lista de números separados por coma") from exc
        if wanted is not None and len(wanted) > MAX_IDS:
            raise HTTPException(status_code=422, detail=f"ids admite como máximo {MAX_IDS} jugadores")
        return run(queries.players_index, season, q, team_id, role.value if role else None, min_minutes, age_min, age_max, wanted, values.value, sort.value, order.value, limit, offset)

    @app.get("/v1/seasons/{season}/player-leaders")
    def player_leaders(season: int, limit: int = Query(default=5, ge=1, le=20)) -> dict[str, Any]:
        return run(queries.player_leaders, season, limit)

    @app.get("/v1/seasons/{season}/player-tables")
    def player_tables_view(season: int, limit: int = Query(default=player_tables.DEFAULT_LIMIT, ge=1, le=player_tables.MAX_LIMIT)) -> dict[str, Any]:
        """Estadísticas de Torneo: tablas de jugadores y clubes de la temporada, por secciones (``player_tables.liga1_tables``)."""
        return run(player_tables.liga1_tables, season, limit)

    @app.get("/v1/seasons/{season}/compare/clubs")
    def compare_clubs(
        season: int,
        a: int,
        b: int,
        tournament: Tournament = Tournament.acumulada,
        condition: Condition = Condition.general,
        side: Side = Side.favor,
        condition_a: Condition | None = Query(default=None, description="condición solo del club A; sin ella vale `condition`"),
        condition_b: Condition | None = Query(default=None, description="condición solo del club B; sin ella vale `condition`"),
        altitude: Altitude = Query(default=Altitude.todas, description="solo los partidos de llano o de altura según la altitud de la sede, para los dos clubes"),
        altitude_a: Altitude | None = Query(default=None, description="altura solo del club A; sin ella vale `altitude`"),
        altitude_b: Altitude | None = Query(default=None, description="altura solo del club B; sin ella vale `altitude`"),
        season_a: int | None = Query(default=None, description="temporada solo del club A; sin ella vale la de la ruta"),
        season_b: int | None = Query(default=None, description="temporada solo del club B; sin ella vale la de la ruta (con otra temporada, A y B pueden ser el mismo club)"),
    ) -> dict[str, Any]:
        context_a = ((condition_a or condition).value, (altitude_a or altitude).value)
        context_b = ((condition_b or condition).value, (altitude_b or altitude).value)
        first = season_a if season_a is not None else season
        return run(queries.compare_clubs, first, a, b, tournament.value, side.value, context_a, context_b, season_b if season_b is not None else season)

    @app.get("/v1/seasons/{season}/title-odds")
    def title_odds(season: int) -> dict[str, Any]:
        return run(queries.title_odds_series, season)

    @app.get("/v1/seasons/{season}/simulator")
    def simulator(
        season: int,
        tournament: Tournament = Tournament.clausura,
        round: int | None = Query(default=None, ge=0, description="fecha desde la que se simula; por omisión la actual (en un torneo terminado, cuatro fechas antes del final)"),
        h: str | None = Query(default=None, max_length=4000, description="hipótesis: partido:goles-goles separadas por coma, por ejemplo 15362077:2-1,15362080:0-0"),
        real: bool = False,
        n: int = queries.DEFAULT_SIMULATIONS,
    ) -> dict[str, Any]:
        return run(queries.simulator, season, tournament.value, round, h, real, n)

    @app.get("/v1/seasons/{season}/final-stage")
    def final_stage(
        season: int,
        h: str | None = Query(default=None, max_length=2000, description="hipótesis: llave.partido:goles-goles separadas por coma, por ejemplo semi1.2:1-0,final.1:0-0"),
        n: int = queries.DEFAULT_SIMULATIONS,
    ) -> dict[str, Any]:
        return run(queries.final_stage, season, h, n, upcoming)

    @app.get("/v1/seasons/{season}/compare/players")
    def compare_players(season: int, ids: str = Query(max_length=120, description="de 2 a 4 ids de jugador separados por coma")) -> dict[str, Any]:
        try:
            wanted = [int(token) for token in ids.split(",") if token.strip()]
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="ids debe ser una lista de números separados por coma") from exc
        return run(queries.compare_players, season, wanted)

    @app.get("/v1/teams/{team_id}/seasons/{season}/matches")
    def team_matches(team_id: int, season: int) -> dict[str, Any]:
        return run(queries.team_matches, team_id, season)

    @app.get("/v1/teams/{team_id}/seasons")
    def team_seasons(
        team_id: int,
        metrics: str | None = Query(default=None, max_length=600, description="métricas separadas por coma (ver METRIC_NAMES); sin valor, el conjunto estándar"),
        tournament: Tournament = Tournament.acumulada,
        seasons: str | None = Query(default=None, max_length=80, description="temporadas separadas por coma; sin valor, todas"),
    ) -> dict[str, Any]:
        wanted = [token.strip() for token in metrics.split(",") if token.strip()] if metrics else list(DEFAULT_METRICS)
        unknown = [name for name in wanted if name not in METRIC_NAMES]
        if unknown:
            raise HTTPException(status_code=422, detail=f"métricas desconocidas: {', '.join(unknown)}; disponibles: {', '.join(METRIC_NAMES)}")
        try:
            years = [int(token) for token in seasons.split(",") if token.strip()] if seasons else None
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="seasons debe ser una lista de años separados por coma") from exc
        return run(queries.team_seasons, team_id, wanted, tournament.value, years)

    @app.get("/v1/teams/{team_id}/seasons/{season}/match-table")
    def team_match_table(team_id: int, season: int) -> dict[str, Any]:
        return run(queries.team_match_table, team_id, season)

    @app.get("/v1/lines")
    def lines(
        line: PublishedLine,
        season: int = Query(default=0, description="0 = toda la carrera 2022-2026"),
        min_matches: int | None = Query(default=None, ge=1, le=500, description="sube el mínimo de partidos juntos (nunca lo baja)"),
        limit: int = Query(default=20, ge=1, le=1000, description="con el mínimo de 3 partidos una temporada tiene hasta ~210 duplas de medios y la carrera ~900"),
    ) -> dict[str, Any]:
        """Estadísticas de Torneo de una línea: combinaciones ordenadas por el puntaje encogido, con los pesos del puntaje y su validación."""
        return run(queries.lines_ranking, line.value, season, min_matches, limit)

    @app.get("/v1/teams/{team_id}/compare-seasons")
    def team_compare_seasons(
        team_id: int,
        target: str = Query(default="2026", max_length=40, description="temporada(s) a evaluar, separadas por coma"),
        reference: str = Query(default="2023,2024,2025", max_length=40, description="temporadas de referencia, separadas por coma"),
        n_boot: int = Query(default=10000, ge=200, le=20000),
    ) -> dict[str, Any]:
        try:
            wanted, base = [int(token) for token in target.split(",") if token.strip()], [int(token) for token in reference.split(",") if token.strip()]
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="target y reference deben ser años separados por coma") from exc
        if not wanted or not base or set(wanted) & set(base):
            raise HTTPException(status_code=422, detail="target y reference no pueden estar vacíos ni compartir temporadas")
        return run(queries.team_compare_seasons, team_id, wanted, base, n_boot)

    @app.get("/v1/teams/{team_id}/seasons/{season}/coaches")
    def team_coaches(team_id: int, season: int) -> dict[str, Any]:
        return run(queries.team_coaches, team_id, season)

    @app.get("/v1/teams/{team_id}/seasons/{season}/goalkeepers")
    def team_goalkeepers(team_id: int, season: int) -> dict[str, Any]:
        return run(queries.team_goalkeepers, team_id, season)

    @app.get("/v1/teams/{team_id}/history")
    def team_history(team_id: int, tournament: Tournament = Tournament.acumulada) -> dict[str, Any]:
        return run(queries.team_history, team_id, tournament.value)

    @app.get("/v1/teams/{team_id}/seasons/{season}/title-race")
    def team_title_race(team_id: int, season: int, tournament: Tournament | None = None) -> dict[str, Any]:
        return run(queries.team_title_race, team_id, season, tournament.value if tournament else None)

    @app.get("/v1/teams/{team_id}/seasons/{season}/style")
    def team_style(team_id: int, season: int, tournament: Tournament = Tournament.clausura) -> dict[str, Any]:
        return run(queries.team_style, team_id, season, tournament.value)

    @app.get("/v1/teams/{team_id}/seasons/{season}/players")
    def team_players(team_id: int, season: int) -> dict[str, Any]:
        return run(queries.team_players, team_id, season)

    @app.get("/v1/matches/{match_id}")
    def match(match_id: int) -> dict[str, Any]:
        return run(queries.match_detail, match_id)

    @app.get("/v1/matches/{match_id}/stretches")
    def match_stretches(match_id: int) -> dict[str, Any]:
        return run(queries.match_stretches, match_id)

    @app.get("/v1/matches/{match_id}/stats")
    def match_stats(match_id: int) -> dict[str, Any]:
        return run(queries.match_stats, match_id)

    @app.get("/v1/matches/{match_id}/momentum")
    def match_momentum(match_id: int) -> dict[str, Any]:
        return run(queries.match_momentum, match_id)

    @app.get("/v1/matches/{match_id}/stints")
    def match_stints(match_id: int) -> dict[str, Any]:
        return run(queries.match_stints, match_id)

    @app.get("/v1/matches/{match_id}/positions")
    def match_positions(match_id: int) -> dict[str, Any]:
        return run(queries.match_positions, match_id)

    @app.get("/v1/players/{player_id}")
    def player(player_id: int, season: str | None = Query(default=None, description="un año o «todas» para sumar todas las temporadas")) -> dict[str, Any]:
        year = _season_or_career(season)
        return run(queries.player_profile, player_id, year, season is not None and year is None)

    @app.get("/v1/players/{player_id}/scouting")
    def player_scouting(player_id: int, season: int | None = None) -> dict[str, Any]:
        return run(queries.player_scouting, player_id, season)

    @app.get("/v1/players/{player_id}/shots")
    def player_shots(player_id: int, season: str | None = None) -> dict[str, Any]:
        return run(queries.player_shots, player_id, _season_or_career(season))

    @app.get("/v1/players/{player_id}/heatmap")
    def player_heatmap(player_id: int, season: str | None = None) -> dict[str, Any]:
        return run(queries.player_heatmap, player_id, _season_or_career(season))

    @app.get("/v1/players/{player_id}/teammates")
    def player_teammates(player_id: int, season: str | None = None, limit: int = Query(default=queries.TEAMMATE_LIMIT, ge=1, le=100)) -> dict[str, Any]:
        return run(queries.player_teammates, player_id, _season_or_career(season), limit)

    @app.get("/v1/players/{player_id}/peers")
    def player_peers(
        player_id: int,
        season: int,
        vs: str | None = Query(default=None, max_length=200, description="ids de jugador separados por coma con quienes comparar; por omisión, sus parecidos"),
    ) -> dict[str, Any]:
        try:
            wanted = [int(token) for token in vs.split(",") if token.strip()] if vs is not None else None
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="vs debe ser una lista de números separados por coma") from exc
        return run(queries.player_peers, player_id, season, wanted)

    @app.get("/v1/players/{player_id}/positions")
    def player_positions(player_id: int, season: str | None = None) -> dict[str, Any]:
        return run(queries.player_positions, player_id, _season_or_career(season))

    @app.get("/v1/players/{player_id}/clean-sheets")
    def player_clean_sheets(player_id: int, season: str | None = None) -> dict[str, Any]:
        return run(queries.player_clean_sheets, player_id, _season_or_career(season))

    app.include_router(competitions.router(competitions_store, upcoming))

    @app.post("/internal/reload")
    def reload(request: Request):
        host = request.client.host if request.client else ""
        if host not in LOCAL_HOSTS:
            raise HTTPException(status_code=403, detail="solo desde localhost")
        body: dict[str, Any]
        failed = False
        try:
            body = {"reloaded": True, "release_id": store.reload().release_id}
            start_warm_up()  # el release nuevo empieza con la memoria vacía
        except ReleaseError as exc:
            failed = True
            body = {"reloaded": False, "error": str(exc), "release_id": store.release.release_id}
        # el bundle de competiciones se recarga aparte: que uno falle no toca al otro
        try:
            loaded = competitions_store.reload()
            current = competitions_store.release
            comp: dict[str, Any] = {"reloaded": loaded is not None, "release_id": current.release_id if current else None}
        except ReleaseError as exc:
            failed = True
            comp = {"reloaded": False, "error": str(exc), "release_id": competitions_store.release.release_id if competitions_store.release else None}
        body["competiciones"] = comp
        return JSONResponse(status_code=409 if failed else 200, content=body)

    for folder in ("players", "teams"):
        if (images_dir / folder).exists():
            app.mount(f"/assets/{folder}", StaticFiles(directory=images_dir / folder), name=f"assets-{folder}")
    return app
