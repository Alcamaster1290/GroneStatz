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
    base = {name: float("nan") for name in TABLES["line_combos"].columns}
    base |= {
        "season": season, "line": line, "team_id": team, "player_ids": ids, "matches": matches, "seasons": "2025,2026", "metric": "ga_pg" if line == "centrales" else "gf_pg", "value": value,
        "ga_pg": value, "gf_pg": 1.1, "gd_pg": 0.3, "points_pg": 1.7, "win_share": 0.5, "clean_sheet_share": 0.4, "xg_pg": 1.2, "xga_pg": 0.9, "xg_matches": matches,
        "n_without": 40, "without_value": 1.1, "without_ga_pg": 1.1, "without_gf_pg": 1.0, "without_points_pg": 1.4, "diff": -0.3, "diff_low": -0.6, "diff_high": -0.01,
        "ci_low": value - 0.3, "ci_high": value + 0.3, "league_mean": 1.1, "shrunk": value + 0.05, "rank": rank, "order": rank, "sample": "corta", "distinguishable": True,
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
        _row(2026, "centrales", 1, "11,21", 21, 1, 0.70, sample="corta"),
        _row(0, "delanteros", 3, "11,31", 16, 1, 2.0, sample="corta"),
        _row(2025, "centrales", 2, "31,41", 3, 1, 0.5, score=0.2, score_shrunk=0.05, p_improves=0.6, order=2),  # empate de puesto: lo decide ``order`` (desempate del paquete)
        _row(2025, "centrales", 1, "11,21", 5, 1, 0.6, score=0.1, score_shrunk=0.05, p_improves=0.55, order=1),
    ]
    frame = pd.DataFrame(rows)[list(TABLES["line_combos"].columns)]
    frame.to_parquet(release / "line_combos.parquet", index=False)
    summary_row = {name: float("nan") for name in TABLES["line_summary"].columns} | {
        "season": 0, "line": "centrales", "metric": "ga_pg", "lower_is_better": True, "n_combos": 2, "n_compared": 2, "n_favorable": 2, "share_favorable": 1.0, "mean_diff": -0.3, "mean_z": -1.1,
        "n_trend_favorable": 1, "n_trend_unfavorable": 0, "share_trend_favorable": 0.5, "expected_trend_by_chance": 0.20, "p_value_favorable": 0.25, "n_distinguishable": 1,
        "share_favorable_min": 0.5, "mean_diff_xgd90": 0.13,
    }
    pd.DataFrame([summary_row])[list(TABLES["line_summary"].columns)].to_parquet(release / "line_summary.parquet", index=False)
    coverage = pd.DataFrame([{"season": 0, "line": "centrales", "reason": "entra", "team_matches": 2299}, {"season": 0, "line": "centrales", "reason": "formacion_3_atras", "team_matches": 450}])
    coverage.to_parquet(release / "line_coverage.parquet", index=False)
    weights = pd.DataFrame([{name: None for name in TABLES["line_weights"].columns} | {
        "line": "centrales", "variable": variable, "higher_is_better": better, "weight": weight, "prior_weight": weight, "baseline_weight": weight if variable == "ga_pg" else 0.0,
        "is_baseline": variable == "ga_pg", "is_current_metric": variable == "ga_pg", "alpha": float("nan"), "alpha_infinite": True, "shrink_k": 14.1, "prior_sd_improve": float("nan"),
        "improve_sigma": 1.1, "improve_pairs": 90, "improve_tau2_z": 0.4,
        "n_obs": 366, "n_combos": 183, "train_seasons": "2022,2023,2024,2025,2026", "baseline_variable": "ga_pg",
        "prior_variable": "ga_pg", "cv_spearman_model": 0.12, "cv_spearman_baseline": 0.15, "cv_spearman_xgd": 0.07, "cv_rmse_model": 0.68, "cv_rmse_baseline": 0.677, "cv_rmse_xgd": 0.683,
        "cv_rmse_null": 0.6825, "cv_spearman_diff_mean": -0.03, "cv_spearman_diff_se": 0.033, "beats_current_metric": False, "equivalent_to_current_metric": True, "beats_null": True, "single_variable": True, "signal_score": True, "signal_improves": False, "signal": False,
        "tie_break": "promedio de los z de las demás variables", "cv_detail": "2022: modelo 0.338", "fallback": False,
    } for variable, better, weight in (("ga_pg", False, 0.094), ("clean_sheet_share", True, 0.0))])[list(TABLES["line_weights"].columns)]
    weights.to_parquet(release / "line_weights.parquet", index=False)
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
    assert rows[0]["diff"] == pytest.approx(-0.3) and rows[0]["without_value"] == pytest.approx(1.1) and rows[0]["n_without"] == 40
    assert {"ci_low", "ci_high", "diff_low", "diff_high", "win_share", "clean_sheet_share", "xga_pg"} <= set(rows[0])
    # las etiquetas de antes siguen en el paquete por compatibilidad, pero la web ya no las recibe (Alvaro, 2026-12-19: sin «muestra corta» ni «no se distingue»)
    assert not {"sample", "distinguishable", "distinguishable_min", "p_better"} & set(rows[0])


