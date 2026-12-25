"""La simulación de pretemporada de punta a punta: el constructor la suma como tablas opcionales (esquema 1.26.0), el validador la acepta, `/v1/pretemporada` la sirve y un release
sin ella (anterior, o construido con ``--sin-pretemporada``) sigue abriéndose y solo responde 404 en esa ruta."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from gronestats.web_bundle.schema import OPTIONAL_GROUPS
from gronestats.web_bundle.validate import validate_bundle
from tests.fixtures.web_inputs import PNG, SEASONS, make_web_inputs

NEXT = SEASONS[-1] + 1
PRESEASON_TABLES = OPTIONAL_GROUPS["preseason"]  # las otras opcionales (player_nationality) van por su cuenta


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    root = tmp_path_factory.mktemp("api_preseason")
    inputs = make_web_inputs(root / "inputs")
    bundle = root / "web"
    release = build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, bundle, seasons=SEASONS, images_dir=inputs.images_dir, preseason_season=NEXT)
    old = root / "old"  # el mismo release sin las tablas opcionales: lo que sirve hoy una API con un paquete 1.25.0
    shutil.copytree(release, old)
    for name in PRESEASON_TABLES:
        (old / f"{name}.parquet").unlink()
    images = root / "images"
    (images / "teams").mkdir(parents=True)
    (images / "players").mkdir()
    (images / "teams" / "1.png").write_bytes(PNG)
    return {"root": root, "release": release, "old": old, "images": images}


@pytest.fixture(scope="module")
def client(world: dict[str, Path]) -> TestClient:
    return TestClient(create_app(bundle_dir=world["root"] / "web", images_dir=world["images"], competitions_dir=world["root"] / "sin-competiciones"))


def test_el_release_trae_la_simulacion_valida_y_su_resumen_en_el_manifiesto(world: dict[str, Path]) -> None:
    assert validate_bundle(world["release"]) == []
    manifest = json.loads((world["release"] / "manifest.json").read_text(encoding="utf-8"))
    info = manifest["preseason"]
    assert info["season"] == NEXT and info["liga"] == "liga-1" and info["tournament"] == "Apertura" and info["n_sim"] == 40000
    assert set(info["params"]) == {"regression", "history_k", "promoted_offset", "promoted_gamma", "sigma"}
    assert info["backtest"]["temporadas"] == [SEASONS[-1]]  # 2025 solo entrena: no tiene Aperturas anteriores con qué ajustarse
    assert {"modelo", "todos_iguales", "tabla_anterior", "elo_sin_ajustes"} <= set(info["backtest"]["metodos"])
    assert all(manifest["tables"][name] > 0 for name in PRESEASON_TABLES)
    assert info["dispute_sensitivity"] is None  # sin plazas en disputa en estos datos
    assert "2023-2026" in info["elo_params_note"] and "por diseño" in info["sigma_note"] and info["elo_params"]["k"] > 0


def test_la_api_sirve_la_tabla_simulada_de_mejor_a_peor(client: TestClient) -> None:
    response = client.get("/v1/pretemporada", params={"liga": "liga-1", "season": NEXT})
    assert response.status_code == 200
    body = response.json()
    clubs = body["clubs"]
    assert body["tournament"] == "Apertura" and body["n_clubs"] == len(clubs) == 4 and body["disputed_out"] == []
    assert [club["position_mean"] for club in clubs] == sorted(club["position_mean"] for club in clubs)
    for club in clubs:
        assert len(club["positions"]) == 4 and sum(club["positions"]) == pytest.approx(1, abs=1e-3)
        assert club["positions"][0] == pytest.approx(club["p_first"], abs=1e-4)
        assert club["points_low"] <= club["points_mean"] <= club["points_high"] <= 9
        assert club["source"] == "liga-1" and club["in_dispute"] is False
    assert sum(club["p_first"] for club in clubs) == pytest.approx(1, abs=1e-3)
    alfa = next(club for club in clubs if club["team_id"] == 1)
    assert alfa["name"] == "Alfa" and alfa["crest"] == "/assets/teams/1.png"
    assert body["backtest"]["temporadas"] == [SEASONS[-1]]
    assert body["dispute_sensitivity"] is None and "por diseño" in body["sigma_note"]


def test_lo_que_no_esta_es_404_y_una_liga_desconocida_422(client: TestClient) -> None:
    assert client.get("/v1/pretemporada", params={"liga": "liga-2", "season": NEXT}).status_code == 404  # Liga 2 y 3 aún sin simulación: la web no muestra la sección
    assert client.get("/v1/pretemporada", params={"liga": "liga-1", "season": SEASONS[-1]}).status_code == 404
    assert client.get("/v1/pretemporada", params={"liga": "liga-9", "season": NEXT}).status_code == 422


def test_un_release_sin_la_simulacion_sigue_abriendose_y_solo_falta_esa_ruta(world: dict[str, Path]) -> None:
    assert validate_bundle(world["old"]) == []
    old = TestClient(create_app(bundle_dir=world["old"], images_dir=world["images"], competitions_dir=world["root"] / "sin-competiciones"))
    assert old.get("/v1/pretemporada", params={"liga": "liga-1", "season": NEXT}).status_code == 404
    assert old.get("/v1/seasons").status_code == 200
