"""Simulación de pretemporada: la tabla final del primer torneo de una temporada que todavía no empieza (hoy, el Apertura 2027), sin calendario y sin ningún partido jugado.

Fuerza de cada club (``preseason_ratings``), con el Elo de ``title_race`` (los mismos parámetros del release) y SOLO lo jugado antes de la temporada:

- Club que jugó la Liga 1 el año anterior: su Elo al terminar esa temporada, la fase final de fin de año incluida (``FINAL_TOURNAMENT``; el Elo ya pondera por antigüedad: cada
  partido mueve el rating y lo viejo pesa cada vez menos),
  expresado como diferencia con la media de esos clubes y encogido hacia ella dos veces: ``1 - regression`` (todos vuelven un poco a la media entre temporadas) y
  ``n / (n + history_k)`` (``n`` = partidos de Liga 1 con los que se calculó: un club con poca historia vuelve más).
- Club que sube de la Liga 2: su fuerza NO sale de un Elo viejo de Liga 1, sino de su nivel en la Liga 2 (un Elo aparte, solo con partidos de Liga 2): la media de la Liga 1
  más ``promoted_offset`` (el descuento de un ascendido medio, que se estima con los ascendidos de años anteriores) más ``promoted_gamma`` veces su diferencia con la media de
  la Liga 2 del año anterior, con los mismos encogimientos. ``promoted_gamma`` también se ajusta: en la retroprueba (2026-12-22) la mejor es 0, es decir, lo que un club destacó
  en la Liga 2 NO predijo cómo le fue en la Liga 1 (Binacional y Alianza Universidad dominaron la Liga 2 2024 y terminaron 16.º y 19.º): todos los ascendidos entran con la
  fuerza de un ascendido medio. Queda como parámetro para cuando haya más ascendidos con datos.
- Club sin historia en ninguna de las dos (sube de la Liga 3 o de la Copa Perú, o su Liga 2 no está en los datos): la media de la Liga 1 más ``promoted_offset``.

``regression``, ``history_k``, ``promoted_offset`` y ``promoted_gamma`` se ajustan con la pérdida logarítmica del 1X2 de los partidos de los Aperturas ANTERIORES (cada uno con su propia historia
previa y los ratings congelados al empezar el torneo); ``sigma`` (la incertidumbre del rating en cada réplica) con el puntaje de probabilidad por rangos (RPS) de los puestos
finales de esos mismos Aperturas. Nada de la temporada simulada entra en el ajuste, y solo cuentan los Aperturas COMPLETOS (``training_seasons``): uno a medias no es caso.

Lo que dijo la retroprueba (2026-12-22, Aperturas 2024-2026), dicho sin adornos:
- La regresión a la media y el encogimiento por historia quedan en 0 en todos los ajustes: no mejoran nada, y el «Elo sin ajustes» de ``backtest`` rinde igual que el modelo. En la
  práctica el modelo es el Elo de ``title_race`` más el trato de los ascendidos (todos con el descuento medio: ``promoted_gamma`` = 0, en el borde de su rejilla y con solo 8
  ascendidos con datos de Liga 2). Los parámetros quedan para cuando haya más años.
- ``SIGMA_GRID`` empieza en 60 POR DISEÑO, y la decisión se tomó viendo los años de prueba: con σ = 0 o 30 el RPS es casi igual (0,120 frente a 0,119) pero el rango del 10 al 90 %
  cubre solo el 68-72 % de los clubes (con 60, el 79-83 %). La cobertura publicada (0,82) depende de esa decisión (``SIGMA_NOTE``).
- Los parámetros del Elo (``parametros_elo.json``: k, ventaja de local, altitud, regresión y empate máximo) se ajustaron con 2023-2026 (aplicado el 2026-12-22 por decisión del dueño), que
  incluye años de la prueba. Reajustados solo con los años anteriores a cada año de prueba salen los mismos k, local y altitud (20, 70 y 60; verificado el 2026-12-22); la regresión (0,1) y
  el empate máximo (0,30) salen de incluir 2026, y con solo los años previos salen 0 y 0,32 (0,0009 de pérdida de diferencia: ruido). Si cambian hay que repetir esa comprobación
  (``ELO_PARAMS_NOTE``, que va al manifiesto; el comando de actualización está en ``title_race --solo-parametros``). Y NO conviene ajustar con un solo año: probado hacia adelante, solo 2024
  predijo 2025 peor (pérdida +0,020 ± 0,006) y solo 2025 predijo 2026 igual (+0,001 ± 0,007); el «óptimo» de solo 2026 se corre al borde de la rejilla (ventaja de local 50 → 30) y su
  ganancia (0,012 ± 0,008) está dentro del ruido.
- Altitud: la sede de cada club (``home_altitudes``) y la ventaja de altitud de cada partido (``scenario_frame``) usan la mediana de los estadios de TODAS las temporadas, no solo de
  las anteriores. Las sedes de local no cambiaron en 2022-2026, así que no mueve las cifras; anotado por si un club se muda.

Simulación (``simulate_table``): todos contra todos a una vuelta (el formato del Apertura 2026), sin calendario: en cada réplica se sortea quién es local en cada cruce. La
ventaja de local y de altitud es la del Elo (altitud = la mediana de los estadios donde el local jugó de local en la Liga 1; sin dato, el cruce no suma altitud). Resultado,
margen y desempate como ``title_race``: puntos, diferencia de gol y azar. No se modelan sanciones, ni formatos aún no publicados (no hay playoffs ni descensos aquí).

``backtest`` es la retroprueba: simula el Apertura de cada año con lo anterior y lo compara con la tabla oficial (error de puntos, Spearman, Brier del primer puesto y RPS
de los puestos) frente a dos referencias ingenuas: todos iguales y la tabla del año anterior.

Uso:
    py -3.11 -m gronestats.analysis.preseason            # retroprueba y estabilidad de Monte Carlo con los paquetes publicados
"""

from __future__ import annotations

import argparse
import itertools
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd

from gronestats.analysis.club_movements import movement_group
from gronestats.analysis.scenario import HIGH_PERCENTILE, LOW_PERCENTILE, kickoffs
from gronestats.analysis.title_race import MARGIN_PROBABILITIES, Elo, EloParams, _advantage, expected_score

