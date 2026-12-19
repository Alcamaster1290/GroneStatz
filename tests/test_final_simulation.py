"""Simulación de las llaves finales: lo jugado queda fijo, lo que falta se simula con el Elo y las hipótesis solo valen donde ya se conocen los dos equipos."""

from __future__ import annotations

import pytest

from gronestats.analysis.final_simulation import RealLeg, simulate_before_each_match, simulate_final_stage
from gronestats.analysis.final_stage import plan_final_stage
from gronestats.analysis.title_race import EloParams

CRISTAL, ALIANZA, MELGAR, HUANCAYO, UNIVERSITARIO, CUSCO = 2302, 2311, 2308, 2310, 2305, 63760
PARAMS = EloParams(k=20, home=100, altitude=0, draw_max=0.3)
RATINGS = {team: 1500.0 for team in (CRISTAL, ALIANZA, MELGAR, HUANCAYO, UNIVERSITARIO, CUSCO)}


def run(plan, rank, real=None, picks=None, ratings=None, altitude=None, sigma=0.0, n_sim=2000):
    return simulate_final_stage(plan, rank, ratings or RATINGS, altitude or {}, PARAMS, sigma, real or {}, picks, n_sim=n_sim)


def leg(match_id, home, away, hg=None, ag=None, date="2026-12-01T20:00:00", **extra):
    return RealLeg(match_id, home, away, hg, ag, date=date, **extra)


def tie(result, tie_id):
    return next(item for item in result.ties if item.spec.tie_id == tie_id)


PLAN_2022 = plan_final_stage(2022, MELGAR, ALIANZA, [CRISTAL, ALIANZA, MELGAR])
RANK_2022 = {CRISTAL: 1, ALIANZA: 2, MELGAR: 3}
REAL_2022 = {
    frozenset({MELGAR, CRISTAL}): [leg(1, MELGAR, CRISTAL, 2, 0, "2022-11-02T15:00:00"), leg(2, CRISTAL, MELGAR, 0, 2, "2022-11-06T15:00:00")],
    frozenset({MELGAR, ALIANZA}): [leg(3, MELGAR, ALIANZA, 1, 0, "2022-11-09T15:00:00"), leg(4, ALIANZA, MELGAR, 2, 0, "2022-11-12T20:00:00")],
}


def test_a_bracket_that_is_all_played_gives_the_real_champion_with_certainty() -> None:
    result = run(PLAN_2022, RANK_2022, REAL_2022)

    assert result.champion == {ALIANZA: 1.0} and result.runner_up == {MELGAR: 1.0}
    assert tie(result, "semi1").winner == MELGAR and tie(result, "final").winner == ALIANZA and tie(result, "final").reason == "goles"
    assert all(item.source == "real" for item_tie in result.ties for item in item_tie.legs)


def test_the_final_of_a_tie_not_decided_yet_is_between_the_bye_team_and_whoever_wins_the_semifinal() -> None:
    real = {frozenset({MELGAR, CRISTAL}): [leg(1, MELGAR, CRISTAL, 0, 0), leg(2, CRISTAL, MELGAR)]}
    result = run(PLAN_2022, RANK_2022, real)

    semi, final = tie(result, "semi1"), tie(result, "final")
    assert semi.winner is None and semi.legs[0].score == (0, 0) and semi.legs[1].score is None and semi.legs[1].home == CRISTAL
    assert final.team_a == ALIANZA and final.team_b is None  # el rival de la final todavía no se conoce
    assert sum(result.champion.values()) == pytest.approx(1.0) and sum(semi.advance.values()) == pytest.approx(1.0)
    assert result.finalist[ALIANZA] == 1.0 and result.finalist[MELGAR] + result.finalist[CRISTAL] == pytest.approx(1.0)


