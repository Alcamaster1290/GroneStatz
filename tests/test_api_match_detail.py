"""Detalle del partido de la API: estadísticas por grupo, impulso y posiciones medias, sobre las entradas sintéticas.

En 2026 los tres primeros partidos jugados traen estadísticas de equipo (posesión 60-40, 400 pases contra 300, 320 y 220 precisos; la roja solo en el primero).
El impulso existe en los partidos jugados de lugar par (el primero trae un minuto inválido y uno repetido, que el bundle ya limpió); las posiciones, en los tres primeros:
el local del segundo trae diez titulares marcados y todos los demás, uno por equipo.
"""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from gronestats.api import queries
from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.web_inputs import SEASONS, make_web_inputs


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("api_match_detail")
    inputs = make_web_inputs(root / "inputs")
    out = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    matches = pd.read_parquet(inputs.data_dir / "2026" / "dashboard" / "current" / "matches.parquet").set_index("match_id")
    return {"client": TestClient(create_app(bundle_dir=out, images_dir=images)), "played": inputs.played[2026], "matches": matches}


def metric(body: dict, key: str) -> dict:
    return next(item for group in body["groups"] for item in group["metrics"] if item["key"] == key)


# --- estadísticas por grupo ---------------------------------------------------------------------------------------------


def test_the_stats_of_a_match_come_in_groups_with_both_sides(world) -> None:
    first = world["played"][0]
    body = world["client"].get(f"/v1/matches/{first}/stats").json()

    assert body["available"] is True and body["detailed"] is True and body["missing_reason"] is None
    assert [group["group"] for group in body["groups"]][0] == "Resumen"
    possession = metric(body, "ballPossession")
    assert (possession["home"]["value"], possession["away"]["value"], possession["unit"]) == (60, 40, "%")
    assert metric(body, "cornerKicks")["unit"] == "" and metric(body, "fouls")["lower_is_better"] is True
    assert body["teams"]["home"]["team_id"] == int(world["matches"].loc[first, "home_id"])


def test_the_counts_of_one_match_are_whole_numbers_and_only_xg_keeps_decimals(world) -> None:
    body = world["client"].get(f"/v1/matches/{world['played'][0]}/stats").json()

    assert metric(body, "cornerKicks")["digits"] == 0 and metric(body, "yellowCards")["digits"] == 0  # el catálogo da 2 decimales a las amarillas porque promedia
    assert metric(body, "xgOwn")["digits"] == 2 and metric(body, "expectedGoals")["digits"] == 2
    assert metric(body, "ballPossession")["digits"] == 1


def test_a_percentage_of_attempts_carries_both_numbers_and_the_pass_accuracy_is_derived(world) -> None:
    body = world["client"].get(f"/v1/matches/{world['played'][0]}/stats").json()

    aerial = metric(body, "aerialDuelsPercentage")
    assert (aerial["home"]["made"], aerial["home"]["of"]) == (6, 22) and aerial["home"]["value"] == pytest.approx(6 / 22 * 100)
    assert aerial["away"]["value"] == pytest.approx(16 / 22 * 100)
    accuracy = metric(body, "passAccuracy")
    assert accuracy["home"]["value"] == pytest.approx(80.0) and accuracy["away"]["value"] == pytest.approx(220 / 300 * 100)
    assert (accuracy["home"]["made"], accuracy["home"]["of"]) == (320, 400)


def test_the_own_xg_and_the_red_card_that_sofascore_omits_are_in_the_stats(world) -> None:
    first, second = world["played"][0], world["played"][1]
    own = metric(world["client"].get(f"/v1/matches/{first}/stats").json(), "xgOwn")
    reds_first = metric(world["client"].get(f"/v1/matches/{first}/stats").json(), "redCards")
    reds_second = metric(world["client"].get(f"/v1/matches/{second}/stats").json(), "redCards")

    assert (own["home"]["value"], own["away"]["value"]) == (pytest.approx(0.4), pytest.approx(0.4))
    assert (reds_first["home"]["value"], reds_first["away"]["value"]) == (1, 0)
    assert (reds_second["home"]["value"], reds_second["away"]["value"]) == (0, 0)  # la roja que se omite en un partido con estadísticas es 0


def test_a_match_with_only_the_shot_map_has_just_the_own_xg_and_is_not_detailed(world) -> None:
    body = world["client"].get(f"/v1/matches/{world['played'][3]}/stats").json()

    assert body["available"] is True and body["detailed"] is False
    assert [item["key"] for group in body["groups"] for item in group["metrics"]] == ["xgOwn"]  # sin posesión ni pases: no se inventan


def test_a_match_without_any_stats_says_so_and_an_unknown_one_is_404(world) -> None:
    postponed = int(world["matches"].index[world["matches"]["status"] == "postponed"][0])
    body = world["client"].get(f"/v1/matches/{postponed}/stats").json()

    assert (body["available"], body["missing_reason"], body["groups"]) == (False, "no_data", [])
    assert world["client"].get("/v1/matches/1/stats").status_code == 404


