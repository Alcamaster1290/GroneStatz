"""`/v1/movimientos`, `/v1/clubs/{id}/trayectoria` y `calendar_status`."""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from gronestats.analysis.club_movements import CALENDAR_STATUSES, CSV_COLUMNS, MOVEMENT_GROUPS
from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.competitions_bundle import write_competitions_bundle
from tests.fixtures.web_inputs import PNG, SEASONS, make_web_inputs


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    root = tmp_path_factory.mktemp("api_movements")
    inputs = make_web_inputs(root / "inputs")
    row = {"club_id": "3", "liga": "liga-1", "temporada": SEASONS[0], "tipo": "descenso", "momento": "fin_de_temporada", "fecha": "", "desde_liga": "liga-1", "hacia_liga": "liga-2",
           "motivo": "Último de la tabla acumulada", "partidos_afectados": "", "fuentes": "https://ejemplo.org (2026-12-16)", "confianza": "alta"}
    pd.DataFrame([row], columns=list(CSV_COLUMNS)).to_csv(inputs.analytics_dir / "movimientos_clubes.csv", index=False, encoding="utf-8-sig")
    bundle = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, bundle, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "teams").mkdir(parents=True)
    (images / "players").mkdir()
    (images / "teams" / "1.png").write_bytes(PNG)
    return TestClient(create_app(bundle_dir=bundle, images_dir=images, competitions_dir=root / "sin-competiciones"))


def test_the_page_of_the_league_season_groups_the_movement(client: TestClient) -> None:
    body = client.get("/v1/movimientos", params={"liga": "liga-1", "season": SEASONS[0]}).json()

    assert body["count"] == 1 and [item["club_id"] for item in body["groups"]["descendieron"]] == ["3"]
    item = body["groups"]["descendieron"][0]
    assert item["name"] == "Gama" and item["motivo"] == "Último de la tabla acumulada" and item["hacia_liga"] == "liga-2"
    assert all(not body["groups"][key] for key in body["groups"] if key != "descendieron")


def test_the_next_league_sees_the_arrival(client: TestClient) -> None:
    body = client.get("/v1/movimientos", params={"liga": "liga-2", "season": SEASONS[0] + 1}).json()

    assert [item["club_id"] for item in body["groups"]["llegaron_por_descenso"]] == ["3"]


def test_an_unknown_league_is_a_422_and_an_empty_season_is_not_an_error(client: TestClient) -> None:
    assert client.get("/v1/movimientos", params={"liga": "liga-9", "season": 2025}).status_code == 422
    empty = client.get("/v1/movimientos", params={"liga": "liga-1", "season": 1999}).json()
    assert empty["count"] == 0


def test_the_trajectory_lists_the_seasons_and_the_movements_of_a_club(client: TestClient) -> None:
    body = client.get("/v1/clubs/3/trayectoria").json()

    assert body["club_id"] == "3" and body["name"] == "Gama"
    assert [(row["liga"], row["season"]) for row in body["seasons"]] == [("liga-1", season) for season in SEASONS]
    assert [move["tipo"] for move in body["movements"]] == ["descenso"]
    assert client.get("/v1/clubs/no-existe/trayectoria").status_code == 404


def test_every_listed_match_carries_a_calendar_status(client: TestClient) -> None:
    rows = client.get(f"/v1/seasons/{SEASONS[-1]}/matches").json()["rows"]

    assert rows and {row["calendar_status"] for row in rows} <= set(CALENDAR_STATUSES)


def test_the_contract_of_the_movements_page_is_stable_and_blanks_are_null(client: TestClient) -> None:
    body = client.get("/v1/movimientos", params={"liga": "liga-1", "season": SEASONS[0]}).json()
    item = body["groups"]["descendieron"][0]

    assert set(body) == {"release_id", "liga", "season", "count", "groups"} and body["liga"] == "liga-1" and body["season"] == SEASONS[0]
    assert list(body["groups"]) == list(MOVEMENT_GROUPS)
    assert item["fecha"] is None and item["partidos_afectados"] is None  # el CSV las dejó vacías: la web espera null, no ""
    assert {"club_id", "name", "club_key", "team_id", "liga", "season", "tipo", "momento", "desde_liga", "hacia_liga", "motivo", "confianza"} <= set(item)
    assert "fuentes" not in item  # las fuentes viven en el CSV, no salen por la API


@pytest.fixture(scope="module")
def plain_client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    """Un release sin ``movimientos_clubes.csv``: las tablas de movimientos van vacías."""
    root = tmp_path_factory.mktemp("api_movements_plain")
    inputs = make_web_inputs(root / "inputs")
    bundle = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, bundle, seasons=SEASONS, images_dir=inputs.images_dir)
    return TestClient(create_app(bundle_dir=bundle, images_dir=root / "images", competitions_dir=root / "sin-competiciones"))


def test_without_a_csv_the_page_is_empty_but_keeps_its_six_groups(plain_client: TestClient) -> None:
    body = plain_client.get("/v1/movimientos", params={"liga": "liga-1", "season": SEASONS[0]})

    assert body.status_code == 200 and body.json()["count"] == 0 and list(body.json()["groups"]) == list(MOVEMENT_GROUPS)
    trajectory = plain_client.get("/v1/clubs/3/trayectoria").json()
    assert trajectory["movements"] == [] and [row["season"] for row in trajectory["seasons"]] == list(SEASONS)


