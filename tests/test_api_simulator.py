"""Simulador de escenarios de la API, sobre las entradas sintéticas.

2026 tiene dos torneos de cuatro equipos y tres fechas: el Apertura está terminado y el Clausura tiene un aplazado (fecha 3, entre los equipos 2 y 3) sin marcador.
En 2025 el Apertura trae un partido anulado (fecha 3, entre 1 y 4), que no cuenta. Los parámetros del Elo son los del release: K 20, local 70, altitud 60, σ 120.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from gronestats.api import queries
from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.web_inputs import SEASONS, make_web_inputs


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    root = tmp_path_factory.mktemp("api_simulator")
    inputs = make_web_inputs(root / "inputs")
    out = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    return TestClient(create_app(bundle_dir=out, images_dir=images))


def simulate(client: TestClient, **params):
    return client.get("/v1/seasons/2026/simulator", params=params)


def team_row(body: dict, team_id: int) -> dict:
    return next(row for row in body["teams"] if row["team"]["team_id"] == team_id)


# --- el estado y la respuesta -------------------------------------------------------------------------------------------


def test_the_default_state_of_a_tournament_in_progress_is_its_current_round_with_the_postponed_match_still_to_play(client: TestClient) -> None:
    body = simulate(client, tournament="Clausura").json()

    assert (body["round"], body["rounds"], body["complete"]) == (3, {"last": 3, "default": 3}, False)
    assert [(item["round"], item["status"], item["real"]) for item in body["remaining"]] == [(3, "postponed", None)]
    assert {row["team"]["team_id"]: row["played"] for row in body["teams"]} == {1: 3, 2: 2, 3: 2, 4: 3}  # el aplazado entre 2 y 3 los deja con un partido menos


def test_a_finished_tournament_starts_four_rounds_before_the_end_or_at_the_start_if_it_was_shorter(client: TestClient) -> None:
    body = simulate(client, tournament="Apertura").json()

    assert body["complete"] is True and body["rounds"] == {"last": 3, "default": 0} and body["round"] == 0  # 3 − 4 < 0: desde antes del primer partido
    assert len(body["remaining"]) == 6 and {row["played"] for row in body["teams"]} == {0}


def test_the_teams_come_with_their_chances_sorted_and_the_probabilities_add_up(client: TestClient) -> None:
    body = simulate(client, tournament="Apertura").json()
    titles = [row["p_title"] for row in body["teams"]]

    assert titles == sorted(titles, reverse=True) and sum(titles) == pytest.approx(1.0, abs=2e-3)
    assert sum(row["p_title_base"] for row in body["teams"]) == pytest.approx(1.0, abs=2e-3)
    assert all(row["points_low"] <= row["points_expected"] <= row["points_high"] for row in body["teams"])
    assert all(row["p_podium"] >= row["p_title"] for row in body["teams"]) and all(1 <= row["position_expected"] <= 4 for row in body["teams"])
    assert all(item["p_home"] + item["p_draw"] + item["p_away"] == pytest.approx(1.0, abs=2e-4) for item in body["remaining"])
    assert body["teams"][0]["team"]["name"] and "crest" in body["teams"][0]["team"]


def test_the_model_is_the_one_the_release_was_fitted_with(client: TestClient) -> None:
    model = simulate(client).json()["model"]

    assert model == {"k": 20, "home": 70, "altitude": 60, "draw_max": 0.32, "sigma": 120, "n_sim": 3000}


def test_a_round_in_the_middle_leaves_the_rest_of_the_matches_with_their_real_score_known(client: TestClient) -> None:
    body = simulate(client, tournament="Apertura", round=1).json()

    assert [item["round"] for item in body["remaining"]] == [2, 2, 3, 3] and all(item["real"] is not None and item["fixed"] is None for item in body["remaining"])
    assert {row["played"] for row in body["teams"]} == {1}
    assert sum(row["points"] for row in body["teams"]) in (4, 5, 6)  # los dos partidos de la fecha 1: 2 o 3 puntos cada uno


def test_the_real_table_of_a_finished_tournament_comes_along_only_when_it_finished(client: TestClient) -> None:
    finished = simulate(client, tournament="Apertura").json()["teams"]
    running = simulate(client, tournament="Clausura").json()["teams"]

    assert all(row["final"] is not None for row in finished) and sorted(row["final"]["pos"] for row in finished) == [1, 2, 3, 4]
    assert all(row["final"] is None and row["sanction"] is None for row in running)  # sin tabla final no hay sanciones conocidas


# --- hipótesis y resultados reales --------------------------------------------------------------------------------------


def test_a_hypothesis_is_applied_as_a_fixed_score_and_reported(client: TestClient) -> None:
    plain = simulate(client, tournament="Apertura", round=1).json()
    target = plain["remaining"][0]
    body = simulate(client, tournament="Apertura", round=1, h=f"{target['match_id']}:3-0").json()
    fixed = next(item for item in body["remaining"] if item["match_id"] == target["match_id"])

    assert fixed["fixed"] == {"home": 3, "away": 0, "source": "hipotesis"} and body["hypotheses"] == 1 and body["fixed"] == 1 and body["ignored"] == []
    assert [row["p_title_base"] for row in body["teams"]] == [row["p_title_base"] for row in plain["teams"]]  # la base no cambia: la diferencia es solo de la hipótesis
    home = team_row(body, target["home"]["team_id"])
    assert home["points_expected"] > team_row(plain, target["home"]["team_id"])["points_expected"]


def test_a_hypothesis_on_a_match_already_played_is_ignored_and_reported(client: TestClient) -> None:
    played = simulate(client, tournament="Apertura", round=3).json()  # todo jugado: no queda nada que fijar
    assert played["remaining"] == []
    early = simulate(client, tournament="Apertura", round=1).json()["remaining"][0]["match_id"]
    body = simulate(client, tournament="Apertura", round=3, h=f"{early}:1-0").json()

    assert body["ignored"] == [early] and body["hypotheses"] == 0 and body["fixed"] == 0


def test_with_the_real_results_every_remaining_match_is_fixed_and_the_points_are_the_real_ones(client: TestClient) -> None:
    body = simulate(client, tournament="Apertura", round=0, real="true").json()

    assert body["real"] is True and body["fixed"] == 6 and body["hypotheses"] == 0
    assert all(item["fixed"]["source"] == "real" for item in body["remaining"])
    for row in body["teams"]:
        assert row["points_expected"] == row["final"]["pts"] and row["points_low"] == row["points_high"] == row["final"]["pts"]
    assert {row["team"]["team_id"]: row["sanction"] for row in body["teams"]} == {1: None, 2: None, 3: None, 4: -3}  # la sanción oficial de -3 está en la tabla y se suma al final
    assert sorted(row["position_expected"] for row in body["teams"]) == [1, 2, 3, 4] and [row["final"]["pos"] for row in sorted(body["teams"], key=lambda row: row["position_expected"])] == [1, 2, 3, 4]


def test_a_hypothesis_on_top_of_the_real_results_is_a_counterfactual(client: TestClient) -> None:
    real = simulate(client, tournament="Apertura", round=0, real="true").json()
    match = real["remaining"][0]
    flipped = (0, 5) if match["real"]["home"] >= match["real"]["away"] else (5, 0)
    body = simulate(client, tournament="Apertura", round=0, real="true", h=f"{match['match_id']}:{flipped[0]}-{flipped[1]}").json()
    changed = next(item for item in body["remaining"] if item["match_id"] == match["match_id"])

    assert changed["fixed"]["source"] == "hipotesis" and body["fixed"] == 6 and body["hypotheses"] == 1
    assert team_row(body, match["home"]["team_id"])["points_expected"] != team_row(real, match["home"]["team_id"])["points_expected"]


def test_the_same_request_always_gives_the_same_answer(client: TestClient) -> None:
    assert simulate(client, tournament="Apertura", n=1000).json() == simulate(client, tournament="Apertura", n=1000).json()


# --- entradas inválidas -------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "params, text",
    [
        ({"tournament": "Acumulada"}, "torneos cortos"),
        ({"tournament": "Apertura", "round": 9}, "entre 0 y 3"),
        ({"tournament": "Apertura", "n": 10}, "simulaciones"),
        ({"tournament": "Apertura", "h": "abc"}, "mal escrita"),
        ({"tournament": "Apertura", "h": "5:99-0"}, "goles"),
        ({"tournament": "Apertura", "h": "5:1-0,5:2-2"}, "dos hipótesis"),
    ],
)
def test_invalid_requests_are_rejected_with_a_reason(client: TestClient, params: dict, text: str) -> None:
    response = simulate(client, **params)

    assert response.status_code == 422 and text in response.json()["detail"]


def test_a_season_without_matches_is_404(client: TestClient) -> None:
    assert client.get("/v1/seasons/1999/simulator", params={"tournament": "Apertura"}).status_code == 404


def test_hypotheses_are_parsed_to_scores_and_blank_entries_are_skipped() -> None:
    assert queries.parse_hypotheses("12:2-1, 13:0-0,,") == {12: (2, 1), 13: (0, 0)}
    assert queries.parse_hypotheses(None) == {} and queries.parse_hypotheses("") == {}


# --- probabilidad de campeonar fecha a fecha -------------------------------------------------------------------------------


def odds(client: TestClient, season: int = 2026):
    return client.get(f"/v1/seasons/{season}/title-odds")


def test_the_title_odds_come_by_tournament_with_the_accumulated_table_last(client: TestClient) -> None:
    body = odds(client).json()

    assert [item["tournament"] for item in body["tournaments"]] == ["Apertura", "Clausura", "Acumulada"]
    apertura, clausura, accumulated = body["tournaments"]
    assert apertura["rounds"] == [0, 1, 2, 3] and apertura["complete"] is True and apertura["last_round"] == 3 and apertura["split"] is None
    assert accumulated["rounds"] == [0, 1, 2, 3, 4, 5, 6] and accumulated["split"] == 3 and accumulated["last_round"] == 6  # 3 fechas del Apertura y 3 del Clausura
    assert clausura["complete"] is False  # el aplazado sin marcador deja el Clausura sin terminar


def test_every_team_has_a_probability_and_points_for_every_round_and_each_round_adds_up_to_one(client: TestClient) -> None:
    for tournament in odds(client).json()["tournaments"]:
        assert len(tournament["teams"]) == 4
        for team in tournament["teams"]:
            assert len(team["p"]) == len(team["points"]) == len(tournament["rounds"]) and set(team["team"]) == {"team_id", "name", "color", "crest"}
        sums = [sum(team["p"][index] for team in tournament["teams"]) for index in range(len(tournament["rounds"]))]
        assert sums == pytest.approx([1.0] * len(sums), abs=2e-3)


def test_the_teams_are_sorted_by_their_latest_probability(client: TestClient) -> None:
    for tournament in odds(client).json()["tournaments"]:
        last = [team["p"][-1] for team in tournament["teams"]]
        assert last == sorted(last, reverse=True)


def test_the_schedule_lists_each_team_fixtures_by_round_with_the_score_from_its_side(client: TestClient) -> None:
    body = odds(client).json()
    schedule = body["schedule"]

    assert set(schedule) == {"Apertura", "Clausura"}
    for tournament in schedule.values():
        assert len(tournament) == 4
        for fixtures in tournament.values():
            assert [item["round"] for item in fixtures] == sorted(item["round"] for item in fixtures)
            assert {"match_id", "round", "date", "rival", "home", "goals_for", "goals_against", "status"} <= set(fixtures[0])
    # cada partido aparece una vez por equipo y con el marcador espejado
    mirrored: dict[int, list[tuple[int | None, int | None]]] = {}
    for fixtures in schedule["Apertura"].values():
        for item in fixtures:
            mirrored.setdefault(item["match_id"], []).append((item["goals_for"], item["goals_against"]))
    assert all(len(pairs) == 2 and pairs[0] == pairs[1][::-1] for pairs in mirrored.values())


def test_a_postponed_match_stays_in_the_schedule_without_a_score(client: TestClient) -> None:
    pending = [item for fixtures in odds(client).json()["schedule"]["Clausura"].values() for item in fixtures if item["goals_for"] is None]

    assert pending and all(item["goals_against"] is None for item in pending)


def test_a_season_without_title_odds_is_404(client: TestClient) -> None:
    assert odds(client, 1999).status_code == 404


def test_each_team_carries_its_pending_matches_per_point_and_each_fixture_its_effective_round(client: TestClient) -> None:
    # «*» de la curva: partidos de fecha ≤ F que todavía no cuentan (un aplazado antes de su fecha efectiva o uno sin marcador); alineado con ``rounds``
    body = odds(client).json()
    apertura, clausura, accumulated = body["tournaments"]
    postponed = [item for items in body["schedule"]["Clausura"].values() for item in items if item["goals_for"] is None]
    owners = {team for team, items in body["schedule"]["Clausura"].items() if any(item["goals_for"] is None for item in items)}

    for item in [item for teams in body["schedule"].values() for items in teams.values() for item in items]:
        assert item["effective_round"] == item["round"]  # en el calendario de prueba no hay partidos jugados después de empezar la fecha siguiente
    assert postponed and all(len(team["pending"]) == len(apertura["rounds"]) and not any(team["pending"]) for team in apertura["teams"])
    for team in clausura["teams"]:
        expected = [1 if str(team["team"]["team_id"]) in owners and number >= 3 else 0 for number in clausura["rounds"]]  # el aplazado sin marcador es de la fecha 3
        assert team["pending"] == expected
    for team in accumulated["teams"]:
        assert team["pending"][-1] == (1 if str(team["team"]["team_id"]) in owners else 0) and len(team["pending"]) == len(accumulated["rounds"])
    assert "cuts" not in clausura
