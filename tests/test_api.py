from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import pandas as pd
from fastapi.testclient import TestClient

from gronestats.analysis import altitude
from gronestats.api import queries
from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from gronestats.web_bundle.schema import SCHEMA_VERSION
from tests.fixtures.web_inputs import PNG, SEASONS, make_web_inputs


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("api")
    inputs = make_web_inputs(root / "inputs")
    out = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    (images / "players" / "11.png").write_bytes(PNG)
    (images / "teams" / "1.png").write_bytes(PNG)
    return {"out": out, "images": images, "inputs": inputs, "root": root}


@pytest.fixture(scope="module")
def client(world) -> TestClient:
    return TestClient(create_app(bundle_dir=world["out"], images_dir=world["images"]))


def test_release_reports_the_version_and_the_seasons(client: TestClient) -> None:
    body = client.get("/v1/release").json()

    assert body["schema_version"] == SCHEMA_VERSION and body["release_id"]
    assert body["seasons"] == [2026, 2025]
    assert {"xg", "elo"} <= set(body["models"])


def test_seasons_list_their_tournaments_and_rounds(client: TestClient) -> None:
    body = client.get("/v1/seasons").json()
    season = next(item for item in body["seasons"] if item["season"] == 2026)

    assert season["tournaments"] == ["Apertura", "Clausura", "Acumulada"]
    assert season["rounds"] == {"Apertura": 3, "Clausura": 3}
    assert body["release_id"]


def test_standings_come_ordered_with_team_names_colors_and_crests(client: TestClient) -> None:
    body = client.get("/v1/seasons/2026/standings", params={"tournament": "Apertura"}).json()
    rows = body["rows"]

    assert [row["pos"] for row in rows] == [1, 2, 3, 4]
    assert body["round_number"] == 3 and body["rounds"] == 3
    assert {"name", "color", "level", "pts", "dg"} <= set(rows[0])
    crests = {row["team_id"]: row["crest"] for row in rows}
    assert crests[1] == "/assets/teams/1.png" and crests[2] is None  # solo hay escudo del equipo 1


def test_standings_after_an_earlier_round_and_error_cases(client: TestClient) -> None:
    first = client.get("/v1/seasons/2026/standings", params={"tournament": "Clausura", "round": 1}).json()

    assert max(row["pj"] for row in first["rows"]) == 1
    assert client.get("/v1/seasons/1999/standings").status_code == 404
    assert client.get("/v1/seasons/2026/standings", params={"tournament": "Verano"}).status_code == 422


def _current(world, name: str) -> pd.DataFrame:
    return pd.read_parquet(world["out"] / "current" / f"{name}.parquet")


def _forecast(world, match_id: int) -> pd.Series:
    return _current(world, "match_forecast").set_index("match_id").loc[match_id]


def test_team_strip_has_result_rival_altitude_formation_importance_and_probabilities(client: TestClient, world) -> None:
    body = client.get("/v1/teams/1/seasons/2026/matches").json()
    apertura = body["tournaments"]["Apertura"]
    first = apertura[0]

    assert body["team"]["name"] == "Alfa" and len(apertura) == 3 and len(body["tournaments"]["Clausura"]) == 3
    assert first["round_number"] == 1 and first["is_home"] is True
    assert first["rival"]["name"] == "Beta" and first["rival"]["level"] == "Competitivo"
    assert first["result"] in {"G", "E", "P"} and first["goals_for"] is not None
    assert first["formation"] == "4-3-3" and first["defenders_ok"] is True
    # la importancia la calcula el build con el estado justo antes del partido (2026-12-19): con 3 partidos por equipo nadie llega a 37 puntos
    assert first["importance"]["threshold_used"] == 40 and first["importance"]["band_name"] == "Fuera de alcance"
    assert (first["importance"]["points_before"], first["importance"]["matches_before"], first["importance"]["matches_remaining"], first["importance"]["lives"]) == (0, 0, 3, -11)
    assert type(first["importance"]["points_before"]) is int  # entero, como la columna publicada antes
    forecast = _forecast(world, first["match_id"])
    assert first["p_title_before"] == pytest.approx(forecast["p_title_home_before"]) and first["p_title_after"] == pytest.approx(forecast["p_title_home_after"])  # Alfa es local: lo previo de verdad, no lo posterior al partido anterior
    assert first["xg_for"] > 0 and first["xg_against"] > 0
    assert first["altitude_m"] == 100  # juega en su estadio
    away = apertura[1]
    assert away["is_home"] is True and apertura[2]["is_home"] is True  # Alfa es local en las tres fechas del calendario sintético
    assert apertura[2]["altitude_m"] == 100


