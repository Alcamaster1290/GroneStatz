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
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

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
