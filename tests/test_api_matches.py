"""Catálogo de partidos de la API, sobre las entradas sintéticas.

2026 tiene 12 partidos: 6 del Apertura y 6 del Clausura, con el aplazado entre los equipos 2 y 3 (Clausura, fecha 3, sin marcador). Cada tiro de la prueba suma 0,4 de xG por
equipo y partido; solo los tres primeros partidos jugados traen estadísticas de equipo (posesión 60-40, 10 tiros contra 8).
"""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from gronestats.analysis import altitude
from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.web_inputs import SEASONS, make_web_inputs


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("api_matches")
    inputs = make_web_inputs(root / "inputs")
    out = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    matches = pd.read_parquet(inputs.data_dir / "2026" / "dashboard" / "current" / "matches.parquet")
    return {"client": TestClient(create_app(bundle_dir=out, images_dir=images)), "matches": matches}


@pytest.fixture(scope="module")
def client(world) -> TestClient:
    return world["client"]


def catalog(client: TestClient, **params):
    return client.get("/v1/seasons/2026/matches", params=params)


def ids(response) -> list[int]:
    return [row["match_id"] for row in response.json()["rows"]]


def test_the_catalog_lists_every_match_newest_first_with_what_is_seen_on_tv(client: TestClient, world) -> None:
    body = catalog(client).json()
    dates = [row["date"] for row in body["rows"]]

    assert body["total"] == 12 and len(body["rows"]) == 12 and body["limit"] == 40
    assert dates == sorted(dates, reverse=True)
    played = next(row for row in body["rows"] if row["match_id"] == 2026010)  # Apertura, fecha 1: 1 contra 2
    assert played["home"]["name"] == "Alfa" and played["away"]["name"] == "Beta" and played["tournament"] == "Apertura" and played["round_number"] == 1
    assert played["estadio"] == "Estadio Alfa" and played["home_score"] is not None
    assert played["xg"] == {"home": pytest.approx(0.4), "away": pytest.approx(0.4)}
    assert played["possession"] == {"home": 60, "away": 40} and played["shots"] == {"home": 10, "away": 8}
    assert played["result"] is None  # sin equipo elegido no hay resultado de un equipo


def test_a_postponed_match_has_no_score_and_is_kept(client: TestClient) -> None:
    row = next(item for item in catalog(client).json()["rows"] if item["status"] == "postponed")

    assert row["home_score"] is None and row["away_score"] is None and row["tournament"] == "Clausura" and row["round_number"] == 3


def test_filters_by_tournament_and_round(client: TestClient) -> None:
    assert len(ids(catalog(client, tournament="Apertura"))) == 6
    assert len(ids(catalog(client, tournament="Clausura", round=3))) == 2
    assert len(ids(catalog(client, round=2))) == 4  # fecha 2 de los dos torneos
    assert catalog(client, tournament="Acumulada").json()["total"] == 12  # «Acumulada» es toda la temporada


def test_filters_by_team_condition_opponent_and_result(client: TestClient, world) -> None:
    matches = world["matches"]
    team_one = matches[(matches["home_id"] == 1) | (matches["away_id"] == 1)]

    assert catalog(client, team_id=1).json()["total"] == len(team_one) == 6
    assert catalog(client, team_id=1, condition="local").json()["total"] == int((team_one["home_id"] == 1).sum())
    assert catalog(client, team_id=1, condition="visita").json()["total"] == int((team_one["away_id"] == 1).sum())
    head_to_head = catalog(client, team_id=1, opponent_id=2)
    assert head_to_head.json()["total"] == 2 and all({row["home"]["team_id"], row["away"]["team_id"]} == {1, 2} for row in head_to_head.json()["rows"])
    expected = {"win": 0, "draw": 0, "loss": 0}
    for row in team_one.itertuples():
        if pd.isna(row.home_score):
            continue
        gf, ga = (row.home_score, row.away_score) if row.home_id == 1 else (row.away_score, row.home_score)
        expected["win" if gf > ga else "draw" if gf == ga else "loss"] += 1
    for kind, count in expected.items():
        body = catalog(client, team_id=1, result=kind).json()
        assert body["total"] == count and all(row["result"] == {"win": "G", "draw": "E", "loss": "P"}[kind] for row in body["rows"])


def test_the_result_of_each_row_is_from_the_chosen_teams_side(client: TestClient) -> None:
    rows = catalog(client, team_id=2).json()["rows"]

    for row in rows:
        if row["home_score"] is None:
            assert row["result"] is None
            continue
        gf, ga = (row["home_score"], row["away_score"]) if row["home"]["team_id"] == 2 else (row["away_score"], row["home_score"])
        assert row["result"] == ("G" if gf > ga else "E" if gf == ga else "P")


def test_filters_by_state(client: TestClient) -> None:
    assert catalog(client, state="pending").json()["total"] == 1
    assert catalog(client, state="played").json()["total"] == 11
    assert catalog(client, state="all").json()["total"] == 12