def test_team_strip_splits_the_record_by_the_altitude_of_the_venue(client: TestClient, world, monkeypatch: pytest.MonkeyPatch) -> None:
    # sedes de prueba a 100, 200, 300 y 400 m: con estos cortes Alfa y Beta son llano y Gama es altura; Delta siempre es visitante y no tiene sede habitual
    monkeypatch.setattr(altitude, "LLANO_MAX_M", 250)
    monkeypatch.setattr(altitude, "ALTURA_MIN_M", 300)
    body = client.get("/v1/teams/4/seasons/2026/matches").json()
    summary = body["altitude"]

    def record(frame) -> tuple[int, int, int]:  # G-E-P de Delta, que siempre es visitante
        return int((frame["away_score"] > frame["home_score"]).sum()), int((frame["away_score"] == frame["home_score"]).sum()), int((frame["away_score"] < frame["home_score"]).sum())

    for tournament in ("Apertura", "Clausura", "Acumulada"):
        delta = _played(world, tournament).pipe(lambda frame: frame[frame["away_id"] == 4])
        for band, homes in (("llano", {1, 2}), ("altura", {3})):
            there = delta[delta["home_id"].isin(homes)]
            split = summary["tournaments"][tournament][band]
            assert (split["wins"], split["draws"], split["losses"]) == record(there) and split["played"] == len(there)
            assert split["points"] == 3 * split["wins"] + split["draws"] and split["goals_for"] == int(there["away_score"].sum()) and split["goals_against"] == int(there["home_score"].sum())
            assert split["pct"] == (pytest.approx(split["points"] / (3 * split["played"])) if split["played"] else None)
    assert summary["cuts"] == {"llano_max_m": 250, "altura_min_m": 300} and summary["base_band"] is None and summary["tournaments"]["Apertura"]["unknown"] == 0
    assert client.get("/v1/teams/1/seasons/2026/matches").json()["altitude"]["base_band"] == "llano"  # Alfa juega de local a 100 m


def test_team_strip_splits_the_record_by_rival_level_and_importance(client: TestClient) -> None:
    body = client.get("/v1/teams/1/seasons/2026/matches").json()  # rivales de Alfa: Beta (Competitivo), Gama (Promedio) y Delta (Descenso, por el CSV de niveles faltantes)
    contexts = body["contexts"]["tournaments"]

    assert set(contexts) == {"Apertura", "Clausura", "Acumulada"}
    for tournament in ("Apertura", "Clausura", "Acumulada"):
        games = [game for name, rows in body["tournaments"].items() for game in rows if (tournament == "Acumulada" or name == tournament) and game["result"] and game["status"] != "annulled"]
        levels = contexts[tournament]["rival_level"]
        assert [row["key"] for row in levels] == ["Candidato", "Competitivo", "Promedio", "Descenso"]  # de más a menos exigente, también los que no tienen partidos
        for row in levels:
            there = [game for game in games if game["rival"]["level"] == row["key"]]
            assert (row["played"], row["wins"], row["draws"], row["losses"]) == (len(there), *(sum(game["result"] == result for game in there) for result in "GEP"))
            assert row["goals_for"] == sum(game["goals_for"] for game in there) and row["goals_against"] == sum(game["goals_against"] for game in there)
            assert row["pct"] == (pytest.approx(row["points"] / (3 * row["played"])) if row["played"] else None)
        assert {row["key"]: row["played"] > 0 for row in levels} == {"Candidato": False, "Competitivo": True, "Promedio": True, "Descenso": True}  # Alfa no se enfrenta a sí mismo
        assert contexts[tournament]["unknown_level"] == 0 and sum(row["played"] for row in levels) == len(games)
        assert [(row["key"], row["played"]) for row in contexts[tournament]["importance"]] == [("Fuera de alcance", len(games))]  # con 3 partidos por equipo nadie llega a 37 puntos
        assert contexts[tournament]["unknown_importance"] == 0


