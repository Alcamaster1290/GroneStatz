"""Un defensa declarado que resulta el punto más adelantado de su equipo (con toques y minutos que lo respalden) jugó más adelantado que su posición."""

from __future__ import annotations

from gronestats.api.queries import flag_ahead_of_role, flag_behind_defense, flag_role_mismatch


def _player(player_id: int, position: str, x: float, points: int | None = 40, minutes: int | None = 90) -> dict:
    return {"player_id": player_id, "position": position, "x": x, "y": 50.0, "points_count": points, "minutes": minutes}


def _flags(players: list[dict]) -> dict[int, bool]:
    return {item["player_id"]: item["ahead_of_role"] for item in flag_ahead_of_role(players)}


def test_a_defender_who_is_the_most_advanced_point_of_the_team_is_flagged_and_nobody_else() -> None:
    team = [_player(1, "G", 9), _player(2, "D", 71), _player(3, "D", 40), _player(4, "M", 58), _player(5, "F", 66)]

    assert _flags(team) == {1: False, 2: True, 3: False, 4: False, 5: False}


def test_a_forward_or_a_midfielder_as_the_most_advanced_point_is_normal() -> None:
    assert not any(_flags([_player(1, "G", 9), _player(2, "D", 40), _player(3, "M", 60), _player(4, "F", 55)]).values())  # un medio por delante: extremo o mediapunta
    assert not any(_flags([_player(1, "G", 9), _player(2, "D", 40), _player(3, "F", 70)]).values())


def test_a_short_stint_does_not_back_the_average_so_it_is_not_flagged() -> None:
    assert _flags([_player(1, "G", 9), _player(2, "D", 71, points=12), _player(3, "F", 60)])[2] is False  # pocos toques
    assert _flags([_player(1, "G", 9), _player(2, "D", 71, minutes=25), _player(3, "F", 60)])[2] is False  # pocos minutos
    assert _flags([_player(1, "G", 9), _player(2, "D", 71, minutes=None), _player(3, "F", 60)])[2] is False  # sin minutos no se puede comprobar
    assert _flags([_player(1, "G", 9), _player(2, "D", 71, points=None), _player(3, "F", 60)])[2] is False


def test_the_goalkeeper_is_never_a_candidate_and_a_tie_flags_nobody() -> None:
    assert not any(_flags([_player(1, "G", 80), _player(2, "D", 40), _player(3, "F", 60)]).values())  # un arquero adelantado sería un dato roto, no un rol
    assert not any(_flags([_player(1, "G", 9), _player(2, "D", 66), _player(3, "F", 66)]).values())  # empate: no se sabe quién


def test_it_keeps_the_players_and_their_order_and_copes_with_empty_or_tiny_teams() -> None:
    team = [_player(1, "G", 9), _player(2, "D", 71)]
    assert [item["player_id"] for item in flag_ahead_of_role(team)] == [1, 2] and _flags(team)[2] is True  # un defensa y un arquero: el defensa es el más adelantado de campo
    assert flag_ahead_of_role([]) == []
    assert all(item["ahead_of_role"] is False for item in flag_ahead_of_role([_player(1, "G", 9)]))


def test_a_player_without_a_position_x_is_ignored_instead_of_breaking_the_rule() -> None:
    team = [_player(1, "G", 9), {**_player(2, "D", 0), "x": None}, _player(3, "D", 71), _player(4, "F", 60)]

    assert _flags(team) == {1: False, 2: False, 3: True, 4: False}


def test_the_defender_must_lead_the_next_outfield_point_by_at_least_the_gap() -> None:
    assert _flags([_player(1, "G", 9), _player(2, "D", 66.1), _player(3, "F", 66.0)])[2] is False  # ventaja de 0,1: ruido, no un rol
    assert _flags([_player(1, "G", 9), _player(2, "D", 68.9), _player(3, "F", 66.0)])[2] is False  # 2,9 todavía no
    assert _flags([_player(1, "G", 9), _player(2, "D", 69.0), _player(3, "F", 66.0)])[2] is True  # 3 exactos sí


def test_the_edges_of_the_touches_and_minutes_that_back_the_average() -> None:
    assert _flags([_player(1, "G", 9), _player(2, "D", 71, points=19), _player(3, "F", 60)])[2] is False
    assert _flags([_player(1, "G", 9), _player(2, "D", 71, points=20), _player(3, "F", 60)])[2] is True
    assert _flags([_player(1, "G", 9), _player(2, "D", 71, minutes=29), _player(3, "F", 60)])[2] is False
    assert _flags([_player(1, "G", 9), _player(2, "D", 71, minutes=30), _player(3, "F", 60)])[2] is True


