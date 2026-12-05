"""Ranking de combinaciones por línea (``GET /v1/lines``): duplas de centrales y duplas de delanteros con su contraste con el equipo sin ellas.

El release de la fixture no llega a los mínimos de partidos juntos, así que se le inyectan filas conocidas para comprobar la forma y el orden de la respuesta.
"""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from gronestats.web_bundle.schema import TABLES
from tests.fixtures.web_inputs import SEASONS, make_web_inputs


def _row(season: int, line: str, team: int, ids: str, matches: int, rank: int, value: float, **over) -> dict:
    base = {
        "season": season, "line": line, "team_id": team, "player_ids": ids, "matches": matches, "seasons": "2025,2026", "metric": "ga_pg" if line == "centrales" else "gf_pg", "value": value,
        "ga_pg": value, "gf_pg": 1.1, "gd_pg": 0.3, "points_pg": 1.7, "win_share": 0.5, "clean_sheet_share": 0.4, "xg_pg": 1.2, "xga_pg": 0.9, "xg_matches": matches,
        "n_without": 40, "without_value": 1.1, "without_ga_pg": 1.1, "without_gf_pg": 1.0, "without_points_pg": 1.4, "diff": -0.3, "diff_low": -0.6, "diff_high": -0.01,
        "ci_low": value - 0.3, "ci_high": value + 0.3, "league_mean": 1.1, "shrunk": value + 0.05, "rank": rank, "sample": "justa", "distinguishable": True,
    }
    return {**base, **over}


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    root = tmp_path_factory.mktemp("api_lines")
    inputs = make_web_inputs(root / "inputs")
    out = root / "web"
    release = build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)  # la API lee de releases/<id>
    rows = [
        _row(0, "centrales", 1, "11,21", 25, 1, 0.80),
        _row(0, "centrales", 2, "31,41", 22, 2, 0.95, distinguishable=False, diff=-0.1, diff_low=-0.5, diff_high=0.3),
        _row(2026, "centrales", 1, "11,21", 21, 1, 0.70, sample="justa"),
        _row(0, "delanteros", 3, "11,31", 16, 1, 2.0, sample="justa"),
    ]
    frame = pd.DataFrame(rows)[list(TABLES["line_combos"].columns)]
    frame.to_parquet(release / "line_combos.parquet", index=False)
    coverage = pd.DataFrame([{"season": 0, "line": "centrales", "reason": "entra", "team_matches": 2299}, {"season": 0, "line": "centrales", "reason": "formacion_3_atras", "team_matches": 450}])
    coverage.to_parquet(release / "line_coverage.parquet", index=False)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    return TestClient(create_app(bundle_dir=out, images_dir=images))


def test_the_ranking_comes_best_first_with_each_player_and_the_team(client: TestClient) -> None:
    body = client.get("/v1/lines", params={"line": "centrales"}).json()
    assert body["line"] == "centrales" and body["season"] == 0 and body["metric"] == "ga_pg" and body["lower_is_better"] is True
    assert [row["rank"] for row in body["rows"]] == [1, 2]
    first = body["rows"][0]
    assert first["matches"] == 25 and first["team"]["team_id"] == 1 and [player["player_id"] for player in first["players"]] == [11, 21]
    assert all(player["name"] for player in first["players"]) and first["value"] == pytest.approx(0.80)


def test_each_row_says_whether_the_pair_beats_its_team_without_it(client: TestClient) -> None:
    rows = client.get("/v1/lines", params={"line": "centrales"}).json()["rows"]
    assert rows[0]["distinguishable"] is True and rows[0]["diff"] == pytest.approx(-0.3) and rows[0]["without_value"] == pytest.approx(1.1) and rows[0]["n_without"] == 40
    assert rows[1]["distinguishable"] is False  # el intervalo cruza el cero: no se distingue de su equipo sin ella
    assert {"ci_low", "ci_high", "diff_low", "diff_high", "sample", "win_share", "clean_sheet_share", "xga_pg"} <= set(rows[0])


def test_season_filter_minimum_and_limit(client: TestClient) -> None:
    assert [row["matches"] for row in client.get("/v1/lines", params={"line": "centrales", "season": 2026}).json()["rows"]] == [21]
    assert [row["rank"] for row in client.get("/v1/lines", params={"line": "centrales", "min_matches": 24}).json()["rows"]] == [1]  # solo sube el mínimo: no muestra lo que el release no publica
    assert len(client.get("/v1/lines", params={"line": "centrales", "limit": 1}).json()["rows"]) == 1
    assert client.get("/v1/lines", params={"line": "delanteros"}).json()["metric"] == "gf_pg"


def test_the_response_carries_the_minimums_and_what_was_left_out(client: TestClient) -> None:
    body = client.get("/v1/lines", params={"line": "centrales"}).json()
    assert body["minimums"] == {"centrales": 20, "delanteros": 15}
    assert {item["reason"]: item["team_matches"] for item in body["coverage"]} == {"entra": 2299, "formacion_3_atras": 450}
    assert "asociación" in body["note"].lower()


def test_invalid_input_and_empty_results(client: TestClient) -> None:
    assert client.get("/v1/lines", params={"line": "medios"}).status_code == 422  # no se publica
    assert client.get("/v1/lines", params={"line": "porteros"}).status_code == 422
    assert client.get("/v1/lines").status_code == 422
    assert client.get("/v1/lines", params={"line": "centrales", "season": 1999}).status_code == 404
    assert client.get("/v1/lines", params={"line": "centrales", "limit": 0}).status_code == 422
    assert client.get("/v1/lines", params={"line": "delanteros", "season": 2026}).json()["rows"] == []  # temporada válida sin combinaciones: lista vacía, no error