def test_team_strip_flags_the_declared_formation_that_misses_the_defenders_and_keeps_postponed_matches(client: TestClient) -> None:
    beta = client.get("/v1/teams/2/seasons/2026/matches").json()["tournaments"]
    first = beta["Apertura"][0]
    postponed = next(match for match in beta["Clausura"] if match["status"] == "postponed")

    assert first["is_home"] is False and first["defenders_ok"] is False  # el visitante de ese partido tiene la formación marcada
    assert first["altitude_m"] == 100 and first["altitude_diff_m"] == 100 - 200  # juega a 100 m y su sede habitual está a 200 m
    assert postponed["result"] is None and postponed["goals_for"] is None
    assert postponed["importance"] is None  # sin partido jugado no hay importancia


def test_title_race_returns_one_series_per_team(client: TestClient, world) -> None:
    body = client.get("/v1/teams/1/seasons/2026/title-race", params={"tournament": "Apertura"}).json()

    assert body["tournament"] == "Apertura" and len(body["teams"]) == 4
    series = next(team for team in body["teams"] if team["team_id"] == 1)["series"]
    assert [point["k"] for point in series] == [0, 1, 2, 3]
    # El cálculo de p_title (antes estricto, después al terminar el bloque de hora, campeón en 1) se prueba en test_match_forecast.py. Aquí, lo que la API arma y se puede
    # comprobar sin la tabla: los puntos de la serie son los de los partidos del equipo en orden, y antes del primer partido las probabilidades suman 1.
    matches = _current(world, "matches").query("season == 2026 and tournament.str.contains('Apertura')", engine="python").sort_values(["date", "match_id"])
    earned, running = [0], 0
    for item in matches[(matches["home_id"] == 1) | (matches["away_id"] == 1)].itertuples():
        own, other = (item.home_score, item.away_score) if item.home_id == 1 else (item.away_score, item.home_score)
        running += 3 if own > other else 1 if own == other else 0
        earned.append(running)
    assert [point["points"] for point in series] == earned
    assert sum(next(point["p_title"] for point in team["series"] if point["k"] == 0) for team in body["teams"]) == pytest.approx(1.0)
    assert all(0.0 <= point["p_title"] <= 1.0 for point in series)


def test_team_players_are_ordered_by_minutes_and_carry_the_photo_url(client: TestClient) -> None:
    body = client.get("/v1/teams/1/seasons/2026/players").json()
    players = body["players"]

    assert [player["player_id"] for player in players] == [11, 12]
    assert players[0]["photo"] == "/assets/players/11.png" and players[1]["photo"] is None
    assert players[0]["minutes"] > players[1]["minutes"] and players[0]["xg"] > 0


def test_match_detail_has_both_teams_shots_and_players(client: TestClient) -> None:
    body = client.get("/v1/matches/2026010").json()

    assert body["match"]["home"]["team"]["name"] == "Alfa" and body["match"]["away"]["team"]["name"] == "Beta"
    assert body["match"]["home"]["formation"] == "4-3-3" and body["match"]["away"]["defenders_ok"] is False
    assert len(body["shots"]) == 4 and {"x", "y", "xg", "is_home", "player_name"} <= set(body["shots"][0])
    assert body["match"]["home"]["xg"] == pytest.approx(sum(shot["xg"] for shot in body["shots"] if shot["is_home"]))
    assert len(body["players"]) == 4
    assert client.get("/v1/matches/1").status_code == 404


def test_player_profile_totals_by_season_and_a_missing_season_is_null_not_zero(client: TestClient) -> None:
    body = client.get("/v1/players/11", params={"season": 2026}).json()

    assert body["player"]["name"] == "Jugador 11" and body["player"]["photo"] == "/assets/players/11.png"
    assert {item["season"] for item in body["seasons"]} == {2025, 2026}
    assert body["season_stats"]["season"] == 2026 and body["season_stats"]["matches"] > 0 and body["season_stats"]["minutes"] > 0
    empty = client.get("/v1/players/11", params={"season": 2024}).json()
    assert empty["season_stats"] is None and empty["missing_reason"] == "no_data_for_season"
    assert client.get("/v1/players/999").status_code == 404