# --- el delantero declarado que quedó por detrás de la línea de defensas ------------------------------------------------


def _behind(players: list[dict]) -> dict[int, bool]:
    return {item["player_id"]: item["behind_defense"] for item in flag_behind_defense(players)}


def test_a_declared_forward_behind_the_mean_line_of_the_defenders_is_flagged() -> None:
    team = [_player(1, "G", 9), _player(2, "D", 40), _player(3, "D", 44), _player(4, "D", 42), _player(5, "M", 55), _player(6, "F", 30), _player(7, "F", 66)]

    assert _behind(team) == {1: False, 2: False, 3: False, 4: False, 5: False, 6: True, 7: False}  # solo el delantero 6, a 12 de la línea (42)


def test_only_a_forward_is_flagged_never_a_midfielder_or_a_defender_behind_the_line() -> None:
    team = [_player(1, "G", 9), _player(2, "D", 40), _player(3, "D", 44), _player(4, "M", 20), _player(5, "D", 30)]

    assert not any(_behind(team).values())


def test_a_forward_ahead_of_or_on_the_line_is_not_flagged() -> None:
    assert not any(_behind([_player(1, "D", 40), _player(2, "D", 44), _player(3, "F", 42)]).values())  # justo en la línea
    assert not any(_behind([_player(1, "D", 40), _player(2, "D", 44), _player(3, "F", 60)]).values())


def test_a_short_stint_or_a_team_without_a_defensive_line_is_not_judged() -> None:
    defenders = [_player(1, "D", 40), _player(2, "D", 44)]
    assert _behind([*defenders, _player(3, "F", 20, points=10)])[3] is False
    assert _behind([*defenders, _player(3, "F", 20, minutes=20)])[3] is False
    assert _behind([*defenders, _player(3, "F", 20, minutes=None)])[3] is False
    assert _behind([_player(1, "D", 40), _player(2, "F", 20)])[2] is False  # con un solo defensa no hay línea


def test_the_edges_of_the_touches_and_minutes_for_the_forward_behind_the_line() -> None:
    defenders = [_player(1, "D", 40), _player(2, "D", 44)]
    assert _behind([*defenders, _player(3, "F", 20, points=19)])[3] is False
    assert _behind([*defenders, _player(3, "F", 20, points=20)])[3] is True
    assert _behind([*defenders, _player(3, "F", 20, minutes=29)])[3] is False
    assert _behind([*defenders, _player(3, "F", 20, minutes=30)])[3] is True


def test_the_goalkeeper_does_not_count_for_the_line_and_a_missing_x_is_ignored() -> None:
    team = [_player(1, "G", 5), _player(2, "D", 40), _player(3, "D", 44), {**_player(4, "D", 0), "x": None}, _player(5, "F", 30)]

    assert _behind(team)[5] is True and _behind(team)[1] is False


def test_both_marks_come_together_and_do_not_mix() -> None:
    team = [_player(1, "G", 9), _player(2, "D", 80), _player(3, "D", 40), _player(4, "F", 20), _player(5, "M", 50)]
    result = {item["player_id"]: (item["ahead_of_role"], item["behind_defense"]) for item in flag_role_mismatch(team)}

    assert result[2] == (True, False) and result[4] == (False, True) and result[3] == (False, False)
    assert [item["player_id"] for item in flag_role_mismatch(team)] == [1, 2, 3, 4, 5]


def test_the_goalkeeper_is_left_out_before_looking_for_the_most_advanced_point() -> None:
    # un arquero con x roto (80) por delante de todos: el más adelantado de CAMPO es el defensa de 70, y ese sí se marca; sin dejar fuera al arquero no se marcaría a nadie
    assert _flags([_player(1, "G", 80), _player(2, "D", 70), _player(3, "F", 60)]) == {1: False, 2: True, 3: False}


def test_a_nan_position_is_ignored_and_does_not_hide_the_real_most_advanced_defender() -> None:
    team = [_player(1, "G", 9), {**_player(2, "D", 0), "x": float("nan")}, _player(3, "D", 71), _player(4, "F", 60)]

    assert _flags(team) == {1: False, 2: False, 3: True, 4: False}
    behind = {item["player_id"]: item["behind_defense"] for item in flag_behind_defense([_player(1, "D", 40), {**_player(2, "D", 0), "x": float("nan")}, _player(3, "D", 44), _player(4, "F", 30)])}
    assert behind[4] is True  # la línea de defensas se calcula con los dos que tienen x