@pytest.fixture(scope="module")
def competitions_client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    """Liga 1 más el release de competiciones (Liga 2 y 3): Delta FC se retira de Liga 2 2025 y cita uno de sus partidos."""
    root = tmp_path_factory.mktemp("api_movements_competitions")
    inputs = make_web_inputs(root / "inputs")
    competitions = root / "competiciones"
    write_competitions_bundle(competitions)
    slug = pd.read_parquet(competitions / "current" / "matches.parquet")["slug"].iloc[0]
    row = {"club_id": "delta-fc", "liga": "liga-2", "temporada": 2025, "tipo": "retiro", "momento": "antes_del_torneo", "fecha": "", "desde_liga": "liga-2", "hacia_liga": "fuera",
           "motivo": "Se retiró antes de empezar", "partidos_afectados": slug, "fuentes": "https://ejemplo.org (2026-12-16)", "confianza": "alta"}
    pd.DataFrame([row], columns=list(CSV_COLUMNS)).to_csv(inputs.analytics_dir / "movimientos_clubes.csv", index=False, encoding="utf-8-sig")
    bundle = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, bundle, seasons=SEASONS, images_dir=inputs.images_dir, competitions_dir=competitions / "current")
    return TestClient(create_app(bundle_dir=bundle, images_dir=root / "images", competitions_dir=competitions))


def test_a_club_of_liga_2_leaves_during_the_tournament_and_its_trajectory_shows_it(competitions_client: TestClient) -> None:
    page = competitions_client.get("/v1/movimientos", params={"liga": "liga-2", "season": 2025}).json()
    left = page["groups"]["salieron_en_torneo"]

    assert page["count"] == 1 and [(item["club_id"], item["name"], item["hacia_liga"]) for item in left] == [("delta-fc", "Delta FC", "fuera")]
    assert left[0]["team_id"] is None and left[0]["club_key"] == "delta-fc" and left[0]["partidos_afectados"]
    trajectory = competitions_client.get("/v1/clubs/delta-fc/trayectoria").json()
    assert [(row["liga"], row["season"]) for row in trajectory["seasons"]] == [("liga-2", 2025)] and [move["tipo"] for move in trajectory["movements"]] == ["retiro"]
    shared = competitions_client.get("/v1/clubs/1/trayectoria").json()  # Alfa tiene el mismo team_id en Liga 1 y en Liga 2: una sola trayectoria
    assert {row["liga"] for row in shared["seasons"]} == {"liga-1", "liga-2"}


def test_the_matches_of_liga_2_carry_a_calendar_status_and_a_walkover_is_awarded(competitions_client: TestClient) -> None:
    base = "/v1/competiciones/liga-2/2025"
    rows = competitions_client.get(f"{base}/partidos", params={"limit": 50}).json()["rows"]
    sheet = competitions_client.get(f"{base}/partidos/2025-05-10-gamma-fc-beta-fc").json()
    club = competitions_client.get(f"{base}/clubes/gamma-fc").json()["matches"]

    assert rows and {row["calendar_status"] for row in rows} <= set(CALENDAR_STATUSES)
    assert {row["calendar_status"] for row in rows if row["walkover"]} == {"awarded"} and {row["calendar_status"] for row in rows if not row["walkover"]} == {"played"}
    assert sheet["walkover"] is True and sheet["calendar_status"] == "awarded"
    assert {(row["walkover"], row["calendar_status"]) for row in club} == {(True, "awarded"), (False, "played")}


@pytest.fixture(scope="module")
def identity_client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    """Como `competitions_client`, pero `club_identidad.csv` renombra a `delta-fc` como `delta-historico`: el CSV de movimientos y la API hablan del club con ese id."""
    root = tmp_path_factory.mktemp("api_movements_identity")
    inputs = make_web_inputs(root / "inputs")
    competitions = root / "competiciones"
    write_competitions_bundle(competitions)
    slug = pd.read_parquet(competitions / "current" / "matches.parquet")["slug"].iloc[0]
    row = {"club_id": "delta-historico", "liga": "liga-2", "temporada": 2025, "tipo": "retiro", "momento": "antes_del_torneo", "fecha": "", "desde_liga": "liga-2", "hacia_liga": "fuera",
           "motivo": "Se retiró antes de empezar", "partidos_afectados": slug, "fuentes": "https://ejemplo.org (2026-12-16)", "confianza": "alta"}
    pd.DataFrame([row], columns=list(CSV_COLUMNS)).to_csv(inputs.analytics_dir / "movimientos_clubes.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame({"club_key": ["delta-fc"], "club_id": ["delta-historico"], "nota": ["id estable del club"]}).to_csv(inputs.analytics_dir / "club_identidad.csv", index=False, encoding="utf-8-sig")
    bundle = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, bundle, seasons=SEASONS, images_dir=inputs.images_dir, competitions_dir=competitions / "current")
    return TestClient(create_app(bundle_dir=bundle, images_dir=root / "images", competitions_dir=competitions))


def test_the_bundle_reads_club_identidad_csv_from_the_analytics_folder(identity_client: TestClient) -> None:
    page = identity_client.get("/v1/movimientos", params={"liga": "liga-2", "season": 2025}).json()
    trajectory = identity_client.get("/v1/clubs/delta-historico/trayectoria").json()

    assert [item["club_id"] for item in page["groups"]["salieron_en_torneo"]] == ["delta-historico"]
    assert [(row["liga"], row["season"], row["club_key"], row["name"]) for row in trajectory["seasons"]] == [("liga-2", 2025, "delta-fc", "Delta FC")]
    assert identity_client.get("/v1/clubs/delta-fc/trayectoria").status_code == 404  # el id viejo ya no existe