def test_season_filter_minimum_and_limit(client: TestClient) -> None:
    assert [row["matches"] for row in client.get("/v1/lines", params={"line": "centrales", "season": 2026}).json()["rows"]] == [21]
    assert [row["rank"] for row in client.get("/v1/lines", params={"line": "centrales", "min_matches": 24}).json()["rows"]] == [1]  # solo sube el mínimo: no muestra lo que el release no publica
    assert len(client.get("/v1/lines", params={"line": "centrales", "limit": 1}).json()["rows"]) == 1
    assert client.get("/v1/lines", params={"line": "delanteros"}).json()["metric"] == "gf_pg"


def test_the_response_carries_the_minimums_and_what_was_left_out(client: TestClient) -> None:
    body = client.get("/v1/lines", params={"line": "centrales"}).json()
    assert body["minimums"] == {"centrales": 3, "medios": 3, "trios": 3, "delanteros": 3}  # Alvaro (2026-12-19): 3 partidos juntos; antes 8
    assert {item["reason"]: item["team_matches"] for item in body["coverage"]} == {"entra": 2299, "formacion_3_atras": 450}
    assert "asociación" in body["note"].lower()


def test_invalid_input_and_empty_results(client: TestClient) -> None:
    assert client.get("/v1/lines", params={"line": "medios"}).status_code == 200  # medios (duplas) y trios se publican desde el 2026-12-05
    assert client.get("/v1/lines", params={"line": "trios"}).status_code == 200
    assert client.get("/v1/lines", params={"line": "cuartetos"}).status_code == 422  # se retiró el 2026-12-06: con 4-4-2 y 4-1-4-1 solo quedaba 1 combinación
    assert client.get("/v1/lines", params={"line": "porteros"}).status_code == 422
    assert client.get("/v1/lines").status_code == 422
    assert client.get("/v1/lines", params={"line": "centrales", "season": 1999}).status_code == 404
    assert client.get("/v1/lines", params={"line": "centrales", "limit": 0}).status_code == 422
    assert client.get("/v1/lines", params={"line": "delanteros", "season": 2026}).json()["rows"] == []  # temporada válida sin combinaciones: lista vacía, no error


def test_the_response_carries_the_aggregate_summary_of_the_line(client: TestClient) -> None:
    body = client.get("/v1/lines", params={"line": "centrales"}).json()
    summary = body["summary"]
    assert summary["line"] == "centrales" and summary["n_combos"] == 2 and 0 <= summary["share_favorable"] <= 1
    assert summary["expected_trend_by_chance"] == pytest.approx(0.20)
    assert {"mean_z", "n_trend_favorable", "p_value_favorable", "share_favorable_min", "mean_diff_xgd90"} <= set(summary)
    assert client.get("/v1/lines", params={"line": "delanteros", "season": 2026}).json()["summary"] is None  # sin combinaciones, sin resumen