MODEL_VERSION = "preseason-elo-1"
FIRST_TOURNAMENT = "Apertura"
FINAL_TOURNAMENT = "Final"  # la fase final de fin de año: no es un torneo corto, pero sus partidos mueven el Elo
FORMAT = "todos-contra-todos-una-vuelta"
DEFAULT_N_SIM = 40000  # con 40 000 réplicas, entre semillas distintas ninguna celda club × puesto se mueve más de 0,7 puntos porcentuales (con 20 000, hasta 1,1; ver ``stability``)
SEED = 7
SOURCES = ("liga-1", "liga-2", "sin-historia")
SIGMA_NOTE = (
    "Incertidumbre mínima del rating (σ ≥ 60) fijada por diseño, viendo los años de prueba: sin ella el rango del 10 al 90 % cubría solo el 68-72 % de los clubes; con ella, el 79-83 %."
)
ELO_PARAMS_NOTE = (
    "Los parámetros del Elo se ajustaron con 2023-2026 (incluye años de la retroprueba); reajustados solo con los años previos a cada año de prueba salen los mismos k, local y altitud "
    "(verificado el 2026-12-22); la regresión (0,1) y el empate máximo (0,30) salen de incluir 2026, y con solo los años previos salen 0 y 0,32 (diferencia dentro del ruido). "
    "Ajustarlos con un solo año no predice mejor el año siguiente. Si se reajustan, hay que repetir esa comprobación."
)
FORECAST_COLUMNS = [
    "liga", "season", "tournament", "club_id", "team_id", "name", "source", "in_dispute", "rating", "points_mean", "points_low", "points_high", "position_mean",
    "p_first", "p_top_half", "p_bottom_half", "n_clubs", "n_sim", "format", "model_version",
]
POSITION_COLUMNS = ["liga", "season", "tournament", "club_id", "position", "probability"]
TRAIN_FROM = 2023  # el primer Apertura con una temporada previa de Liga 1 en los datos (2022)


@dataclass(frozen=True)
class PreseasonParams:
    regression: float = 0.3
    history_k: float = 17.0
    promoted_offset: float = -75.0
    promoted_gamma: float = 0.0
    sigma: float = 120.0


GRID = {
    "regression": (0.0, 0.15, 0.3, 0.45, 0.6), "history_k": (0.0, 17.0, 34.0, 68.0), "promoted_offset": (-200.0, -150.0, -125.0, -100.0, -75.0, -50.0, -25.0, 0.0),
    "promoted_gamma": (0.0, 0.25, 0.5, 1.0),
}
SIGMA_GRID = (60.0, 90.0, 120.0, 150.0, 200.0)  # sin 0: supondría conocer la fuerza sin error, y en la retroprueba deja el rango del 10 al 90 % con solo 68-72 % de cobertura (con 60, 79-83 %)


@dataclass(frozen=True)
class Club:
    """Un club de la temporada simulada y lo que se sabe de él antes de empezar."""

    club_id: str
    team_id: int | None
    source: str  # liga de la que viene su fuerza: ``SOURCES``
    deviation: float  # su Elo menos la media de su liga de origen (0 sin historia)
    matches: int  # partidos con los que se calculó ese Elo
    altitude: float | None  # altitud de su sede de local (m), si se conoce


def preseason_ratings(clubs: list[Club], params: PreseasonParams) -> np.ndarray:
    """Rating de pretemporada de cada club (en el orden de ``clubs``), con media 1500 para los que vienen de la Liga 1. Ver el docstring del módulo."""
    ratings = []
    for club in clubs:
        weight = (1 - params.regression) * (club.matches / (club.matches + params.history_k) if params.history_k > 0 else 1.0)
        if club.source == "liga-1":
            ratings.append(1500 + weight * club.deviation)
        elif club.source == "liga-2":
            ratings.append(1500 + params.promoted_offset + params.promoted_gamma * weight * club.deviation)
        else:
            ratings.append(1500 + params.promoted_offset)
    return np.array(ratings, dtype=float)


# --- historia: Elo de Liga 1 y de Liga 2 hasta antes de la temporada ---------------------------------------------------------------------------------------------


def run_elo(frame: pd.DataFrame, params: EloParams, before: pd.Timestamp | None, *, altitude: bool = True) -> tuple[dict, dict]:
    """(rating, partidos) de cada club con los partidos jugados ANTES de ``before`` (todos si es ``None``), en orden de fecha, como ``title_race.Elo``: los adjudicados
    no mueven el Elo. ``frame`` trae ``season, date, match_id, home_id, away_id, home_score, away_score, awarded`` y, con ``altitude``, ``altitude_edge``. Los ids pueden ser de
    cualquier tipo (los de Liga 2 son ``club_id`` de texto)."""
    played = frame[frame["home_score"].notna() & frame["away_score"].notna() & ~frame["awarded"].astype(bool)]
    if before is not None:
        played = played[pd.to_datetime(played["date"]) < before]
    played = played.assign(_when=pd.to_datetime(played["date"])).sort_values(["_when", "match_id"], kind="mergesort")
    elo, counts = Elo(params), {}
    for row in played.itertuples():
        elo.new_season(row.season)
        edge = float(row.altitude_edge) if altitude and "altitude_edge" in played.columns and not pd.isna(row.altitude_edge) else 0.0
        elo.update(row.home_id, row.away_id, row.home_score, row.away_score, edge)
        counts[row.home_id] = counts.get(row.home_id, 0) + 1
        counts[row.away_id] = counts.get(row.away_id, 0) + 1
    return dict(elo.ratings), counts


def home_altitudes(liga1_matches: pd.DataFrame, venues: pd.DataFrame) -> dict[int, float]:
    """Altitud de la sede de cada club de Liga 1: la mediana de los estadios donde jugó de local (la misma «sede habitual» que ``scenario_frame``)."""
    frame = liga1_matches[["home_id", "estadio", "ciudad"]].merge(venues[["estadio", "ciudad", "altitud_msnm"]].drop_duplicates(["estadio", "ciudad"]), on=["estadio", "ciudad"], how="left")
    return {int(team): float(value) for team, value in frame.groupby("home_id")["altitud_msnm"].median().dropna().items()}


def liga2_frame(competition_matches: pd.DataFrame, club_seasons: pd.DataFrame) -> pd.DataFrame:
    """Los partidos de Liga 2 con ``home_id``/``away_id`` = ``club_id`` (el de ``club_seasons``, que une a los clubes renombrados) y ``awarded`` = walkover o resultado cambiado por
    una resolución (el marcador de cancha no mueve el Elo de una adjudicación)."""
    l2 = competition_matches[competition_matches["liga"] == "liga-2"].copy()
    ids = club_seasons[club_seasons["liga"] == "liga-2"].dropna(subset=["club_key"]).set_index(["season", "club_key"])["club_id"].to_dict()
    l2["home_id"] = [ids.get((int(season), key), key) for season, key in zip(l2["season"], l2["home_key"])]
    l2["away_id"] = [ids.get((int(season), key), key) for season, key in zip(l2["season"], l2["away_key"])]
    overridden = l2["official_home_score"].notna() if "official_home_score" in l2.columns else False
    l2["awarded"] = l2["walkover"].fillna(False).astype(bool) | overridden
    l2["season"] = l2["season"].astype(int)
    return l2[["season", "date", "match_id", "home_id", "away_id", "home_score", "away_score", "awarded"]].reset_index(drop=True)


