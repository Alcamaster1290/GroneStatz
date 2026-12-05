"""Una llamada para comparar temporadas de un equipo: ``/teams/{id}/seasons`` (métricas con puesto y z en su liga) y ``/teams/{id}/seasons/{season}/match-table``."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tests.test_api_altitude import _world


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    return _world(tmp_path_factory.mktemp("api_team_seasons"), {"Estadio Alfa": 100, "Estadio Beta": 3300, "Estadio Gama": 100, "Estadio Delta": 100})["client"]


def test_the_seasons_come_oldest_first_with_value_rank_z_and_pool_of_each_metric(client: TestClient) -> None:
    body = client.get("/v1/teams/2/seasons", params={"metrics": "points_per_match,ga_per_match"}).json()
    assert body["team"]["name"] == "Beta" and body["tournament"] == "Acumulada" and body["metrics"] == ["points_per_match", "ga_per_match"]
    assert [entry["season"] for entry in body["seasons"]] == [2025, 2026]
    cell = body["seasons"][0]["values"]["points_per_match"]
    assert set(cell) == {"value", "rank", "z", "pool"} and cell["pool"] == 4 and 1 <= cell["rank"] <= 4


def test_the_figures_are_those_of_the_team_page(client: TestClient) -> None:
    body = client.get("/v1/teams/2/seasons", params={"metrics": "points_per_match,matches,gf_per_match"}).json()
    for entry in body["seasons"]:
        page = client.get(f"/v1/teams/2/seasons/{entry['season']}/matches").json()
        played = [game for games in page["tournaments"].values() for game in games if game["goals_for"] is not None and game["status"] != "annulled"]
        points = sum(3 if game["goals_for"] > game["goals_against"] else 1 if game["goals_for"] == game["goals_against"] else 0 for game in played)
        assert entry["values"]["matches"]["value"] == len(played)
        assert abs(entry["values"]["points_per_match"]["value"] - points / len(played)) < 1e-9
        assert abs(entry["values"]["gf_per_match"]["value"] - sum(game["goals_for"] for game in played) / len(played)) < 1e-9


def test_a_tournament_and_a_season_filter_narrow_the_answer(client: TestClient) -> None:
    body = client.get("/v1/teams/2/seasons", params={"metrics": "gf_per_match", "tournament": "Apertura", "seasons": "2026"}).json()
    assert [entry["season"] for entry in body["seasons"]] == [2026] and body["tournament"] == "Apertura"


def test_without_metrics_it_answers_the_default_set(client: TestClient) -> None:
    body = client.get("/v1/teams/2/seasons").json()
    assert {"points_per_match", "gd_per_match", "xgd_per_match", "ga_per_match", "xga_per_match"} <= set(body["metrics"])


def test_an_unknown_metric_or_team_is_rejected(client: TestClient) -> None:
    assert client.get("/v1/teams/2/seasons", params={"metrics": "nope"}).status_code == 422
    assert client.get("/v1/teams/999/seasons").status_code == 404


def test_the_match_table_lists_each_played_match_of_the_season_with_the_mirror_figures(client: TestClient) -> None:
    body = client.get("/v1/teams/2/seasons/2026/match-table").json()
    assert body["season"] == 2026 and body["team"]["name"] == "Beta"
    rows = body["matches"]
    assert len(rows) > 0 and {"match_id", "opp_id", "gf", "ga", "points", "xg", "xga", "xpts", "pens_against", "rest_days"} <= set(rows[0])
    assert all(row["points"] == (3 if row["gf"] > row["ga"] else 1 if row["gf"] == row["ga"] else 0) for row in rows)
    assert [row["date"] for row in rows] == sorted(row["date"] for row in rows)
    assert client.get("/v1/teams/2/seasons/1999/match-table").json()["matches"] == []
