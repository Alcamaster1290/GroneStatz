"""Índice de jugadores, líderes y perfil de scouting de la API, sobre las entradas sintéticas.

En 2026 los cuatro titulares (11, 21, 31, 41) juegan 90 minutos por partido (540 los equipos 1 y 4, 450 los equipos 2 y 3 por el aplazado) y aportan
tantos pases clave por partido como el número de su equipo; los cuatro suplentes (12, 22, 32, 42) juegan 20 minutos y no llegan al mínimo de 450.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.web_inputs import PNG, SEASONS, _match_rows, make_web_inputs

STARTERS = [11, 21, 31, 41]


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    root = tmp_path_factory.mktemp("api_players")
    inputs = make_web_inputs(root / "inputs")
    out = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    (images / "players" / "11.png").write_bytes(PNG)
    (images / "teams" / "1.png").write_bytes(PNG)
    return TestClient(create_app(bundle_dir=out, images_dir=images))


def ids(response) -> list[int]:
    return [row["player_id"] for row in response.json()["rows"]]


def test_the_index_lists_only_players_with_enough_minutes_by_default(client: TestClient) -> None:
    body = client.get("/v1/seasons/2026/players").json()

    assert body["total"] == 4 and sorted(ids(client.get("/v1/seasons/2026/players"))) == STARTERS
    assert body["filters"]["min_minutes"] == 450 and body["filters"]["values"] == "totales"
    first = next(row for row in body["rows"] if row["player_id"] == 11)
    assert first["name"] == "Jugador 11" and first["role"] == "F" and first["minutes"] == 540 and first["matches"] == 6
    assert first["team"]["name"] == "Alfa" and first["team"]["crest"] == "/assets/teams/1.png" and first["photo"] == "/assets/players/11.png"
    assert client.get("/v1/seasons/2026/players", params={"min_minutes": 0}).json()["total"] == 8


def test_totals_and_per_90_values_and_unrecorded_stats_stay_null(client: TestClient) -> None:
    totals = {row["player_id"]: row for row in client.get("/v1/seasons/2026/players").json()["rows"]}
    per90 = {row["player_id"]: row for row in client.get("/v1/seasons/2026/players", params={"values": "por90"}).json()["rows"]}

    assert totals[41]["key_passes"] == 24 and totals[11]["key_passes"] == 6  # 4 pases clave por partido durante 6 partidos
    assert per90[41]["key_passes"] == pytest.approx(4.0) and per90[11]["key_passes"] == pytest.approx(1.0)
    assert totals[11]["pass_pct"] == pytest.approx(77.5) == per90[11]["pass_pct"]  # el porcentaje no cambia con «valores»
    assert totals[11]["tackles"] is None and per90[11]["tackles"] is None  # la fuente no trae entradas: dato ausente, no 0
    unavailable = client.get("/v1/seasons/2026/players").json()["unavailable"]
    assert "tackles" in unavailable and "saves" in unavailable and "goals" not in unavailable


def test_the_index_sorts_filters_searches_and_pages(client: TestClient) -> None:
    def get(**params):
        return client.get("/v1/seasons/2026/players", params={"min_minutes": 0, **params})

    assert ids(get(sort="key_passes", order="desc"))[:4] == [41, 31, 21, 11]
    assert ids(get(sort="key_passes", order="asc"))[-4:] == [11, 21, 31, 41]
    assert sorted(ids(get(team_id=1))) == [11, 12]
    assert sorted(ids(get(q="jugador 4"))) == [41, 42] and ids(get(q="J41")) == [41]  # nombre completo o abreviado, sin distinguir mayúsculas
    assert sorted(ids(get(age_min=25))) == STARTERS and sorted(ids(get(age_max=25))) == [12, 22, 32, 42]  # titulares de 25,5 años, suplentes de 24,5
    assert sorted(ids(get(role="F"))) == sorted(STARTERS + [12, 22, 32, 42]) and ids(get(role="G")) == []
    assert sorted(ids(get(ids="11,21"))) == [11, 21]
    page = get(sort="key_passes", limit=2, offset=2).json()
    assert page["total"] == 8 and len(page["rows"]) == 2 and page["limit"] == 2 and page["offset"] == 2
    assert ids(get(sort="name", order="asc"))[0] == 11


def test_a_search_ignores_accents_and_case(client: TestClient) -> None:
    from gronestats.api.queries import _fold

    assert _fold("Álvaro Peña") == "alvaro pena" and _fold("ÑUÑEZ") == "nunez"
    for text in ("Júgador 11", "JUGADÓR 11"):  # los nombres de la prueba no llevan tilde: buscar con ella también los encuentra
        assert ids(client.get("/v1/seasons/2026/players", params={"min_minutes": 0, "q": text})) == [11]


def test_the_index_rejects_bad_options_and_unknown_seasons(client: TestClient) -> None:
    for params in ({"sort": "magia"}, {"role": "X"}, {"values": "mucho"}, {"ids": "a,b"}, {"ids": ",".join(str(n) for n in range(51))}, {"limit": 0}, {"limit": 1000}, {"min_minutes": -1}, {"age_min": 3}):
        assert client.get("/v1/seasons/2026/players", params=params).status_code == 422, params
    assert client.get("/v1/seasons/1999/players").status_code == 404


def test_leaders_are_the_top_of_each_television_list(client: TestClient) -> None:
    body = client.get("/v1/seasons/2026/player-leaders", params={"limit": 2}).json()
    lists = {item["key"]: item for item in body["categories"]}

    assert list(lists) == ["goals", "assists", "goal_actions", "xg", "shots_on_target", "key_passes", "rating", "tackles", "clearances", "saves", "clean_sheets"]
    assert {key for key, item in lists.items() if item["group"] == "defensa"} == {"tackles", "clearances", "saves", "clean_sheets"}  # el resto es de ataque y juego
    assert all(lists[key]["rows"] == [] for key in ("tackles", "clearances", "clean_sheets"))  # la prueba no trae entradas ni despejes, ni tiene arqueros: listas vacías, no ceros
    assert lists["clean_sheets"]["role"] == "G" and lists["tackles"]["role"] is None
    assert [(row["player_id"], row["value"]) for row in lists["key_passes"]["rows"]] == [(41, 24), (31, 15)]
    assert [row["player_id"] for row in lists["xg"]["rows"]] == [11, 41] and lists["xg"]["rows"][0]["value"] == pytest.approx(2.4)  # empate a 2,4: gana el nombre
    assert lists["saves"]["rows"] == [] and lists["saves"]["role"] == "G"  # nadie tiene atajadas registradas: lista vacía, no ceros
    assert lists["rating"]["rows"] == [] and lists["rating"]["min_minutes"] == 900  # ningún titular llega a los 900 minutos
    assert lists["goals"]["rows"] == sorted(lists["goals"]["rows"], key=lambda row: -row["value"]) and all(row["value"] > 0 for row in lists["goals"]["rows"])
    assert lists["key_passes"]["rows"][0]["team"]["name"] == "Delta"
    assert client.get("/v1/seasons/2026/player-leaders", params={"limit": 0}).status_code == 422
    assert client.get("/v1/seasons/1999/player-leaders").status_code == 404


def test_scouting_gives_per_90_values_with_their_percentile_and_the_similar_players(client: TestClient) -> None:
    body = client.get("/v1/players/41/scouting", params={"season": 2026}).json()
    metrics = {metric["key"]: metric for group in body["groups"] for metric in group["metrics"]}

    assert body["available"] and body["role"] == "F" and body["role_label"] == "Delantero" and body["eligible"] and body["minutes"] == 540
    assert body["min_minutes"] == 450 and body["team"]["name"] == "Delta" and body["seasons"] == [2026, 2025]
    assert metrics["key_passes_p90"]["value"] == pytest.approx(4.0) and metrics["key_passes_p90"]["percentile"] == 87.5 and metrics["key_passes_p90"]["pool"] == 4
    assert metrics["key_passes_p90"]["unit"] == "por 90" and not metrics["key_passes_p90"]["lower_is_better"]
    assert "tackles_p90" not in metrics and "xa_p90" not in metrics  # sin dato en origen: la métrica no aparece
    assert [group["group"] for group in body["groups"]][0] == "Ataque"
    assert [item["rank"] for item in body["similar"]] == [1, 2, 3] and 41 not in [item["player_id"] for item in body["similar"]]
    assert {item["player_id"] for item in body["similar"]} == {11, 21, 31} and body["similar"][0]["team"]["name"] and body["similar"][0]["similarity"] <= 100


def test_scouting_of_a_player_below_the_minutes_threshold_shows_values_without_percentiles(client: TestClient) -> None:
    body = client.get("/v1/players/42/scouting", params={"season": 2026}).json()
    metrics = [metric for group in body["groups"] for metric in group["metrics"]]

    assert body["available"] and body["eligible"] is False and body["minutes"] == 120
    assert metrics and all(metric["percentile"] is None and metric["pool"] is None for metric in metrics)
    assert body["similar"] == []  # los parecidos se buscan solo entre jugadores con minutos suficientes


def test_scouting_uses_the_latest_season_by_default_and_reports_missing_seasons(client: TestClient) -> None:
    latest = client.get("/v1/players/11/scouting").json()
    assert latest["season"] == 2026 and latest["available"]
    missing = client.get("/v1/players/11/scouting", params={"season": 2020}).json()
    assert missing["available"] is False and missing["missing_reason"] == "no_data_for_season" and missing["groups"] == []
    assert client.get("/v1/players/999999/scouting").status_code == 404
    assert client.get("/v1/players/11/scouting", params={"season": "x"}).status_code == 422


def _expected_clean_sheets(season: int, team: int) -> tuple[int, int]:
    """Partidos jugados y vallas invictas del equipo en las entradas sintéticas (sin el aplazado ni el anulado)."""
    rows = [row for row in _match_rows(season) if row["home_score"] is not None and row["status"] != "annulled" and team in (row["home_id"], row["away_id"])]
    conceded = [row["away_score"] if row["home_id"] == team else row["home_score"] for row in rows]
    return len(rows), sum(value == 0 for value in conceded)


def test_clean_sheets_count_the_matches_where_the_team_conceded_nothing_with_him_on_the_pitch(client: TestClient) -> None:
    body = client.get("/v1/players/11/clean-sheets", params={"season": 2026}).json()
    played, clean = _expected_clean_sheets(2026, 1)

    assert played == 6 and 0 < clean < played  # la prueba tiene los dos casos
    assert body["min_minutes"] == 60 and body["role"] == "F" and body["missing_reason"] is None
    assert body["summary"]["with"]["matches"] == played and body["summary"]["with"]["clean_sheets"] == clean
    assert body["summary"]["with"]["share"] == pytest.approx(clean / played)
    assert body["summary"]["without"]["matches"] == 0 and body["summary"]["without"]["share"] is None and body["summary"]["partial"] == 0  # jugó todos: no hay «sin él»
    assert len(body["games"]) == played and all(game["stint"] == "with" and game["minutes"] == 90 for game in body["games"])
    assert [game["date"] for game in body["games"]] == sorted((game["date"] for game in body["games"]), reverse=True)
    assert sum(game["clean_sheet"] for game in body["games"]) == clean and all(game["clean_sheet"] == (game["goals_against"] == 0) for game in body["games"])
    assert body["games"][0]["rival"] in {"Beta", "Gama", "Delta"}


def test_a_substitute_below_the_minimum_has_partial_games_and_no_clean_sheets(client: TestClient) -> None:
    body = client.get("/v1/players/12/clean-sheets", params={"season": 2026}).json()

    assert body["summary"]["with"] == {"matches": 0, "clean_sheets": 0, "goals_against": 0, "share": None, "goals_against_per_match": None}
    assert body["summary"]["partial"] == 6 and all(game["stint"] == "partial" and game["minutes"] == 20 for game in body["games"])


def test_clean_sheets_by_season_and_for_the_whole_career(client: TestClient) -> None:
    career = client.get("/v1/players/11/clean-sheets").json()
    only = client.get("/v1/players/11/clean-sheets", params={"season": 2025}).json()

    assert [item["season"] for item in career["seasons"]] == [2026, 2025]  # la más reciente primero
    assert career["summary"]["with"]["matches"] == sum(item["with"]["matches"] for item in career["seasons"])
    assert career["summary"]["with"]["clean_sheets"] == sum(item["with"]["clean_sheets"] for item in career["seasons"])
    assert only["summary"]["with"]["matches"] == _expected_clean_sheets(2025, 1)[0] == 5  # el anulado de 2025 no cuenta
    assert {game["season"] for game in only["games"]} == {2025} and [item["season"] for item in only["seasons"]] == [2026, 2025]


def test_clean_sheets_report_unknown_seasons_and_players(client: TestClient) -> None:
    body = client.get("/v1/players/11/clean-sheets", params={"season": 1999}).json()

    assert body["summary"] is None and body["games"] == [] and body["missing_reason"] == "no_data_for_season"
    assert client.get("/v1/players/999999/clean-sheets").status_code == 404


def test_scouting_gives_the_rank_of_the_player_in_his_group_and_the_mean_of_that_group(client: TestClient) -> None:
    metrics = {metric["key"]: metric for group in client.get("/v1/players/41/scouting", params={"season": 2026}).json()["groups"] for metric in group["metrics"]}
    cell = metrics["key_passes_p90"]
    assert cell["percentile"] == 87.5 and cell["pool"] == 4 and cell["rank"] == 1  # el mejor de 4
    assert cell["pool_mean"] is not None and cell["pool_mean"] < cell["value"]  # el mejor está por encima de la media del grupo


def test_scouting_of_a_player_below_the_threshold_has_no_rank_nor_group_mean(client: TestClient) -> None:
    metrics = [metric for group in client.get("/v1/players/42/scouting", params={"season": 2026}).json()["groups"] for metric in group["metrics"]]
    assert metrics and all(metric["rank"] is None and metric["pool_mean"] is None for metric in metrics)
