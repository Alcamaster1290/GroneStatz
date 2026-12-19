"""Simulador de escenarios: estado del torneo en una fecha, resultados hipotéticos y su comparación con la base.

El torneo de la prueba es un Apertura 2026 de cuatro equipos y tres fechas (más un Clausura 2025 que solo mueve los ratings). El equipo 1 gana todo: termina con 9 puntos;
el 2 con 4, el 4 con 2 y el 3 con 1.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from gronestats.analysis.scenario import elo_start, kickoffs, simulate_scenario, state_as_of, tournament_state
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


# --- probabilidad fecha a fecha: torneo corto y acumulada --------------------------------------------------------------------

from gronestats.analysis.scenario import combined_state, elo_settings, scenario_frame, title_odds  # noqa: E402

# (fecha, local, visita, goles local, goles visita); el Clausura termina con 6 | 7 | 3 | 4 puntos para los equipos 1 a 4
CLAUSURA = [(1, 2, 1, 1, 0), (1, 4, 3, 2, 0), (2, 3, 1, 0, 2), (2, 4, 2, 1, 1), (3, 4, 1, 0, 3), (3, 3, 2, 1, 2)]


def season_frame(*, clausura=CLAUSURA, apertura=APERTURA) -> pd.DataFrame:
    base = frame(apertura)
    rows = []
    for index, (round_number, home, away, home_goals, away_goals) in enumerate(clausura):
        rows.append({"season": 2026, "tour": "Clausura", "round_number": round_number, "date": datetime(2026, 8, 1) + timedelta(days=index), "match_id": 300 + index, "home_id": home, "away_id": away,
                     "home_score": float("nan") if home_goals is None else float(home_goals), "away_score": float("nan") if away_goals is None else float(away_goals), "awarded": False, "altitude_edge": 0.0})
    return pd.concat([base, pd.DataFrame(rows)], ignore_index=True)


def odds(**kwargs) -> pd.DataFrame:
    return title_odds(season_frame(**{key: kwargs.pop(key) for key in ("clausura", "apertura") if key in kwargs}), PARAMS, 2026, n_sim=400, **kwargs)


def at(table: pd.DataFrame, tournament: str, round_number: int, column: str) -> list[float]:
    return table[(table["tournament"] == tournament) & (table["round"] == round_number)].sort_values("team_id")[column].tolist()


def test_the_odds_cover_every_round_of_each_tournament_and_of_the_accumulated_table() -> None:
    table = odds()

    assert table.groupby("tournament")["round"].agg(["min", "max"]).to_dict("index") == {"Acumulada": {"min": 0, "max": 6}, "Apertura": {"min": 0, "max": 3}, "Clausura": {"min": 0, "max": 3}}
    assert len(table) == 4 * (4 + 4 + 7) and list(table.columns) == ["season", "tournament", "round", "team_id", "p_title", "points"]
    assert table.groupby(["tournament", "round"])["p_title"].sum().tolist() == pytest.approx([1.0] * 15)  # en cada fecha el título lo gana alguien


def test_the_points_follow_the_tournaments_and_the_accumulated_table_adds_them() -> None:
    table = odds()

    assert at(table, "Apertura", 3, "points") == [9, 4, 1, 2] and at(table, "Clausura", 3, "points") == [6, 7, 0, 4]
    assert at(table, "Acumulada", 3, "points") == [9, 4, 1, 2]  # con el Apertura terminado y el Clausura sin empezar
    assert at(table, "Acumulada", 4, "points") == [9, 7, 1, 5]  # más la primera fecha del Clausura
    assert at(table, "Acumulada", 6, "points") == [15, 11, 1, 6]


def test_the_last_round_of_a_finished_tournament_has_the_champion_with_certainty() -> None:
    table = odds()

    assert at(table, "Apertura", 3, "p_title") == [1.0, 0.0, 0.0, 0.0]
    assert at(table, "Clausura", 3, "p_title") == [0.0, 1.0, 0.0, 0.0]
    assert at(table, "Acumulada", 6, "p_title") == [1.0, 0.0, 0.0, 0.0]  # 15 puntos contra 11


def test_a_sanction_only_counts_in_the_last_round_like_in_the_official_tables() -> None:
    plain, sanctioned = odds(), odds(sanctions={"Apertura": {1: -6}})

    assert at(sanctioned, "Apertura", 3, "p_title") == [0.0, 1.0, 0.0, 0.0]  # 9 − 6 = 3 puntos: el 2, con 4, es campeón
    before = lambda table: table[(table["tournament"] == "Apertura") & (table["round"] < 3)]  # noqa: E731
    assert before(plain).equals(before(sanctioned))  # antes de la última fecha nadie sabía de la sanción
    assert at(sanctioned, "Clausura", 3, "p_title") == at(plain, "Clausura", 3, "p_title")


def test_the_points_of_the_last_round_include_the_sanction_so_they_match_the_official_table() -> None:
    plain, sanctioned = odds(), odds(sanctions={"Apertura": {1: -6}, "Acumulada": {1: -6}})
    expected = at(plain, "Apertura", 3, "points")

    assert at(sanctioned, "Apertura", 3, "points") == [expected[0] - 6, *expected[1:]]  # 9 − 6, igual que la tabla oficial
    assert at(sanctioned, "Apertura", 2, "points") == at(plain, "Apertura", 2, "points")  # antes de la última fecha nadie sabía de la sanción
    accumulated = at(plain, "Acumulada", 6, "points")
    assert at(sanctioned, "Acumulada", 6, "points") == [accumulated[0] - 6, *accumulated[1:]]
    assert at(sanctioned, "Clausura", 3, "points") == at(plain, "Clausura", 3, "points")


def test_a_tournament_in_progress_stops_at_its_last_round_with_a_score() -> None:
    running = [row if row[0] < 3 else (row[0], row[1], row[2], None, None) for row in CLAUSURA]
    table = odds(clausura=running)

    assert table[table["tournament"] == "Clausura"]["round"].max() == 2 and table[table["tournament"] == "Acumulada"]["round"].max() == 5  # 3 del Apertura + 2 del Clausura
    assert at(table, "Acumulada", 5, "points") == [12, 8, 1, 6]  # el Apertura entero más las dos primeras fechas del Clausura
    assert sum(at(table, "Clausura", 2, "p_title")) == pytest.approx(1.0)


def test_before_the_second_tournament_starts_the_accumulated_table_only_has_the_first_ones_rounds() -> None:
    unplayed = [(row[0], row[1], row[2], None, None) for row in CLAUSURA]
    table = odds(clausura=unplayed)

    assert table[table["tournament"] == "Clausura"]["round"].tolist() == [0, 0, 0, 0]  # solo «antes del torneo»
    assert table[table["tournament"] == "Acumulada"]["round"].max() == 3


def test_with_a_single_tournament_there_is_no_accumulated_table() -> None:
    table = title_odds(frame(), PARAMS, 2026, n_sim=200)

    assert set(table["tournament"]) == {"Apertura"}


def test_the_same_inputs_give_the_same_curves() -> None:
    assert odds().equals(odds())


def test_the_accumulated_table_does_not_use_what_happens_later_in_the_year() -> None:
    first = tournament_state(season_frame(), PARAMS, 2026, "Apertura", 1)
    second = tournament_state(season_frame(), PARAMS, 2026, "Clausura", 0)  # sus ratings ya traen todo el Apertura
    state = combined_state(first, second, PARAMS, 1)

    assert state.ratings.tolist() == pytest.approx(first.ratings.tolist())  # en la fecha 1 del Apertura se conoce lo del Apertura hasta la fecha 1 y nada más
    assert state.ratings.tolist() != pytest.approx(second.ratings.tolist())
    assert len(state.fixtures) == len(first.fixtures) + len(second.fixtures) == 4 + 6


def test_the_scenario_frame_drops_annulled_matches_marks_awards_and_measures_the_altitude_advantage() -> None:
    matches = pd.DataFrame(
        [
            {"season": 2026, "tournament": "Apertura", "round_number": 1, "match_id": 1, "status": None, "home_id": 1, "away_id": 2, "home_score": 1, "away_score": 0, "date": "2026-02-01 15:00:00", "estadio": "Alto", "ciudad": "Cusco"},
            {"season": 2026, "tournament": "Apertura", "round_number": 2, "match_id": 2, "status": "awarded", "home_id": 2, "away_id": 1, "home_score": 3, "away_score": 0, "date": "2026-02-08 15:00:00", "estadio": "Playa", "ciudad": "Lima"},
            {"season": 2026, "tournament": "Apertura", "round_number": 3, "match_id": 3, "status": "annulled", "home_id": 1, "away_id": 2, "home_score": 2, "away_score": 2, "date": "2026-02-15 15:00:00", "estadio": "Alto", "ciudad": "Cusco"},
        ]
    )
    venues = pd.DataFrame([{"estadio": "Alto", "ciudad": "Cusco", "altitud_msnm": 3300.0}, {"estadio": "Playa", "ciudad": "Lima", "altitud_msnm": 100.0}])
    result = scenario_frame(matches, venues).set_index("match_id")

    assert list(result.index) == [1, 2] and result["awarded"].to_dict() == {1: False, 2: True}  # el anulado no cuenta
    assert result.loc[1, "altitude_edge"] == pytest.approx(3200.0) and result.loc[2, "altitude_edge"] == 0.0  # del nivel del mar a 3.300 m; hacia abajo no hay ventaja
    assert str(result["date"].dtype).startswith("datetime64") and "tour" in result.columns


def test_the_elo_settings_come_from_the_saved_run_and_default_when_missing() -> None:
    params, sigma = elo_settings({"k": 25, "home": 70, "altitude": 60, "regression": 0.0, "draw_max": 0.32, "initial": 1450, "sigma": 90, "n_sim": 3000})
    assert (params.k, params.home, params.altitude, params.regression, sigma) == (25, 70, 60, 0.0, 90)
    default_params, default_sigma = elo_settings(None)
    assert default_params == EloParams() and default_sigma == 120.0
    assert elo_settings({"k": 30})[0].k == 30 and elo_settings({"sigma": None})[1] == 120.0


# --- estado «a una fecha y hora», estricto (2026-12-19) ------------------------------------------------------------------
# En ``frame()`` cada partido del Apertura se juega un día distinto a medianoche (sin hora): 200 el 1/2, 201 el 2/2… 205 el 6/2.


def test_the_state_as_of_a_date_counts_only_the_matches_of_earlier_days_when_there_is_no_time() -> None:
    state = state_as_of(frame(), PARAMS, 2026, "Apertura", datetime(2026, 2, 3))  # el 202 se juega ese día: no cuenta

    assert state.played.sum() == 4 and [fixture.match_id for fixture in state.fixtures] == [202, 203, 204, 205]
    assert [fixture.real for fixture in state.fixtures][:1] == [(1, 0)]


def test_the_state_as_of_the_first_match_and_after_the_last_match_are_those_of_the_tournament_by_round() -> None:
    first = state_as_of(frame(), PARAMS, 2026, "Apertura", datetime(2026, 2, 1))
    last = state_as_of(frame(), PARAMS, 2026, "Apertura", datetime(2026, 3, 1))

    for strict, by_round in ((first, tournament_state(frame(), PARAMS, 2026, "Apertura", 0)), (last, tournament_state(frame(), PARAMS, 2026, "Apertura", 3))):
        assert strict.teams == by_round.teams and strict.points.tolist() == by_round.points.tolist() and strict.ratings.tolist() == pytest.approx(by_round.ratings.tolist())
        assert [fixture.match_id for fixture in strict.fixtures] == [fixture.match_id for fixture in by_round.fixtures]


def test_with_a_time_a_match_earlier_that_same_day_counts_and_one_at_the_same_time_does_not() -> None:
    base = frame()
    timed = base.assign(date=base["date"].where(base["season"] != 2026, datetime(2026, 2, 1, 15)))  # todo el Apertura el mismo día a las 15:00
    timed.loc[timed["match_id"] == 200, "date"] = datetime(2026, 2, 1, 13)

    state = state_as_of(timed, PARAMS, 2026, "Apertura", datetime(2026, 2, 1, 15))

    assert state.played.sum() == 2 and 200 not in [fixture.match_id for fixture in state.fixtures]
    assert state_as_of(timed, PARAMS, 2026, "Apertura", datetime(2026, 2, 1)).played.sum() == 0  # sin hora en el corte: nada de ese día


def test_a_postponed_match_played_late_counts_by_its_real_date_and_not_by_its_round() -> None:
    late = frame()
    late.loc[late["match_id"] == 201, "date"] = datetime(2026, 2, 10)  # de la fecha 1, jugado después de la fecha 3

    by_round = tournament_state(late, PARAMS, 2026, "Apertura", 2)
    strict = state_as_of(late, PARAMS, 2026, "Apertura", datetime(2026, 2, 5))  # ya pasaron las fechas 1 y 2, pero el 201 todavía no se jugaba

    assert 201 not in [fixture.match_id for fixture in by_round.fixtures]  # el corte por fecha del torneo lo cuenta (la fuga que se evita)
    assert 201 in [fixture.match_id for fixture in strict.fixtures] and strict.played.sum() == 6


def test_an_annulled_match_is_left_out_and_a_match_without_a_date_takes_its_round_day_and_is_marked() -> None:
    base = frame().assign(status=None)
    base.loc[base["match_id"] == 205, "status"] = "annulled"
    base.loc[base["match_id"] == 203, "date"] = pd.NaT

    timed = kickoffs(base)

    assert 205 not in set(timed["match_id"])
    marked = timed.set_index("match_id")
    assert bool(marked.loc[203, "kickoff_estimated"]) and not bool(marked.loc[204, "kickoff_estimated"])
    assert marked.loc[203, "kickoff"] == pd.Timestamp(2026, 2, 3) and not bool(marked.loc[203, "timed"])  # el día de su fecha (la 2), sin hora


def test_starting_from_the_elo_of_the_days_before_gives_the_same_state_and_a_start_that_is_too_late_is_rejected() -> None:
    timed = kickoffs(frame())
    start = elo_start(timed, PARAMS, datetime(2026, 2, 1))

    for before in (datetime(2026, 2, 1), datetime(2026, 2, 4), datetime(2026, 2, 4, 18), datetime(2026, 3, 1)):
        plain, fast = state_as_of(timed, PARAMS, 2026, "Apertura", before), state_as_of(timed, PARAMS, 2026, "Apertura", before, start=start)
        assert fast.ratings.tolist() == plain.ratings.tolist() and fast.points.tolist() == plain.points.tolist()
    with pytest.raises(ValueError):
        state_as_of(timed, PARAMS, 2026, "Apertura", datetime(2026, 1, 15), start=start)  # el punto de partida ya vio partidos posteriores al corte