@dataclass(frozen=True)
class History:
    """Lo necesario para armar los clubes de cualquier temporada: los partidos de Liga 1 (``scenario_frame``) y de Liga 2 (``liga2_frame``), las plantillas y las altitudes."""

    liga1: pd.DataFrame
    liga2: pd.DataFrame
    club_seasons: pd.DataFrame
    altitudes: dict[int, float]


def season_start(history: History, season: int) -> pd.Timestamp | None:
    """El primer partido de Liga 1 de ``season`` (``None`` si aún no tiene ninguno: entonces cuenta todo lo jugado)."""
    dates = pd.to_datetime(history.liga1.loc[history.liga1["season"] == season, "date"])
    return None if dates.dropna().empty else dates.min().normalize()


def build_clubs(history: History, params: EloParams, season: int, participants: list[str], sources: dict[str, str] | None = None) -> list[Club]:
    """Los clubes de ``season`` (``club_id`` de ``participants``) con lo que se sabe antes de su primer partido. La liga de origen es la que jugó en ``season - 1`` según
    ``club_seasons`` (o la de ``sources``, si se da)."""
    before = season_start(history, season)
    l1_ratings, l1_counts = run_elo(history.liga1[history.liga1["season"] < season], params, before)
    l2_ratings, l2_counts = run_elo(history.liga2[history.liga2["season"] < season], params, None, altitude=False)
    previous = history.club_seasons[history.club_seasons["season"] == season - 1]
    played_in = {liga: set(group["club_id"].astype(str)) for liga, group in previous.groupby("liga")}
    team_ids = history.club_seasons.dropna(subset=["team_id"]).drop_duplicates("club_id", keep="last").set_index("club_id")["team_id"].to_dict()
    l1_members = [club for club in participants if _source(club, played_in, sources) == "liga-1" and _l1_key(club) in l1_ratings]
    l1_center = float(np.mean([l1_ratings[_l1_key(club)] for club in l1_members])) if l1_members else 1500.0
    l2_present = [club for club in played_in.get("liga-2", set()) if club in l2_ratings]
    l2_center = float(np.mean([l2_ratings[club] for club in l2_present])) if l2_present else 1500.0
    clubs = []
    for club in participants:
        source = _source(club, played_in, sources)
        team_id = team_ids.get(club)
        team_id = int(team_id) if team_id is not None and not pd.isna(team_id) else None
        if source == "liga-1" and _l1_key(club) in l1_ratings:
            deviation, matches = l1_ratings[_l1_key(club)] - l1_center, l1_counts[_l1_key(club)]
        elif source == "liga-2" and club in l2_ratings:
            deviation, matches = l2_ratings[club] - l2_center, l2_counts[club]
        else:
            source, deviation, matches = "sin-historia", 0.0, 0
        clubs.append(Club(club, team_id, source, float(deviation), int(matches), history.altitudes.get(team_id) if team_id is not None else None))
    return clubs


def _l1_key(club_id: str) -> int | None:
    return int(club_id) if str(club_id).isdigit() else None


def _source(club: str, played_in: dict[str, set[str]], sources: dict[str, str] | None) -> str:
    if sources and club in sources:
        return sources[club]
    for liga in ("liga-1", "liga-2"):
        if club in played_in.get(liga, set()):
            return liga
    return "sin-historia"


def next_participants(club_seasons: pd.DataFrame, movements: pd.DataFrame, liga: str, season: int) -> tuple[list[str], list[str]]:
    """(``club_id`` que juegan ``liga`` en ``season``, suspendidos) según la plantilla de ``season - 1`` y los movimientos: salen los que ascendieron, descendieron o se fueron
    con el torneo en marcha, y entran los que llegan por ascenso, por descenso o repuestos (los mismos grupos que la página de movimientos). Un suspendido (plaza en disputa)
    se queda si ya jugaba esa liga y no entra si no la jugaba: hasta que se resuelva, cuenta la plantilla deportiva."""
    previous = club_seasons[(club_seasons["liga"] == liga) & (club_seasons["season"] == season - 1)]
    played = previous[previous["n_matches"].fillna(0) > 0] if (previous["n_matches"].fillna(0) > 0).any() else previous
    members = set(played["club_id"].astype(str))
    suspended = []
    for row in movements.itertuples():
        moment = getattr(row, "momento", "fin_de_temporada")
        leaving = movement_group(row.tipo, row.liga, int(row.season), row.hacia_liga, liga, season - 1, moment, row.desde_liga)
        arriving = movement_group(row.tipo, row.liga, int(row.season), row.hacia_liga, liga, season, moment, row.desde_liga)
        if leaving in ("ascendieron", "descendieron", "salieron_en_torneo"):
            members.discard(str(row.club_id))
        if arriving in ("llegaron_por_ascenso", "llegaron_por_descenso", "repuestos"):
            members.add(str(row.club_id))
        if arriving == "suspendidos":
            suspended.append(str(row.club_id))
    return sorted(members), sorted(suspended)


# --- simulación sin calendario ------------------------------------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class TableSimulation:
    points: np.ndarray  # réplicas × clubes
    goal_diff: np.ndarray
    positions: np.ndarray  # réplicas × clubes: puesto final (1 = primero)
    draws: np.ndarray  # réplicas: partidos empatados

    @property
    def n_clubs(self) -> int:
        return self.points.shape[1]

    def position_probabilities(self) -> np.ndarray:
        """clubes × puestos: probabilidad de que cada club termine en cada puesto. Cada fila y cada columna suman 1."""
        n_sim, n = self.positions.shape
        matrix = np.zeros((n, n))
        for club in range(n):
            matrix[club] = np.bincount(self.positions[:, club] - 1, minlength=n) / n_sim
        return matrix