def test_text_search_covers_teams_stadium_city_and_referee_and_ignores_accents(client: TestClient) -> None:
    assert catalog(client, q="estadio alfa").json()["total"] == 6  # los seis partidos de Alfa: tres por torneo, y es el estadio de sus partidos de local, pero también aparece en el nombre del equipo
    assert catalog(client, q="gama").json()["total"] == 6
    assert catalog(client, q="ARBITRO uno").json()["total"] == 12 and catalog(client, q="Árbitro Uno").json()["total"] == 12
    assert catalog(client, q="zzz").json()["total"] == 0


def test_date_range_is_inclusive_of_both_days(client: TestClient, world) -> None:
    matches = world["matches"]
    clausura = matches[matches["tournament"] == "Liga 1, Clausura"]
    first = pd.to_datetime(clausura["fecha"], format="%d/%m/%Y %H:%M").min().strftime("%Y-%m-%d")

    assert catalog(client, date_from=first).json()["total"] == 6  # desde el primer día del Clausura: solo el Clausura
    assert catalog(client, date_to="2026-03-01").json()["total"] == 6  # hasta el fin del Apertura


def test_summary_describes_the_filtered_matches_and_the_team_record(client: TestClient, world) -> None:
    matches = world["matches"]
    played = matches[matches["home_score"].notna()]
    summary = catalog(client).json()["summary"]

    assert summary["matches"] == 11
    assert summary["goals_per_match"] == pytest.approx((played["home_score"] + played["away_score"]).mean(), abs=1e-3)
    assert summary["home_wins"] + summary["draws"] + summary["away_wins"] == 11 and summary["xg_per_match"] == pytest.approx(0.8)
    team = catalog(client, team_id=1).json()["summary"]["team"]
    assert team["wins"] + team["draws"] + team["losses"] == 6 and team["points"] == 3 * team["wins"] + team["draws"]
    assert catalog(client, q="zzz").json()["summary"] == {"matches": 0}


def test_sorting_and_paging(client: TestClient) -> None:
    ascending = ids(catalog(client, order="asc"))
    page = catalog(client, order="asc", limit=5, offset=5).json()

    assert ids(catalog(client, order="desc")) == ascending[::-1] and [row["match_id"] for row in page["rows"]] == ascending[5:10] and page["total"] == 12
    by_goals = [row["home_score"] + row["away_score"] for row in catalog(client, sort="goals", state="played").json()["rows"]]
    assert by_goals == sorted(by_goals, reverse=True)


def test_filters_by_the_altitude_of_the_venue(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    # las sedes de prueba están a 100, 200, 300 y 400 m (el equipo 4 nunca es local): con estos cortes, Alfa y Beta juegan en el llano y Gama en la altura
    monkeypatch.setattr(altitude, "LLANO_MAX_M", 250)
    monkeypatch.setattr(altitude, "ALTURA_MIN_M", 300)
    llano, altura = catalog(client, altitude="llano").json(), catalog(client, altitude="altura").json()

    assert catalog(client).json()["total"] == 12 and llano["total"] == 10 and altura["total"] == 2  # los aplazados también tienen sede
    assert {row["estadio"] for row in altura["rows"]} == {"Estadio Gama"} and {row["altitude_m"] for row in altura["rows"]} == {300}
    assert all(row["altitude_m"] < 250 for row in llano["rows"]) and llano["filters"]["altitude"] == "llano"
    assert set(ids(catalog(client, altitude="llano"))).isdisjoint(ids(catalog(client, altitude="altura")))


def test_the_altitude_filter_combines_with_the_team_condition_and_the_tournament(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(altitude, "LLANO_MAX_M", 250)
    monkeypatch.setattr(altitude, "ALTURA_MIN_M", 300)
    # el equipo 4 siempre es visitante: en la fecha 1 va a Gama (altura) y en las fechas 2 y 3 a Beta y Alfa (llano)
    assert len(ids(catalog(client, team_id=4, condition="visita", altitude="altura"))) == 2
    assert len(ids(catalog(client, team_id=4, condition="visita", altitude="llano"))) == 4
    assert len(ids(catalog(client, team_id=4, condition="visita", altitude="llano", tournament="Apertura"))) == 2
    assert catalog(client, team_id=4, condition="local", altitude="llano").json()["total"] == 0
    summary = catalog(client, team_id=4, altitude="altura", state="played").json()["summary"]
    assert summary["matches"] == 2 and summary["team"]["wins"] + summary["team"]["draws"] + summary["team"]["losses"] == 2


def test_the_catalog_rejects_bad_requests(client: TestClient) -> None:
    assert catalog(client, altitude="cielo").status_code == 422
    assert catalog(client, result="win").status_code == 422  # el resultado es de un equipo
    assert catalog(client, condition="local").status_code == 422
    assert catalog(client, opponent_id=2).status_code == 422
    assert catalog(client, date_from="ayer").status_code == 422
    assert catalog(client, tournament="Verano").status_code == 422
    assert catalog(client, sort="magia").status_code == 422
    assert catalog(client, limit=0).status_code == 422 and catalog(client, limit=500).status_code == 422
    assert client.get("/v1/seasons/1999/matches").status_code == 404