def test_player_shots_and_heatmap_report_missing_data_instead_of_zeros(client: TestClient) -> None:
    shots = client.get("/v1/players/11/shots", params={"season": 2026}).json()
    heat = client.get("/v1/players/11/heatmap", params={"season": 2026}).json()
    no_shots = client.get("/v1/players/12/shots", params={"season": 2026}).json()
    no_heat = client.get("/v1/players/12/heatmap", params={"season": 2026}).json()

    assert shots["shots"] and {"x", "y", "xg", "is_goal", "match_id"} <= set(shots["shots"][0]) and shots["missing_reason"] is None
    assert heat["total"] == 10 and heat["cols"] == 20 and all(0 <= cell["ix"] < 20 and 0 <= cell["iy"] < 20 for cell in heat["cells"])
    assert no_shots["shots"] == [] and no_shots["missing_reason"] == "no_data"
    assert no_heat["total"] == 0 and no_heat["missing_reason"] == "no_data"


def test_status_exposes_coverage_known_gaps_models_and_the_release_log(client: TestClient) -> None:
    body = client.get("/v1/status").json()

    assert {"season", "kind", "expected", "present", "missing"} <= set(body["coverage"][0])
    kinds = [gap["kind"] for gap in body["known_gaps"]]
    assert kinds.count("venue") == 1 and set(kinds) == {"venue", "coach"}  # también los partidos sin entrenador cruzado quedan declarados
    assert {model["model"] for model in body["models"]} == {"xg", "elo"}
    assert body["release_log"] and body["stale"] is False and body["data_as_of"]


def test_images_are_served_and_unknown_files_are_404(client: TestClient) -> None:
    ok = client.get("/assets/players/11.png")

    assert ok.status_code == 200 and ok.content == PNG
    assert client.get("/assets/players/nope.png").status_code == 404


def test_reload_is_only_allowed_from_localhost(world) -> None:
    app = create_app(bundle_dir=world["out"], images_dir=world["images"])
    local = TestClient(app)
    remote = TestClient(app, client=("203.0.113.9", 50000))

    assert local.post("/internal/reload").json()["reloaded"] is True
    assert remote.post("/internal/reload").status_code == 403


def test_an_invalid_release_leaves_the_previous_one_serving(world) -> None:
    copy = world["root"] / "broken"
    shutil.copytree(world["out"], copy)
    app = create_app(bundle_dir=copy, images_dir=world["images"])
    client = TestClient(app)
    before = client.get("/v1/release").json()["release_id"]

    # un release nuevo al que le falta una tabla, y el puntero `current` apuntándolo
    good = next((copy / "releases").iterdir())
    bad = copy / "releases" / "bad"
    shutil.copytree(good, bad)
    (bad / "standings.parquet").unlink()
    manifest = json.loads((copy / "current" / "manifest.json").read_text(encoding="utf-8"))
    (copy / "current" / "manifest.json").write_text(json.dumps({**manifest, "release_id": "bad"}), encoding="utf-8")
    reloaded = client.post("/internal/reload")

    assert reloaded.status_code == 409 and "standings" in reloaded.json()["error"]
    assert client.get("/v1/release").json()["release_id"] == before
    assert client.get("/v1/seasons/2026/standings").status_code == 200  # sigue sirviendo el release anterior


def test_responses_carry_an_etag_per_release_and_answer_304_when_unchanged(client: TestClient) -> None:
    first = client.get("/v1/seasons")
    again = client.get("/v1/seasons", headers={"If-None-Match": first.headers["etag"]})

    assert first.headers["cache-control"].startswith("public") and first.headers["etag"].startswith('W/"')
    assert again.status_code == 304


def test_team_strip_carries_the_team_cards_and_none_when_the_match_has_no_team_stats(client: TestClient) -> None:
    apertura = client.get("/v1/teams/1/seasons/2026/matches").json()["tournaments"]["Apertura"]
    first, last = apertura[0], apertura[2]

    assert (first["yellow_for"], first["yellow_against"], first["red_for"], first["red_against"]) == (2, 1, 1, 0)  # Alfa local: 2 amarillas y 1 roja; Beta, 1 amarilla
    assert last["yellow_for"] is None and last["red_for"] is None  # sin estadísticas de equipo no hay ceros inventados