def simulate_table(ratings: np.ndarray, altitudes: list[float | None], params: EloParams, *, sigma: float, n_sim: int = DEFAULT_N_SIM, seed: int = SEED) -> TableSimulation:
    """Todos contra todos a una vuelta entre los clubes de ``ratings``, ``n_sim`` veces. En cada réplica: un ruido de rating por club (``sigma``), la localía de cada cruce a
    cara o sello y cada partido con el 1X2 del Elo (ventaja de local y de altitud) y el margen de ``title_race``. Desempate: diferencia de gol y luego azar."""
    rng = np.random.default_rng(seed)
    n = len(ratings)
    pairs = np.array(list(itertools.combinations(range(n), 2)), dtype=int).reshape(-1, 2)
    noisy = ratings[None, :] + (sigma * rng.standard_normal((n_sim, n)) if sigma else np.zeros((n_sim, n)))
    first_home = rng.random((n_sim, len(pairs))) < 0.5
    home = np.where(first_home, pairs[:, 0], pairs[:, 1])
    away = np.where(first_home, pairs[:, 1], pairs[:, 0])
    height = np.array([np.nan if value is None else float(value) for value in altitudes])
    edge = np.nan_to_num(np.clip(height[home] - height[away], 0, None), nan=0.0)  # sin altitud de alguno de los dos, el cruce no suma altitud
    rows = np.arange(n_sim)[:, None]
    expected = expected_score(noisy[rows, home], noisy[rows, away], _advantage(params, 0.0) + params.altitude * edge / 1000)
    draw = params.draw_max * 4 * expected * (1 - expected)
    roll = rng.random(home.shape)
    home_win, away_win = roll < expected - draw / 2, roll >= expected + draw / 2
    tie = ~home_win & ~away_win
    margin = rng.choice([1, 2, 3], size=home.shape, p=MARGIN_PROBABILITIES)
    swing = margin * (home_win.astype(int) - away_win.astype(int))
    cell_home, cell_away = (rows * n + home).ravel(), (rows * n + away).ravel()  # la celda réplica × club de cada partido, para sumar con ``bincount``

    def tally(on_home: np.ndarray, on_away: np.ndarray) -> np.ndarray:
        total = np.bincount(cell_home, weights=on_home.ravel(), minlength=n_sim * n) + np.bincount(cell_away, weights=on_away.ravel(), minlength=n_sim * n)
        return total.reshape(n_sim, n)

    points = tally(3 * home_win + tie, 3 * away_win + tie)
    diff = tally(swing, -swing)
    key = points * 1e4 + diff * 10 + rng.random((n_sim, n))
    order = np.argsort(-key, axis=1)
    positions = np.empty_like(order)
    positions[rows, order] = np.arange(1, n + 1)[None, :]
    return TableSimulation(points, diff, positions, tie.sum(axis=1))


def summarize(clubs: list[Club], ratings: np.ndarray, simulation: TableSimulation) -> tuple[pd.DataFrame, np.ndarray]:
    """Una fila por club (puntos esperados con su rango del 10 al 90 %, puesto esperado, primero, mitad de arriba y de abajo) y la matriz de puestos."""
    matrix = simulation.position_probabilities()
    n = simulation.n_clubs
    half = n // 2
    frame = pd.DataFrame(
        {
            "club_id": [club.club_id for club in clubs], "team_id": pd.array([club.team_id for club in clubs], dtype="Int64"), "source": [club.source for club in clubs], "rating": ratings,
            "points_mean": simulation.points.mean(axis=0), "points_low": np.percentile(simulation.points, LOW_PERCENTILE, axis=0),
            "points_high": np.percentile(simulation.points, HIGH_PERCENTILE, axis=0), "position_mean": simulation.positions.mean(axis=0),
            "p_first": matrix[:, 0], "p_top_half": matrix[:, :half].sum(axis=1), "p_bottom_half": matrix[:, n - half:].sum(axis=1),
        }
    )
    return frame, matrix


# --- ajuste con los Aperturas anteriores ----------------------------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Case:
    """Un Apertura ya jugado, visto desde antes de empezar: sus clubes y sus partidos (índices de ``clubs``), y la tabla oficial (puesto y puntos, en el orden de ``clubs``)."""

    season: int
    clubs: list[Club]
    home: np.ndarray
    away: np.ndarray
    edge: np.ndarray
    outcome: np.ndarray  # 0 gana el local, 1 empate, 2 gana la visita
    position: np.ndarray
    points: np.ndarray


def with_first_tournament(history: History, seasons) -> list[int]:
    """Las temporadas de ``seasons`` cuyo primer torneo de Liga 1 está COMPLETO: tiene partidos y todos con marcador (los anulados ya no están). Uno a medias no sirve de caso:
    su tabla no es la final."""
    first = history.liga1[history.liga1["tour"] == FIRST_TOURNAMENT]
    scored = first["home_score"].notna() & first["away_score"].notna()
    complete = {int(season) for season, done in scored.groupby(first["season"]).all().items() if done}
    return [int(season) for season in seasons if int(season) in complete]


def training_seasons(history: History, season: int) -> list[int]:
    """Los Aperturas con que se ajustan los parámetros para simular ``season``: los completos desde ``TRAIN_FROM`` y ESTRICTAMENTE anteriores (nunca el que se simula)."""
    return with_first_tournament(history, range(TRAIN_FROM, season))


def has_played(history: History, season: int) -> bool:
    """¿El primer torneo de ``season`` ya tiene algún partido con marcador? Entonces no es una pretemporada."""
    first = history.liga1[(history.liga1["season"] == season) & (history.liga1["tour"] == FIRST_TOURNAMENT)]
    return bool((first["home_score"].notna() & first["away_score"].notna()).any())


def build_case(history: History, params: EloParams, standings: pd.DataFrame, season: int) -> Case:
    """El Apertura de ``season`` con sus clubes reales (los que lo jugaron: se sabían antes de empezar) y la tabla oficial de su última fecha."""
    mine = history.liga1[(history.liga1["season"] == season) & (history.liga1["tour"] == FIRST_TOURNAMENT)]
    participants = sorted({str(int(value)) for value in pd.concat([mine["home_id"], mine["away_id"]])})
    clubs = build_clubs(history, params, season, participants)
    index = {club.club_id: i for i, club in enumerate(clubs)}
    played = mine[mine["home_score"].notna() & mine["away_score"].notna() & ~mine["awarded"].astype(bool)]
    home = np.array([index[str(int(value))] for value in played["home_id"]], dtype=int)
    away = np.array([index[str(int(value))] for value in played["away_id"]], dtype=int)
    outcome = np.where(played["home_score"] > played["away_score"], 0, np.where(played["home_score"] == played["away_score"], 1, 2))
    table = standings[(standings["season"] == season) & (standings["tournament"] == FIRST_TOURNAMENT)]
    table = table[table["round_number"] == table["round_number"].max()]
    table = table.set_index(table["team_id"].astype(int).astype(str))
    return Case(
        season, clubs, home, away, played["altitude_edge"].fillna(0.0).to_numpy(dtype=float), outcome,
        np.array([int(table.loc[club.club_id, "pos"]) for club in clubs]), np.array([float(table.loc[club.club_id, "pts"]) for club in clubs]),
    )


