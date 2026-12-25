"""`calendar_status` en cada partido que devuelve la API de Liga 1: ficha, partidos de un equipo, simulador y calendario de title-odds (el catálogo ya lo tenía).

El bundle de juguete trae dos partidos con estado: 2025030 (Apertura 2025, Alfa-Delta) anulado con marcador y 2026131 (Clausura 2026, Beta-Gama) aplazado sin marcador.
La fixture le quita el marcador y el estado a un tercero, 2026130 (Clausura 2026, Alfa-Delta): aún sin jugar y sin dato, es decir, `pending`.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from gronestats.analysis.club_movements import CALENDAR_STATUSES
from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.competitions_bundle import write_competitions_bundle
from tests.fixtures.web_inputs import SEASONS, make_web_inputs

ANNULLED, POSTPONED, PLAYED, NOT_YET = 2025030, 2026131, 2025010, 2026130


@pytest.fixture(scope="module")
def root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """El bundle de Liga 1 de juguete (con un partido sin marcador ni estado) en `root/web`."""
    root = tmp_path_factory.mktemp("api_calendar_status")
    inputs = make_web_inputs(root / "inputs")
    bundle = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, bundle, seasons=SEASONS, images_dir=inputs.images_dir)
    for path in bundle.glob("**/matches.parquet"):  # la API lee `releases/<id>/`; `current` es solo el puntero: se editan los dos
        matches = pd.read_parquet(path)
        matches.loc[matches["match_id"] == NOT_YET, ["home_score", "away_score"]] = pd.NA
        matches.loc[matches["match_id"] == NOT_YET, "status"] = None
        matches.to_parquet(path, index=False)
    return root


@pytest.fixture(scope="module")
def client(root: Path) -> TestClient:
    return TestClient(create_app(bundle_dir=root / "web", images_dir=root / "images", competitions_dir=root / "sin-competiciones"))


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


# --- `pending`: sin marcador y sin un estado que lo explique (aún sin jugar o sin dato) -----------------------------------------------------------

def test_a_match_without_score_or_status_is_pending_everywhere_and_a_postponed_one_stays_postponed(client: TestClient) -> None:
    catalog = _by_match(client.get("/v1/seasons/2026/matches", params={"limit": 200}).json()["rows"])
    team = _by_match([row for matches in client.get("/v1/teams/1/seasons/2026/matches").json()["tournaments"].values() for row in matches])
    sheet = client.get(f"/v1/matches/{NOT_YET}").json()["match"]
    remaining = _by_match(client.get("/v1/seasons/2026/simulator", params={"tournament": "Clausura", "n": 500}).json()["remaining"])
    schedule = _by_match(client.get("/v1/seasons/2026/title-odds").json()["schedule"]["Clausura"]["1"])

    assert catalog[NOT_YET] == "pending" and catalog[POSTPONED] == "postponed"
    assert team[NOT_YET] == "pending"
    assert sheet["calendar_status"] == "pending" and sheet["status"] is None
    assert remaining[NOT_YET] == "pending" and remaining[POSTPONED] == "postponed"
    assert schedule[NOT_YET] == "pending"


UNSCORED_SLUG = "2025-05-03-beta-fc-gamma-fc"


def _competitions_client(root: Path, tmp_path: Path) -> TestClient:
    """Liga 2 de juguete donde a un partido sin hoja y sin W.O. (Beta-Gamma, 3 de mayo) se le quita el marcador."""
    competitions = tmp_path / "competiciones"
    write_competitions_bundle(competitions)
    for path in competitions.glob("**/matches.parquet"):
        matches = pd.read_parquet(path)
        matches.loc[matches["slug"] == UNSCORED_SLUG, ["home_score", "away_score"]] = pd.NA
        matches.to_parquet(path, index=False)
    return TestClient(create_app(bundle_dir=root / "web", images_dir=root / "images", competitions_dir=competitions))


def test_a_competition_match_without_score_and_without_walkover_is_pending(root: Path, tmp_path) -> None:
    api = _competitions_client(root, tmp_path)
    base = "/v1/competiciones/liga-2/2025"

    listed = {row["slug"]: row["calendar_status"] for row in api.get(f"{base}/partidos", params={"limit": 50}).json()["rows"]}
    sheet = api.get(f"{base}/partidos/{UNSCORED_SLUG}").json()
    club = api.get(f"{base}/clubes/gamma-fc").json()["matches"]

    assert listed[UNSCORED_SLUG] == "pending" and listed["2025-05-10-gamma-fc-beta-fc"] == "awarded" and listed["2025-04-05-alfa-fc-beta-fc"] == "played"
    assert sheet["calendar_status"] == "pending"
    assert {(row["walkover"], row["calendar_status"]) for row in club} == {(True, "awarded"), (False, "played"), (False, "pending")}