def test_with_equal_ratings_the_better_placed_team_wins_slightly_more_by_hosting_the_second_leg_only_if_home_advantage_exists() -> None:
    real = {frozenset({MELGAR, CRISTAL}): [leg(1, MELGAR, CRISTAL, 0, 0), leg(2, CRISTAL, MELGAR)]}
    result = run(PLAN_2022, RANK_2022, real, n_sim=20000)

    # Cristal (mejor ubicado) hace de local en la vuelta, con 100 puntos Elo de ventaja: pasa más seguido que Melgar
    assert tie(result, "semi1").advance[CRISTAL] > tie(result, "semi1").advance[MELGAR]


def test_a_much_stronger_team_goes_through_almost_always() -> None:
    ratings = {**RATINGS, CRISTAL: 2000.0}
    result = run(PLAN_2022, RANK_2022, picks=None, ratings=ratings, n_sim=3000)

    assert tie(result, "semi1").advance[CRISTAL] > 0.9 and result.champion[CRISTAL] > result.champion[ALIANZA]


def test_the_first_leg_is_hosted_by_the_worse_placed_team_and_the_second_by_the_better() -> None:
    result = run(PLAN_2022, RANK_2022)
    semi = tie(result, "semi1")

    assert [(item.home, item.away) for item in semi.legs] == [(MELGAR, CRISTAL), (CRISTAL, MELGAR)]
    assert semi.legs[0].odds is not None and sum(semi.legs[0].odds) == pytest.approx(1.0)
    final = tie(result, "final")
    assert final.legs[0].home is None  # todavía no se sabe quién juega
    assert (final.legs[1].home, final.legs[1].away) == (None, None)  # el rival puede estar mejor ubicado que Alianza: quién hace de local en la vuelta depende de la semifinal


def test_a_team_with_a_bye_that_is_first_in_the_table_hosts_the_second_leg_of_the_final_against_anyone() -> None:
    plan = plan_final_stage(2026, ALIANZA, HUANCAYO, [ALIANZA, UNIVERSITARIO, CRISTAL, CUSCO, MELGAR, HUANCAYO])
    rank = {ALIANZA: 1, UNIVERSITARIO: 2, HUANCAYO: 6}

    final = tie(run(plan, rank), "final")

    assert (final.legs[0].home, final.legs[0].away) == (None, ALIANZA) and (final.legs[1].home, final.legs[1].away) == (ALIANZA, None)


def test_a_picked_result_in_a_known_match_fixes_it_and_opens_the_next_tie_when_the_series_is_decided() -> None:
    real = {frozenset({MELGAR, CRISTAL}): [leg(1, MELGAR, CRISTAL, 0, 0), leg(2, CRISTAL, MELGAR)]}
    result = run(PLAN_2022, RANK_2022, real, picks={("semi1", 2): (0, 1)})

    semi, final = tie(result, "semi1"), tie(result, "final")
    assert semi.legs[1].source == "hipotesis" and semi.legs[1].score == (0, 1) and semi.winner == MELGAR
    assert final.team_b == MELGAR and final.legs[0].pickable  # la final ya tiene rival: se pueden elegir sus resultados
    assert not result.ignored


def test_a_pick_in_a_match_whose_teams_are_not_known_yet_is_ignored() -> None:
    result = run(PLAN_2022, RANK_2022, picks={("final", 1): (1, 0)})

    assert result.ignored == [("final", 1)] and tie(result, "final").legs[0].source is None


def test_a_pick_cannot_change_a_match_that_was_played_and_is_reported_as_ignored() -> None:
    baseline = run(PLAN_2022, RANK_2022, REAL_2022)
    result = run(PLAN_2022, RANK_2022, REAL_2022, picks={("final", 2): (0, 3)})

    final, base_final = tie(result, "final"), tie(baseline, "final")
    assert final.legs[1].source == "real" and final.legs[1].score == base_final.legs[1].score and not final.legs[1].pickable
    assert final.winner == base_final.winner and result.champion == baseline.champion
    assert result.ignored == [("final", 2)]


