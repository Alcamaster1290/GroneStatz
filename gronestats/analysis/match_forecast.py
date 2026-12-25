"""Predicción previa por partido de los torneos cortos (Apertura y Clausura): lo que decía el modelo justo ANTES de cada partido, y cómo quedó justo después.

Una fila por partido jugado o con fecha programada (``build_match_forecasts``):

- ``as_of``: el corte, que es la fecha y hora del partido (o su día, si no tiene hora). El «antes» es ``scenario.state_as_of`` en ese corte: solo cuenta lo jugado
  estrictamente antes, con las reglas de ese módulo (aplazados por su fecha real, los del mismo día sin hora o a la misma hora no se ven, anulados fuera, adjudicados
  sin Elo). Sin fecha ni marcador no hay fila; con marcador y sin fecha, el corte es el día de su ronda y la fila queda marcada (``as_of_estimated``).
- ``rating_home``/``rating_away`` y el 1X2 (``p_home``, ``p_draw``, ``p_away``): los ratings de ese estado y ``expected_score``/``outcome_probabilities`` con la ventaja de local
  y de altitud de siempre (``title_race._advantage``), sin la incertidumbre σ.
- ``p_title_*_before``: probabilidad de ganar el torneo corto del partido (terminar primero; desempate por diferencia de gol y azar, y por goles a favor cuando ya no
  queda nada por jugar), la misma semántica de ``title_probability`` y de la base de ``scenario.simulate_scenario``. No modela sanciones de puntos (``title_probability``
  tampoco; ``title_odds`` solo las suma en la última fecha de un torneo terminado).
- ``p_title_*_after``: el estado AL TERMINAR el partido (2026-12-19): todo lo jugado hasta su hora inclusive (``scenario.state_at``), es decir, el «antes» más ese partido y los
  que empezaron a su misma hora (terminan a la vez); uno que empieza después no entra. Sin hora, el bloque es su día entero. Así, tras la última fecha simultánea de un torneo
  el «después» es la tabla final y el campeón tiene 1. Solo si se jugó.

Números aleatorios comunes: cada llamada siembra una vez el ruido de rating de cada equipo, la tirada de cada partido del torneo (por ``match_id``) y el desempate; todos los
estados usan los mismos números, así que el antes y el después de un partido difieren solo por lo que se jugó en ese bloque, no por el azar. Por eso las cifras no son idénticas a las de
``simulate_scenario`` con la misma semilla (otro orden de sorteo), pero sí lo es su distribución.

Costo: una simulación por corte distinto para el «antes» (los partidos a la misma hora, o del mismo día sin hora, comparten estado) y una por bloque de hora jugado para el
«después» (los partidos del mismo bloque lo comparten).

``build_title_tables`` (2026-12-19) saca de esos mismos estados las tablas ``title_probability`` y ``match_importance`` del release, sin simular nada más:

- ``title_probability``: por torneo, una fila ``k = 0`` por equipo (el «antes» del primer partido del torneo) y, por cada partido jugado, una fila para cada uno de sus dos
  equipos con el «después» de ese partido: ``p_title`` (= ``p_title_*_after``), ``points`` y ``rating`` de ese estado y ``k`` = partidos del equipo conocidos tras él. Dos
  partidos a la misma hora no se ven en el «antes»; su «después» es el mismo (el del bloque terminado). Hasta el 2026-12-19 era una tabla publicada a mano que iba partido a
  partido en orden de ``(fecha, match_id)``, así que el segundo de dos partidos simultáneos ya veía al primero.
- ``match_importance``: por cada partido jugado y cada uno de sus equipos, ``title_race.importance_band`` con los puntos del equipo justo antes (``points_before``), sus
  partidos conocidos a esa hora (``matches_before``) y los que le quedan (``matches_remaining``: los de su calendario que todavía no se conocían, este incluido; un aplazado
  pendiente sigue quedando).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from gronestats.analysis.scenario import DEFAULT_SIGMA, SHORT_TOURNAMENTS, Fixture, TournamentState, _seen_at, elo_start, kickoffs, state_as_of, state_at
from gronestats.analysis.title_race import BAND_NAMES, MARGIN_PROBABILITIES, EloParams, _advantage, _edge, expected_score, goal_multiplier, importance_band, outcome_probabilities

MODEL_VERSION = "elo-asof-1"
COLUMNS = [
    "season", "tournament", "match_id", "as_of", "as_of_estimated", "home_id", "away_id", "rating_home", "rating_away", "p_home", "p_draw", "p_away",
    "p_title_home_before", "p_title_away_before", "p_title_home_after", "p_title_away_after", "model_version",
]
PROBABILITY_COLUMNS = ["season", "tournament", "match_id", "team_id", "k", "p_title", "points", "rating"]  # las de ``title_probability``
IMPORTANCE_COLUMNS = [  # las de ``match_importance``
    "season", "tournament", "match_id", "round_number", "team_id", "matches_before", "points_before", "matches_remaining", "threshold_used", "points_needed", "lives", "band", "band_name",
]


@dataclass(frozen=True)
class CommonDraws:
    """Los números al azar de un torneo, sorteados una vez: ruido de rating por equipo, tirada y margen por partido, y desempate."""

    teams: list[int]
    noise: np.ndarray  # simulaciones × equipos
    roll: dict[int, np.ndarray]
    margin: dict[int, np.ndarray]
    tiebreak: np.ndarray  # simulaciones × equipos

    @classmethod
    def draw(cls, teams: list[int], match_ids: list[int], *, n_sim: int, sigma: float, seed: int) -> "CommonDraws":
        rng = np.random.default_rng(seed)
        noise = sigma * rng.standard_normal((n_sim, len(teams))) if sigma else np.zeros((n_sim, len(teams)))
        roll, margin = {}, {}
        for match_id in match_ids:
            roll[match_id] = rng.random(n_sim)
            margin[match_id] = rng.choice([1, 2, 3], size=n_sim, p=MARGIN_PROBABILITIES)
        return cls(teams, noise, roll, margin, rng.random((n_sim, len(teams))))


def title_chances(state: TournamentState, params: EloParams, draws: CommonDraws) -> np.ndarray:
    """Probabilidad de ganar el torneo de cada equipo de ``state`` (en su orden), simulando lo que falta con los números de ``draws``. Suma 1."""
    if state.teams != draws.teams:
        raise ValueError("los equipos del estado y de los números al azar no coinciden")
    n_sim, n_teams = draws.noise.shape
    index = {team: position for position, team in enumerate(state.teams)}
    ratings = state.ratings + draws.noise
    points, diff, goals = np.tile(state.points, (n_sim, 1)), np.tile(state.goal_diff, (n_sim, 1)), np.tile(state.goals_for, (n_sim, 1))
    for fixture in state.fixtures:
        h, a = index[fixture.home_id], index[fixture.away_id]
        expected = expected_score(ratings[:, h], ratings[:, a], _advantage(params, fixture.edge))
        draw = params.draw_max * 4 * expected * (1 - expected)
        p_home = expected - draw / 2
        roll = draws.roll[fixture.match_id]
        home_win, away_win = roll < p_home, roll >= p_home + draw
        tie = ~home_win & ~away_win
        swing = draws.margin[fixture.match_id] * (home_win.astype(int) - away_win.astype(int))
        points[:, h] += 3 * home_win + tie
        points[:, a] += 3 * away_win + tie
        diff[:, h] += swing
        diff[:, a] -= swing
    key = points * 1e4 + diff * 10 + draws.tiebreak if state.fixtures else points * 1e6 + diff * 1e3 + goals + draws.tiebreak * 0.5  # como ``simulate_scenario``
    return np.bincount(key.argmax(axis=1), minlength=n_teams) / n_sim


def with_match(state: TournamentState, params: EloParams, match_id: int, home_goals: int, away_goals: int, awarded: bool) -> TournamentState:
    """``state`` más un partido que en ``state`` todavía estaba por jugar: suma puntos y goles y, si no es adjudicado, mueve el Elo de los dos equipos."""
    fixture: Fixture = next(item for item in state.fixtures if item.match_id == match_id)
    index = {team: position for position, team in enumerate(state.teams)}
    h, a = index[fixture.home_id], index[fixture.away_id]
    ratings, points, goal_diff, goals_for, played = state.ratings.copy(), state.points.copy(), state.goal_diff.copy(), state.goals_for.copy(), state.played.copy()
    if not awarded:  # la misma cuenta que ``title_race.Elo.update``
        expected = expected_score(ratings[h], ratings[a], _advantage(params, fixture.edge))
        actual = 1.0 if home_goals > away_goals else 0.5 if home_goals == away_goals else 0.0
        delta = params.k * goal_multiplier(abs(home_goals - away_goals)) * (actual - expected)
        ratings[h], ratings[a] = ratings[h] + delta, ratings[a] - delta
    won_home, won_away = (3, 0) if home_goals > away_goals else (1, 1) if home_goals == away_goals else (0, 3)
    points[h] += won_home
    points[a] += won_away
    goal_diff[h] += home_goals - away_goals
    goal_diff[a] -= home_goals - away_goals
    goals_for[h] += home_goals
    goals_for[a] += away_goals
    played[h] += 1
    played[a] += 1
    fixtures = [item for item in state.fixtures if item.match_id != match_id]
    cut = max(state.cut_round, fixture.round_number or 0)
    return TournamentState(state.season, state.tour, cut, state.teams, ratings, points, goal_diff, goals_for, played, fixtures)


@dataclass(frozen=True)
class TitleTables:
    """Las tres tablas que salen de los mismos estados estrictos: ``forecast`` (``COLUMNS``), ``probability`` (``PROBABILITY_COLUMNS``) e ``importance``
    (``IMPORTANCE_COLUMNS``)."""

    forecast: pd.DataFrame
    probability: pd.DataFrame
    importance: pd.DataFrame


def build_match_forecasts(
    matches: pd.DataFrame, params: EloParams, season: int, *, sigma: float = DEFAULT_SIGMA, n_sim: int = 3000, seed: int = 7
) -> pd.DataFrame:
    """La predicción previa (y la posterior) de cada partido del Apertura y el Clausura de ``season``. ``matches`` trae todas las temporadas, como ``scenario_frame``
    (con ``status`` si se quiere dejar fuera a los anulados). Ver el docstring del módulo para las columnas."""
    return build_title_tables(matches, params, season, sigma=sigma, n_sim=n_sim, seed=seed).forecast


def build_title_tables(
    matches: pd.DataFrame, params: EloParams, season: int, *, sigma: float = DEFAULT_SIGMA, n_sim: int = 3000, seed: int = 7
) -> TitleTables:
    """La predicción previa por partido, la probabilidad de título tras cada partido (``title_probability``) y la importancia de cada partido para cada equipo
    (``match_importance``) del Apertura y el Clausura de ``season``, con los MISMOS estados estrictos y números al azar (ver el docstring del módulo). Las dos últimas no
    cuestan simulaciones de más: son el «después» (estado al terminar el bloque de hora del partido) y el «antes» (estricto) que ya calcula la predicción."""
    frame = kickoffs(matches)
    rows: list[dict] = []
    probability: list[dict] = []
    importance: list[dict] = []
    for tour in SHORT_TOURNAMENTS:
        mine = frame[(frame["season"] == season) & (frame["tour"] == tour)].sort_values(["kickoff", "match_id"], kind="mergesort")
        if mine.empty:
            continue
        teams = sorted(set(mine["home_id"].astype(int)) | set(mine["away_id"].astype(int)))
        scheduled = pd.concat([mine["home_id"], mine["away_id"]]).astype(int).value_counts().to_dict()  # partidos de cada equipo en el torneo (sin anulados)
        draws = CommonDraws.draw(teams, [int(value) for value in mine["match_id"]], n_sim=n_sim, sigma=sigma, seed=seed)
        before: dict[tuple[pd.Timestamp, bool], tuple[TournamentState, np.ndarray]] = {}
        ended: dict[pd.Timestamp, tuple[TournamentState, np.ndarray]] = {}  # el estado al terminar cada bloque de hora (o de día, sin hora)
        start = elo_start(frame, params, mine["kickoff"].min()) if mine["kickoff"].notna().any() else None  # la historia anterior al torneo, una sola vez
        mine = mine.assign(seen_at=_seen_at(mine))
        for row in mine[mine["kickoff"].notna()].itertuples():
            key = (row.kickoff, bool(row.timed))
            if key not in before:
                state = state_as_of(frame, params, season, tour, row.kickoff, before_timed=bool(row.timed), start=start)
                before[key] = (state, title_chances(state, params, draws))
                if len(before) == 1:  # k = 0: antes del primer partido del torneo
                    probability += [
                        {"season": season, "tournament": tour, "match_id": None, "team_id": team, "k": int(state.played[i]), "p_title": float(before[key][1][i]),
                         "points": int(state.points[i]), "rating": float(state.ratings[i])}
                        for i, team in enumerate(state.teams)
                    ]
            state, chances = before[key]
            index = {team: position for position, team in enumerate(state.teams)}
            h, a = index[int(row.home_id)], index[int(row.away_id)]
            mean = float(expected_score(state.ratings[h], state.ratings[a], _advantage(params, _edge(row))))
            p_home, p_draw, p_away = (float(value) for value in outcome_probabilities(mean, params.draw_max))
            after = (float("nan"), float("nan"))
            if not pd.isna(row.home_score) and not pd.isna(row.away_score):
                if row.seen_at not in ended:  # todo lo que empezó a esta hora o antes ya terminó; lo que empieza después, no
                    finished = state_at(frame, params, season, tour, row.seen_at, start=start)
                    ended[row.seen_at] = (finished, title_chances(finished, params, draws))
                later, after_chances = ended[row.seen_at]
                after = (float(after_chances[h]), float(after_chances[a]))
                for i in (h, a):
                    team = state.teams[i]
                    probability.append(
                        {"season": season, "tournament": tour, "match_id": int(row.match_id), "team_id": team, "k": int(later.played[i]), "p_title": float(after_chances[i]),
                         "points": int(later.points[i]), "rating": float(later.ratings[i])}
                    )
                    importance.append(_importance_row(season, tour, row, team, state.points[i], int(state.played[i]), scheduled[team]))
            rows.append(
                {
                    "season": season, "tournament": tour, "match_id": int(row.match_id), "as_of": row.kickoff, "as_of_estimated": bool(row.kickoff_estimated),
                    "home_id": int(row.home_id), "away_id": int(row.away_id), "rating_home": float(state.ratings[h]), "rating_away": float(state.ratings[a]),
                    "p_home": p_home, "p_draw": p_draw, "p_away": p_away, "p_title_home_before": float(chances[h]), "p_title_away_before": float(chances[a]),
                    "p_title_home_after": after[0], "p_title_away_after": after[1], "model_version": MODEL_VERSION,
                }
            )
    importance_frame = pd.DataFrame(importance, columns=IMPORTANCE_COLUMNS)
    importance_frame[["band", "lives"]] = importance_frame[["band", "lives"]].astype("Int64")
    importance_frame[["points_before", "matches_before", "matches_remaining"]] = importance_frame[["points_before", "matches_before", "matches_remaining"]].astype("int64")
    return TitleTables(pd.DataFrame(rows, columns=COLUMNS), pd.DataFrame(probability, columns=PROBABILITY_COLUMNS), importance_frame)


def _importance_row(season: int, tour: str, row, team: int, points_before: float, matches_before: int, scheduled: int) -> dict:
    """La importancia del partido ``row`` para ``team`` (``title_race.importance_band``) con el estado justo antes: sus puntos y partidos conocidos a esa hora; los que le
    quedan son los de su calendario que todavía no se conocían, este incluido (un aplazado pendiente sigue quedando)."""
    remaining = scheduled - matches_before
    band, lives, used = importance_band(float(points_before), remaining)
    return {
        "season": season, "tournament": tour, "match_id": int(row.match_id), "round_number": None if pd.isna(row.round_number) else int(row.round_number), "team_id": team,
        "matches_before": matches_before, "points_before": int(points_before), "matches_remaining": remaining, "threshold_used": float(used), "points_needed": float(used - points_before),
        "lives": lives, "band": band, "band_name": BAND_NAMES[band] if band is not None else None,
    }