def test_the_response_carries_the_score_weights_and_validation_of_the_line(client: TestClient) -> None:
    body = client.get("/v1/lines", params={"line": "centrales"}).json()
    assert body["sort"] == "order"
    assert [item["variable"] for item in body["weights"]] == ["ga_pg", "clean_sheet_share"]
    assert body["weights"][0] == {"variable": "ga_pg", "higher_is_better": False, "weight": pytest.approx(0.094), "prior_weight": pytest.approx(0.094),
                                  "baseline_weight": pytest.approx(0.094), "is_baseline": True, "is_current_metric": True}
    model = body["model"]
    assert model["shrink_k"] == pytest.approx(14.1) and model["prior_variable"] == "ga_pg"
    assert model["alpha"] is None and model["alpha_infinite"] is True  # infinito: el puntaje es exactamente la línea base
    assert model["beats_current_metric"] is False and model["beats_null"] is True and model["single_variable"] is True
    assert model["signal_score"] is True and model["signal_improves"] is False and model["signal"] is False and "model_beats_baseline" not in model
    assert {"cv_spearman_model", "cv_spearman_baseline", "cv_spearman_xgd", "cv_rmse_model", "cv_rmse_baseline", "cv_rmse_null", "train_seasons", "cv_detail", "tie_break"} <= set(model)
    assert model["equivalent_to_current_metric"] is True and model["cv_spearman_diff_se"] == pytest.approx(0.033)
    notice = body["notice"]
    assert "rindió igual que la métrica anterior, no mejor" in notice and "«% de mejora»" in notice  # equivalente y sin señal en el % de mejora
    assert "promedio" not in notice and "mejora sobre" in notice  # no dice que el puntaje no supere al promedio (sí lo supera) ni lo vende como mejora
    other = client.get("/v1/lines", params={"line": "delanteros"}).json()
    assert other["weights"] == [] and other["model"] is None and other["notice"] is None  # sin filas en line_weights: lista vacía, modelo y aviso nulos


def test_rows_carry_the_new_tournament_stats(client: TestClient) -> None:
    from gronestats.analysis import line_score

    row = client.get("/v1/lines", params={"line": "centrales"}).json()["rows"][0]
    assert set(line_score.COLUMNS) <= set(row)
    assert {"score", "score_shrunk", "p_improves", "rank_metric", "clean_sheets", "z_ga_pg", "pct_ga_pg", "member_goal_share", "fair_share"} <= set(row)


def test_ties_in_rank_are_broken_deterministically(client: TestClient) -> None:
    rows = client.get("/v1/lines", params={"line": "centrales", "season": 2025}).json()["rows"]
    assert [row["matches"] for row in rows] == [5, 3]  # mismo puesto: primero la de más partidos


def test_the_note_explains_the_improvement_only_if_some_line_publishes_it(client: TestClient) -> None:
    from gronestats.api import queries

    note = client.get("/v1/lines", params={"line": "centrales"}).json()["note"]
    assert note == queries.lines_note(False)  # en la fixture ninguna línea tiene ``signal_improves``
    assert "su margen de error" not in note and "No se publica un «% de mejora»" in note
    assert "su margen de error" in queries.lines_note(True) and "sin puesto" in queries.lines_note(True)


def test_the_note_is_a_single_public_methodology_note_without_row_labels_or_sources(client: TestClient) -> None:
    note = client.get("/v1/lines", params={"line": "centrales"}).json()["note"]
    assert note.lower().count("una asociación no es una causa") == 1
    for banned in ("«corta»", "muestra corta", "falta evidencia", "no se distingue", "dechalaca", "sofascore"):
        assert banned not in note.lower()