def test_a_leg_without_a_score_yet_stays_pickable_even_when_its_match_exists() -> None:
    real = {frozenset({MELGAR, CRISTAL}): [leg(1, MELGAR, CRISTAL, 0, 0), leg(2, CRISTAL, MELGAR)]}
    semi = tie(run(PLAN_2022, RANK_2022, real), "semi1")

    assert not semi.legs[0].pickable and semi.legs[1].pickable  # la ida jugada es fija; la vuelta pendiente se puede elegir


def test_a_series_tied_on_everything_is_decided_by_a_coin_flip_when_there_is_no_shootout_in_the_data() -> None:
    real = {frozenset({MELGAR, ALIANZA}): [leg(3, MELGAR, ALIANZA, 1, 0), leg(4, ALIANZA, MELGAR, 1, 0)]}
    semi_real = REAL_2022[frozenset({MELGAR, CRISTAL})]
    result = run(PLAN_2022, RANK_2022, {**real, frozenset({MELGAR, CRISTAL}): semi_real}, n_sim=4000)

    final = tie(result, "final")
    assert final.winner is None and 0.4 < result.champion[ALIANZA] < 0.6 and result.champion[ALIANZA] + result.champion[MELGAR] == pytest.approx(1.0)


def test_the_real_shootout_decides_a_series_level_on_everything() -> None:
    plan = plan_final_stage(2025, UNIVERSITARIO, UNIVERSITARIO, [UNIVERSITARIO, CUSCO, ALIANZA, CRISTAL])
    rank = {UNIVERSITARIO: 1, CUSCO: 2, ALIANZA: 3, CRISTAL: 4}
    real = {
        frozenset({CRISTAL, ALIANZA}): [leg(1, CRISTAL, ALIANZA, 1, 1, "2025-12-02T20:00:00"), leg(2, ALIANZA, CRISTAL, 3, 3, "2025-12-06T20:00:00", pens_home=4, pens_away=5)],
        frozenset({CRISTAL, CUSCO}): [leg(3, CRISTAL, CUSCO, 1, 0, "2025-12-10T20:00:00"), leg(4, CUSCO, CRISTAL, 2, 0, "2025-12-14T18:00:00")],
    }

    result = run(plan, rank, real)

    assert tie(result, "fase1").winner == CRISTAL and tie(result, "fase1").reason == "penales"
    assert tie(result, "fase2").winner == CUSCO
    assert result.champion == {UNIVERSITARIO: 1.0} and result.runner_up == {CUSCO: 1.0} and result.finalist == {}


def test_the_same_inputs_give_the_same_probabilities() -> None:
    first = run(PLAN_2022, RANK_2022, sigma=100.0)
    second = run(PLAN_2022, RANK_2022, sigma=100.0)

    assert first.champion == second.champion


def test_the_altitude_of_the_host_helps_it() -> None:
    flat = run(PLAN_2022, RANK_2022, n_sim=20000)
    high = simulate_final_stage(PLAN_2022, RANK_2022, RATINGS, {MELGAR: 3300.0, CRISTAL: 150.0}, EloParams(k=20, home=100, altitude=60, draw_max=0.3), 0.0, {}, n_sim=20000)

    assert tie(high, "semi1").advance[MELGAR] > tie(flat, "semi1").advance[MELGAR]


# --- La predicción previa: lo que decía el modelo justo antes de cada partido (2026-12-19) ---

SEMI_PAIR, FINAL_PAIR = frozenset({MELGAR, CRISTAL}), frozenset({MELGAR, ALIANZA})
UNEVEN = {**RATINGS, CRISTAL: 1620.0, MELGAR: 1540.0, ALIANZA: 1580.0}
HIGH = {MELGAR: 2335.0, CRISTAL: 150.0, ALIANZA: 150.0}
HIGH_PARAMS = EloParams(k=20, home=100, altitude=40, draw_max=0.3)


def before(real, plan=PLAN_2022, rank=RANK_2022, ratings=None, sigma=60.0, n_sim=2000):
    return simulate_before_each_match(plan, rank, ratings or UNEVEN, HIGH, HIGH_PARAMS, sigma, real, n_sim=n_sim)


