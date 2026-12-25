"""Estilo de juego por bloques de la API, sobre las entradas sintéticas.

El equipo 1 (Alfa) juega seis partidos en 2026 (tres por torneo); solo los tres primeros partidos de cada temporada traen estadísticas de equipo, y de ellos Alfa juega dos en el Apertura
(contra Beta y contra Gama, de local, con 60 % de posesión, 10 tiros a favor y 8 en contra, y 320 pases precisos de 400). Su titular (11) juega 90 minutos con 6,6 de valoración y su suplente (12), 20.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.web_inputs import PNG, SEASONS, make_web_inputs


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    root = tmp_path_factory.mktemp("api_style")
    inputs = make_web_inputs(root / "inputs")
    out = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    (images / "players" / "11.png").write_bytes(PNG)
    return TestClient(create_app(bundle_dir=out, images_dir=images))


def style(client: TestClient, team: int = 1, season: int = 2026, tournament: str = "Apertura") -> dict:
    return client.get(f"/v1/teams/{team}/seasons/{season}/style", params={"tournament": tournament}).json()


def test_a_tournament_of_three_matches_is_one_incomplete_block(client: TestClient) -> None:
    body = style(client)

    assert body["block_size"] == 5 and body["team"]["name"] == "Alfa" and body["tournament"] == "Apertura" and body["missing_reason"] is None
    assert len(body["blocks"]) == 1 and body["blocks"][0]["complete"] is False and body["blocks"][0]["stats"]["matches"] == 3
    assert body["blocks"][0]["first_round"] == 1 and body["blocks"][0]["last_round"] == 3 and body["blocks"][0]["tournament"] == "Apertura"
    assert body["overall"]["matches"] == 3 and body["overall"]["points"] == body["blocks"][0]["stats"]["points"]


def test_the_whole_season_splits_into_five_and_one_and_the_blocks_add_up(client: TestClient) -> None:
    body = style(client, tournament="Acumulada")
    sizes = [block["stats"]["matches"] for block in body["blocks"]]

    assert sizes == [5, 1] and [block["complete"] for block in body["blocks"]] == [True, False]
    assert sum(block["stats"]["points"] for block in body["blocks"]) == body["overall"]["points"] and body["overall"]["matches"] == 6
    assert body["blocks"][0]["tournament"] is None and body["blocks"][1]["tournament"] == "Clausura"  # el primer bloque cruza de torneo
    assert [block["index"] for block in body["blocks"]] == [1, 2]


def test_team_stats_are_averaged_only_over_matches_that_have_them(client: TestClient) -> None:
    stats = style(client)["blocks"][0]["stats"]

    assert stats["matches"] == 3 and stats["with_stats"] == 2  # Alfa juega tres partidos de Apertura y solo dos traen estadísticas
    assert (stats["possession"], stats["shots_for"], stats["shots_against"]) == (60.0, 10.0, 8.0)
    assert stats["pass_pct"] == pytest.approx(0.8) and stats["xg_for"] is not None
    assert stats["points_per_match"] == pytest.approx(stats["points"] / 3)  # los puntos cuentan los tres


def test_the_figure_needs_two_real_appearances_and_ignores_cameos(client: TestClient) -> None:
    whole, partial = style(client, tournament="Acumulada")["blocks"]

    assert whole["figure"]["player_id"] == 11 and whole["figure"]["matches"] == 5 and whole["figure"]["rating"] == pytest.approx(6.6)
    assert whole["figure"]["name"] == "Jugador 11" and whole["figure"]["photo"] == "/assets/players/11.png"
    assert partial["figure"] is None  # un solo partido: nadie llega a las dos actuaciones


def test_a_postponed_match_does_not_count_and_a_season_without_the_team_is_empty(client: TestClient) -> None:
    assert style(client, team=2, tournament="Clausura")["overall"]["matches"] == 2  # Beta tiene un aplazado en el Clausura de 2026
    missing = style(client, season=1999)

    assert missing["blocks"] == [] and missing["overall"] is None and missing["missing_reason"] == "no_data"


def test_style_rejects_unknown_teams_and_tournaments(client: TestClient) -> None:
    assert client.get("/v1/teams/999/seasons/2026/style").status_code == 404
    assert client.get("/v1/teams/1/seasons/2026/style", params={"tournament": "Verano"}).status_code == 422
