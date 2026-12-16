"""La API que se despliega en Vercel no instala pyarrow (pesa ~140 MB): leer parquet pasa por DuckDB. Se prueba con pyarrow bloqueado en un subproceso."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pandas as pd
import pytest

from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.competitions_bundle import write_competitions_bundle
from tests.fixtures.web_inputs import PNG, SEASONS, make_web_inputs

ROOT = Path(__file__).resolve().parents[1]
FIXTURE_COLUMNS = ["liga", "season", "source_match_id", "kickoff_utc", "status", "home_id", "home_name", "away_id", "away_name", "round", "round_name", "tournament_name", "venue", "fetched_at"]

SCRIPT = textwrap.dedent(
    """
    import importlib.abc, json, os, sys
    from pathlib import Path


    class NoPyarrow(importlib.abc.MetaPathFinder):
        def find_spec(self, name, path=None, target=None):
            if name == "pyarrow" or name.startswith("pyarrow."):
                raise ModuleNotFoundError(f"No module named {name!r}", name=name)
            return None


    sys.meta_path.insert(0, NoPyarrow())
    config = json.loads(sys.argv[1])
    os.environ["GRONESTATS_UPCOMING_FIXTURES"] = config["fixtures"]

    from fastapi.testclient import TestClient

    from gronestats.api.app import create_app
    from gronestats.api.upcoming import Upcoming

    client = TestClient(create_app(bundle_dir=Path(config["liga1"]), images_dir=Path(config["images"]), competitions_dir=Path(config["competitions"])))
    statuses = {path: client.get(path).status_code for path in config["paths"]}
    legs = Upcoming(Path(config["fixtures"])).pair("liga-1", 2026, 1, 2)
    print(json.dumps({"statuses": statuses, "legs": len(legs), "pyarrow_loaded": any(name == "pyarrow" or name.startswith("pyarrow.") for name in sys.modules)}))
    """
)


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> dict:
    root = tmp_path_factory.mktemp("api_without_pyarrow")
    inputs = make_web_inputs(root / "inputs")
    liga1 = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, liga1, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    (images / "teams" / "1.png").write_bytes(PNG)
    competitions = root / "competiciones"
    write_competitions_bundle(competitions)
    fixtures = root / "fixtures.parquet"
    row = {"liga": "liga-1", "season": 2026, "source_match_id": 1, "kickoff_utc": "2026-12-13T20:30:00+00:00", "status": "notstarted", "home_id": 1, "home_name": "T1", "away_id": 2, "away_name": "T2",
           "round": None, "round_name": "Final", "tournament_name": "Liga 1", "venue": "Estadio", "fetched_at": "2026-12-04T12:00:00+00:00"}
    frame = pd.DataFrame([row], columns=FIXTURE_COLUMNS)
    frame["season"] = frame["season"].astype("Int64")
    frame.to_parquet(fixtures, index=False)
    return {"root": root, "liga1": liga1, "images": images, "competitions": competitions, "fixtures": fixtures}


def test_the_api_starts_and_answers_without_pyarrow(world: dict) -> None:
    season = SEASONS[-1]
    paths = ["/v1/status", "/v1/competiciones", f"/v1/seasons/{season}/league-table", f"/v1/seasons/{season}/final-stage", f"/v1/seasons/{season}/players"]
    config = {key: str(value) for key, value in world.items() if key != "root"} | {"paths": paths}
    script = world["root"] / "sin_pyarrow.py"
    script.write_text(SCRIPT, encoding="utf-8")
    environment = {key: value for key, value in os.environ.items() if not key.startswith("GRONESTATS_")} | {"PYTHONPATH": str(ROOT)}

    done = subprocess.run([sys.executable, str(script), json.dumps(config)], capture_output=True, text=True, env=environment, cwd=world["root"], timeout=300)

    assert done.returncode == 0, done.stderr[-2000:]
    result = json.loads(done.stdout.strip().splitlines()[-1])
    assert result["statuses"]["/v1/status"] == 200 and result["statuses"]["/v1/competiciones"] == 200
    assert all(code < 500 for code in result["statuses"].values()), result["statuses"]
    assert result["legs"] == 1  # el calendario se leyó (con pyarrow bloqueado un archivo ilegible se ignora en silencio y daría 0)
    assert result["pyarrow_loaded"] is False
