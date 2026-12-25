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
    assert client.get("/v1/teams/2/seasons/1999/match-table").status_code == 404  # una temporada que el equipo no jugó no es una lista vacía


def test_the_rival_level_is_the_one_of_that_season_not_the_fixed_reference(client: TestClient) -> None:
    for season in (2025, 2026):
        page = client.get(f"/v1/teams/2/seasons/{season}/matches").json()
        levels = {game["rival"]["team_id"]: game["rival"]["level"] for games in page["tournaments"].values() for game in games}
        assert len(levels) > 0 and all(level in {"Candidato", "Competitivo", "Promedio", "Descenso"} for level in levels.values())  # los 4 clubes tienen nivel en cada temporada, también el sin nivel de referencia


def test_the_coaches_of_a_season_split_the_team_figures_and_declare_the_matches_without_one(client: TestClient) -> None:
    body = client.get("/v1/teams/1/seasons/2026/coaches").json()
    assert body["team"]["name"] == "Alfa" and body["season"] == 2026
    assert len(body["coaches"]) >= 1 and {"coach_key", "name", "matches", "points_per_match", "gf_per_match", "ga_per_match", "xga_per_match", "first_date", "last_date"} <= set(body["coaches"][0])
    table = client.get("/v1/teams/1/seasons/2026/match-table").json()["matches"]
    assert sum(entry["matches"] for entry in body["coaches"]) + body["without_coach"] == len(table)  # cada partido está con un técnico o declarado sin él
    assert client.get("/v1/teams/999/seasons/2026/coaches").status_code == 404


def test_the_goalkeepers_endpoint_answers_even_when_the_season_has_none(client: TestClient) -> None:
    body = client.get("/v1/teams/1/seasons/2026/goalkeepers").json()
    assert body["team"]["name"] == "Alfa" and isinstance(body["goalkeepers"], list)
    assert client.get("/v1/teams/999/seasons/2026/goalkeepers").status_code == 404


def test_compare_seasons_answers_the_verdict_with_the_fixed_method_in_one_call(client: TestClient) -> None:
    body = client.get("/v1/teams/2/compare-seasons", params={"target": "2026", "reference": "2025", "n_boot": 500}).json()
    assert body["team"]["name"] == "Beta" and body["target"] == [2026] and body["reference"] == [2025]
    assert body["verdict"] in {"SÍ, peor", "NO, mejor", "EN PARTE", "sin diferencia distinguible"} and body["verdict_reason"]
    assert {"gd", "points", "ga", "xga"} <= set(body["metrics"]) and {"diff", "ci_low", "ci_high"} <= set(body["metrics"]["gd"])
    assert "markdown" in body and "# " in body["markdown"] and {"penalties", "npxga", "finishing"} <= set(body["ga_decomposition"])


def test_compare_seasons_rejects_bad_input(client: TestClient) -> None:
    assert client.get("/v1/teams/2/compare-seasons", params={"target": "x"}).status_code == 422
    assert client.get("/v1/teams/2/compare-seasons", params={"target": "2026", "reference": "2026"}).status_code == 422  # el mismo año en los dos lados
    assert client.get("/v1/teams/2/compare-seasons", params={"target": "1999", "reference": "2025"}).status_code == 404
    assert client.get("/v1/teams/999/compare-seasons").status_code == 404


def test_coaches_and_goalkeepers_of_a_season_the_team_did_not_play_are_404(client: TestClient) -> None:
    assert client.get("/v1/teams/2/seasons/1999/coaches").status_code == 404
    assert client.get("/v1/teams/2/seasons/1999/goalkeepers").status_code == 404


def test_compare_seasons_metrics_carry_their_significance_and_direction(client: TestClient) -> None:
    metric = client.get("/v1/teams/2/compare-seasons", params={"target": "2026", "reference": "2025", "n_boot": 500}).json()["metrics"]["gd"]
    assert metric["significant"] in (True, False) and metric["direction"] in {"peor", "mejor", "sin diferencia"}


def test_compare_seasons_says_whether_the_verdict_is_firm_or_on_the_frontier(client: TestClient) -> None:
    body = client.get("/v1/teams/2/compare-seasons", params={"target": "2026", "reference": "2025", "n_boot": 500}).json()
    assert body["verdict_status"] == ("frontera" if body["borderline"] else "firme")


def test_match_stretches_lists_each_stretch_with_its_lineup_names_and_the_reason_it_is_not_valid(client: TestClient) -> None:
    matches = client.get("/v1/teams/1/seasons/2026/match-table").json()["matches"]
    for row in matches:
        body = client.get(f"/v1/matches/{row['match_id']}/stretches").json()
        if body["sides"]:
            break
    assert body["match_id"] == row["match_id"] and body["sides"]
    team = body["sides"][0]
    assert {"team", "stretches", "valid_minutes"} <= set(team) and team["stretches"]
    stretch = team["stretches"][0]
    assert {"stretch", "start", "end", "duration", "valid", "reason", "relative", "lineup"} <= set(stretch) and stretch["start"] == 0
    assert all(isinstance(player["player_id"], int) for player in stretch["lineup"])


def test_match_stretches_of_an_unknown_match_is_404(client: TestClient) -> None:
    assert client.get("/v1/matches/999999999/stretches").status_code == 404
