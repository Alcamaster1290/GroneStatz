"""Comparador de clubes y de jugadores de la API, sobre las entradas sintéticas.

En 2026 solo los tres primeros partidos jugados traen estadísticas de equipo (Apertura: 1 contra 2, 3 contra 4 y 1 contra 3); el local tiene 60 % de posesión y el
visitante 40 %, 400 pases (320 precisos) contra 300 (220), 6 de 22 duelos aéreos contra 16 de 22, y solo el primer partido tiene una roja (del local).
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.web_inputs import PNG, SEASONS, make_web_inputs


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("api_compare")
    inputs = make_web_inputs(root / "inputs")
    out = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    (images / "teams" / "1.png").write_bytes(PNG)
    return {"client": TestClient(create_app(bundle_dir=out, images_dir=images)), "out": out, "images": images, "root": root}


@pytest.fixture(scope="module")
def client(world) -> TestClient:
    return world["client"]


def clubs(client: TestClient, a: int = 1, b: int = 2, **params):
    return client.get("/v1/seasons/2026/compare/clubs", params={"a": a, "b": b, **params})


def metrics(body: dict) -> dict[str, dict]:
    return {metric["key"]: metric for group in body["groups"] for metric in group["metrics"]}


def test_clubs_are_compared_with_their_average_rank_and_league_average(client: TestClient) -> None:
    body = clubs(client).json()
    possession = metrics(body)["ballPossession"]

    assert body["teams"]["a"]["name"] == "Alfa" and body["teams"]["a"]["crest"] == "/assets/teams/1.png" and body["teams"]["b"]["name"] == "Beta"
    assert body["tournament"] == "Acumulada" and body["condition"] == "general" and body["side"] == "favor"
    assert body["matches"] == {"a": 2, "b": 1}  # el equipo 1 jugó dos de los tres partidos con estadísticas y el 2 uno
    assert (possession["a"]["value"], possession["a"]["n"], possession["a"]["rank"]) == (60, 2, 1)
    assert (possession["b"]["value"], possession["b"]["n"], possession["b"]["rank"]) == (40, 1, 3)  # empata con el 4 en el puesto 3
    assert possession["league"] == pytest.approx(47.5) and possession["n_clubs"] == 4 and possession["lower_is_better"] is False
    assert [group["group"] for group in body["groups"]][0] == "Resumen"


def test_percentages_are_added_up_instead_of_averaging_the_match_percentages(client: TestClient) -> None:
    found = metrics(clubs(client).json())

    assert found["aerialDuelsPercentage"]["a"]["value"] == pytest.approx(12 / 44 * 100)  # (6 + 6) de (22 + 22)
    assert found["aerialDuelsPercentage"]["b"]["value"] == pytest.approx(16 / 22 * 100)
    assert found["passAccuracy"]["a"]["value"] == pytest.approx(80) and found["passAccuracy"]["b"]["value"] == pytest.approx(220 / 300 * 100)  # precisos sobre pases


def test_omitted_zeros_count_as_zero_and_stats_never_recorded_are_listed_as_unavailable(client: TestClient) -> None:
    body = clubs(client).json()
    found = metrics(body)

    assert found["redCards"]["a"]["value"] == pytest.approx(0.5) and found["redCards"]["b"]["value"] == 0  # la roja del primer partido y un cero omitido en el tercero
    assert found["redCards"]["a"]["rank"] == 4 and found["redCards"]["b"]["rank"] == 1 and found["redCards"]["lower_is_better"] is True
    assert "Tiros al palo" in body["unavailable"] and "Posesión" not in body["unavailable"]  # la fuente no trae «hitWoodwork»: no es un cero
    assert "hitWoodwork" not in found


def test_the_own_xg_comes_from_the_shots(client: TestClient) -> None:
    found = metrics(clubs(client).json())

    assert found["xgOwn"]["a"]["value"] == pytest.approx(0.4) and found["xgOwn"]["a"]["n"] > 2  # todos los partidos con tiros, no solo los que traen estadísticas de equipo


def test_condition_counts_only_the_matches_of_that_side(client: TestClient) -> None:
    home = metrics(clubs(client, condition="local").json())["ballPossession"]
    away = metrics(clubs(client, condition="visita").json())["ballPossession"]

    assert home["a"]["value"] == 60 and home["b"]["value"] is None and home["b"]["n"] == 0 and home["b"]["rank"] is None  # el 2 solo fue visitante: sin dato, no 0
    assert away["a"]["value"] is None and away["b"]["value"] == 40


def test_against_shows_what_the_rivals_do_and_flips_what_is_better(client: TestClient) -> None:
    body = clubs(client, side="contra").json()
    possession = metrics(body)["ballPossession"]

    assert body["side"] == "contra" and body["note"]
    assert possession["a"]["value"] == 40 and possession["b"]["value"] == 60  # a Alfa le hicieron 40 % de posesión; a Beta, 60 %
    assert possession["lower_is_better"] is True and possession["a"]["rank"] == 1 and possession["b"]["rank"] == 3  # conceder menos posesión es mejor
    assert metrics(body)["fouls"]["lower_is_better"] is False  # las faltas que cometen los rivales le convienen al club


def test_a_tournament_without_team_stats_shows_no_data_instead_of_zeros(client: TestClient) -> None:
    body = clubs(client, tournament="Clausura").json()

    assert body["matches"] == {"a": 0, "b": 0}
    assert "ballPossession" not in metrics(body) and "Posesión" in body["unavailable"]
    assert "xgOwn" in metrics(body)  # el xG propio sí existe en el Clausura


def test_compare_clubs_rejects_bad_requests(client: TestClient) -> None:
    assert clubs(client, a=1, b=1).status_code == 422
    assert clubs(client, tournament="Verano").status_code == 422
    assert clubs(client, side="neutral").status_code == 422
    assert clubs(client, b=999).status_code == 404
    assert client.get("/v1/seasons/1999/compare/clubs", params={"a": 1, "b": 2}).status_code == 404
    assert client.get("/v1/seasons/2026/compare/clubs", params={"a": 1}).status_code == 422


def players(client: TestClient, ids: str, season: int = 2026):
    return client.get(f"/v1/seasons/{season}/compare/players", params={"ids": ids})


def test_players_of_the_same_role_are_compared_side_by_side_with_their_percentiles(client: TestClient) -> None:
    body = players(client, "11,41").json()
    key_passes = next(metric for group in body["groups"] for metric in group["metrics"] if metric["key"] == "key_passes_p90")

    assert body["role"] == "F" and body["role_label"] == "Delantero" and [player["player_id"] for player in body["players"]] == [11, 41]
    assert body["players"][0]["name"] == "Jugador 11" and body["players"][0]["team"]["name"] == "Alfa" and body["players"][0]["eligible"] is True
    assert [(cell["player_id"], cell["value"], cell["percentile"]) for cell in key_passes["values"]] == [(11, 1.0, 12.5), (41, 4.0, 87.5)]
    assert key_passes["leader_id"] == 41 and key_passes["unit"] == "por 90"
    assert [group["group"] for group in body["groups"]][0] == "Ataque"


def test_the_order_of_the_players_is_the_order_requested(client: TestClient) -> None:
    body = players(client, "41,11,31").json()

    assert [player["player_id"] for player in body["players"]] == [41, 11, 31]
    assert all([cell["player_id"] for cell in metric["values"]] == [41, 11, 31] for group in body["groups"] for metric in group["metrics"])


def test_a_player_below_the_minutes_threshold_has_values_but_no_percentile_and_no_leader(client: TestClient) -> None:
    body = players(client, "11,12").json()
    key_passes = next(metric for group in body["groups"] for metric in group["metrics"] if metric["key"] == "key_passes_p90")
    by_player = {cell["player_id"]: cell for cell in key_passes["values"]}

    assert body["players"][1]["eligible"] is False
    assert by_player[12]["value"] == 0 and by_player[12]["percentile"] is None and by_player[11]["percentile"] == 12.5
    assert key_passes["leader_id"] is None  # no se mezclan un percentil y una cifra sin comparar


def test_compare_players_adds_the_radar_with_axes_pool_average_and_no_values_below_the_threshold(client: TestClient) -> None:
    body = players(client, "11,12,41").json()
    radar = body["radar"]
    axes = {axis["key"]: axis for axis in radar["axes"]}
    by_player = {entry["player_id"]: entry["values"] for entry in radar["players"]}

    assert list(axes) == ["tiro", "pase", "regate", "defensa", "intensidad"]
    assert radar["average_label"] == "Promedio de delanteros"
    assert axes["defensa"]["available"] is False and axes["defensa"]["average"] is None  # un delantero no tiene entradas ni despejes en su perfil
    assert axes["pase"]["available"] is True and 0 <= axes["pase"]["average"] <= 100
    assert all(value is None for value in by_player[12].values())  # sin 450 minutos no hay percentil: no se dibuja
    assert by_player[41]["pase"] > by_player[11]["pase"]  # 41 tiene el mayor percentil de pases clave
    assert all(0 <= value <= 100 for value in by_player[41].values() if value is not None)


def test_compare_players_rejects_bad_requests(client: TestClient) -> None:
    assert players(client, "11").status_code == 422  # menos de dos
    assert players(client, "11,21,31,41,12").status_code == 422  # más de cuatro
    assert players(client, "11,11").status_code == 422
    assert players(client, "11,x").status_code == 422
    assert players(client, "11,999999").status_code == 404
    assert players(client, "11,21", season=2020).status_code == 404
    assert client.get("/v1/seasons/2026/compare/players").status_code == 422


def test_players_of_different_roles_are_not_compared(world, tmp_path: Path) -> None:
    release = next((world["out"] / "releases").iterdir())
    copy = tmp_path / "web"
    shutil.copytree(release, copy)
    season = pd.read_parquet(copy / "player_season.parquet")
    season.loc[season["player_id"] == 21, "role"] = "D"
    season.to_parquet(copy / "player_season.parquet", index=False)
    other = TestClient(create_app(bundle_dir=copy, images_dir=world["images"]))

    response = players(other, "11,21")

    assert response.status_code == 422 and "misma posición" in response.json()["detail"]


# ---- contexto propio de cada club: condición y altura de la sede (a, b) ----

CONTEXTS = {"a": {"condition": "local", "altitude": "todas"}, "b": {"condition": "visita", "altitude": "todas"}}


def test_each_club_can_be_measured_in_its_own_condition(client: TestClient) -> None:
    mixed = metrics(clubs(client, a=1, b=3, condition_a="local", condition_b="visita").json())
    as_home = metrics(clubs(client, a=1, b=3, condition="local").json())
    as_away = metrics(clubs(client, a=1, b=3, condition="visita").json())

    assert mixed
    for key, metric in mixed.items():
        assert metric["a"]["value"] == as_home[key]["a"]["value"] and metric["a"]["rank"] == as_home[key]["a"]["rank"], key  # el club A, como local
        assert metric["b"]["value"] == as_away[key]["b"]["value"] and metric["b"]["rank"] == as_away[key]["b"]["rank"], key  # el club B, de visita


def test_the_league_average_and_the_rank_come_from_each_clubs_own_context(client: TestClient) -> None:
    mixed = metrics(clubs(client, a=1, b=3, condition_a="local", condition_b="visita").json())["ballPossession"]
    home = metrics(clubs(client, a=1, b=3, condition="local").json())["ballPossession"]
    away = metrics(clubs(client, a=1, b=3, condition="visita").json())["ballPossession"]

    assert mixed["a"]["league"] == home["league"] and mixed["a"]["n_clubs"] == home["n_clubs"]
    assert mixed["b"]["league"] == away["league"] and mixed["b"]["n_clubs"] == away["n_clubs"]
    assert mixed["league"] == mixed["a"]["league"] and mixed["n_clubs"] == mixed["a"]["n_clubs"]  # los campos de siempre son los del club A


def test_a_club_without_matches_in_its_context_has_no_data_and_the_page_says_so(client: TestClient) -> None:
    body = clubs(client, a=1, b=2, condition_a="local", condition_b="local").json()  # el 2 solo fue visitante
    possession = metrics(body)["ballPossession"]

    assert body["matches"]["a"] == 2 and body["matches"]["b"] == 0
    assert possession["a"]["value"] == 60 and possession["b"] == {"value": None, "n": 0, "rank": None, "n_clubs": possession["a"]["n_clubs"], "league": possession["a"]["league"]}


def test_the_legacy_condition_applies_to_both_clubs_and_the_contexts_are_reported(client: TestClient) -> None:
    body = clubs(client, condition="local").json()
    assert body["contexts"] == {"a": {"condition": "local", "altitude": "todas"}, "b": {"condition": "local", "altitude": "todas"}} and body["condition"] == "local"
    assert body["note"] is None
    assert clubs(client).json()["contexts"] == {"a": {"condition": "general", "altitude": "todas"}, "b": {"condition": "general", "altitude": "todas"}}
    assert clubs(client, condition_a="local").json()["contexts"]["b"]["condition"] == "general"  # el que no se indica usa el general


def test_different_contexts_come_with_a_note_that_says_how_to_read_the_ranks(client: TestClient) -> None:
    note = clubs(client, a=1, b=3, **{"condition_a": "local", "condition_b": "visita"}).json()["note"]
    assert note and "contexto" in note.lower()


def test_the_new_context_parameters_reject_unknown_values(client: TestClient) -> None:
    for name, value in (("condition_a", "neutral"), ("condition_b", "neutral"), ("altitude", "cielo"), ("altitude_a", "cielo"), ("altitude_b", "cielo")):
        assert clubs(client, **{name: value}).status_code == 422, name


@pytest.fixture(scope="module")
def tall(tmp_path_factory: pytest.TempPathFactory):
    """Alfa y Delta en el llano; Beta y Gama a 3.300 m. Los tres partidos con estadísticas: 1-2 en Alfa (llano), 3-4 en Gama (altura) y 1-3 en Alfa (llano)."""
    from tests.test_api_altitude import _world

    return _world(tmp_path_factory.mktemp("api_compare_altitude"), {"Estadio Alfa": 100, "Estadio Beta": 3300, "Estadio Gama": 3300, "Estadio Delta": 100})["client"]


def test_the_altitude_filter_keeps_only_the_matches_played_at_that_height(tall: TestClient) -> None:
    body = clubs(tall, a=3, b=1, altitude_a="altura", altitude_b="llano").json()

    assert body["contexts"] == {"a": {"condition": "general", "altitude": "altura"}, "b": {"condition": "general", "altitude": "llano"}}
    assert body["matches"] == {"a": 1, "b": 2}  # el 3 en Gama (altura); el 1 dos veces en Alfa (llano)
    only_high = metrics(clubs(tall, a=3, b=1, altitude="altura").json())["ballPossession"]
    only_low = metrics(clubs(tall, a=3, b=1, altitude="llano").json())["ballPossession"]
    mixed = metrics(body)["ballPossession"]
    assert mixed["a"]["value"] == only_high["a"]["value"] and mixed["a"]["rank"] == only_high["a"]["rank"]
    assert mixed["b"]["value"] == only_low["b"]["value"] and mixed["b"]["rank"] == only_low["b"]["rank"]


def test_the_rank_pool_is_the_clubs_that_played_in_that_context(tall: TestClient) -> None:
    mixed = metrics(clubs(tall, a=3, b=1, altitude_a="altura", altitude_b="llano").json())["ballPossession"]

    assert mixed["a"]["n_clubs"] == 2  # en la altura solo jugaron el 3 y el 4
    assert mixed["b"]["n_clubs"] == 3  # en el llano, el 1, el 2 y el 3


def test_a_home_club_against_a_high_club_playing_away_in_the_lowlands(tall: TestClient) -> None:
    """Caso de uso: un club de local frente a un club de altura de visita jugando en el llano."""
    body = clubs(tall, a=1, b=3, condition_a="local", condition_b="visita", altitude_b="llano").json()
    possession = metrics(body)["ballPossession"]

    assert body["matches"] == {"a": 2, "b": 1}  # el 3 de visita en Alfa (llano) una vez; el 1, de local, dos
    assert possession["a"]["value"] == 60 and possession["b"]["value"] == 40
    assert body["note"]


# ---- un club contra sí mismo en dos temporadas: season_a y season_b ----


def test_the_same_club_can_be_compared_across_two_seasons(client: TestClient) -> None:
    body = clubs(client, a=1, b=1, season_b=2025).json()

    assert body["teams"]["a"]["name"] == "Alfa" and body["teams"]["b"]["name"] == "Alfa"
    assert body["season"] == 2026 and body["seasons"] == {"a": 2026, "b": 2025}
    assert body["matches"] == {"a": 2, "b": 2}
    assert body["note"] and "temporada" in body["note"].lower()


def test_without_season_b_or_with_the_same_season_passing_the_route_season_explicitly_changes_nothing(client: TestClient) -> None:
    legacy = clubs(client, a=1, b=2)
    explicit = clubs(client, a=1, b=2, season_a=2026, season_b=2026)

    assert legacy.status_code == explicit.status_code == 200
    assert legacy.content == explicit.content
    assert "seasons" not in legacy.json()


def test_season_a_overrides_the_season_of_the_path(client: TestClient) -> None:
    by_path = clubs(client, a=1, b=1, season_b=2025)
    by_param = client.get("/v1/seasons/2025/compare/clubs", params={"a": 1, "b": 1, "season_a": 2026})

    assert by_param.status_code == 200 and by_param.content == by_path.content


def test_the_same_club_in_the_same_season_is_still_rejected(client: TestClient) -> None:
    assert clubs(client, a=1, b=1, season_b=2026).status_code == 422
    assert clubs(client, a=1, b=1, season_a=2025, season_b=2025).status_code == 422


def test_cross_season_requests_reject_unknown_seasons_clubs_and_tournaments(client: TestClient) -> None:
    assert clubs(client, a=1, b=1, season_b=1999).status_code == 404  # sin partidos en 1999
    assert clubs(client, a=1, b=999, season_b=2025).status_code == 404
    assert clubs(client, a=1, b=1, season_b=2025, tournament="Verano").status_code == 422
    assert clubs(client, a=1, b=1, season_b="dosmil").status_code == 422


@pytest.fixture(scope="module")
def seasons_apart(world, tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    """El mismo mundo, pero en 2025 la posesión es diez puntos menor (50 % el local y 30 % el visitante) y Delta no jugó."""
    release = next((world["out"] / "releases").iterdir())
    copy = tmp_path_factory.mktemp("api_compare_seasons") / "web"
    shutil.copytree(release, copy)
    values = pd.read_parquet(copy / "team_stat_values.parquet")
    changed = (values["season"] == 2025) & (values["key"] == "ballPossession")
    values.loc[changed, "value"] = values.loc[changed, "value"] - 10
    values.to_parquet(copy / "team_stat_values.parquet", index=False)
    matches = pd.read_parquet(copy / "matches.parquet")
    matches = matches[~((matches["season"] == 2025) & ((matches["home_id"] == 4) | (matches["away_id"] == 4)))]
    matches.to_parquet(copy / "matches.parquet", index=False)
    return TestClient(create_app(bundle_dir=copy, images_dir=world["images"]))


def test_each_side_is_measured_against_the_league_of_its_own_season(seasons_apart: TestClient) -> None:
    cross = metrics(clubs(seasons_apart, a=1, b=1, season_b=2025).json())
    now = metrics(clubs(seasons_apart, a=1, b=2).json())
    then = metrics(seasons_apart.get("/v1/seasons/2025/compare/clubs", params={"a": 1, "b": 2}).json())

    assert cross["ballPossession"]["a"]["value"] == 60 and cross["ballPossession"]["b"]["value"] == 50
    for key, metric in cross.items():
        assert metric["a"] == now[key]["a"], key  # Alfa 2026, frente a la liga de 2026
        assert metric["b"] == then[key]["a"], key  # Alfa 2025, frente a la liga de 2025
    assert cross["ballPossession"]["league"] == now["ballPossession"]["league"]  # los campos de siempre son los del lado A


def test_different_clubs_in_different_seasons(seasons_apart: TestClient) -> None:
    body = clubs(seasons_apart, a=1, b=2, season_b=2025).json()
    then = seasons_apart.get("/v1/seasons/2025/compare/clubs", params={"a": 3, "b": 2}).json()

    assert body["seasons"] == {"a": 2026, "b": 2025} and body["teams"]["b"]["name"] == "Beta"
    assert body["matches"]["b"] == then["matches"]["b"]
    assert metrics(body)["ballPossession"]["b"] == metrics(then)["ballPossession"]["b"]


def test_a_club_that_did_not_play_that_season_is_not_found(seasons_apart: TestClient) -> None:
    response = clubs(seasons_apart, a=4, b=4, season_b=2025)

    assert response.status_code == 404 and "2025" in response.json()["detail"]
