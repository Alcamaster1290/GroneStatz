"""Posiciones estándar de un jugador (`/v1/players/{id}/positions`), sobre las entradas sintéticas.

Las posiciones medias existen solo en los tres primeros partidos jugados de cada temporada y todos los jugadores del fixture son delanteros centrales
(letra F, `y` entre 45 y 50): el jugador 11 es titular de 90 minutos y el 12, suplente de 20.
"""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.web_inputs import SEASONS, make_web_inputs


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("api_player_positions")
    inputs = make_web_inputs(root / "inputs")
    out = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    rows = pd.read_parquet(inputs.data_dir / "2026" / "dashboard" / "current" / "average_positions.parquet")
    return {"client": TestClient(create_app(bundle_dir=out, images_dir=images)), "with_position": int(rows.loc[rows["player_id"] == 11, "match_id"].nunique())}


def test_a_player_is_counted_by_match_in_each_standard_position(world) -> None:
    body = world["client"].get("/v1/players/11/positions", params={"season": 2026}).json()

    assert body["main"] == "DC" and body["missing_reason"] is None
    assert [{key: value for key, value in item.items() if key != "games"} for item in body["positions"]] == [
        {"code": "DC", "label": "Delantero centro", "matches": world["with_position"], "minutes": 90 * world["with_position"], "share": 1.0}
    ]
    assert body["classified"] == world["with_position"] and body["season"] == 2026 and body["min_minutes"] == 20


def test_matches_without_a_position_are_not_counted_but_stay_in_the_appearances(world) -> None:
    body = world["client"].get("/v1/players/11/positions", params={"season": 2026}).json()

    assert body["appearances"] > body["classified"]


def test_without_a_season_it_adds_up_the_whole_career(world) -> None:
    client = world["client"]
    career = client.get("/v1/players/11/positions").json()
    one = client.get("/v1/players/11/positions", params={"season": 2026}).json()

    assert career["season"] is None and career["classified"] > one["classified"]
    assert career["positions"][0]["share"] == 1.0


def test_a_player_who_only_came_on_for_a_few_minutes_still_counts_from_twenty(world) -> None:
    body = world["client"].get("/v1/players/12/positions", params={"season": 2026}).json()

    assert body["classified"] > 0 and body["positions"][0]["minutes"] == 20 * body["classified"]


def test_a_season_without_data_says_why_instead_of_returning_zeros(world) -> None:
    body = world["client"].get("/v1/players/11/positions", params={"season": 1999}).json()

    assert body["positions"] == [] and body["main"] is None and body["missing_reason"] == "no_data" and body["appearances"] == 0


def test_an_unknown_player_is_a_404(world) -> None:
    assert world["client"].get("/v1/players/987654/positions").status_code == 404


def test_each_position_lists_its_matches_newest_first_with_the_opponent_and_the_score(world) -> None:
    body = world["client"].get("/v1/players/11/positions", params={"season": 2026}).json()
    games = body["positions"][0]["games"]

    assert len(games) == body["positions"][0]["matches"]
    assert [game["date"] for game in games] == sorted((game["date"] for game in games), reverse=True)
    first = games[0]
    assert first["season"] == 2026 and first["rival"] and first["minutes"] == 90 and first["starter"] is True
    assert (first["goals_for"] is None) == (first["goals_against"] is None)


def test_the_games_of_the_whole_career_come_from_every_season(world) -> None:
    body = world["client"].get("/v1/players/11/positions").json()
    games = body["positions"][0]["games"]

    assert len(games) == body["classified"] and len({game["season"] for game in games}) > 1