def case_log_loss(case: Case, ratings: np.ndarray, params: EloParams) -> float:
    """Pérdida logarítmica media del 1X2 de los partidos del caso con los ratings de pretemporada congelados."""
    expected = expected_score(ratings[case.home], ratings[case.away], _advantage(params, 0.0) + params.altitude * case.edge / 1000)
    draw = params.draw_max * 4 * expected * (1 - expected)
    probabilities = np.stack([expected - draw / 2, draw, 1 - expected - draw / 2], axis=1)
    return float(-np.mean(np.log(np.clip(probabilities[np.arange(len(case.outcome)), case.outcome], 1e-9, None))))


def fit_preseason(cases: list[Case], params: EloParams, base: PreseasonParams = PreseasonParams(), *, n_sim: int = 4000, seed: int = SEED) -> PreseasonParams:
    """Los parámetros que mejor predicen los ``cases`` (Aperturas anteriores a la temporada que se simulará): ``regression``, ``history_k``, ``promoted_offset`` y ``promoted_gamma`` por la pérdida
    logarítmica del 1X2 de todos sus partidos; ``sigma`` por el RPS de sus puestos finales. Sin casos, ``base``."""
    if not cases:
        return base
    best, best_loss = base, np.inf
    for regression, history_k, offset, gamma in itertools.product(GRID["regression"], GRID["history_k"], GRID["promoted_offset"], GRID["promoted_gamma"]):
        candidate = replace(base, regression=regression, history_k=history_k, promoted_offset=offset, promoted_gamma=gamma)
        losses = [case_log_loss(case, preseason_ratings(case.clubs, candidate), params) * len(case.outcome) for case in cases]
        loss = sum(losses) / sum(len(case.outcome) for case in cases)
        if loss < best_loss - 1e-12:
            best, best_loss = candidate, loss
    scores = {}
    for sigma in SIGMA_GRID:
        candidate = replace(best, sigma=sigma)
        scores[sigma] = float(np.mean([
            ranked_probability_score(simulate_table(preseason_ratings(case.clubs, candidate), [club.altitude for club in case.clubs], params, sigma=sigma, n_sim=n_sim, seed=seed)
                                     .position_probabilities(), case.position) for case in cases
        ]))
    return replace(best, sigma=min(scores, key=scores.get))


# --- métricas y retroprueba -----------------------------------------------------------------------------------------------------------------------------------------


def ranked_probability_score(matrix: np.ndarray, positions: np.ndarray) -> float:
    """RPS medio de los puestos: por club, la suma de las diferencias al cuadrado entre la probabilidad acumulada de terminar en el puesto k o mejor y lo que pasó, entre
    ``n - 1``. 0 es acertar con certeza."""
    n = matrix.shape[1]
    predicted = np.cumsum(matrix, axis=1)[:, :-1]
    observed = (np.arange(1, n)[None, :] >= positions[:, None]).astype(float)
    return float(np.mean(np.sum((predicted - observed) ** 2, axis=1) / (n - 1)))


def brier_first(p_first: np.ndarray, positions: np.ndarray) -> float:
    """Brier del primer puesto (multiclase: suma sobre los clubes). Todos iguales da ``(n - 1) / n``."""
    return float(np.sum((p_first - (positions == 1)) ** 2))


def spearman(a: np.ndarray, b: np.ndarray) -> float:
    ra, rb = pd.Series(a).rank().to_numpy(), pd.Series(b).rank().to_numpy()
    if np.std(ra) == 0 or np.std(rb) == 0:
        return 0.0
    return float(np.corrcoef(ra, rb)[0, 1])


def scores(points_pred: np.ndarray, position_pred: np.ndarray, matrix: np.ndarray, case: Case) -> dict[str, float]:
    return {
        "mae_puntos": float(np.mean(np.abs(points_pred - case.points))), "spearman": spearman(position_pred, case.position),
        "brier_primero": brier_first(matrix[:, 0], case.position), "rps_puestos": ranked_probability_score(matrix, case.position),
    }


def naive_previous_table(history: History, standings: pd.DataFrame, case: Case) -> dict[str, float]:
    """Referencia ingenua: la tabla acumulada del año anterior. Puntos = sus puntos por partido × los partidos de este torneo (un recién llegado: la media de los que llegaron
    en los años anteriores en su primer Apertura, o la media de la liga si no hay); puesto = el orden de esos puntos; probabilidades = todo en ese puesto (con certeza)."""
    games = len(case.clubs) - 1
    table = standings[(standings["season"] == case.season - 1) & (standings["tournament"] == "Acumulada")]
    table = table[table["round_number"] == table["round_number"].max()]
    ppg = {str(int(row.team_id)): row.pts / row.pj for row in table.itertuples() if row.pj}
    newcomers = _newcomer_ppg(history, standings, case.season)
    fallback = float(np.mean(newcomers)) if newcomers else float(np.mean(list(ppg.values()))) if ppg else float(case.points.mean()) / games  # sin año anterior: todos iguales
    points = np.array([ppg.get(club.club_id, fallback) * games for club in case.clubs])
    order = pd.Series(-points).rank(method="first").to_numpy().astype(int)
    matrix = np.zeros((len(points), len(points)))
    matrix[np.arange(len(points)), order - 1] = 1.0
    return scores(points, order.astype(float), matrix, case)


def _newcomer_ppg(history: History, standings: pd.DataFrame, season: int) -> list[float]:
    """Puntos por partido en su primer Apertura de los clubes que llegaron a la Liga 1 en las temporadas anteriores a ``season`` (desde la segunda con datos)."""
    l1 = history.club_seasons[history.club_seasons["liga"] == "liga-1"]
    values = []
    for year in sorted(set(l1["season"])):
        if year >= season or year - 1 not in set(l1["season"]):
            continue
        new = set(l1[l1["season"] == year]["club_id"]) - set(l1[l1["season"] == year - 1]["club_id"])
        table = standings[(standings["season"] == year) & (standings["tournament"] == FIRST_TOURNAMENT)]
        table = table[table["round_number"] == table["round_number"].max()]
        values += [row.pts / row.pj for row in table.itertuples() if str(int(row.team_id)) in new and row.pj]
    return values


