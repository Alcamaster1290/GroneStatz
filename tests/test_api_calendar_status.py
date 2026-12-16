"""`calendar_status` en cada partido que devuelve la API de Liga 1: ficha, partidos de un equipo, simulador y calendario de title-odds (el catálogo ya lo tenía).

El bundle de juguete trae dos partidos con estado: 2025030 (Apertura 2025, Alfa-Delta) anulado con marcador y 2026131 (Clausura 2026, Beta-Gama) aplazado sin marcador.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from gronestats.analysis.club_movements import CALENDAR_STATUSES
from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.web_inputs import SEASONS, make_web_inputs

ANNULLED, POSTPONED, PLAYED = 2025030, 2026131, 2025010


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    root = tmp_path_factory.mktemp("api_calendar_status")
    inputs = make_web_inputs(root / "inputs")
    bundle = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, bundle, seasons=SEASONS, images_dir=inputs.images_dir)
    return TestClient(create_app(bundle_dir=bundle, images_dir=root / "images", competitions_dir=root / "sin-competiciones"))


def _by_match(rows: list[dict]) -> dict[int, str]:
    return {row["match_id"]: row["calendar_status"] for row in rows}


def test_the_matches_of_a_team_carry_the_calendar_status(client: TestClient) -> None:
    alfa = client.get("/v1/teams/1/seasons/2025/matches").json()["tournaments"]
    beta = client.get("/v1/teams/2/seasons/2026/matches").json()["tournaments"]

    rows = _by_match([row for matches in alfa.values() for row in matches])
    assert rows[ANNULLED] == "annulled" and rows[PLAYED] == "played" and set(rows.values()) <= set(CALENDAR_STATUSES)
    assert _by_match(beta["Clausura"])[POSTPONED] == "postponed"


def test_the_match_sheet_carries_the_calendar_status(client: TestClient) -> None:
    statuses = {match_id: client.get(f"/v1/matches/{match_id}").json()["match"]["calendar_status"] for match_id in (ANNULLED, POSTPONED, PLAYED)}

    assert statuses == {ANNULLED: "annulled", POSTPONED: "postponed", PLAYED: "played"}


def test_the_simulator_fixtures_carry_the_calendar_status_of_the_real_match(client: TestClient) -> None:
    pending = client.get("/v1/seasons/2026/simulator", params={"tournament": "Clausura", "n": 500}).json()["remaining"]
    whole = client.get("/v1/seasons/2025/simulator", params={"tournament": "Apertura", "round": 0, "n": 500}).json()["remaining"]

    assert _by_match(pending)[POSTPONED] == "postponed"  # sin marcador ni jornada jugada: queda aplazado
    rows = _by_match(whole)
    assert rows[PLAYED] == "played"  # la fecha de corte es 0 y el simulador lo da por pendiente, pero el partido de verdad se jugó
    assert set(rows.values()) <= set(CALENDAR_STATUSES)


def test_the_title_odds_schedule_carries_the_calendar_status(client: TestClient) -> None:
    of_2025 = client.get("/v1/seasons/2025/title-odds").json()["schedule"]
    of_2026 = client.get("/v1/seasons/2026/title-odds").json()["schedule"]

    alfa = _by_match(of_2025["Apertura"]["1"])
    assert alfa[ANNULLED] == "annulled" and alfa[PLAYED] == "played"
    assert _by_match(of_2026["Clausura"]["2"])[POSTPONED] == "postponed"
    assert all(set(_by_match(matches).values()) <= set(CALENDAR_STATUSES) for schedule in (of_2025, of_2026) for tournament in schedule.values() for matches in tournament.values())