def test_a_played_match_keeps_the_same_odds_it_had_before_it_was_played() -> None:
    pending = {SEMI_PAIR: [leg(1, MELGAR, CRISTAL), leg(2, CRISTAL, MELGAR)]}
    played = {SEMI_PAIR: [leg(1, MELGAR, CRISTAL, 3, 0), leg(2, CRISTAL, MELGAR, 0, 1)]}

    open_semi = tie(simulate_final_stage(PLAN_2022, RANK_2022, UNEVEN, HIGH, HIGH_PARAMS, 60.0, pending, n_sim=500), "semi1")
    done_semi = tie(simulate_final_stage(PLAN_2022, RANK_2022, UNEVEN, HIGH, HIGH_PARAMS, 60.0, played, n_sim=500), "semi1")

    assert all(item.odds is not None for item in open_semi.legs + done_semi.legs)
    assert [item.odds for item in done_semi.legs] == [item.odds for item in open_semi.legs]
    assert done_semi.legs[0].odds[0] > done_semi.legs[0].odds[2]  # Melgar de local en la altura es favorito aunque tenga menos Elo


def test_before_each_played_match_the_chance_of_going_through_adds_up_to_one_and_moves_with_the_results() -> None:
    result = before(REAL_2022)

    assert set(result.advance) == {1, 2, 3, 4}
    assert all(sum(shares.values()) == pytest.approx(1.0) for shares in result.advance.values())
    assert set(result.advance[1]) == {MELGAR, CRISTAL} and set(result.advance[3]) == {MELGAR, ALIANZA}  # antes de la final ya se sabe que llegó Melgar
    assert 0 < result.advance[1][MELGAR] < 1 and result.advance[2][MELGAR] > result.advance[1][MELGAR]  # ganó la ida 2-0: antes de la vuelta era más probable que pase
    assert result.advance[4][MELGAR] > result.advance[3][MELGAR]  # ganó 1-0 la ida de la final


def test_the_prediction_before_a_match_does_not_see_that_match_or_any_later_one() -> None:
    other = {
        SEMI_PAIR: [leg(1, MELGAR, CRISTAL, 2, 0, "2022-11-02T15:00:00"), leg(2, CRISTAL, MELGAR, 4, 0, "2022-11-06T15:00:00")],  # ahora pasa Cristal
        FINAL_PAIR: [leg(3, MELGAR, ALIANZA, 0, 5, "2022-11-09T15:00:00"), leg(4, ALIANZA, MELGAR, 0, 3, "2022-11-12T20:00:00")],
    }
    real, changed = before(REAL_2022), before(other)

    assert changed.advance[2] == real.advance[2] and changed.advance[1] == real.advance[1]
    main, main_changed = run(PLAN_2022, RANK_2022, REAL_2022), run(PLAN_2022, RANK_2022, other)
    assert tie(main, "semi1").legs[1].odds == tie(main_changed, "semi1").legs[1].odds


def test_the_state_before_the_first_match_is_an_open_title_race_even_if_the_final_is_decided() -> None:
    result = before(REAL_2022)

    assert run(PLAN_2022, RANK_2022, REAL_2022).champion == {ALIANZA: 1.0}
    assert 0 < result.start.champion[ALIANZA] < 1 and sum(result.start.champion.values()) == pytest.approx(1.0)
    assert result.start.finalist[ALIANZA] == 1.0 and 0 < result.start.finalist[MELGAR] < 1
    assert result.advance[1] == tie(result.start, "semi1").advance


def test_the_prediction_before_ignores_the_picks_and_needs_no_played_match() -> None:
    result = before({SEMI_PAIR: [leg(1, MELGAR, CRISTAL), leg(2, CRISTAL, MELGAR)]})

    assert result.advance == {} and 0 < result.start.champion[ALIANZA] < 1