def test_a_team_without_shots_in_a_match_with_a_shot_map_has_zero_xg_not_a_missing_one() -> None:
    class Release:
        release_id = "r"

        def team(self, team_id: int) -> dict:
            return {"team_id": team_id, "name": f"Equipo {team_id}"}

        def q(self, sql: str, params=None) -> pd.DataFrame:
            if "FROM matches" in sql:
                return pd.DataFrame([{"match_id": 7, "season": 2026, "tournament": "Clausura", "home_id": 1, "away_id": 2}])
            return pd.DataFrame([{"team_id": 1, "key": "xgOwn", "value": 1.3, "total": float("nan")}])

    xg = metric(queries.match_stats(Release(), 7), "xgOwn")  # type: ignore[arg-type]

    assert (xg["home"]["value"], xg["away"]["value"]) == (1.3, 0.0)


# --- impulso ------------------------------------------------------------------------------------------------------------


def test_the_momentum_has_the_curve_a_smoothed_line_and_who_dominated(world) -> None:
    body = world["client"].get(f"/v1/matches/{world['played'][0]}/momentum").json()

    assert body["available"] is True
    assert [(point["minute"], point["value"]) for point in body["points"]] == [(1.0, 5), (2.0, -4), (45.5, 4)]  # el minuto -14 y el repetido ya vienen limpios del bundle
    assert [point["smooth"] for point in body["points"]] == [pytest.approx(1.67, abs=0.01)] * 3  # media móvil centrada de 5 puntos con los 3 que hay
    assert body["dominance"] == {"home": 2, "away": 1, "neutral": 0} and body["max_abs"] == 5
    assert body["teams"]["away"]["team_id"] == int(world["matches"].loc[world["played"][0], "away_id"])


def test_a_match_without_momentum_is_not_available_and_an_unknown_one_is_404(world) -> None:
    body = world["client"].get(f"/v1/matches/{world['played'][1]}/momentum").json()

    assert (body["available"], body["missing_reason"], body["points"], body["dominance"]) == (False, "no_data", [], None)
    assert world["client"].get("/v1/matches/1/momentum").status_code == 404


# --- posiciones medias --------------------------------------------------------------------------------------------------


def test_without_enough_marked_starters_the_lineup_comes_from_the_minutes_played(world) -> None:
    first = world["played"][0]
    body = world["client"].get(f"/v1/matches/{first}/positions").json()
    home = int(world["matches"].loc[first, "home_id"])

    assert body["available"] is True
    assert (body["home"]["strategy"], body["away"]["strategy"]) == ("minutos", "minutos")  # un solo titular marcado por equipo: menos de ocho
    players = body["home"]["players"]
    assert [item["player_id"] for item in players] == [home * 10 + 1, home * 10 + 2]  # de atrás hacia adelante, por la x en el sentido de ataque
    assert (players[0]["x"], players[0]["y"], players[0]["shirt_number"], players[0]["minutes"]) == (50.0 + home, 45.0, 1, 90)
    assert players[0]["name"] == f"Jugador {home}1"
    assert all(isinstance(item["ahead_of_role"], bool) for side in ("home", "away") for item in body[side]["players"])  # cada jugador trae si jugó más adelantado que su posición
    assert all(isinstance(item["behind_defense"], bool) for side in ("home", "away") for item in body[side]["players"])  # y si jugó por detrás de su línea de defensas


def test_with_eight_or_more_marked_starters_only_they_are_shown(world) -> None:
    second = world["played"][1]
    body = world["client"].get(f"/v1/matches/{second}/positions").json()
    home = int(world["matches"].loc[second, "home_id"])

    assert body["home"]["strategy"] == "titulares" and body["away"]["strategy"] == "minutos"
    ids = [item["player_id"] for item in body["home"]["players"]]
    assert len(ids) == 10 and home * 10 + 2 not in ids  # el suplente que entró no está entre los titulares
    xs = [item["x"] for item in body["home"]["players"]]
    assert xs == sorted(xs) and body["home"]["players"][0]["name"] is None  # los titulares de relleno no están en la tabla de jugadores: sin nombre, pero con su punto


def test_a_match_without_positions_is_not_available_and_an_unknown_one_is_404(world) -> None:
    body = world["client"].get(f"/v1/matches/{world['played'][4]}/positions").json()

    assert (body["available"], body["missing_reason"]) == (False, "no_data") and body["home"]["players"] == []
    assert world["client"].get("/v1/matches/1/positions").status_code == 404


# --- atajadas en la lista de jugadores ----------------------------------------------------------------------------------


def test_the_match_players_carry_their_saves(world) -> None:
    body = world["client"].get(f"/v1/matches/{world['played'][0]}").json()

    assert all("saves" in player for player in body["players"])
    assert {player["saves"] for player in body["players"] if player["minutesplayed"] > 0} == {0}  # quien jugó tiene un cero, no un nulo
