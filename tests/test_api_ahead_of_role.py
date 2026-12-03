"""Un defensa declarado que resulta el punto más adelantado de su equipo (con toques y minutos que lo respalden) jugó más adelantado que su posición."""

from __future__ import annotations

from gronestats.api.queries import flag_ahead_of_role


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
