from __future__ import annotations

import pytest

from gronestats.analysis.style import BLOCK_SIZE, blocks, figure, per_match

OWN = {"possession": 60.0, "shots": 10.0, "shots_on_target": 4.0, "passes": 400.0, "accurate_passes": 320.0, "fouls": 12.0, "xg": 1.5}
RIVAL = {"possession": 40.0, "shots": 6.0, "shots_on_target": 2.0, "passes": 300.0, "accurate_passes": 210.0, "fouls": 14.0, "xg": 0.5}


def _game(number: int, result: str = "G", gf: int = 1, ga: int = 0, own: dict | None = OWN, rival: dict | None = RIVAL) -> dict:
    return {"match_id": number, "date": f"2026-02-{number:02d}T15:00:00", "round_number": number, "result": result, "goals_for": gf, "goals_against": ga, "own": own, "rival": rival}


def test_blocks_are_consecutive_groups_of_five_and_the_last_may_be_partial() -> None:
    games = [_game(n) for n in range(1, 18)]
    result = blocks(games)

    assert BLOCK_SIZE == 5 and [len(block) for block in result] == [5, 5, 5, 2]
    assert [game["match_id"] for game in result[1]] == [6, 7, 8, 9, 10]


def test_blocks_follow_the_date_even_when_the_input_is_shuffled() -> None:
    games = [_game(3), _game(1), _game(2)]

    assert [game["match_id"] for block in blocks(games, size=2) for game in block] == [1, 2, 3]


def test_per_match_averages_points_goals_and_team_stats() -> None:
    games = [_game(1, "G", 2, 0), _game(2, "E", 1, 1), _game(3, "P", 0, 3)]
    result = per_match(games)

    assert result["matches"] == 3 and result["points"] == 4 and result["points_per_match"] == pytest.approx(4 / 3)
    assert (result["goals_for"], result["goals_against"]) == (pytest.approx(1.0), pytest.approx(4 / 3))
    assert (result["xg_for"], result["xg_against"]) == (pytest.approx(1.5), pytest.approx(0.5))
    assert (result["possession"], result["shots_for"], result["shots_against"], result["fouls"]) == (60.0, 10.0, 6.0, 12.0)
    assert result["pass_pct"] == pytest.approx(0.8)


def test_pass_accuracy_is_weighted_by_passes_not_an_average_of_percentages() -> None:
    a = {**OWN, "passes": 100.0, "accurate_passes": 90.0}
    b = {**OWN, "passes": 300.0, "accurate_passes": 150.0}

    assert per_match([_game(1, own=a), _game(2, own=b)])["pass_pct"] == pytest.approx(240 / 400)  # no (0,9 + 0,5) / 2


def test_matches_without_team_stats_do_not_count_in_those_averages() -> None:
    games = [_game(1), _game(2, "E", own=None, rival=None)]
    result = per_match(games)

    assert result["matches"] == 2 and result["with_stats"] == 1 and result["possession"] == 60.0 and result["points_per_match"] == pytest.approx(4 / 2)  # los puntos sí cuentan los dos partidos


def test_without_any_team_stats_the_averages_are_none() -> None:
    result = per_match([_game(1, own=None, rival=None)])

    assert result["possession"] is None and result["pass_pct"] is None and result["xg_for"] is None and result["with_stats"] == 0


def test_figure_is_the_best_average_rating_with_at_least_two_real_appearances() -> None:
    rows = [
        (1, 7.9, 90), (1, 7.5, 70),  # el 1: una sola actuación grande, dos en total
        (2, 8.5, 90),  # el 2: solo una; no alcanza
        (3, 7.0, 90), (3, 7.2, 90), (3, 7.1, 90),  # el 3: tres, media 7,1
        (4, 9.9, 20), (4, 9.9, 15),  # el 4: no llega a 45 minutos en ninguna
    ]
    best = figure([{"player_id": p, "rating": r, "minutes": m} for p, r, m in rows])

    assert best == {"player_id": 1, "rating": pytest.approx(7.7), "matches": 2}


def test_figure_breaks_ties_with_more_matches_and_is_none_without_candidates() -> None:
    tie = [{"player_id": 5, "rating": 7.0, "minutes": 90}, {"player_id": 5, "rating": 7.0, "minutes": 90}, {"player_id": 6, "rating": 7.0, "minutes": 90}, {"player_id": 6, "rating": 7.0, "minutes": 90},
           {"player_id": 6, "rating": 7.0, "minutes": 90}]

    assert figure(tie)["player_id"] == 6
    assert figure([{"player_id": 7, "rating": 8.0, "minutes": 90}]) is None
    assert figure([]) is None