def naive_uniform(case: Case) -> dict[str, float]:
    """Referencia ingenua: todos iguales. Puntos = la media de puntos de la tabla real (no se puede hacer mejor sin distinguir a nadie); puestos uniformes."""
    n = len(case.clubs)
    matrix = np.full((n, n), 1 / n)
    return scores(np.full(n, case.points.mean()), np.full(n, (n + 1) / 2), matrix, case)


def evaluate(case: Case, ratings: np.ndarray, params: EloParams, sigma: float, n_sim: int, seed: int) -> dict[str, float]:
    """Las métricas de ``scores`` más la cobertura del rango de puntos (qué parte de los clubes terminó dentro de su 10-90 %: debería rondar 0,8) y la probabilidad de primer
    puesto que se le dio al que terminó primero."""
    simulation = simulate_table(ratings, [club.altitude for club in case.clubs], params, sigma=sigma, n_sim=n_sim, seed=seed)
    matrix = simulation.position_probabilities()
    low, high = np.percentile(simulation.points, LOW_PERCENTILE, axis=0), np.percentile(simulation.points, HIGH_PERCENTILE, axis=0)
    return {
        **scores(simulation.points.mean(axis=0), simulation.positions.mean(axis=0), matrix, case), "cobertura_10_90": float(np.mean((case.points >= low) & (case.points <= high))),
        "p_primero_real": float(matrix[case.position == 1, 0].sum()),
    }


def backtest(history: History, params: EloParams, standings: pd.DataFrame, targets: list[int], *, n_sim: int = 10000, seed: int = SEED) -> pd.DataFrame:
    """Retroprueba: para cada temporada de ``targets``, los parámetros se ajustan solo con los Aperturas anteriores (desde ``TRAIN_FROM``) y se simula su Apertura con la historia
    previa. Una fila por temporada y método: el modelo, el Elo tal cual (sin encoger y con el ascendido en el rating inicial de ``title_race``), todos iguales y la tabla anterior."""
    rows = []
    for season in targets:
        case = build_case(history, params, standings, season)
        train = [build_case(history, params, standings, year) for year in training_seasons(history, season)]
        fitted = fit_preseason(train, params)
        model = evaluate(case, preseason_ratings(case.clubs, fitted), params, fitted.sigma, n_sim, seed)
        raw_elo = np.array([1500 + club.deviation if club.source == "liga-1" else params.initial for club in case.clubs])
        rows.append({"temporada": season, "metodo": "modelo", **model, "parametros": asdict(fitted)})
        rows.append({"temporada": season, "metodo": "elo_sin_ajustes", **evaluate(case, raw_elo, params, fitted.sigma, n_sim, seed), "parametros": None})
        rows.append({"temporada": season, "metodo": "todos_iguales", **naive_uniform(case), "parametros": None})
        rows.append({"temporada": season, "metodo": "tabla_anterior", **naive_previous_table(history, standings, case), "parametros": None})
    return pd.DataFrame(rows)


def stability(ratings: np.ndarray, altitudes: list[float | None], params: EloParams, sigma: float, sizes: tuple[int, ...] = (2000, 5000, 10000, 20000), seeds: tuple[int, ...] = (1, 2, 3)) -> dict[int, float]:
    """Para cada número de réplicas, la mayor diferencia (en probabilidad) de cualquier celda club × puesto entre semillas distintas."""
    result = {}
    for size in sizes:
        matrices = [simulate_table(ratings, altitudes, params, sigma=sigma, n_sim=size, seed=seed).position_probabilities() for seed in seeds]
        result[size] = float(max(np.abs(a - b).max() for a, b in itertools.combinations(matrices, 2)))
    return result


# --- la tabla del paquete -------------------------------------------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Forecast:
    forecast: pd.DataFrame  # ``FORECAST_COLUMNS``
    positions: pd.DataFrame  # ``POSITION_COLUMNS``
    params: PreseasonParams
    suspended: list[str]
    dispute: dict | None = None  # ``dispute_sensitivity``


@dataclass(frozen=True)
class Prediction:
    params: PreseasonParams
    clubs: list[Club]
    ratings: np.ndarray
    simulation: TableSimulation


def predict(history: History, params: EloParams, standings: pd.DataFrame, season: int, participants: list[str], *, n_sim: int = DEFAULT_N_SIM, seed: int = SEED) -> Prediction:
    """La predicción de pretemporada de ``season`` para ``participants``: parámetros ajustados con ``training_seasons`` (solo Aperturas completos y anteriores), clubes con lo
    jugado antes de la temporada y la simulación. Nada de ``season`` ni de lo posterior la mueve."""
    fitted = fit_preseason([build_case(history, params, standings, year) for year in training_seasons(history, season)], params)
    clubs = build_clubs(history, params, season, participants)
    ratings = preseason_ratings(clubs, fitted)
    return Prediction(fitted, clubs, ratings, simulate_table(ratings, [club.altitude for club in clubs], params, sigma=fitted.sigma, n_sim=n_sim, seed=seed))


def dispute_sensitivity(history: History, params: EloParams, base: Prediction, season: int, suspended: list[str], *, n_sim: int = DEFAULT_N_SIM, seed: int = SEED) -> dict | None:
    """Cuánto cambia la tabla si las plazas en disputa se resuelven al revés (sale el suspendido que se simula y entra el que no): la mayor diferencia de puntos y de puesto
    esperados entre los clubes que están en las dos versiones, con los mismos parámetros. ``None`` si no hay plazas en disputa."""
    current = [club.club_id for club in base.clubs]
    out = [club for club in suspended if club in current]
    inside = [club for club in suspended if club not in current]
    if not out and not inside:
        return None
    clubs = build_clubs(history, params, season, sorted((set(current) - set(out)) | set(inside)))
    ratings = preseason_ratings(clubs, base.params)
    other = simulate_table(ratings, [club.altitude for club in clubs], params, sigma=base.params.sigma, n_sim=n_sim, seed=seed)
    before = {club.club_id: i for i, club in enumerate(base.clubs)}
    after = {club.club_id: i for i, club in enumerate(clubs)}
    common = sorted(set(before) & set(after))
    points = [abs(base.simulation.points[:, before[c]].mean() - other.points[:, after[c]].mean()) for c in common]
    places = [abs(base.simulation.positions[:, before[c]].mean() - other.positions[:, after[c]].mean()) for c in common]
    return {"out": out, "in": inside, "max_points": round(float(max(points)), 2), "max_position": round(float(max(places)), 2)}


