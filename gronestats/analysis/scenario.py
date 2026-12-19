"""Simulador de escenarios de un torneo corto: «¿y si…?» sobre el estado del torneo tras una fecha.

Reutiliza el Elo con altitud y la simulación de ``title_race`` (mismos parámetros, misma incertidumbre de rating σ y mismo orden de números aleatorios), así que sin
hipótesis la probabilidad de campeonar es exactamente la de ``title_race._title_probabilities`` con la misma semilla. Lo nuevo es:

- el estado del torneo en cualquier fecha (los partidos de fechas posteriores, o sin jugar, son los que quedan por simular);
- resultados hipotéticos para partidos concretos, que se fijan en lugar de simularse;
- la distribución de puestos y de puntos finales, no solo la probabilidad de campeonar;
- la comparación del escenario con la base (sin hipótesis) usando los mismos números aleatorios, de modo que la diferencia se debe a las hipótesis y no al ruido.

Reglas (2026-11-28):
- Un partido está jugado en la fecha F si su ``round_number`` es menor o igual que F y tiene marcador. Un aplazado sin marcador queda entre los que faltan.
- Los ratings son los del Elo partido a partido hasta ese punto (todo lo anterior al torneo más los partidos jugados del torneo); durante lo simulado no se actualizan,
  como en ``title_race``. Un partido adjudicado suma puntos pero no mueve el Elo.
- El desempate es diferencia de gol y, si sigue el empate, azar; cuando todos los partidos que quedan están fijados (por ejemplo, con los resultados reales) la tabla es
  una sola y se desempata como la oficial: diferencia de gol y goles a favor. Las sanciones de puntos no se modelan hacia adelante (``title_race`` tampoco),
  pero las de un torneo terminado, que ya son un hecho, se suman al final (``sanctions``): con los resultados reales el simulador reproduce la tabla oficial.
- Una hipótesis es un marcador fijo; la diferencia de gol del marcador cuenta para el desempate.

``tournament_state`` corta por fecha del TORNEO (``round_number``): es lo que pide el simulador «tras la fecha F», pero un aplazado de la fecha 5 jugado después de la 9 cuenta
desde el corte 5 (fuga) y uno adelantado no cuenta hasta su fecha. Para la predicción previa de un partido está ``state_as_of`` (2026-12-19), un corte por fecha y hora real:
- Solo cuenta lo que se jugó ESTRICTAMENTE antes del corte. Si el partido y el corte tienen hora, se compara la hora; si a alguno le falta (medianoche), solo cuentan los días
  anteriores (conservador: los del mismo día no se ven entre sí). Dos partidos a la misma hora nunca se ven.
- Un aplazado cuenta por la fecha en que se jugó de verdad. Uno sin fecha toma el día de la última fecha conocida de su ronda, sin hora, y queda marcado (``kickoff_estimated``).
- Los anulados no existen; los adjudicados suman en la tabla pero no mueven el Elo. El Elo usa todo lo jugado antes del corte, de cualquier torneo.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from gronestats.analysis.match_status import is_annulled, is_official_award
from gronestats.analysis.title_race import MARGIN_PROBABILITIES, Elo, EloParams, _advantage, _edge, chronological, expected_score, outcome_probabilities

LOW_PERCENTILE, HIGH_PERCENTILE = 10, 90  # rango de puntos finales que se muestra: el 80 % central de las simulaciones
PODIUM = 3


@dataclass(frozen=True)
class Fixture:
    """Un partido que falta por jugar (o que, en un torneo terminado, se jugó después de la fecha elegida)."""

    match_id: int
    round_number: int | None
    home_id: int
    away_id: int
    edge: float
    real: tuple[int, int] | None  # marcador real si ya se jugó (solo si el torneo se mira desde una fecha anterior)


@dataclass(frozen=True)
class TournamentState:
    season: int
    tour: str
    cut_round: int
    teams: list[int]
    ratings: np.ndarray
    points: np.ndarray
    goal_diff: np.ndarray
    goals_for: np.ndarray
    played: np.ndarray
    fixtures: list[Fixture]


@dataclass(frozen=True)
class ScenarioResult:
    teams: list[int]
    p_title: np.ndarray
    p_title_base: np.ndarray
    p_podium: np.ndarray
    p_position: np.ndarray  # equipos × puestos (fila: equipo; columna: puesto 1..n)
    points_mean: np.ndarray
    points_low: np.ndarray
    points_high: np.ndarray
    expected_position: np.ndarray
    fixture_probabilities: list[tuple[float, float, float]]  # local, empate, visita según los ratings, sin incertidumbre


def _score_points(home: int, away: int) -> tuple[int, int]:
    return (3, 0) if home > away else (1, 1) if home == away else (0, 3)


def tournament_state(matches: pd.DataFrame, params: EloParams, season: int, tour: str, cut_round: int) -> TournamentState:
    """Estado del torneo tras la fecha ``cut_round`` (0 = antes del primer partido). ``matches`` trae todos los partidos de todas las temporadas, sin anulados, con
    ``season, tour, round_number, date, match_id, home_id, away_id, home_score, away_score, awarded`` y ``altitude_edge``."""
    ordered = chronological(matches)
    mine = ordered[(ordered["season"] == season) & (ordered["tour"] == tour)].reset_index(drop=True)
    if mine.empty:
        raise ValueError(f"no hay partidos del {tour} {season}")
    first = mine.iloc[0]
    earlier = ordered[(ordered["date"] < first["date"]) | ((ordered["date"] == first["date"]) & (ordered["match_id"] < first["match_id"]))]
    earlier = earlier[earlier["home_score"].notna() & ~earlier["awarded"]]
    elo = Elo(params)
    for row in earlier.itertuples():
        elo.new_season(row.season)
        elo.update(int(row.home_id), int(row.away_id), row.home_score, row.away_score, _edge(row))
    elo.new_season(season)

    teams = sorted(set(mine["home_id"].astype(int)) | set(mine["away_id"].astype(int)))
    index = {team: position for position, team in enumerate(teams)}
    for team in teams:
        elo.rating(team)
    points, goal_diff, goals_for, played = np.zeros(len(teams)), np.zeros(len(teams)), np.zeros(len(teams)), np.zeros(len(teams), dtype=int)
    has_score = (mine["home_score"].notna() & mine["away_score"].notna()).to_numpy()
    in_cut = (mine["round_number"] <= cut_round).fillna(False).to_numpy()
    fixtures: list[Fixture] = []
    for position, row in enumerate(mine.itertuples()):
        home, away = int(row.home_id), int(row.away_id)
        if has_score[position] and in_cut[position]:
            if not row.awarded:
                elo.update(home, away, row.home_score, row.away_score, _edge(row))
            h, a = index[home], index[away]
            won_home, won_away = _score_points(int(row.home_score), int(row.away_score))
            points[h] += won_home
            points[a] += won_away
            goal_diff[h] += row.home_score - row.away_score
            goal_diff[a] -= row.home_score - row.away_score
            goals_for[h] += row.home_score
            goals_for[a] += row.away_score
            played[h] += 1
            played[a] += 1
        else:
            real = (int(row.home_score), int(row.away_score)) if has_score[position] else None
            fixtures.append(Fixture(int(row.match_id), None if pd.isna(row.round_number) else int(row.round_number), home, away, _edge(row), real))
    ratings = np.array([elo.rating(team) for team in teams])
    return TournamentState(season, tour, cut_round, teams, ratings, points, goal_diff, goals_for, played, fixtures)


def simulate_scenario(
    state: TournamentState, params: EloParams, fixed: dict[int, tuple[int, int]] | None = None, *, n_sim: int = 3000, sigma: float = 120.0, seed: int = 7, sanctions: dict[int, int] | None = None
) -> ScenarioResult:
    """Simula lo que falta del torneo ``n_sim`` veces. ``fixed`` fija el marcador de partidos que faltan (los demás se simulan con el Elo).

    La base (sin hipótesis) y el escenario comparten ratings, tiradas y desempates al azar: la diferencia entre ambos es el efecto de las hipótesis.
    Sin ``fixed`` ni ``sanctions``, la base es idéntica a ``title_race._title_probabilities`` con la misma semilla. ``sanctions`` (equipo -> puntos, negativos si se quitan)
    se suma a los puntos finales de cada simulación: son las sanciones oficiales que ya se conocen de un torneo terminado."""
    fixed = fixed or {}
    rng = np.random.default_rng(seed)
    n_teams = len(state.teams)
    index = {team: position for position, team in enumerate(state.teams)}
    noise = sigma * rng.standard_normal((n_sim, n_teams)) if sigma else np.zeros((n_sim, n_teams))
    ratings = state.ratings + noise
    base_points, base_diff = np.tile(state.points, (n_sim, 1)), np.tile(state.goal_diff, (n_sim, 1))
    scenario_points, scenario_diff = base_points.copy(), base_diff.copy()
    scenario_goals = np.tile(state.goals_for, (n_sim, 1))  # solo desempata si no queda nada por simular
    probabilities: list[tuple[float, float, float]] = []

    for fixture in state.fixtures:
        h, a = index[fixture.home_id], index[fixture.away_id]
        advantage = _advantage(params, fixture.edge)
        expected = expected_score(ratings[:, h], ratings[:, a], advantage)
        draw = params.draw_max * 4 * expected * (1 - expected)
        p_home = expected - draw / 2
        roll = rng.random(n_sim)
        home_win, away_win = roll < p_home, roll >= p_home + draw
        margin = rng.choice([1, 2, 3], size=n_sim, p=MARGIN_PROBABILITIES)
        swing = margin * (home_win.astype(int) - away_win.astype(int))
        tie = ~home_win & ~away_win
        base_points[:, h] += 3 * home_win + tie
        base_points[:, a] += 3 * away_win + tie
        base_diff[:, h] += swing
        base_diff[:, a] -= swing
        if fixture.match_id in fixed:
            home_goals, away_goals = fixed[fixture.match_id]
            won_home, won_away = _score_points(home_goals, away_goals)
            scenario_points[:, h] += won_home
            scenario_points[:, a] += won_away
            scenario_diff[:, h] += home_goals - away_goals
            scenario_diff[:, a] -= home_goals - away_goals
            scenario_goals[:, h] += home_goals
            scenario_goals[:, a] += away_goals
        else:
            scenario_points[:, h] += 3 * home_win + tie
            scenario_points[:, a] += 3 * away_win + tie
            scenario_diff[:, h] += swing
            scenario_diff[:, a] -= swing
        mean_expected = float(expected_score(state.ratings[h], state.ratings[a], advantage))
        win, drawn, lose = outcome_probabilities(mean_expected, params.draw_max)
        probabilities.append((float(win), float(drawn), float(lose)))

    tiebreak = rng.random(base_points.shape)
    if sanctions:
        adjustment = np.array([sanctions.get(team, 0) for team in state.teams], dtype=float)
        base_points = base_points + adjustment
        scenario_points = scenario_points + adjustment

    def standings(points: np.ndarray, diff: np.ndarray, goals: np.ndarray | None = None) -> np.ndarray:
        """Puesto (0 = campeón) de cada equipo en cada simulación: puntos, diferencia de gol y azar; con ``goals`` (tabla ya conocida), también los goles a favor antes del azar."""
        key = points * 1e4 + diff * 10 + tiebreak if goals is None else points * 1e6 + diff * 1e3 + goals + tiebreak * 0.5
        order = np.argsort(-key, axis=1, kind="stable")
        position = np.empty_like(order)
        position[np.arange(n_sim)[:, None], order] = np.arange(n_teams)
        return position

    known = all(fixture.match_id in fixed for fixture in state.fixtures)  # todo fijado: la tabla es una sola y se desempata como la oficial
    scenario_position = standings(scenario_points, scenario_diff, scenario_goals if known else None)
    base_position = scenario_position if not fixed else standings(base_points, base_diff, np.tile(state.goals_for, (n_sim, 1)) if not state.fixtures else None)
    p_position = np.stack([(scenario_position == place).mean(axis=0) for place in range(n_teams)], axis=1)
    return ScenarioResult(
        teams=state.teams,
        p_title=p_position[:, 0],
        p_title_base=(base_position == 0).mean(axis=0),
        p_podium=p_position[:, : min(PODIUM, n_teams)].sum(axis=1),
        p_position=p_position,
        points_mean=scenario_points.mean(axis=0),
        points_low=np.percentile(scenario_points, LOW_PERCENTILE, axis=0),
        points_high=np.percentile(scenario_points, HIGH_PERCENTILE, axis=0),
        expected_position=scenario_position.mean(axis=0) + 1,
        fixture_probabilities=probabilities,
    )


# --- estado «a una fecha y hora», estricto (sin fuga) --------------------------------------------------------------------


def _has_time(when: pd.Series) -> pd.Series:
    return when.notna() & ((when.dt.hour != 0) | (when.dt.minute != 0) | (when.dt.second != 0))


def kickoffs(matches: pd.DataFrame) -> pd.DataFrame:
    """Copia de ``matches`` sin anulados y con ``kickoff`` (la fecha real, o el día de su ronda si no tiene), ``timed`` (si se sabe la hora) y ``kickoff_estimated``.
    Si no trae ``awarded``, se deduce de ``status``."""
    frame = matches
    if "status" in frame.columns:
        frame = frame[~is_annulled(frame["status"])]
    frame = frame.copy()
    if "awarded" not in frame.columns:
        frame["awarded"] = is_official_award(frame["status"]) if "status" in frame.columns else False
    when = pd.to_datetime(frame["date"])
    estimated = when.isna()
    if estimated.any():
        fallback = when.groupby([frame["season"], frame["tour"], frame["round_number"]]).transform("max").dt.normalize()
        when = when.fillna(fallback)
    frame["kickoff"] = when
    frame["timed"] = _has_time(when) & ~estimated
    frame["kickoff_estimated"] = estimated & when.notna()
    return frame


def known_before(frame: pd.DataFrame, before: pd.Timestamp, before_timed: bool) -> pd.Series:
    """¿El partido ya se había jugado antes de ``before``? Con hora en los dos, por hora; si a alguno le falta, solo los días anteriores. Sin fecha: no."""
    earlier_day = (frame["kickoff"].dt.normalize() < before.normalize()).fillna(False)
    if not before_timed:
        return earlier_day
    return earlier_day | (frame["timed"] & (frame["kickoff"] < before)).fillna(False)


@dataclass(frozen=True)
class EloStart:
    """El Elo tras todo lo jugado en días anteriores a ``until``: un atajo para muchos cortes de ``state_as_of`` desde ``until`` en adelante (no recorre la historia cada vez)."""

    until: pd.Timestamp
    ratings: dict[int, float]
    season: int | None
    applied: frozenset[int]


def elo_start(matches: pd.DataFrame, params: EloParams, until) -> EloStart:
    """El Elo con los partidos jugados en días anteriores a ``until`` (``matches`` ya pasado por ``kickoffs``), en orden. En ``(kickoff, match_id)`` son un prefijo de todo
    lo que conoce un corte posterior, así que ``state_as_of`` puede seguir desde aquí sin cambiar el orden de las actualizaciones."""
    until = pd.Timestamp(until).normalize()
    ordered = matches.sort_values(["kickoff", "match_id"], kind="mergesort")
    scored = ordered["home_score"].notna() & ordered["away_score"].notna()
    applied = ordered[known_before(ordered, until, False) & scored]
    elo = Elo(params)
    for row in applied[~applied["awarded"].to_numpy(dtype=bool)].itertuples():
        elo.new_season(row.season)
        elo.update(int(row.home_id), int(row.away_id), row.home_score, row.away_score, _edge(row))
    return EloStart(until, dict(elo.ratings), elo.season, frozenset(int(value) for value in applied["match_id"]))


def state_as_of(
    matches: pd.DataFrame, params: EloParams, season: int, tour: str, before, *, before_timed: bool | None = None, start: EloStart | None = None
) -> TournamentState:
    """Estado del torneo justo antes de ``before`` (fecha y hora): ver las reglas del docstring del módulo. ``matches`` es como el de ``tournament_state`` (puede traer
    ``status``) o ya pasado por ``kickoffs``. ``before_timed`` dice si el corte tiene hora (por omisión, si no es medianoche). ``cut_round`` es la fecha más alta que cuenta.
    ``start`` (de ``elo_start``, con los mismos ``matches``) evita recorrer otra vez la historia; tiene que ser de un día no posterior al del corte."""
    frame = matches if "kickoff" in matches.columns else kickoffs(matches)
    before = pd.Timestamp(before)
    if before_timed is None:
        before_timed = bool(before.hour or before.minute or before.second)
    ordered = frame.sort_values(["kickoff", "match_id"], kind="mergesort").reset_index(drop=True)
    scored = (ordered["home_score"].notna() & ordered["away_score"].notna()).to_numpy()
    known = known_before(ordered, before, before_timed).to_numpy() & scored
    in_tour = ((ordered["season"] == season) & (ordered["tour"] == tour)).to_numpy()
    if not in_tour.any():
        raise ValueError(f"no hay partidos del {tour} {season}")

    elo = Elo(params)
    walk = known & ~ordered["awarded"].to_numpy(dtype=bool)
    if start is not None:
        if before.normalize() < start.until:
            raise ValueError("el punto de partida del Elo es posterior al corte")
        elo.ratings, elo.season = dict(start.ratings), start.season
        walk &= ~ordered["match_id"].isin(start.applied).to_numpy()
    for row in ordered[walk].itertuples():
        elo.new_season(row.season)
        elo.update(int(row.home_id), int(row.away_id), row.home_score, row.away_score, _edge(row))
    elo.new_season(season)

    mine = ordered[in_tour]
    teams = sorted(set(mine["home_id"].astype(int)) | set(mine["away_id"].astype(int)))
    index = {team: position for position, team in enumerate(teams)}
    points, goal_diff, goals_for, played = np.zeros(len(teams)), np.zeros(len(teams)), np.zeros(len(teams)), np.zeros(len(teams), dtype=int)
    fixtures: list[Fixture] = []
    cut_round = 0
    for position, row in zip(np.flatnonzero(in_tour), mine.itertuples()):
        home, away = int(row.home_id), int(row.away_id)
        if known[position]:
            h, a = index[home], index[away]
            won_home, won_away = _score_points(int(row.home_score), int(row.away_score))
            points[h] += won_home
            points[a] += won_away
            goal_diff[h] += row.home_score - row.away_score
            goal_diff[a] -= row.home_score - row.away_score
            goals_for[h] += row.home_score
            goals_for[a] += row.away_score
            played[h] += 1
            played[a] += 1
            if not pd.isna(row.round_number):
                cut_round = max(cut_round, int(row.round_number))
        else:
            real = (int(row.home_score), int(row.away_score)) if scored[position] else None
            fixtures.append(Fixture(int(row.match_id), None if pd.isna(row.round_number) else int(row.round_number), home, away, _edge(row), real))
    ratings = np.array([elo.rating(team) for team in teams])
    return TournamentState(season, tour, cut_round, teams, ratings, points, goal_diff, goals_for, played, fixtures)


# --- el estado de los partidos y del modelo, a partir de las tablas del bundle ---------------------------------------------


def scenario_frame(matches: pd.DataFrame, venues: pd.DataFrame) -> pd.DataFrame:
    """Los partidos de todas las temporadas como los pide ``tournament_state``: sin anulados, con ``tour``, ``awarded`` y la ventaja de altitud (``title_race.altitude_edge``:
    metros que el estadio supera a la sede habitual del visitante, la mediana de sus partidos de local). ``matches`` y ``venues`` son las tablas del bundle."""
    frame = matches[["season", "tournament", "round_number", "match_id", "status", "home_id", "away_id", "home_score", "away_score", "date", "estadio", "ciudad"]].rename(columns={"tournament": "tour"})
    frame = frame.merge(venues[["estadio", "ciudad", "altitud_msnm"]].drop_duplicates(["estadio", "ciudad"]), on=["estadio", "ciudad"], how="left")
    frame = frame[~is_annulled(frame["status"])].copy()
    frame["awarded"] = is_official_award(frame["status"])
    frame["date"] = pd.to_datetime(frame["date"])
    venue = frame["altitud_msnm"].astype(float)
    base = venue.groupby(frame["home_id"]).median()
    frame["altitude_edge"] = (venue - frame["away_id"].map(base)).clip(lower=0)
    return frame.drop(columns=["altitud_msnm", "estadio", "ciudad"]).reset_index(drop=True)


DEFAULT_SIGMA = 120.0


def elo_settings(saved: dict | None) -> tuple[EloParams, float]:
    """Parámetros del Elo y σ del rating guardados con el release (``model_runs``); lo que falte toma el valor de ``EloParams`` y σ = 120."""
    saved = saved or {}
    fields = {name: float(saved[name]) for name in ("k", "home", "altitude", "regression", "draw_max", "initial") if saved.get(name) is not None}
    return EloParams(**fields), float(saved.get("sigma") or DEFAULT_SIGMA)


# --- probabilidad de campeonar fecha a fecha, del torneo corto y del acumulado ------------------------------------------------

SHORT_TOURNAMENTS = ("Apertura", "Clausura")


def combined_state(first: TournamentState, second: TournamentState, params: EloParams, season_cut: int) -> TournamentState:
    """El año como una sola tabla (la acumulada): puntos, diferencia y goles de los dos torneos y los partidos que faltan de ambos. Los ratings son los del estado más
    reciente (el del segundo torneo si ya empezó, si no el del primero): lo que falta del segundo torneo se simula con la fuerza que se conocía en ese momento."""
    teams = sorted(set(first.teams) | set(second.teams))
    index = {team: position for position, team in enumerate(teams)}

    def spread(state: TournamentState, values: np.ndarray, default: float = 0.0) -> np.ndarray:
        out = np.full(len(teams), default, dtype=float)
        for position, team in enumerate(state.teams):
            out[index[team]] = values[position]
        return out

    latest, other = (second, first) if second.cut_round > 0 else (first, second)
    ratings = spread(other, other.ratings, params.initial)
    for position, team in enumerate(latest.teams):
        ratings[index[team]] = latest.ratings[position]
    played = spread(first, first.played.astype(float)) + spread(second, second.played.astype(float))
    return TournamentState(
        first.season, "Acumulada", season_cut, teams, ratings, spread(first, first.points) + spread(second, second.points), spread(first, first.goal_diff) + spread(second, second.goal_diff),
        spread(first, first.goals_for) + spread(second, second.goals_for), played.astype(int), first.fixtures + second.fixtures,
    )


def _progress(group: pd.DataFrame) -> tuple[int, int, bool]:
    """Fecha más avanzada con algún marcador, última fecha del torneo y si ya terminó."""
    scored = group["home_score"].notna() & group["away_score"].notna()
    return (int(group.loc[scored, "round_number"].max()) if scored.any() else 0), int(group["round_number"].max()), bool(scored.all())


def title_odds(
    matches: pd.DataFrame, params: EloParams, season: int, *, sigma: float = DEFAULT_SIGMA, n_sim: int = 3000, seed: int = 7, sanctions: dict[str, dict[int, int]] | None = None
) -> pd.DataFrame:
    """Probabilidad de campeonar de cada equipo tras cada fecha, del Apertura, del Clausura y de la acumulada (terminar primero entre los dos torneos).

    Una fila por (torneo, fecha, equipo) con ``p_title`` y ``points`` (los de los partidos; en la última fecha de un torneo terminado, con su sanción). Las fechas van de 0 (antes del primer partido) a la última con marcador; la acumulada
    cuenta las fechas del Apertura y después las del Clausura (con el Apertura ya terminado). Todas las fechas de un torneo usan la misma semilla, de modo que la curva no
    tiembla por el azar de cada simulación. ``sanctions`` (torneo -> equipo -> puntos) se aplica solo en la última fecha de un torneo terminado, como en las tablas oficiales.

    Ojo (2026-12-19): el corte es por fecha del torneo (``tournament_state``), así que un aplazado de la fecha 5 jugado después de la 9 ya cuenta en el punto de la fecha 5
    de la curva. No se corrige aquí: el eje del gráfico es «tras la fecha F» y un corte por hora necesita decidir qué hora es «el final de la fecha F» (la de su último
    partido sin aplazar), lo que cambia todas las curvas publicadas. La predicción previa por partido, sin esa fuga, es ``match_forecast`` (``state_as_of``)."""
    sanctions = sanctions or {}
    mine = matches[matches["season"] == season]
    groups = {tour: mine[mine["tour"] == tour] for tour in SHORT_TOURNAMENTS if not mine[mine["tour"] == tour].empty}
    progress = {tour: _progress(group) for tour, group in groups.items()}
    states: dict[tuple[str, int], TournamentState] = {}

    def state_of(tour: str, cut: int) -> TournamentState:
        if (tour, cut) not in states:
            states[(tour, cut)] = tournament_state(matches, params, season, tour, cut)
        return states[(tour, cut)]

    rows: list[dict] = []

    def add(label: str, cut: int, state: TournamentState, last: bool) -> None:
        applied = sanctions.get(label) if last else None
        result = simulate_scenario(state, params, None, n_sim=n_sim, sigma=sigma, seed=seed, sanctions=applied)
        for position, team in enumerate(state.teams):
            points = int(state.points[position]) + (applied or {}).get(team, 0)  # la última fecha lleva la sanción, como la tabla oficial
            rows.append({"season": season, "tournament": label, "round": cut, "team_id": team, "p_title": float(result.p_title[position]), "points": points})

    for tour, (done, last_round, complete) in progress.items():
        for cut in range(done + 1):
            add(tour, cut, state_of(tour, cut), complete and cut == last_round)
    if len(groups) == 2:
        (done_a, last_a, complete_a), (done_c, last_c, complete_c) = progress["Apertura"], progress["Clausura"]
        frames = done_a if done_c == 0 else last_a + done_c  # Clausura sin empezar: solo las fechas del Apertura
        for cut in range(frames + 1):
            first = state_of("Apertura", min(cut, last_a))
            second = state_of("Clausura", max(0, cut - last_a))
            add("Acumulada", cut, combined_state(first, second, params, cut), complete_a and complete_c and cut == last_a + last_c)
    return pd.DataFrame(rows, columns=["season", "tournament", "round", "team_id", "p_title", "points"])


def match_points(group: pd.DataFrame) -> dict[int, int]:
    """Puntos que cada equipo sumó en los partidos con marcador de ``group`` (los de un torneo, o de los dos en la acumulada)."""
    earned: dict[int, int] = {}
    for item in group[group["home_score"].notna() & group["away_score"].notna()].itertuples():
        won_home, won_away = _score_points(int(item.home_score), int(item.away_score))
        earned[int(item.home_id)] = earned.get(int(item.home_id), 0) + won_home
        earned[int(item.away_id)] = earned.get(int(item.away_id), 0) + won_away
    return earned


def sanctions_from_table(group: pd.DataFrame, official: dict[int, int]) -> dict[int, int]:
    """Sanciones de puntos de un torneo terminado: lo que la tabla oficial (``official``: equipo -> puntos) suma o resta frente a los puntos de los partidos."""
    earned = match_points(group)
    return {team: points - earned.get(team, 0) for team, points in official.items() if points != earned.get(team, 0)}