def test_a_tie_decided_on_penalties_still_resolves_and_opens_the_next_tie_before_its_first_match() -> None:
    plan = plan_final_stage(2025, UNIVERSITARIO, UNIVERSITARIO, [UNIVERSITARIO, CUSCO, ALIANZA, CRISTAL])
    rank = {UNIVERSITARIO: 1, CUSCO: 2, ALIANZA: 3, CRISTAL: 4}
    real = {
        frozenset({CRISTAL, ALIANZA}): [leg(1, CRISTAL, ALIANZA, 1, 1, "2025-12-02T20:00:00"), leg(2, ALIANZA, CRISTAL, 3, 3, "2025-12-06T20:00:00", pens_home=4, pens_away=5)],
        frozenset({CRISTAL, CUSCO}): [leg(3, CRISTAL, CUSCO, 1, 0, "2025-12-10T20:00:00"), leg(4, CUSCO, CRISTAL, 2, 0, "2025-12-14T18:00:00")],
    }

    result = before(real, plan=plan, rank=rank, ratings=RATINGS)

    assert set(result.advance[2]) == {CRISTAL, ALIANZA} and 0 < result.advance[2][CRISTAL] < 1  # antes de la vuelta 3-3 nadie había pasado
    assert set(result.advance[3]) == {CRISTAL, CUSCO}  # la tanda de la vuelta decidió la fase 1: la fase 2 ya tiene rival
    assert result.start.champion == {UNIVERSITARIO: 1.0} and 0 < result.start.runner_up[CUSCO] < 1
    main = run(plan, rank, real)
    assert tie(main, "fase1").winner == CRISTAL and all(item.odds is not None for item in tie(main, "fase1").legs)


# --- orden estricto del «antes» (2026-12-19, revisión en frío) ---

PLAN_SEMIS = plan_final_stage(2023, CRISTAL, MELGAR, [ALIANZA, UNIVERSITARIO, CRISTAL, MELGAR, HUANCAYO])  # semi1 Alianza-Melgar, semi2 Universitario-Cristal
RANK_SEMIS = {ALIANZA: 1, UNIVERSITARIO: 2, CRISTAL: 3, MELGAR: 4, HUANCAYO: 5}


def semis(first_score=(1, 0), *, first_date="2023-11-01T20:00:00", other_date="2023-11-01T20:00:00") -> dict:
    return {
        frozenset({ALIANZA, MELGAR}): [leg(1, MELGAR, ALIANZA, *first_score, first_date), leg(3, ALIANZA, MELGAR, 2, 2, "2023-11-05T20:00:00")],
        frozenset({UNIVERSITARIO, CRISTAL}): [leg(2, CRISTAL, UNIVERSITARIO, 0, 1, other_date), leg(4, UNIVERSITARIO, CRISTAL, 1, 1, "2023-11-05T20:00:00")],
    }


def test_two_matches_at_the_same_time_in_different_ties_do_not_see_each_other() -> None:
    real, changed = before(semis(), plan=PLAN_SEMIS, rank=RANK_SEMIS), before(semis((0, 4)), plan=PLAN_SEMIS, rank=RANK_SEMIS)

    assert real.fixed[1] == frozenset() and real.fixed[2] == frozenset()  # a la misma hora: ninguno es «anterior» del otro
    assert real.fixed[3] == real.fixed[4] == frozenset({1, 2})  # las vueltas, también simultáneas, ven solo las idas
    assert changed.advance[2] == real.advance[2]


def test_a_played_match_without_a_date_is_nobodys_before_and_has_no_before_itself() -> None:
    undated = semis(first_date=None)
    result = before(undated, plan=PLAN_SEMIS, rank=RANK_SEMIS)

    assert 1 not in result.advance and all(1 not in fixed for fixed in result.fixed.values())
    assert result.advance[3] == tie(result.start, "semi1").advance  # la ida sin fecha no se ve antes de la vuelta: la llave sigue como antes de empezar
    assert tie(run(PLAN_SEMIS, RANK_SEMIS, undated), "semi1").winner == MELGAR  # en el estado actual sí cuenta: Melgar ganó 1-0 la ida y empató la vuelta
