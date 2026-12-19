"""Llaves finales de la API (`/v1/seasons/{temporada}/final-stage`), sobre las entradas sintéticas.

En 2025 los dos torneos terminaron y a los datos se les agregan los partidos «Grand Final» de la primera llave que salga de las reglas; en 2026 el Clausura tiene un aplazado y todavía no hay llaves.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from gronestats.analysis.final_stage import plan_final_stage
from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.web_inputs import SEASONS, make_web_inputs


def _standings(path) -> tuple[int, int, list[int]]:
    table = pd.read_parquet(path / "current" / "standings.parquet")
    table = table[table["season"] == 2025]
    winners = {name: int(table[(table["tournament"] == name) & (table["pos"] == 1) & (table["round_number"] == table[table["tournament"] == name]["round_number"].max())]["team_id"].iloc[0]) for name in ("Apertura", "Clausura")}
    aggregate = table[(table["tournament"] == "Acumulada") & (table["round_number"] == 0)].sort_values("pos")
    return winners["Apertura"], winners["Clausura"], [int(team) for team in aggregate["team_id"]]


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("api_final_stage")
    inputs = make_web_inputs(root / "inputs")
    trial = root / "trial"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, trial, seasons=SEASONS, images_dir=inputs.images_dir)
    apertura, clausura, order = _standings(trial)
    plan = plan_final_stage(2025, apertura, clausura, order)
    rank = {team: place + 1 for place, team in enumerate(order)}

    first = next(tie for tie in plan.ties if tie.a.team is not None and tie.b.team is not None) if plan.ties else None
    path = inputs.data_dir / "2025" / "dashboard" / "current" / "matches.parquet"
    matches = pd.read_parquet(path)
    extra, expected = [], None
    if first is not None:
        worse, better = sorted((first.a.team, first.b.team), key=lambda team: -rank[team])  # la ida la juega de local el peor ubicado
        kickoff = datetime(2025, 12, 3, 20, 0)
        for number, (home, away, goals) in enumerate(((worse, better, (2, 0)), (better, worse, (1, 0))), start=1):
            extra.append(
                {"match_id": 2025900 + number, "round_number": 28, "tournament": "Primera Division, Grand Final", "season": 2025, "status": None, "home_id": home, "away_id": away,
                 "home": "x", "away": "y", "home_score": goals[0], "away_score": goals[1], "resultado_final": f"{goals[0]} - {goals[1]}", "fecha": (kickoff + timedelta(days=4 * number)).strftime("%d/%m/%Y %H:%M"),
                 "estadio": f"Estadio {home}", "ciudad": "Lima", "arbitro": "Árbitro Uno"}
            )
        expected = {"tie": first.tie_id, "winner": worse, "ids": [2025901, 2025902]}  # empatan en puntos y gana el que ganó la ida por diferencia de gol
        pd.concat([matches, pd.DataFrame(extra)], ignore_index=True).to_parquet(path, index=False)

    out = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    return {"client": TestClient(create_app(bundle_dir=out, images_dir=images)), "plan": plan, "expected": expected}


def stage(world, season: int = 2025, **params):
    return world["client"].get(f"/v1/seasons/{season}/final-stage", params=params)


def test_a_season_with_both_tournaments_finished_has_its_qualified_teams_and_ties(world) -> None:
    body = stage(world).json()

    assert body["status"] == "ok" and body["outcome"] == world["plan"].outcome
    assert [item["team"]["team_id"] for item in body["qualified"]] == [team for team, _ in world["plan"].qualified]
    assert [item["id"] for item in body["ties"]] == [tie.tie_id for tie in world["plan"].ties]
    assert body["rules"]["winner_top"] == 7 and body["unassigned"] == []


def test_the_real_matches_of_a_tie_are_attached_to_it_and_decide_it(world) -> None:
    expected = world["expected"]
    if expected is None:
        pytest.skip("en la temporada sintética un equipo ganó los dos torneos y no hay llave por el subcampeonato")
    tie = next(item for item in stage(world).json()["ties"] if item["id"] == expected["tie"])

    assert [leg["match_id"] for leg in tie["legs"]] == expected["ids"] and all(leg["source"] == "real" and leg["score"] for leg in tie["legs"])
    assert tie["winner"]["team_id"] == expected["winner"] and tie["reason"] == "goles"


def test_the_probabilities_of_the_title_add_up_to_one_and_a_decided_season_is_a_fact(world) -> None:
    body = stage(world).json()

    assert sum(row["p_champion"] for row in body["teams"]) == pytest.approx(1.0, abs=2e-3)
    if body["outcome"] == "same_winner":
        assert body["champion"] is not None and body["champion"]["team_id"] == world["plan"].direct_champion


def test_a_season_whose_tournaments_have_not_finished_has_no_ties_yet(world) -> None:
    body = stage(world, 2026).json()

    assert body["status"] == "pending" and body["ties"] == [] and body["finished"]["Clausura"] is False


def test_a_picked_result_is_applied_and_one_that_cannot_be_applied_is_reported(world) -> None:
    ties = world["plan"].ties
    if not ties:
        pytest.skip("sin llaves en esta temporada")
    wanted = ties[-1].tie_id
    body = stage(world, h=f"{wanted}.1:0-0,{wanted}.2:0-0").json()

    assert body["picks"] + len(body["ignored"]) == 2


def test_a_badly_written_pick_or_a_wrong_number_of_simulations_is_a_422(world) -> None:
    assert stage(world, h="semi1:1-0").status_code == 422
    assert stage(world, h="semi1.1:1-0,semi1.1:2-0").status_code == 422
    assert stage(world, h="semi1.1:99-0").status_code == 422
    assert stage(world, n=10).status_code == 422


def test_an_unknown_season_is_a_404(world) -> None:
    assert stage(world, 1999).status_code == 404


@pytest.mark.parametrize("season", SEASONS)
def test_every_season_answers(world, season: int) -> None:
    assert stage(world, season).status_code == 200


# --- La predicción previa en lo jugado (2026-12-19) ---

def _decided_tie(world) -> dict:
    expected = world["expected"]
    if expected is None:
        pytest.skip("en la temporada sintética no hay una llave con partidos jugados")
    return next(item for item in stage(world).json()["ties"] if item["id"] == expected["tie"])


def test_a_played_match_keeps_its_prior_odds_and_the_chance_of_going_through_before_it(world) -> None:
    tie = _decided_tie(world)

    assert tie["winner"] is not None
    for leg in tie["legs"]:
        assert leg["score"] and leg["odds"] is not None and sum(leg["odds"].values()) == pytest.approx(1.0, abs=1e-3)
        assert leg["advance_before"] and sum(item["p"] for item in leg["advance_before"]) == pytest.approx(1.0, abs=1e-3)
    assert {item["team"]["team_id"] for item in tie["legs"][0]["advance_before"]} == {tie["a"]["team_id"], tie["b"]["team_id"]}


def test_a_decided_tie_keeps_its_chances_before_its_first_match(world) -> None:
    tie = _decided_tie(world)

    assert tie["advance_before_tie"] == tie["legs"][0]["advance_before"]
    assert all(0 < item["p"] < 1 for item in tie["advance_before_tie"])  # antes de la ida nada estaba decidido
    assert {item["team"]["team_id"] for item in tie["advance"]} == {tie["winner"]["team_id"]}  # lo actual sigue siendo un hecho


def test_every_match_and_tie_has_the_new_fields_and_an_unplayed_match_has_no_before(world) -> None:
    body = stage(world).json()

    for tie in body["ties"]:
        assert "advance_before_tie" in tie
        for leg in tie["legs"]:
            assert "advance_before" in leg
            if not leg["score"]:
                assert leg["advance_before"] == []


def test_the_table_keeps_the_chances_before_the_first_match_and_picks_do_not_change_them(world) -> None:
    body = stage(world).json()

    assert all("p_final_before" in row and "p_champion_before" in row for row in body["teams"])
    assert sum(row["p_champion_before"] for row in body["teams"]) == pytest.approx(1.0, abs=2e-3)
    ties = world["plan"].ties
    if ties:
        wanted = ties[-1].tie_id
        picked = stage(world, h=f"{wanted}.1:3-0,{wanted}.2:3-0").json()
        before = {row["team"]["team_id"]: row["p_champion_before"] for row in body["teams"]}
        assert {row["team"]["team_id"]: row["p_champion_before"] for row in picked["teams"]} == before  # una hipótesis no reescribe la historia
