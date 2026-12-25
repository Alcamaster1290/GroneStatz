"""Historial por temporada de un equipo: la altitud de la sede, el nivel del rival y la importancia del partido, temporada por temporada.

Reutiliza lo que ya calcula la ficha de cada temporada (`/teams/{id}/seasons/{season}/matches`), así que las cifras tienen que coincidir con ella.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tests.test_api_altitude import _world


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    return _world(tmp_path_factory.mktemp("api_team_history"), {"Estadio Alfa": 100, "Estadio Beta": 3300, "Estadio Gama": 100, "Estadio Delta": 100})["client"]


def history(client: TestClient, team: int = 2, **params):
    return client.get(f"/v1/teams/{team}/history", params=params)


def test_there_is_one_entry_per_season_oldest_first(client: TestClient) -> None:
    body = history(client).json()

    assert body["tournament"] == "Acumulada" and body["team"]["name"] == "Beta"
    assert [entry["season"] for entry in body["seasons"]] == [2025, 2026]


def test_each_season_has_exactly_the_figures_of_its_team_page(client: TestClient) -> None:
    for entry in history(client).json()["seasons"]:
        page = client.get(f"/v1/teams/2/seasons/{entry['season']}/matches").json()
        wanted = page["contexts"]["tournaments"]["Acumulada"]

        assert entry["base_altitude_m"] == page["base_altitude_m"]
        assert entry["altitude"] == page["altitude"]["tournaments"]["Acumulada"]
        assert entry["rival_level"] == wanted["rival_level"] and entry["importance"] == wanted["importance"]
        assert entry["unknown_level"] == wanted["unknown_level"] and entry["unknown_importance"] == wanted["unknown_importance"]


def test_a_tournament_can_be_chosen(client: TestClient) -> None:
    body = history(client, tournament="Clausura").json()

    assert body["tournament"] == "Clausura" and body["seasons"]
    for entry in body["seasons"]:
        page = client.get(f"/v1/teams/2/seasons/{entry['season']}/matches").json()
        assert entry["altitude"] == page["altitude"]["tournaments"]["Clausura"]
        assert entry["rival_level"] == page["contexts"]["tournaments"]["Clausura"]["rival_level"]


def test_the_altitude_record_of_the_only_high_club_is_in_every_season(client: TestClient) -> None:
    for entry in history(client).json()["seasons"]:
        assert entry["base_altitude_m"] == 3300
        assert entry["altitude"]["altura"]["played"] > 0  # Beta es local en Beta, a 3.300 m


def test_a_team_that_did_not_play_every_season_only_lists_the_ones_it_played(client: TestClient) -> None:
    seasons = [entry["season"] for entry in history(client, team=3).json()["seasons"]]
    assert seasons == sorted(seasons) and set(seasons) <= {2025, 2026}


def test_history_rejects_bad_requests(client: TestClient) -> None:
    assert history(client, team=999).status_code == 404
    assert history(client, tournament="Verano").status_code == 422