def test_status_classifies_the_gaps_and_lists_the_recoverable_ones(client: TestClient) -> None:
    body = client.get("/v1/status").json()
    momentum = next(row for row in body["coverage"] if row["season"] == 2025 and row["kind"] == "momentum")
    actionable = [row for row in body["actionable"] if row["season"] == 2025 and row["kind"] == "momentum"]

    assert (momentum["missing_from_source"], momentum["failed"], momentum["blocked"], momentum["pending"]) == (1, 1, 1, 2)
    assert actionable == [{"season": 2025, "kind": "momentum", "pending": 2, "failed": 1, "blocked": 1}]  # el 404 no es recuperable


def _played(world, tournament: str, season: int = 2026, up_to_round: int | None = None):
    import pandas as pd

    matches = pd.read_parquet(world["out"] / "current" / "matches.parquet")
    played = matches[(matches["season"] == season) & matches["home_score"].notna() & (matches["status"].fillna("") != "annulled")]
    if tournament != "Acumulada":
        played = played[played["tournament"] == tournament]
    if up_to_round is not None:
        played = played[played["round_number"] <= up_to_round]
    return played


def _by_team(response) -> dict[int, dict]:
    return {row["team_id"]: row for row in response.json()["rows"]}


def test_league_table_general_keeps_the_official_points_and_averages_the_team_stats(client: TestClient, world) -> None:
    body = client.get("/v1/seasons/2026/league-table", params={"tournament": "Apertura"}).json()
    official = {row["team_id"]: row for row in client.get("/v1/seasons/2026/standings", params={"tournament": "Apertura"}).json()["rows"]}
    rows = {row["team_id"]: row for row in body["rows"]}

    assert body["condition"] == "general" and body["values"] == "promedio" and body["round_number"] == 3
    assert [row["pos"] for row in body["rows"]] == [1, 2, 3, 4]
    assert all(rows[team]["pts"] == official[team]["pts"] and rows[team]["pos"] == official[team]["pos"] for team in rows)  # incluida la sanción del equipo 4
    assert rows[1]["eff"] == pytest.approx(rows[1]["pts"] / (3 * rows[1]["pj"]))
    # el equipo 1 fue local en los dos partidos con estadísticas de equipo: posesión 60, tiros 10 y córners 5 de media
    assert (rows[1]["possession"], rows[1]["shots"], rows[1]["corners"], rows[1]["n_stats"]) == (60, 10, 5, 2)
    assert (rows[3]["possession"], rows[3]["shots"]) == (50, 9)  # local con 60 y visita con 40; tiros 10 y 8
    assert rows[1]["gf"] == pytest.approx(official[1]["gf"] / official[1]["pj"])  # en promedio, los goles son por partido
    assert rows[1]["dg"] == official[1]["dg"]  # la diferencia de gol siempre es el total


def test_league_table_totals_sum_the_stats_but_keep_possession_as_an_average(client: TestClient) -> None:
    rows = _by_team(client.get("/v1/seasons/2026/league-table", params={"tournament": "Apertura", "values": "total"}))

    assert (rows[1]["shots"], rows[1]["corners"], rows[1]["saves"]) == (20, 10, 6)  # dos partidos con estadísticas
    assert rows[1]["possession"] == 60  # sumar porcentajes no tiene sentido
    assert rows[1]["gf"] == int(rows[1]["gf"])  # goles totales como entero


def test_league_table_by_condition_counts_only_home_or_away_matches_without_sanctions(client: TestClient, world) -> None:
    local = client.get("/v1/seasons/2026/league-table", params={"tournament": "Apertura", "condition": "local"}).json()
    visita = _by_team(client.get("/v1/seasons/2026/league-table", params={"tournament": "Apertura", "condition": "visita"}))
    played = _played(world, "Apertura")
    home_games = played.groupby("home_id").size().to_dict()
    away_games = played.groupby("away_id").size().to_dict()
    rows = {row["team_id"]: row for row in local["rows"]}

    assert {team: row["pj"] for team, row in rows.items()} == home_games  # el equipo 4 nunca juega de local: no aparece
    assert {team: row["pj"] for team, row in visita.items()} == away_games
    assert 4 not in rows and "sin sanciones" in local["note"].lower()
    assert [row["pos"] for row in local["rows"]] == list(range(1, len(local["rows"]) + 1))


