"""Compañeros y parecidos del jugador (`/v1/players/{id}/teammates` y `/peers`), sobre las entradas sintéticas.

Cada equipo tiene dos jugadores (``equipo·10 + 1`` titular de 90 minutos y ``equipo·10 + 2`` suplente de 20, todos delanteros) y cuatro equipos, así que el único compañero del
jugador 11 es el 12 y a quien se puede comparar con él es a los demás titulares (21, 31, 41).
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.web_inputs import SEASONS, make_web_inputs


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    root = tmp_path_factory.mktemp("api_player_teammates")
    inputs = make_web_inputs(root / "inputs")
    out = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    return TestClient(create_app(bundle_dir=out, images_dir=images))


def teammates(client: TestClient, player: int = 11, **params):
    return client.get(f"/v1/players/{player}/teammates", params=params)


def peers(client: TestClient, player: int = 11, **params):
    return client.get(f"/v1/players/{player}/peers", params={"season": 2026, **params})


# --- compañeros -------------------------------------------------------------------------------------------------------------


def test_the_only_teammate_of_a_player_in_a_season_is_the_other_one_of_his_team(client: TestClient) -> None:
    body = teammates(client, season=2026).json()

    assert [item["player_id"] for item in body["teammates"]] == [12] and body["total"] == 1 and body["season"] == 2026
    mate = body["teammates"][0]
    assert mate["name"] == "Jugador 12" and mate["team"]["team_id"] == 1
    assert mate["minutes_together"] > 0 and 0 <= mate["share_of_player"] <= 1 and mate["verdict"] in {"better", "worse", "unclear", "none"}
    assert mate["eligible"] == (mate["n_with"] >= body["min_matches"])


def test_without_a_season_it_is_the_whole_career_and_adds_up_the_seasons(client: TestClient) -> None:
    season = teammates(client, season=2026).json()["teammates"][0]
    career = teammates(client).json()
    mate = career["teammates"][0]

    assert career["season"] is None and mate["player_id"] == 12
    assert mate["n_with"] >= season["n_with"] and mate["minutes_together"] > season["minutes_together"]


def test_the_position_of_the_player_and_of_his_teammates_comes_with_them(client: TestClient) -> None:
    body = teammates(client, season=2026).json()

    assert body["own"] is None or {"x", "y"} <= set(body["own"])
    assert body["teammates"][0]["pos"] is None or 0 <= body["teammates"][0]["pos"]["x"] <= 100


def test_a_player_without_teammates_in_a_season_says_why(client: TestClient) -> None:
    body = teammates(client, season=1999).json()

    assert body["teammates"] == [] and body["missing_reason"] == "no_data" and body["total"] == 0


def test_an_unknown_player_is_a_404_and_a_bad_limit_a_422(client: TestClient) -> None:
    assert teammates(client, 987654).status_code == 404
    assert teammates(client, limit=0).status_code == 422


# --- parecidos --------------------------------------------------------------------------------------------------------------


def test_without_a_choice_the_player_is_compared_with_the_suggested_ones(client: TestClient) -> None:
    body = peers(client).json()

    assert body["available"] and body["role"] == "F" and body["role_label"] == "Delantero" and body["season"] == 2026
    suggested = [item["player_id"] for item in body["suggested"]]
    assert suggested and 11 not in suggested
    assert [item["player_id"] for item in body["compared"]] == [11, *suggested] and body["compared"][0]["is_self"]
    assert all(item["suggested"] for item in body["compared"][1:]) and body["rejected"] == []


def test_a_chosen_list_replaces_the_suggestion_and_keeps_the_order(client: TestClient) -> None:
    body = peers(client, vs="31,21").json()

    assert [item["player_id"] for item in body["compared"]] == [11, 31, 21]
    assert body["stats"]["players"] and [item["player_id"] for item in body["stats"]["players"]] == [11, 31, 21]


def test_each_compared_player_has_a_heatmap_and_its_similarity_with_the_first(client: TestClient) -> None:
    body = peers(client, vs="21").json()
    own, other = body["compared"]

    assert own["heat_similarity"] == 1.0 and (other["heat_similarity"] is None or 0 <= other["heat_similarity"] <= 1)
    assert own["heat"]["cols"] == own["heat"]["rows"] == 20 and own["heat"]["total"] == sum(cell["n"] for cell in own["heat"]["cells"])


def test_the_difference_map_is_the_players_share_minus_the_average_of_the_others(client: TestClient) -> None:
    body = peers(client, vs="21,31").json()

    assert all(abs(item["d"]) >= 0.0005 for item in body["difference"])  # los jugadores sintéticos tienen todos el mismo heatmap: no hay diferencia que mostrar
    assert sum(item["d"] for item in body["difference"]) == pytest.approx(0.0, abs=0.05)  # los dos reparten el 100 % de su tiempo: lo que uno gana en una zona lo pierde en otra


def test_unknown_players_and_himself_are_dropped_and_the_unknown_are_reported(client: TestClient) -> None:
    body = peers(client, vs="11,21,987654").json()

    assert [item["player_id"] for item in body["compared"]] == [11, 21]
    assert body["rejected"] == [{"player_id": 987654, "name": None, "reason": "unknown"}]


def test_an_empty_choice_is_compared_with_nobody_and_has_no_stats(client: TestClient) -> None:
    body = peers(client, vs="").json()

    assert [item["player_id"] for item in body["compared"]] == [11] and body["stats"] is None and body["difference"] == []


def test_a_season_without_stats_or_a_badly_written_choice_is_explained(client: TestClient) -> None:
    body = client.get("/v1/players/11/peers", params={"season": 1999}).json()

    assert body["available"] is False and body["missing_reason"] == "no_data_for_season" and body["compared"] == []
    assert peers(client, vs="a,b").status_code == 422
    assert client.get("/v1/players/987654/peers", params={"season": 2026}).status_code == 404


def test_better_or_worse_needs_enough_matches_together_and_apart() -> None:
    from gronestats.api.queries import _synergy_verdict

    wide = {"synergy": 0.5, "synergy_low": 0.1, "synergy_high": 0.9}
    assert _synergy_verdict({**wide, "n_with": 12, "n_one": 6}) == "better"
    assert _synergy_verdict({"synergy": -0.5, "synergy_low": -0.9, "synergy_high": -0.1, "n_with": 12, "n_one": 6}) == "worse"
    assert _synergy_verdict({**wide, "synergy_low": -0.2, "n_with": 12, "n_one": 6}) == "unclear"  # el intervalo cruza el cero
    assert _synergy_verdict({**wide, "n_with": 2, "n_one": 6}) == "unclear" and _synergy_verdict({**wide, "n_with": 12, "n_one": 2}) == "unclear"
    assert _synergy_verdict({"synergy": None, "synergy_low": None, "synergy_high": None, "n_with": 31, "n_one": 0}) == "none"