def build_preseason_forecast(
    history: History, params: EloParams, standings: pd.DataFrame, movements: pd.DataFrame, season: int, *, liga: str = "liga-1", names: dict[str, str] | None = None,
    n_sim: int = DEFAULT_N_SIM, seed: int = SEED,
) -> Forecast:
    """La simulación del primer torneo de ``season`` (que aún no tiene partidos): clubes según ``next_participants``, parámetros ajustados con todos los Aperturas anteriores y
    ``n_sim`` réplicas con semilla fija. Solo Liga 1 por ahora (``liga`` queda en la tabla para sumar Liga 2 y 3 sin cambiar el contrato)."""
    if liga != "liga-1":
        raise ValueError("la simulación de pretemporada solo está validada para la Liga 1")
    if has_played(history, season):
        raise ValueError(f"el {FIRST_TOURNAMENT} {season} ya tiene partidos jugados: no es una pretemporada")
    participants, suspended = next_participants(history.club_seasons, movements, liga, season)
    base = predict(history, params, standings, season, participants, n_sim=n_sim, seed=seed)
    clubs, ratings, fitted = base.clubs, base.ratings, base.params
    frame, matrix = summarize(clubs, ratings, base.simulation)
    names = names or {}
    frame = frame.assign(
        liga=liga, season=season, tournament=FIRST_TOURNAMENT, name=[names.get(club.club_id) for club in clubs], in_dispute=[club.club_id in suspended for club in clubs],
        n_clubs=len(clubs), n_sim=n_sim, format=FORMAT,
        model_version=MODEL_VERSION,
    )[FORECAST_COLUMNS]
    positions = pd.DataFrame(
        [{"liga": liga, "season": season, "tournament": FIRST_TOURNAMENT, "club_id": club.club_id, "position": place + 1, "probability": float(matrix[i, place])}
         for i, club in enumerate(clubs) for place in range(len(clubs))],
        columns=POSITION_COLUMNS,
    )
    return Forecast(frame, positions, fitted, suspended, dispute_sensitivity(history, params, base, season, suspended, n_sim=n_sim, seed=seed))


def preseason_errors(forecast: pd.DataFrame, positions: pd.DataFrame, tolerance: float = 1e-6, played: set[tuple[str, int, str]] | None = None) -> list[str]:
    """Reglas de las dos tablas: por torneo, cada club tiene una fila por puesto; toda probabilidad está entre 0 y 1; la de cada club suma 1 sobre los puestos y la de cada
    puesto suma 1 sobre los clubes; ``p_first``, ``p_top_half`` y ``p_bottom_half`` son la suma de sus puestos (el 1.º, la mitad de arriba y la de abajo) y el puesto esperado,
    la media de los puestos (entre 1 y n); los puntos esperados están dentro de su rango y entre 0 y 3 × (clubes - 1); ``n_sim`` es positivo y los ratings finitos. ``played``
    son los torneos ``(liga, temporada, torneo)`` que ya tienen partidos jugados: una simulación de pretemporada de uno de ellos no vale (la retroprueba no pasa por aquí)."""
    errors = []
    for (liga, season, tournament), group in forecast.groupby(["liga", "season", "tournament"]):
        where = f"{liga} {season} {tournament}"
        n = len(group)
        if played and (liga, int(season), tournament) in played:
            errors.append(f"{where}: el torneo ya tiene partidos jugados, no es una pretemporada")
        if (group["n_clubs"] != n).any():
            errors.append(f"{where}: n_clubs no coincide con las {n} filas")
        if (group["n_sim"] <= 0).any():
            errors.append(f"{where}: n_sim debe ser positivo")
        if not np.isfinite(group[["rating", "points_mean", "points_low", "points_high", "position_mean"]].to_numpy(dtype=float)).all():
            errors.append(f"{where}: rating o puntos no finitos")
        shares = group[["p_first", "p_top_half", "p_bottom_half"]].to_numpy(dtype=float)
        if not ((shares >= -tolerance) & (shares <= 1 + tolerance)).all():
            errors.append(f"{where}: probabilidades fuera de 0 a 1")
        mine = positions[(positions["liga"] == liga) & (positions["season"] == season) & (positions["tournament"] == tournament)]
        if set(mine["club_id"]) != set(group["club_id"]) or len(mine) != n * n or set(mine["position"]) != set(range(1, n + 1)):
            errors.append(f"{where}: preseason_positions no tiene una fila por club y puesto")
            continue
        if not mine["probability"].between(-tolerance, 1 + tolerance).all():
            errors.append(f"{where}: probabilidades de puesto fuera de 0 a 1")
        by_club = mine.groupby("club_id")["probability"].sum()
        by_place = mine.groupby("position")["probability"].sum()
        if (by_club - 1).abs().max() > tolerance or (by_place - 1).abs().max() > tolerance:
            errors.append(f"{where}: las probabilidades de puesto no suman 1 por club y por puesto")
        first = mine[mine["position"] == 1].set_index("club_id")["probability"]
        if (group.set_index("club_id")["p_first"] - first).abs().max() > tolerance:
            errors.append(f"{where}: p_first no coincide con el puesto 1")
        half = n // 2
        indexed = group.set_index("club_id")
        top_half = mine[mine["position"] <= half].groupby("club_id")["probability"].sum().reindex(indexed.index, fill_value=0)
        bottom_half = mine[mine["position"] > n - half].groupby("club_id")["probability"].sum().reindex(indexed.index, fill_value=0)
        if (indexed["p_top_half"] - top_half).abs().max() > tolerance or (indexed["p_bottom_half"] - bottom_half).abs().max() > tolerance:
            errors.append(f"{where}: p_top_half o p_bottom_half no coinciden con sus puestos")
        expected_place = (mine["position"] * mine["probability"]).groupby(mine["club_id"]).sum().reindex(indexed.index)
        if ((indexed["position_mean"] < 1 - tolerance) | (indexed["position_mean"] > n + tolerance)).any() or (indexed["position_mean"] - expected_place).abs().max() > 1e-4:
            errors.append(f"{where}: puesto esperado fuera de 1 a {n} o distinto de la media de sus puestos")
        top = 3 * (n - 1)
        if ((group["points_low"] > group["points_mean"] + tolerance) | (group["points_mean"] > group["points_high"] + tolerance) | (group["points_low"] < 0) | (group["points_high"] > top)).any():
            errors.append(f"{where}: puntos esperados fuera de su rango o de 0 a {top}")
        if not group["source"].isin(SOURCES).all():
            errors.append(f"{where}: source fuera de {SOURCES}")
    return errors


