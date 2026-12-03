"""La ficha de un partido de fase final (solo está en ``final_matches``, no en ``matches``): detalle, estadísticas, impulso, posiciones y minutos.

El bundle sintético no trae partidos de fase final; se agrega uno a las tablas ya construidas, con impulso, posiciones, minutos y estadísticas, como lo hará el bundle real.
"""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.web_inputs import SEASONS, make_web_inputs

FINAL_ID = 2026999001


def _append(folder, name: str, rows: list[dict]) -> None:
    path = folder / f"{name}.parquet"
    frame = pd.read_parquet(path)
    extra = pd.DataFrame(rows).reindex(columns=frame.columns).astype(frame.dtypes.to_dict())
    pd.concat([frame, extra], ignore_index=True).to_parquet(path, index=False)


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("api_final_match")
    inputs = make_web_inputs(root / "inputs")
    out = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    release_id = pd.read_json(out / "current" / "manifest.json", typ="series")["release_id"]
    current = out / "releases" / release_id  # la API sirve el release inmutable que apunta current
    league = pd.read_parquet(current / "matches.parquet")
    home_id, away_id = int(league.iloc[0]["home_id"]), int(league.iloc[0]["away_id"])
    player_home = int(pd.read_parquet(current / "player_stints.parquet").query("team_id == @home_id").iloc[0]["player_id"])
    player_away = int(pd.read_parquet(current / "player_stints.parquet").query("team_id == @away_id").iloc[0]["player_id"])
    _append(current, "final_matches", [{"season": 2026, "match_id": FINAL_ID, "round_number": 28, "status": "finished", "home_id": home_id, "away_id": away_id, "home_score": 0, "away_score": 0,
                                         "pens_home": 4, "pens_away": 5, "date": pd.Timestamp("2026-11-29 15:00"), "estadio": "Estadio X", "ciudad": "Huancayo"}])
    _append(current, "match_momentum", [{"season": 2026, "match_id": FINAL_ID, "minute": float(minute), "value": float(minute % 7 - 3)} for minute in range(1, 11)])
    _append(current, "average_positions", [{"season": 2026, "match_id": FINAL_ID, "player_id": player_home, "team_id": home_id, "shirt_number": 1, "position": "G", "average_x": 10.0, "average_y": 50.0, "points_count": 30, "is_starter": True},
                                             {"season": 2026, "match_id": FINAL_ID, "player_id": player_away, "team_id": away_id, "shirt_number": 1, "position": "G", "average_x": 12.0, "average_y": 50.0, "points_count": 30, "is_starter": True}])
    _append(current, "player_stints", [{"season": 2026, "match_id": FINAL_ID, "player_id": player_home, "team_id": home_id, "shirt_number": 1, "is_starter": True, "minute_in": 0, "minute_out": None, "minutes": 90,
                                          "exit_reason": None, "source": "dechalaca", "review": False}])
    _append(current, "team_stat_values", [{"season": 2026, "match_id": FINAL_ID, "team_id": home_id, "key": "ballPossession", "value": 55.0, "total": None},
                                            {"season": 2026, "match_id": FINAL_ID, "team_id": away_id, "key": "ballPossession", "value": 45.0, "total": None}])
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    return {"client": TestClient(create_app(bundle_dir=out, images_dir=images)), "home": home_id, "away": away_id, "league": int(league.iloc[0]["match_id"])}


def test_the_detail_of_a_final_stage_match_is_served_with_its_penalties(world) -> None:
    response = world["client"].get(f"/v1/matches/{FINAL_ID}")

    assert response.status_code == 200
    match = response.json()["match"]
    assert match["match_id"] == FINAL_ID and match["season"] == 2026 and match["tournament"] == "Fase final"
    assert (match["home"]["score"], match["away"]["score"]) == (0, 0)
    assert match["home"]["team"]["team_id"] == world["home"] and match["home"]["importance"] is None and match["home"]["p_title_after"] is None
    assert match["penalties"] == {"home": 4, "away": 5} and match["estadio"] == "Estadio X"


def test_the_stats_momentum_positions_and_minutes_of_a_final_stage_match_come_from_their_tables(world) -> None:
    client = world["client"]

    assert client.get(f"/v1/matches/{FINAL_ID}/stats").json()["available"] is True
    momentum = client.get(f"/v1/matches/{FINAL_ID}/momentum").json()
    assert momentum["available"] is True and len(momentum["points"]) == 10
    positions = client.get(f"/v1/matches/{FINAL_ID}/positions").json()
    assert positions["available"] is True and len(positions["home"]["players"]) == 1
    stints = client.get(f"/v1/matches/{FINAL_ID}/stints").json()
    assert stints["available"] is True and len(stints["players"]["home"]) == 1


def test_an_unknown_match_is_still_a_404_and_a_league_match_has_no_penalties(world) -> None:
    client = world["client"]

    assert client.get("/v1/matches/1/stats").status_code == 404 and client.get("/v1/matches/1").status_code == 404
    assert "penalties" not in client.get(f"/v1/matches/{world['league']}").json()["match"]
