"""Perfil de jugador (`/v1/players/{id}`): tarjetas de la ficha de DeChalaca y la opción «todas las temporadas», sobre las entradas sintéticas.

Solo 2026 tiene fichas (`player_stints`): el 11 recibe una amarilla en la ficha del primer partido, el 21 es expulsado ahí mismo y 2025 no trae ficha alguna.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.web_inputs import SEASONS, make_web_inputs


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    root = tmp_path_factory.mktemp("api_player_profile")
    inputs = make_web_inputs(root / "inputs")
    out = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    return TestClient(create_app(bundle_dir=out, images_dir=images))


def profile(client: TestClient, player: int, **params):
    return client.get(f"/v1/players/{player}", params=params)


def season_row(body: dict, season: int) -> dict:
    return next(item for item in body["seasons"] if item["season"] == season)


def test_cards_come_from_the_dechalaca_sheets_and_stay_null_without_one(client: TestClient) -> None:
    body = profile(client, 11, season=2026).json()
    assert (body["season_stats"]["yellow_cards"], body["season_stats"]["red_cards"]) == (1, 0)
    assert (season_row(body, 2026)["yellow_cards"], season_row(body, 2026)["red_cards"]) == (1, 0)
    # 2025 no tiene ficha: ni un cero inventado
    assert (season_row(body, 2025)["yellow_cards"], season_row(body, 2025)["red_cards"]) == (None, None)
    assert profile(client, 11, season=2025).json()["season_stats"]["yellow_cards"] is None


def test_a_sent_off_player_has_a_red_and_no_yellow_and_a_clean_one_has_zeros(client: TestClient) -> None:
    sent_off = profile(client, 21, season=2026).json()["season_stats"]
    assert (sent_off["yellow_cards"], sent_off["red_cards"]) == (0, 1)
    clean = profile(client, 12, season=2026).json()["season_stats"]
    assert (clean["yellow_cards"], clean["red_cards"]) == (0, 0)


def test_all_seasons_add_up_each_season_and_say_they_are_the_career(client: TestClient) -> None:
    body = profile(client, 11, season="todas").json()
    stats, rows = body["season_stats"], body["seasons"]
    assert body["scope"] == "career" and body["selected_season"] is None and stats["season"] is None and body["missing_reason"] is None
    assert stats["matches"] == sum(item["matches"] for item in rows) and stats["minutes"] == sum(item["minutes"] for item in rows)
    assert stats["goals"] == sum(item["goals"] for item in rows) and stats["assists"] == sum(item["assists"] for item in rows)
    assert stats["shots"] == sum(item["shots"] for item in rows) and stats["xg"] == pytest.approx(sum(item["xg"] for item in rows))
    assert stats["goals_minus_xg"] == pytest.approx(stats["goals"] - stats["xg"])
    assert (stats["yellow_cards"], stats["red_cards"]) == (1, 0)  # solo cuenta lo que tiene ficha
    assert len(rows) == 2 and body["player"]["player_id"] == 11


def test_a_single_season_keeps_its_scope_and_the_default_is_the_latest(client: TestClient) -> None:
    assert profile(client, 11, season=2025).json()["scope"] == "season"
    default = profile(client, 11).json()
    assert default["scope"] == "season" and default["selected_season"] == 2026


def test_all_seasons_without_card_sheets_have_null_cards(client: TestClient) -> None:
    body = profile(client, 12, season="todas").json()
    assert body["season_stats"]["yellow_cards"] == 0  # la ficha de 2026 existe y no lista tarjetas
    assert profile(client, 11, season=2025).json()["season_stats"]["red_cards"] is None


def test_a_bad_season_is_still_an_error_and_a_missing_one_reports_it(client: TestClient) -> None:
    assert profile(client, 11, season="abc").status_code == 422
    assert profile(client, 999999, season="todas").status_code == 404
    missing = profile(client, 11, season=1999).json()
    assert missing["season_stats"] is None and missing["missing_reason"] == "no_data_for_season"


@pytest.mark.parametrize("path", ["shots", "heatmap", "positions", "teammates", "clean-sheets"])
def test_the_other_player_endpoints_accept_all_seasons_as_the_career(client: TestClient, path: str) -> None:
    everything = client.get(f"/v1/players/11/{path}", params={"season": "todas"})
    career = client.get(f"/v1/players/11/{path}")
    assert everything.status_code == 200 and everything.json() == career.json()
    assert everything.json()["season"] is None or path == "clean-sheets"
    assert client.get(f"/v1/players/11/{path}", params={"season": "abc"}).status_code == 422


def test_the_career_row_adds_every_field_season_by_season_and_keeps_a_missing_card_count_missing() -> None:
    from gronestats.api.queries import _career_stats

    def season(year: int, **over: object) -> dict:
        base = {"season": year, "team_id": 1, "team": {"team_id": 1}, "matches": 10, "minutes": 900, "goals": 3, "assists": 2, "yellow": None, "red": None, "rating": None,
                "shots": 20, "xg": 2.5, "yellow_cards": 1, "red_cards": 0}
        return {**base, **over}

    # la lista viene de la temporada más nueva a la más vieja: cada campo tiene valores distintos para que una suma mal hecha (o tomar solo la primera) se note
    career = _career_stats([season(2026, assists=3, red_cards=1, yellow_cards=2, matches=11), season(2025, assists=4, red_cards=2, yellow_cards=5, matches=12)])

    assert career["matches"] == 23 and career["assists"] == 7 and career["red_cards"] == 3 and career["yellow_cards"] == 7
    # una temporada sin ficha (None) no borra a la que sí la tiene, y si ninguna la tiene sigue siendo None (no un cero inventado)
    mixed = _career_stats([season(2026, red_cards=None, yellow_cards=None), season(2025, red_cards=2, yellow_cards=5)])
    assert mixed["red_cards"] == 2 and mixed["yellow_cards"] == 5
    none = _career_stats([season(2026, red_cards=None, yellow_cards=None), season(2025, red_cards=None, yellow_cards=None)])
    assert none["red_cards"] is None and none["yellow_cards"] is None