# --- línea de comandos ----------------------------------------------------------------------------------------------------------------------------------------------


def played_tournaments(matches: pd.DataFrame, liga: str = "liga-1") -> set[tuple[str, int, str]]:
    """Los torneos ``(liga, temporada, torneo)`` de la tabla ``matches`` del paquete con algún partido con marcador (para ``preseason_errors``)."""
    scored = matches[matches["home_score"].notna() & matches["away_score"].notna()]
    return {(liga, int(season), str(tournament)) for season, tournament in zip(scored["season"], scored["tournament"])}


def load_elo_params(path: Path) -> EloParams:
    """Los parámetros del Elo del release (``parametros_elo.json``; lo que falte, los de ``EloParams``). Ver ``ELO_PARAMS_NOTE``."""
    import json

    from gronestats.analysis.scenario import elo_settings

    saved = json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).exists() else {}
    return elo_settings({**saved.get("params", {}), "sigma": saved.get("sigma")})[0]


def make_history(
    matches: pd.DataFrame, venues: pd.DataFrame, club_seasons: pd.DataFrame, competition_matches: pd.DataFrame | None = None, final_matches: pd.DataFrame | None = None,
) -> History:
    """La historia con las tablas del paquete de Liga 1 (``matches``, ``venues``, ``club_seasons``) y, si se tiene, ``matches`` del de competiciones (sin él, ningún ascendido tiene Liga 2).

    ``final_matches`` son las llaves de fin de año (semifinales y final), que no están en ``matches``: entran como un torneo aparte (``FINAL_TOURNAMENT``) para que el Elo llegue
    hasta el último partido oficial del año. No son el Apertura (ni entrenan ni se simulan) y los penales no cuentan: un empate en el marcador es un empate."""
    from gronestats.analysis.scenario import scenario_frame

    if final_matches is not None and len(final_matches):
        finals = final_matches[~final_matches["match_id"].isin(matches["match_id"])].assign(tournament=FINAL_TOURNAMENT)
        shared = [column for column in matches.columns if column in finals.columns]
        league = pd.concat([matches[shared], finals[shared]], ignore_index=True)
    else:
        league = matches
    frame = kickoffs(scenario_frame(league, venues)).assign(date=lambda f: f["kickoff"])
    l2 = liga2_frame(competition_matches, club_seasons) if competition_matches is not None and len(competition_matches) else pd.DataFrame(columns=["season", "date", "match_id", "home_id", "away_id", "home_score", "away_score", "awarded"])
    return History(frame, l2, club_seasons, home_altitudes(matches, venues))


def club_names(club_seasons: pd.DataFrame) -> dict[str, str]:
    """El nombre más reciente de cada ``club_id``."""
    named = club_seasons.dropna(subset=["name"]).sort_values("season", kind="mergesort").drop_duplicates("club_id", keep="last")
    return {str(key): str(value) for key, value in zip(named["club_id"], named["name"])}


def backtest_summary(results: pd.DataFrame) -> dict:
    """La retroprueba resumida para el manifiesto: las temporadas y, por método, la media de cada métrica (3 decimales)."""
    metrics = [column for column in results.columns if column not in ("temporada", "metodo", "parametros")]
    means = results.groupby("metodo")[metrics].mean()
    return {
        "temporadas": sorted(int(value) for value in results["temporada"].unique()),
        "metodos": {method: {metric: (None if pd.isna(value) else round(float(value), 3)) for metric, value in row.items()} for method, row in means.iterrows()},
    }


def load_history(liga1_dir: Path, competitions_dir: Path) -> tuple[History, pd.DataFrame, pd.DataFrame, dict[str, str]]:
    """(historia, tabla oficial, movimientos, nombres) desde los paquetes publicados."""
    club_seasons = pd.read_parquet(liga1_dir / "club_seasons.parquet")
    competition = pd.read_parquet(competitions_dir / "matches.parquet") if (competitions_dir / "matches.parquet").exists() else None
    finals = pd.read_parquet(liga1_dir / "final_matches.parquet") if (liga1_dir / "final_matches.parquet").exists() else None
    history = make_history(pd.read_parquet(liga1_dir / "matches.parquet"), pd.read_parquet(liga1_dir / "venues.parquet"), club_seasons, competition, finals)
    return history, pd.read_parquet(liga1_dir / "standings.parquet"), pd.read_parquet(liga1_dir / "club_movements.parquet"), club_names(club_seasons)


def main(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Retroprueba de la simulación de pretemporada del Apertura (Liga 1).")
    parser.add_argument("--liga1-dir", type=Path, default=root / "data" / "Liga 1 Peru" / "web" / "current")
    parser.add_argument("--competitions-dir", type=Path, default=root / "data" / "competiciones" / "web" / "current")
    parser.add_argument("--elo", type=Path, default=root.parent / "docs" / "recursos-dashboard" / "datos-de-apoyo" / "title-race" / "parametros_elo.json")
    parser.add_argument("--targets", default="2024,2025,2026")
    parser.add_argument("--season", type=int, default=2027)
    args = parser.parse_args(argv)
    params = load_elo_params(args.elo)
    history, standings, movements, names = load_history(args.liga1_dir, args.competitions_dir)
    pd.set_option("display.width", 200)
    results = backtest(history, params, standings, [int(token) for token in args.targets.split(",")])
    print("=== retroprueba del Apertura (parámetros ajustados solo con Aperturas anteriores) ===")
    print(results.drop(columns=["parametros"]).round(3).to_string(index=False))
    print("\nmedia por método:")
    print(results.drop(columns=["parametros", "temporada"]).groupby("metodo").mean().round(3).to_string())
    for row in results[results["metodo"] == "modelo"].itertuples():
        print(f"  parámetros para {row.temporada}: {row.parametros}")
    result = build_preseason_forecast(history, params, standings, movements, args.season, names=names)
    print(f"\n=== Apertura {args.season}: {len(result.forecast)} clubes, suspendidos {result.suspended}, parámetros {asdict(result.params)}, plazas al revés {result.dispute} ===")
    print(result.forecast[["name", "source", "rating", "points_mean", "points_low", "points_high", "position_mean", "p_first", "p_top_half"]].sort_values("position_mean").round(3).to_string(index=False))
    clubs = build_clubs(history, params, args.season, list(result.forecast["club_id"]))
    print("\nestabilidad (mayor diferencia entre semillas, club × puesto):", stability(preseason_ratings(clubs, result.params), [club.altitude for club in clubs], params, result.params.sigma))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
