"""Un jugador suma en la temporada también los partidos de la fase final (``final_matches``): la plantilla del equipo, la ficha y el mapa de tiros.

El bundle sintético no trae fase final; se agrega una a las tablas ya construidas. Un partido que no es de liga ni de fase final (los play-offs de descenso de 2022, que
``player_match`` sí trae) no cuenta: por eso la unión es ``matches`` más ``final_matches`` y no «todo lo que haya en ``player_match``».
"""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.web_inputs import SEASONS, make_web_inputs

FINAL_ID = 2026999011
GHOST_ID = 2026999012  # ni de liga ni de fase final
FINAL_GOALS, FINAL_ASSISTS, FINAL_MINUTES = 2.0, 1.0, 90.0
GHOST_GOALS = 5.0


def _append(folder, name: str, rows: list[dict]) -> None:
    path = folder / f"{name}.parquet"
    frame = pd.read_parquet(path)
    extra = pd.DataFrame(rows).reindex(columns=frame.columns).astype(frame.dtypes.to_dict())
    pd.concat([frame, extra], ignore_index=True).to_parquet(path, index=False)


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("api_player_finals")
    inputs = make_web_inputs(root / "inputs")
    out = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    release_id = pd.read_json(out / "current" / "manifest.json", typ="series")["release_id"]
    current = out / "releases" / release_id  # la API sirve el release inmutable que apunta current
    league = pd.read_parquet(current / "matches.parquet")
    home_id, away_id = int(league.iloc[0]["home_id"]), int(league.iloc[0]["away_id"])
    played = pd.read_parquet(current / "player_match.parquet")
    template = played[played["team_id"] == home_id].iloc[0].to_dict()
    player = int(template["player_id"])
    mine = played[(played["player_id"] == player) & (played["season"] == 2026) & played["match_id"].isin(league["match_id"])]
    before = {
        "goals": float(mine["goals"].fillna(0).sum()), "assists": float(mine["assists"].fillna(0).sum()),
        "matches": int((mine["minutesplayed"].fillna(0) > 0).sum()), "minutes": float(mine["minutesplayed"].fillna(0).sum()),
    }
    final_row = {**template, "season": 2026, "match_id": FINAL_ID, "team_id": home_id, "minutesplayed": FINAL_MINUTES, "goals": FINAL_GOALS, "assists": FINAL_ASSISTS, "rating": 7.0}
    _append(current, "player_match", [final_row, {**final_row, "match_id": GHOST_ID, "goals": GHOST_GOALS}])
    _append(current, "final_matches", [{"season": 2026, "match_id": FINAL_ID, "round_number": 28, "status": "finished", "home_id": home_id, "away_id": away_id, "home_score": 2, "away_score": 0,
                                         "pens_home": None, "pens_away": None, "date": pd.Timestamp("2026-12-13 17:00"), "estadio": "Estadio X", "ciudad": "Lima"}])
    shot = pd.read_parquet(current / "shot_events.parquet").iloc[0].to_dict()
    _append(current, "shot_events", [{**shot, "season": 2026, "match_id": FINAL_ID, "shot_id": 9_000_001, "player_id": player, "team_id": home_id, "is_goal": True},
                                      {**shot, "season": 2026, "match_id": GHOST_ID, "shot_id": 9_000_002, "player_id": player, "team_id": home_id, "is_goal": True}])
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    return {"client": TestClient(create_app(bundle_dir=out, images_dir=images)), "home": home_id, "player": player, "before": before}


def test_the_squad_of_a_team_counts_the_final_match_and_not_a_match_outside_the_published_ones(world) -> None:
    body = world["client"].get(f"/v1/teams/{world['home']}/seasons/2026/players").json()

    row = next(item for item in body["players"] if item["player_id"] == world["player"])
    before = world["before"]
    assert (row["goals"], row["assists"], row["matches"], row["minutes"]) == (before["goals"] + FINAL_GOALS, before["assists"] + FINAL_ASSISTS, before["matches"] + 1, before["minutes"] + FINAL_MINUTES)


def test_the_profile_of_a_player_counts_the_final_match_in_its_season_and_not_a_match_outside_the_published_ones(world) -> None:
    stats = world["client"].get(f"/v1/players/{world['player']}?season=2026").json()["season_stats"]

    before = world["before"]
    assert (stats["goals"], stats["assists"], stats["matches"], stats["minutes"]) == (before["goals"] + FINAL_GOALS, before["assists"] + FINAL_ASSISTS, before["matches"] + 1, before["minutes"] + FINAL_MINUTES)


def test_the_shot_map_of_a_player_shows_the_shot_of_the_final_match_and_not_one_outside_the_published_ones(world) -> None:
    shots = world["client"].get(f"/v1/players/{world['player']}/shots?season=2026").json()["shots"]

    matches = {item["match_id"] for item in shots}
    assert FINAL_ID in matches and GHOST_ID not in matches