def _games_by_team(frame) -> dict[int, int]:
    counts = frame.groupby("home_id").size().add(frame.groupby("away_id").size(), fill_value=0)
    return {int(team): int(count) for team, count in counts.items()}


def test_league_table_by_altitude_counts_only_the_matches_of_that_band_without_sanctions(client: TestClient, world, monkeypatch: pytest.MonkeyPatch) -> None:
    # sedes de prueba a 100, 200, 300 y 400 m: con estos cortes Alfa y Beta son llano y Gama es altura (Delta nunca es local)
    monkeypatch.setattr(altitude, "LLANO_MAX_M", 250)
    monkeypatch.setattr(altitude, "ALTURA_MIN_M", 300)
    played = _played(world, "Apertura")
    for band, homes in (("llano", {1, 2}), ("altura", {3, 4})):
        body = client.get("/v1/seasons/2026/league-table", params={"tournament": "Apertura", "altitude": band}).json()
        expected = played[played["home_id"].isin(homes)]

        assert {row["team_id"]: row["pj"] for row in body["rows"]} == _games_by_team(expected)
        assert body["altitude"] == band and "sin sanciones" in body["note"].lower() and "sedes de" in body["note"]
        assert [row["pos"] for row in body["rows"]] == list(range(1, len(body["rows"]) + 1))
    assert "menos de 250 m" in client.get("/v1/seasons/2026/league-table", params={"tournament": "Apertura", "altitude": "llano"}).json()["note"]  # el texto dice los cortes vigentes


