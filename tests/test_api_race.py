"""Carrera de puntos por jornada de la API, sobre las entradas sintéticas.

Cada torneo tiene 3 fechas con 4 equipos. En 2026 el Delta (equipo 4) lleva una sanción de 3 puntos en el Apertura y el partido del Clausura entre los equipos 2 y 3 está
aplazado; en 2025 se anuló el partido del Apertura entre los equipos 1 y 4.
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
    root = tmp_path_factory.mktemp("api_race")
    inputs = make_web_inputs(root / "inputs")
    out = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    return {"client": TestClient(create_app(bundle_dir=out, images_dir=images)), "inputs": inputs}


@pytest.fixture(scope="module")
def client(world) -> TestClient:
    return world["client"]


def race(client: TestClient, season: int, tournament: str) -> dict:
    response = client.get(f"/v1/seasons/{season}/points-race", params={"tournament": tournament})
    assert response.status_code == 200, response.text
    return response.json()


def by_team(body: dict) -> dict[int, dict]:
    return {team["team_id"]: team for team in body["teams"]}


def points_of(world, season: int, tournament: str) -> dict[int, list[int]]:
    """Puntos acumulados tras cada partido, calculados aparte con los marcadores de la prueba (sin sanciones)."""
    matches = pd.read_parquet(world["inputs"].data_dir / str(season) / "dashboard" / "current" / "matches.parquet")
    matches = matches[(matches["tournament"] == f"Liga 1, {tournament}") & matches["home_score"].notna() & (matches["status"] != "annulled")].sort_values(["round_number", "match_id"])
    cumulative: dict[int, list[int]] = {}
    for row in matches.itertuples():
        home = 3 if row.home_score > row.away_score else 1 if row.home_score == row.away_score else 0
        away = 3 if row.away_score > row.home_score else 1 if row.home_score == row.away_score else 0
        for team, gained in ((row.home_id, home), (row.away_id, away)):
            previous = cumulative[team][-1] if team in cumulative else 0
            cumulative.setdefault(team, []).append(previous + gained)
    return cumulative


def test_each_frame_adds_the_points_of_the_next_match_of_every_team(client: TestClient, world) -> None:
    body = race(client, 2026, "Apertura")
    expected = points_of(world, 2026, "Apertura")
    teams = by_team(body)

    assert body["frames"] == 3 and body["tournament"] == "Apertura" and body["phase_split"] is None
    for team_id in (1, 2, 3):
        assert teams[team_id]["points"] == expected[team_id]
    assert [team["team_id"] for team in body["teams"]][0] in teams  # una fila por equipo, de la tabla final hacia abajo
    first = teams[1]["games"][0]
    assert first["o"] == 2 and first["h"] is True and first["pts"] in (0, 1, 3) and first["m"] > 0 and "gf" in first and "gc" in first


def test_a_sanction_is_applied_at_the_last_match_so_the_final_frame_is_the_official_table(client: TestClient, world) -> None:
    body = race(client, 2026, "Apertura")
    expected = points_of(world, 2026, "Apertura")
    delta = by_team(body)[4]

    assert delta["points"][:2] == expected[4][:2] and delta["points"][2] == expected[4][2] - 3  # la sanción cae en el último partido
    assert delta["games"][2]["adj"] == -3 and delta["games"][0]["adj"] == 0
    official = client.get("/v1/seasons/2026/standings", params={"tournament": "Apertura"}).json()["rows"]
    assert {team["team_id"]: (team["points"][-1], team["pos"][-1]) for team in body["teams"]} == {row["team_id"]: (row["pts"], row["pos"]) for row in official}


def test_positions_are_a_permutation_in_every_frame(client: TestClient) -> None:
    body = race(client, 2026, "Apertura")

    for frame in range(body["frames"]):
        assert sorted(team["pos"][frame] for team in body["teams"]) == [1, 2, 3, 4]


def test_a_postponed_match_leaves_the_team_without_a_game_and_keeps_its_points(client: TestClient) -> None:
    body = race(client, 2026, "Clausura")
    teams = by_team(body)

    assert body["frames"] == 3  # los equipos 1 y 4 llevan tres partidos
    for team_id in (2, 3):  # el 2 contra el 3 está aplazado: solo llevan dos
        assert teams[team_id]["games"][2] is None and teams[team_id]["points"][2] == teams[team_id]["points"][1]
    assert all(game is not None for game in teams[1]["games"])
    official = client.get("/v1/seasons/2026/standings", params={"tournament": "Clausura"}).json()["rows"]
    assert {team["team_id"]: team["points"][-1] for team in body["teams"]} == {row["team_id"]: row["pts"] for row in official}


def test_an_annulled_match_does_not_count(client: TestClient) -> None:
    body = race(client, 2025, "Apertura")
    teams = by_team(body)

    assert sum(game is not None for game in teams[1]["games"]) == 2 and sum(game is not None for game in teams[2]["games"]) == 3  # la anulada era del 1 contra el 4
    assert all(game is None or game["m"] != 2025030 for team in body["teams"] for game in team["games"])


def test_the_cumulative_race_continues_from_apertura_into_clausura_and_ends_on_the_official_table(client: TestClient) -> None:
    body = race(client, 2026, "Acumulada")
    teams = by_team(body)

    assert body["frames"] == 6 and body["phase_split"] == 3  # tres partidos de cada torneo para los equipos 1 y 4
    assert all(teams[1]["points"][index] <= teams[1]["points"][index + 1] for index in range(5))  # sin sanciones los puntos no bajan
    official = client.get("/v1/seasons/2026/standings", params={"tournament": "Acumulada"}).json()["rows"]
    assert {team["team_id"]: (team["points"][-1], team["pos"][-1]) for team in body["teams"]} == {row["team_id"]: (row["pts"], row["pos"]) for row in official}


def test_race_rejects_unknown_seasons_and_tournaments(client: TestClient) -> None:
    assert client.get("/v1/seasons/1999/points-race").status_code == 404
    assert client.get("/v1/seasons/2026/points-race", params={"tournament": "Verano"}).status_code == 422
