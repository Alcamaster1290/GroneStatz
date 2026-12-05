"""Ubicación del tiro en la portería: normalización, bundle, API y garantía de que el xG propio no la usa (sería xGOT)."""

from __future__ import annotations

import ast
import inspect

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from gronestats.analysis import xg_model
from gronestats.api.app import create_app
from gronestats.web_bundle import build as bundle_build
from gronestats.web_bundle.build import build_web_bundle
from gronestats.web_bundle.schema import TABLES
from tests.fixtures.web_inputs import SEASONS, make_web_inputs


def _normalize(rows: list[dict]) -> pd.DataFrame:
    return bundle_build.normalize_goal_mouth(pd.DataFrame(rows))


def test_the_schema_declares_the_goal_mouth_columns() -> None:
    assert {"goal_mouth_y", "goal_mouth_z", "goal_mouth_zone"} <= set(TABLES["shot_events"].columns)


def test_goal_mouth_coordinates_are_parsed_from_the_dict_text() -> None:
    out = _normalize([{"shot_type": "goal", "goal_mouth_location": "low-left", "goal_mouth_coordinates": "{'x': 0, 'y': 52.1, 'z': 9.5}"}])
    assert out.loc[0, "goal_mouth_y"] == 52.1 and out.loc[0, "goal_mouth_z"] == 9.5 and out.loc[0, "goal_mouth_zone"] == "low-left"


@pytest.mark.parametrize("bad", [None, "", "nan", "no es un dict", "{'x': 0, 'y': 'a', 'z': 3}", "{'x': 0, 'y': 50}", float("nan")])
def test_unparseable_coordinates_become_null_without_failing(bad) -> None:
    out = _normalize([{"shot_type": "save", "goal_mouth_location": "high", "goal_mouth_coordinates": bad}])
    assert pd.isna(out.loc[0, "goal_mouth_y"]) and pd.isna(out.loc[0, "goal_mouth_z"])
    assert out.loc[0, "goal_mouth_zone"] == "high"  # la zona de texto se conserva aunque falte el número


def test_blocked_shots_drop_the_placeholder_coordinates() -> None:
    """En los bloqueados el z es casi siempre 19 (valor por defecto): no es una ubicación real."""
    out = _normalize([{"shot_type": t, "goal_mouth_location": "low-centre", "goal_mouth_coordinates": "{'x': 0, 'y': 50.2, 'z': 19}"} for t in ("block", "blocked-off-line")])
    assert out["goal_mouth_y"].isna().all() and out["goal_mouth_z"].isna().all()
    assert (out["goal_mouth_zone"] == "blocked").all()


def test_missing_columns_give_all_null_goal_mouth() -> None:
    out = bundle_build.normalize_goal_mouth(pd.DataFrame({"shot_type": ["goal", "miss"]}))
    assert len(out) == 2 and out["goal_mouth_y"].isna().all() and out["goal_mouth_zone"].isna().all()


# --- xG propio: no debe leer nada posterior al disparo --------------------------------------------------------------


def test_xg_model_code_never_references_goal_mouth_or_block_coordinates() -> None:
    tree = ast.parse(inspect.getsource(xg_model))
    docstrings = {id(node.body[0].value) for node in ast.walk(tree) if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)) and node.body and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant)}
    leaked = [node.value for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings and ("goal_mouth" in node.value or "block_coord" in node.value)]
    assert leaked == []


def test_xg_does_not_change_when_goal_mouth_columns_change() -> None:
    rng = np.random.default_rng(3)
    rows = 600
    shots = pd.DataFrame({
        "season": np.repeat([2024, 2025, 2026], rows // 3), "match_id": rng.integers(1, 50, rows), "shot_id": np.arange(rows),
        "x": rng.uniform(3, 45, rows), "y": rng.uniform(20, 80, rows), "body_part": "right-foot", "situation": "regular",
        "shot_type": np.where(rng.random(rows) < 0.2, "goal", "miss"), "goal_type": None, "player_id": 1, "team_id": 1, "is_home": True, "time": 10,
    })
    shots["is_goal"] = shots["shot_type"] == "goal"
    spoiled = shots.assign(goal_mouth_y=np.where(shots["is_goal"], 50.0, 20.0), goal_mouth_z=np.where(shots["is_goal"], 5.0, 90.0), goal_mouth_location="low-left")
    base, other = xg_model.fit_model(shots), xg_model.fit_model(spoiled)
    assert np.allclose(base.beta, other.beta)


# --- bundle y API --------------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("goal_mouth")
    inputs = make_web_inputs(root / "inputs")
    xg = pd.read_parquet(inputs.analytics_dir / "xg-prototipo" / "xg_tiros.parquet")
    xg26 = xg[xg["season"] == 2026].sort_values("shot_id").reset_index(drop=True)
    curated = xg26[["match_id", "shot_id"]].copy()
    curated["goal_mouth_location"] = "low-left"
    curated["goal_mouth_coordinates"] = "{'x': 0, 'y': 52.1, 'z': 9.5}"
    curated.to_parquet(inputs.data_dir / "2026" / "dashboard" / "current" / "shot_events.parquet", index=False)
    out = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    return {"client": TestClient(create_app(bundle_dir=out, images_dir=images)), "xg26": xg26, "out": out}


def test_the_bundle_carries_the_goal_mouth_joined_by_season_match_and_shot(world) -> None:
    shots = pd.read_parquet(world["out"] / "current" / "shot_events.parquet")
    first = world["xg26"].iloc[0]
    row = shots[(shots["season"] == 2026) & (shots["shot_id"] == first["shot_id"])].iloc[0]
    assert (row["goal_mouth_y"], row["goal_mouth_z"], row["goal_mouth_zone"]) == (52.1, 9.5, "low-left")
    assert shots[shots["season"] != 2026]["goal_mouth_y"].isna().all()  # el resto de temporadas no trae curado en el fixture
    assert len(shots) == len(world["xg26"]) + int((pd.read_parquet(world["out"] / "current" / "shot_events.parquet")["season"] != 2026).sum())  # el cruce no duplica tiros


def test_the_match_and_player_shot_endpoints_serve_the_new_columns(world) -> None:
    client, first = world["client"], world["xg26"].iloc[0]
    match = client.get(f"/v1/matches/{int(first['match_id'])}").json()
    shot = next(item for item in match["shots"] if item["shot_id"] == first["shot_id"])
    assert shot["goal_mouth_y"] == 52.1 and shot["goal_mouth_z"] == 9.5 and shot["goal_mouth_zone"] == "low-left"
    shots = client.get(f"/v1/players/{int(first['player_id'])}/shots?season=2026").json()["shots"]
    assert {"goal_mouth_y", "goal_mouth_z", "goal_mouth_zone"} <= set(shots[0])