def test_league_table_altitude_combines_with_condition_and_round_and_todas_is_the_official_table(client: TestClient, world, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(altitude, "LLANO_MAX_M", 250)
    monkeypatch.setattr(altitude, "ALTURA_MIN_M", 300)
    played = _played(world, "Apertura")
    away_in_llano = played[played["home_id"].isin({1, 2})]
    rows = _by_team(client.get("/v1/seasons/2026/league-table", params={"tournament": "Apertura", "altitude": "llano", "condition": "visita"}))
    first_round = _by_team(client.get("/v1/seasons/2026/league-table", params={"tournament": "Apertura", "altitude": "llano", "round": 1}))
    official = client.get("/v1/seasons/2026/league-table", params={"tournament": "Apertura", "altitude": "todas"}).json()

    assert {team: row["pj"] for team, row in rows.items()} == away_in_llano.groupby("away_id").size().to_dict()
    assert max(row["pj"] for row in first_round.values()) == 1
    assert official["note"] is None and official["altitude"] == "todas"  # sin filtro sigue la tabla oficial con sanciones


def test_the_league_note_says_which_venues_count_and_how_many_matches_without_altitude_were_left_out() -> None:
    assert queries._league_note("general", "todas", 0) is None
    assert queries._league_note("local", "todas", 0) == "Sin sanciones de puntos: se cuentan solo los partidos jugados de esa condición."
    assert queries._league_note("general", "altura", 0).endswith("Solo partidos en sedes de 2.000 m o más.")
    assert queries._league_note("general", "llano", 1).endswith("Solo partidos en sedes de menos de 1.500 m. 1 partido sin altitud de la sede no cuenta.")
    assert queries._league_note("visita", "llano", 2).endswith("2 partidos sin altitud de la sede no cuentan.")


def test_league_table_sorts_by_any_stat_but_keeps_the_position_by_points(client: TestClient) -> None:
    default = {row["team_id"]: row["pos"] for row in client.get("/v1/seasons/2026/league-table", params={"tournament": "Apertura"}).json()["rows"]}
    body = client.get("/v1/seasons/2026/league-table", params={"tournament": "Apertura", "sort": "shots"}).json()
    shots = [row["shots"] for row in body["rows"]]
    asc = client.get("/v1/seasons/2026/league-table", params={"tournament": "Apertura", "sort": "shots", "order": "asc"}).json()

    assert shots == sorted(shots, reverse=True) and body["sort"] == "shots"
    assert {row["team_id"]: row["pos"] for row in body["rows"]} == default  # ordenar por otra columna no cambia la posición por puntos
    assert [row["shots"] for row in asc["rows"]] == sorted(row["shots"] for row in asc["rows"])


def test_league_table_after_an_earlier_round_and_for_both_tournaments(client: TestClient, world) -> None:
    first = _by_team(client.get("/v1/seasons/2026/league-table", params={"tournament": "Apertura", "round": 1}))
    both = _by_team(client.get("/v1/seasons/2026/league-table", params={"tournament": "Acumulada"}))
    total_games = _played(world, "Acumulada").pipe(lambda frame: frame.groupby("home_id").size().add(frame.groupby("away_id").size(), fill_value=0)).to_dict()

    assert max(row["pj"] for row in first.values()) == 1
    assert {team: row["pj"] for team, row in both.items()} == {team: int(count) for team, count in total_games.items()}


def test_league_table_rejects_unknown_options_and_seasons(client: TestClient) -> None:
    assert client.get("/v1/seasons/2026/league-table", params={"condition": "neutral"}).status_code == 422
    assert client.get("/v1/seasons/2026/league-table", params={"sort": "magia"}).status_code == 422
    assert client.get("/v1/seasons/2026/league-table", params={"altitude": "cielo"}).status_code == 422
    assert client.get("/v1/seasons/1999/league-table").status_code == 404


def test_league_table_shots_against_are_what_the_rivals_shot_in_the_same_matches(client: TestClient) -> None:
    average = _by_team(client.get("/v1/seasons/2026/league-table", params={"tournament": "Apertura"}))
    total = _by_team(client.get("/v1/seasons/2026/league-table", params={"tournament": "Apertura", "values": "total"}))

    # los tres partidos con estadísticas: 1-2 (10 y 8 tiros), 3-4 (10 y 8) y 1-3 (10 y 8); cada equipo recibe los tiros de su rival
    assert [average[team]["shots_against"] for team in (1, 2, 3, 4)] == [8, 10, 9, 10]
    assert [total[team]["shots_against"] for team in (1, 2, 3, 4)] == [16, 10, 18, 10]
    assert all(isinstance(total[team]["shots_against"], int) for team in total)  # un conteo: entero cuando se piden los totales


def test_league_table_shots_against_can_be_sorted_and_follow_the_condition(client: TestClient) -> None:
    ordered = client.get("/v1/seasons/2026/league-table", params={"tournament": "Apertura", "sort": "shots_against", "order": "asc"})
    assert ordered.status_code == 200 and ordered.json()["rows"][0]["team_id"] == 1  # el que menos tiros recibe
    home = _by_team(client.get("/v1/seasons/2026/league-table", params={"tournament": "Apertura", "condition": "local"}))
    assert home[1]["shots_against"] == 8 and home[3]["shots_against"] == 8  # de local: el 1 recibe 8 y 8; el 3, solo los 8 del 4


# --- predicción previa por partido (match_forecast, 2026-12-19) ---

FORECAST_KEYS = {"p_home", "p_draw", "p_away", "p_title_home_before", "p_title_away_before", "p_title_home_after", "p_title_away_after", "as_of", "as_of_estimated", "model_version"}


def test_match_detail_carries_the_forecast_from_before_the_match(client: TestClient, world) -> None:
    match = client.get("/v1/matches/2026010").json()["match"]
    forecast, row = match["forecast"], _forecast(world, 2026010)

    assert set(forecast) == FORECAST_KEYS
    assert forecast["p_home"] + forecast["p_draw"] + forecast["p_away"] == pytest.approx(1.0, abs=1e-3)  # la API redondea a 4 decimales
    assert forecast["p_title_home_before"] == pytest.approx(row["p_title_home_before"], abs=1e-4) and forecast["p_title_away_after"] == pytest.approx(row["p_title_away_after"], abs=1e-4)
    assert forecast["as_of"].startswith(str(row["as_of"].date())) and forecast["as_of_estimated"] is False and forecast["model_version"] == row["model_version"]
    assert {"p_title_after", "importance"} <= set(match["home"])  # lo de antes sigue: el campo es aditivo


def test_an_annulled_match_has_no_forecast(client: TestClient, world) -> None:
    matches = _current(world, "matches")
    annulled = matches[matches["status"].fillna("") == "annulled"]
    assert not annulled.empty

    assert client.get(f"/v1/matches/{int(annulled['match_id'].iloc[0])}").json()["match"]["forecast"] is None
