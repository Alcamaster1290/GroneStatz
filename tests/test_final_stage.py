"""Reglas de las llaves finales: quién clasifica, cómo se cruzan y quién pasa. Los casos reales (2022, 2023, 2025 y 2026) salen de las tablas y de los partidos «Grand Final» del repo."""

from __future__ import annotations

import pytest

from gronestats.analysis.final_stage import Leg, Slot, hosts_second_leg, plan_final_stage, rules_for, tie_winner

CRISTAL, ALIANZA, MELGAR, HUANCAYO, UNIVERSITARIO, CUSCO = 2302, 2311, 2308, 2310, 2305, 63760


def teams(plan):
    return [(tie.tie_id, tie.a, tie.b) for tie in plan.ties]


def test_2022_the_apertura_winner_plays_the_semifinal_and_the_clausura_winner_who_is_second_has_a_bye() -> None:
    plan = plan_final_stage(2022, MELGAR, ALIANZA, [CRISTAL, ALIANZA, MELGAR, HUANCAYO, UNIVERSITARIO])

    assert plan.outcome == "playoffs" and plan.direct_champion is None
    assert teams(plan) == [("semi1", Slot(team=CRISTAL), Slot(team=MELGAR)), ("final", Slot(team=ALIANZA), Slot(winner_of="semi1"))]
    assert [team for team, _ in plan.qualified] == [CRISTAL, ALIANZA, MELGAR]
    assert dict(plan.qualified)[ALIANZA] == "Ganador del Clausura y 2.º de la acumulada"


def test_2023_two_winners_who_are_the_two_best_go_straight_to_the_final() -> None:
    plan = plan_final_stage(2023, ALIANZA, UNIVERSITARIO, [ALIANZA, UNIVERSITARIO, CRISTAL, MELGAR])

    assert teams(plan) == [("final", Slot(team=ALIANZA), Slot(team=UNIVERSITARIO))]


@pytest.mark.parametrize(("season", "has_playoff"), [(2024, False), (2025, True), (2026, True)])
def test_one_team_that_wins_both_tournaments_is_the_champion(season: int, has_playoff: bool) -> None:
    plan = plan_final_stage(season, UNIVERSITARIO, UNIVERSITARIO, [UNIVERSITARIO, CUSCO, ALIANZA, CRISTAL])

    assert plan.outcome == "same_winner" and plan.direct_champion == UNIVERSITARIO
    assert (len(plan.ties) == 2) is has_playoff


def test_2025_the_runner_up_playoff_is_third_against_fourth_and_the_winner_against_second() -> None:
    plan = plan_final_stage(2025, UNIVERSITARIO, UNIVERSITARIO, [UNIVERSITARIO, CUSCO, ALIANZA, CRISTAL])

    assert teams(plan) == [("fase1", Slot(team=ALIANZA), Slot(team=CRISTAL)), ("fase2", Slot(winner_of="fase1"), Slot(team=CUSCO))]
    assert {tie.purpose for tie in plan.ties} == {"runner_up"}


def test_2026_the_apertura_winner_first_in_the_table_waits_in_the_final_for_the_winner_of_the_semifinal() -> None:
    plan = plan_final_stage(2026, ALIANZA, HUANCAYO, [ALIANZA, UNIVERSITARIO, CRISTAL, CUSCO, MELGAR, HUANCAYO, 1, 2, 3])

    assert teams(plan) == [("semi1", Slot(team=UNIVERSITARIO), Slot(team=HUANCAYO)), ("final", Slot(team=ALIANZA), Slot(winner_of="semi1"))]
    assert dict(plan.qualified)[HUANCAYO] == "Ganador del Clausura"


def test_a_winner_outside_the_cut_does_not_qualify() -> None:
    order = [ALIANZA, UNIVERSITARIO, CRISTAL, CUSCO, MELGAR, 1, 2, 3, 4, HUANCAYO]  # el ganador del Clausura terminó décimo
    plan = plan_final_stage(2026, ALIANZA, HUANCAYO, order)

    assert [team for team, _ in plan.qualified] == [ALIANZA, UNIVERSITARIO]
    assert teams(plan) == [("final", Slot(team=ALIANZA), Slot(team=UNIVERSITARIO))]


def test_without_a_winner_among_the_two_best_the_seeds_cross_best_against_worst() -> None:
    order = [CRISTAL, UNIVERSITARIO, MELGAR, HUANCAYO, CUSCO]
    plan = plan_final_stage(2023, MELGAR, HUANCAYO, order)

    assert teams(plan)[:2] == [("semi1", Slot(team=CRISTAL), Slot(team=HUANCAYO)), ("semi2", Slot(team=UNIVERSITARIO), Slot(team=MELGAR))]
    assert teams(plan)[2] == ("final", Slot(winner_of="semi1"), Slot(winner_of="semi2"))


def test_rules_of_a_future_season_are_the_latest_known() -> None:
    assert rules_for(2030) == rules_for(2026) and rules_for(2022).winner_top == 8


def test_the_better_placed_team_hosts_the_second_leg() -> None:
    assert hosts_second_leg(1, 4) and not hosts_second_leg(4, 1)


# --- quién pasa --------------------------------------------------------------------------------------------------------------


def test_2022_final_was_decided_by_goal_difference_after_a_split_on_points() -> None:
    legs = [Leg(MELGAR, ALIANZA, 1, 0), Leg(ALIANZA, MELGAR, 2, 0)]

    assert tie_winner(MELGAR, ALIANZA, legs) == (ALIANZA, "diferencia de gol")


def test_2025_stage_one_was_decided_by_penalties() -> None:
    legs = [Leg(CRISTAL, ALIANZA, 1, 1), Leg(ALIANZA, CRISTAL, 3, 3, pens_home=4, pens_away=5)]

    assert tie_winner(ALIANZA, CRISTAL, legs) == (CRISTAL, "penales")


def test_2023_final_and_2025_stage_two_are_decided_on_points() -> None:
    assert tie_winner(UNIVERSITARIO, ALIANZA, [Leg(UNIVERSITARIO, ALIANZA, 1, 1), Leg(ALIANZA, UNIVERSITARIO, 0, 2)]) == (UNIVERSITARIO, "puntos")
    assert tie_winner(CUSCO, CRISTAL, [Leg(CRISTAL, CUSCO, 1, 0), Leg(CUSCO, CRISTAL, 2, 0)]) == (CUSCO, "diferencia de gol")


def test_a_tie_with_a_missing_score_has_no_winner_yet() -> None:
    assert tie_winner(1, 2, [Leg(1, 2, 0, 0), Leg(2, 1)]) == (None, None)
    assert tie_winner(1, 2, [Leg(1, 2, 0, 0)]) == (None, None)


def test_a_series_level_on_everything_without_a_shootout_in_the_data_waits_for_it() -> None:
    legs = [Leg(1, 2, 1, 0), Leg(2, 1, 1, 0)]

    assert tie_winner(1, 2, legs) == (None, None)
    assert tie_winner(1, 2, legs, shootout_a_wins=True) == (1, "penales")
    assert tie_winner(1, 2, legs, shootout_a_wins=False) == (2, "penales")
