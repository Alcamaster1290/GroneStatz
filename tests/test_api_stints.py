"""`GET /v1/matches/{id}/stints`: quién jugó, desde qué minuto y hasta cuál, con los cambios agrupados para marcarlos sobre el impulso.

Sobre las entradas sintéticas (`tests/fixtures/web_inputs.py`): Alfa-Beta trae ficha de DeChalaca (Beta lleva un expulsado al 88'), Gama-Delta trae una ficha que contradice
a SofaScore y Alfa-Gama no tiene ficha (todo estimado).
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.web_inputs import PNG, SEASONS, make_web_inputs


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("api_stints")
    inputs = make_web_inputs(root / "inputs")
    out = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    (images / "teams" / "1.png").write_bytes(PNG)
    return {"client": TestClient(create_app(bundle_dir=out, images_dir=images)), "played": inputs.played}


def stints(world, match_id: int):
    return world["client"].get(f"/v1/matches/{match_id}/stints")


def test_a_match_with_a_sheet_lists_each_team_starters_first_then_the_substitutes(world) -> None:
    body = stints(world, world["played"][2026][0]).json()

    assert body["available"] is True and body["missing_reason"] is None and body["teams"]["home"]["name"] == "Alfa"
    assert [(p["player_id"], p["is_starter"], p["minute_in"]) for p in body["players"]["home"]] == [(11, True, 0), (12, False, 70)]
    assert [p["player_id"] for p in body["players"]["away"]] == [21, 22]
    starter = body["players"]["home"][0]
    assert {"name", "photo", "shirt_number", "position", "minute_out", "minutes", "exit_reason", "source", "review", "rating"} <= set(starter)
    assert (starter["source"], starter["minutes"], starter["minute_out"], starter["review"]) == ("dechalaca", 90, None, False)  # un dato que falta es nulo, nunca un 0


def test_the_changes_group_the_entries_and_the_exits_of_each_side_by_minute(world) -> None:
    body = stints(world, world["played"][2026][1]).json()  # Gama-Delta: el 31 sale al 80' y el 32 entra al 60'

    home = [(change["minute"], change["out"], change["in"], change["approx"]) for change in body["changes"] if change["side"] == "home"]
    assert home == [(60, [], [32], False), (80, [31], [], False)]  # la ficha no junta la entrada y la salida en el mismo minuto
    away_change = next(change for change in body["changes"] if change["side"] == "away")
    assert (away_change["minute"], away_change["in"], away_change["out"]) == (70, [42], [])  # la ficha no dice quién salió
    assert [change["minute"] for change in body["changes"]] == sorted(change["minute"] for change in body["changes"])


def test_a_red_card_is_not_a_change(world) -> None:
    body = stints(world, world["played"][2026][0]).json()

    assert body["reds"] == [{"minute": 88, "side": "away", "player_id": 21}]
    assert all(21 not in change["out"] for change in body["changes"])


def test_an_estimated_change_says_so(world) -> None:
    body = stints(world, world["played"][2026][2]).json()  # Alfa-Gama: sin ficha

    assert {change["approx"] for change in body["changes"]} == {True}
    assert body["sources"] == {"sofascore": 0, "dechalaca": 0, "estimado": 4, "review": 0}


def test_the_sources_count_exact_estimated_and_the_rows_to_review(world) -> None:
    assert stints(world, world["played"][2026][0]).json()["sources"] == {"sofascore": 0, "dechalaca": 4, "estimado": 0, "review": 0}
    assert stints(world, world["played"][2026][1]).json()["sources"] == {"sofascore": 0, "dechalaca": 4, "estimado": 0, "review": 2}


def test_a_match_without_minutes_says_why_instead_of_inventing_them(world) -> None:
    postponed = 2026 * 1000 + 100 + 3 * 10 + 1  # el Clausura aplazado: no se jugó
    body = stints(world, postponed).json()

    assert body["available"] is False and body["missing_reason"] == "no_data"
    assert body["players"] == {"home": [], "away": []} and body["changes"] == [] and body["reds"] == []


def test_an_unknown_match_is_a_404(world) -> None:
    assert stints(world, 1).status_code == 404


def test_minutes_and_shirt_numbers_are_whole_numbers_in_the_json(world) -> None:
    body = stints(world, world["played"][2026][0]).json()  # to_json deja los enteros con nulos como 62.0; aquí son minutos y dorsales enteros
    for player in [*body["players"]["home"], *body["players"]["away"]]:
        for key in ("shirt_number", "minute_in", "minute_out", "minutes"):
            assert player[key] is None or type(player[key]) is int, (key, player[key])
    assert all(type(change["minute"]) is int for change in body["changes"]) and all(type(red["minute"]) is int for red in body["reds"])


def test_each_player_carries_his_yellow_cards_as_a_whole_number_or_null_when_the_match_has_no_sheet(world) -> None:
    with_sheet = stints(world, world["played"][2026][0]).json()
    by_id = {p["player_id"]: p for p in [*with_sheet["players"]["home"], *with_sheet["players"]["away"]]}

    assert by_id[11]["yellows"] == 1 and type(by_id[11]["yellows"]) is int  # amarilla al 30'
    assert by_id[21]["yellows"] == 0  # con ficha y sin amarillas: cero
    assert by_id[21]["reds"] == 1 and by_id[11]["reds"] == 0 and type(by_id[21]["reds"]) is int  # el expulsado de la ficha trae su roja; con ficha y sin roja es cero
    without = stints(world, world["played"][2026][2]).json()
    assert all(p["yellows"] is None for p in [*without["players"]["home"], *without["players"]["away"]])  # sin ficha: se ignora, no son ceros
