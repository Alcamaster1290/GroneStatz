"""Simulador de escenarios: estado del torneo en una fecha, resultados hipotéticos y su comparación con la base.

El torneo de la prueba es un Apertura 2026 de cuatro equipos y tres fechas (más un Clausura 2025 que solo mueve los ratings). El equipo 1 gana todo: termina con 9 puntos;
el 2 con 4, el 4 con 2 y el 3 con 1.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from gronestats.analysis.scenario import simulate_scenario, tournament_state
from gronestats.analysis.title_race import Elo, EloParams, _title_probabilities

PARAMS = EloParams(k=20, home=70, altitude=60, regression=0.0, draw_max=0.32, initial=1450)

# (fecha, local, visita, goles local, goles visita)
APERTURA = [(1, 1, 2, 2, 0), (1, 3, 4, 1, 1), (2, 1, 3, 1, 0), (2, 2, 4, 0, 0), (3, 1, 4, 3, 1), (3, 2, 3, 3, 0)]
PREVIOUS = [(1, 1, 2, 0, 1), (1, 3, 4, 2, 2), (2, 1, 3, 1, 1), (2, 2, 4, 3, 0)]


def frame(apertura=APERTURA, *, edge: float = 0.0) -> pd.DataFrame:
    rows = []
    for index, (round_number, home, away, home_goals, away_goals) in enumerate(PREVIOUS):
        rows.append({"season": 2025, "tour": "Clausura", "round_number": round_number, "date": datetime(2025, 9, 1) + timedelta(days=index), "match_id": 100 + index, "home_id": home, "away_id": away,
                     "home_score": float(home_goals), "away_score": float(away_goals), "awarded": False, "altitude_edge": 0.0})
    for index, (round_number, home, away, home_goals, away_goals) in enumerate(apertura):
        rows.append({"season": 2026, "tour": "Apertura", "round_number": round_number, "date": datetime(2026, 2, 1) + timedelta(days=index), "match_id": 200 + index, "home_id": home, "away_id": away,
                     "home_score": float("nan") if home_goals is None else float(home_goals), "away_score": float("nan") if away_goals is None else float(away_goals), "awarded": False, "altitude_edge": edge})
    return pd.DataFrame(rows)


def real_scores(state) -> dict[int, tuple[int, int]]:
    return {fixture.match_id: fixture.real for fixture in state.fixtures if fixture.real is not None}


# --- estado del torneo -------------------------------------------------------------------------------------------------


def test_the_state_after_a_round_has_the_points_goal_difference_and_the_rest_of_the_matches() -> None:
    state = tournament_state(frame(), PARAMS, 2026, "Apertura", 2)

    assert state.teams == [1, 2, 3, 4]
    assert state.points.tolist() == [6, 1, 1, 2] and state.goal_diff.tolist() == [3, -2, -1, 0] and state.played.tolist() == [2, 2, 2, 2]
    assert [fixture.match_id for fixture in state.fixtures] == [204, 205]  # la fecha 3, en orden de fecha
    assert [fixture.real for fixture in state.fixtures] == [(3, 1), (3, 0)]  # se jugaron después de la fecha elegida: se conoce el marcador real


def test_before_the_first_round_nothing_is_played_and_every_match_is_left_to_simulate() -> None:
    state = tournament_state(frame(), PARAMS, 2026, "Apertura", 0)

    assert state.points.sum() == 0 and state.played.sum() == 0 and len(state.fixtures) == 6


def test_a_finished_tournament_seen_from_its_last_round_has_nothing_left_to_simulate() -> None:
    state = tournament_state(frame(), PARAMS, 2026, "Apertura", 3)

    assert state.fixtures == [] and state.points.tolist() == [9, 4, 1, 2]


def test_a_match_without_score_stays_open_even_if_its_round_has_passed() -> None:
    postponed = [(1, 1, 2, 2, 0), (1, 3, 4, None, None), (2, 1, 3, 1, 0), (2, 2, 4, 0, 0)]
    state = tournament_state(frame(postponed), PARAMS, 2026, "Apertura", 2)

    assert [(fixture.match_id, fixture.real) for fixture in state.fixtures] == [(201, None)]  # aplazado: ni jugado ni con marcador real
    assert state.played.tolist() == [2, 2, 1, 1]


def test_the_ratings_are_the_elo_walk_over_everything_before_the_tournament_and_the_played_matches() -> None:
    state = tournament_state(frame(), PARAMS, 2026, "Apertura", 2)
    elo = Elo(PARAMS)
    for season, rows in ((2025, PREVIOUS), (2026, [row for row in APERTURA if row[0] <= 2])):
        elo.new_season(season)
        for _, home, away, home_goals, away_goals in rows:
            elo.update(home, away, home_goals, away_goals, 0.0)

    assert state.ratings.tolist() == pytest.approx([elo.rating(team) for team in state.teams])
    assert tournament_state(frame(), PARAMS, 2026, "Apertura", 0).ratings.tolist() != state.ratings.tolist()  # los partidos del torneo mueven el rating


def test_an_awarded_match_gives_points_but_does_not_move_the_ratings() -> None:
    base = frame()
    awarded = base.assign(awarded=base["match_id"] == 200)
    with_award = tournament_state(awarded, PARAMS, 2026, "Apertura", 1)
    without = tournament_state(base, PARAMS, 2026, "Apertura", 1)

    assert with_award.points.tolist() == without.points.tolist()
    assert with_award.ratings[0] != without.ratings[0]  # sin el partido adjudicado el equipo 1 no sube de rating


def test_an_unknown_tournament_is_an_error() -> None:
    with pytest.raises(ValueError, match="Clausura 2026"):
        tournament_state(frame(), PARAMS, 2026, "Clausura", 1)


# --- la simulación -----------------------------------------------------------------------------------------------------


def test_without_hypotheses_the_base_is_exactly_the_title_race_simulation_with_the_same_seed() -> None:
    state = tournament_state(frame(edge=300.0), PARAMS, 2026, "Apertura", 1)
    result = simulate_scenario(state, PARAMS, n_sim=500, sigma=120.0, seed=11)

    elo = Elo(PARAMS)
    elo.ratings = {team: float(rating) for team, rating in zip(state.teams, state.ratings)}
    remaining = [pd.Series({"home_id": fixture.home_id, "away_id": fixture.away_id, "altitude_edge": fixture.edge}) for fixture in state.fixtures]
    expected = _title_probabilities(remaining, {team: position for position, team in enumerate(state.teams)}, elo, state.points.copy(), state.goal_diff.copy(), PARAMS, 500, 120.0, np.random.default_rng(11))

    assert result.p_title_base.tolist() == pytest.approx(expected.tolist(), abs=1e-12)
    assert result.p_title.tolist() == result.p_title_base.tolist()  # sin hipótesis el escenario es la base


def test_fixing_every_match_to_its_real_score_makes_the_real_table_certain() -> None:
    state = tournament_state(frame(), PARAMS, 2026, "Apertura", 1)
    result = simulate_scenario(state, PARAMS, real_scores(state), n_sim=400)

    assert result.p_title.tolist() == [1.0, 0.0, 0.0, 0.0]
    assert result.points_mean.tolist() == [9, 4, 1, 2] and result.points_low.tolist() == [9, 4, 1, 2] and result.points_high.tolist() == [9, 4, 1, 2]
    assert result.expected_position.tolist() == [1, 2, 4, 3]  # 9, 4, 2 y 1 puntos
    assert result.p_title_base.sum() == pytest.approx(1.0) and result.p_title_base[0] < 1.0  # la base, sin hipótesis, no lo sabía


def test_a_hypothetical_defeat_of_the_leader_lowers_its_chances_and_raises_the_rest() -> None:
    state = tournament_state(frame(), PARAMS, 2026, "Apertura", 1)  # con 3 puntos de 9 posibles el título todavía está en juego
    leader_match = next(fixture.match_id for fixture in state.fixtures if 1 in (fixture.home_id, fixture.away_id))
    leader_home = next(fixture.home_id for fixture in state.fixtures if fixture.match_id == leader_match) == 1
    loss = (0, 2) if leader_home else (2, 0)
    result = simulate_scenario(state, PARAMS, {leader_match: loss}, n_sim=3000)

    assert result.p_title[0] < result.p_title_base[0]
    assert result.p_title.sum() == pytest.approx(1.0) and result.p_title_base.sum() == pytest.approx(1.0)
    assert result.points_mean[0] < simulate_scenario(state, PARAMS, n_sim=3000).points_mean[0]


def test_the_base_does_not_change_when_hypotheses_are_added_so_the_difference_is_only_theirs() -> None:
    state = tournament_state(frame(), PARAMS, 2026, "Apertura", 1)
    plain = simulate_scenario(state, PARAMS, n_sim=800)
    with_hypothesis = simulate_scenario(state, PARAMS, {state.fixtures[0].match_id: (1, 0)}, n_sim=800)

    assert with_hypothesis.p_title_base.tolist() == plain.p_title.tolist()


def test_the_distributions_are_consistent() -> None:
    state = tournament_state(frame(), PARAMS, 2026, "Apertura", 1)
    result = simulate_scenario(state, PARAMS, {state.fixtures[0].match_id: (2, 2)}, n_sim=1000)

    assert result.p_position.sum(axis=0).tolist() == pytest.approx([1.0] * 4)  # cada puesto lo ocupa alguien
    assert result.p_position.sum(axis=1).tolist() == pytest.approx([1.0] * 4)  # cada equipo ocupa un puesto
    assert result.p_podium.tolist() == pytest.approx(result.p_position[:, :3].sum(axis=1).tolist())
    assert (result.points_low <= result.points_mean).all() and (result.points_mean <= result.points_high).all()
    assert result.expected_position.sum() == pytest.approx(10.0)  # 1 + 2 + 3 + 4
    assert all(sum(item) == pytest.approx(1.0) for item in result.fixture_probabilities) and len(result.fixture_probabilities) == len(state.fixtures)


def test_the_same_seed_gives_the_same_answer_and_another_seed_a_different_one() -> None:
    state = tournament_state(frame(), PARAMS, 2026, "Apertura", 0)

    assert simulate_scenario(state, PARAMS, n_sim=300, seed=3).p_title.tolist() == simulate_scenario(state, PARAMS, n_sim=300, seed=3).p_title.tolist()
    assert simulate_scenario(state, PARAMS, n_sim=300, seed=3).p_title.tolist() != simulate_scenario(state, PARAMS, n_sim=300, seed=4).p_title.tolist()


def test_a_draw_hypothesis_gives_each_team_one_point_and_no_goal_difference() -> None:
    state = tournament_state(frame(), PARAMS, 2026, "Apertura", 2)
    draws = {fixture.match_id: (1, 1) for fixture in state.fixtures}
    result = simulate_scenario(state, PARAMS, draws, n_sim=200)

    assert result.points_mean.tolist() == [7, 2, 2, 3]  # 6, 1, 1, 2 más un punto de cada uno


def test_the_known_sanctions_are_added_to_the_final_points_and_change_the_positions() -> None:
    state = tournament_state(frame(), PARAMS, 2026, "Apertura", 1)
    fixed = real_scores(state)
    plain = simulate_scenario(state, PARAMS, fixed, n_sim=200)
    sanctioned = simulate_scenario(state, PARAMS, fixed, n_sim=200, sanctions={2: -3})

    assert plain.points_mean.tolist() == [9, 4, 1, 2] and sanctioned.points_mean.tolist() == [9, 1, 1, 2]  # al equipo 2 se le quitan 3 puntos al final
    assert plain.expected_position.tolist() == [1, 2, 4, 3] and sanctioned.expected_position[1] > plain.expected_position[1]  # cae de segundo a empatar en puntos con el 3


def _tied_state(fixtures):
    from gronestats.analysis.scenario import TournamentState

    # equipos 2 y 3 empatados en puntos (3) y diferencia de gol (0); el 2 marcó 4 goles y el 3 solo 2
    return TournamentState(2026, "Apertura", 1, [1, 2, 3, 4], np.array([1500.0] * 4), np.array([6.0, 3.0, 3.0, 0.0]), np.array([5.0, 0.0, 0.0, -5.0]), np.array([8.0, 4.0, 2.0, 1.0]), np.array([2, 2, 2, 2]), fixtures)


def test_a_finished_table_breaks_ties_by_goals_for_like_the_official_one() -> None:
    result = simulate_scenario(_tied_state([]), PARAMS, n_sim=300)

    assert result.p_position[1].tolist() == [0.0, 1.0, 0.0, 0.0] and result.p_position[2].tolist() == [0.0, 0.0, 1.0, 0.0]  # el 2, con más goles a favor, queda segundo siempre


def test_when_every_remaining_match_is_fixed_the_tie_is_still_decided_by_goals_for() -> None:
    from gronestats.analysis.scenario import Fixture

    fixtures = [Fixture(900, 3, 1, 4, 0.0, (2, 0))]  # no toca a los equipos 2 y 3: siguen empatados
    result = simulate_scenario(_tied_state(fixtures), PARAMS, {900: (2, 0)}, n_sim=300)

    assert result.p_position[1].tolist() == [0.0, 1.0, 0.0, 0.0] and result.points_mean.tolist() == [9, 3, 3, 0]


def test_with_something_left_to_simulate_a_tie_on_points_and_goal_difference_is_still_a_coin_flip() -> None:
    from gronestats.analysis.scenario import Fixture

    fixtures = [Fixture(900, 3, 1, 4, 0.0, (2, 0)), Fixture(901, 3, 2, 3, 0.0, None)]
    result = simulate_scenario(_tied_state(fixtures), PARAMS, {900: (2, 0)}, n_sim=600)  # el 901 se simula: ya no hay una sola tabla

    assert 0.0 < result.p_position[1][1] < 1.0
