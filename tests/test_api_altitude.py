"""Ranking de altura de la API, sobre las entradas sintéticas con sedes propias.

Beta (equipo 2) es el único club de altura: su estadio está a 3.300 m y los demás, a 100 m. Cada pareja de un torneo es (local, visita): 1-2 y 3-4 en la fecha 1, 1-3 y 2-4 en la 2,
1-4 y 2-3 en la 3. Así Beta juega en el llano una vez por torneo (de visita en Alfa) y Gama visita la altura una vez (en Beta, en la fecha 3, que en el Clausura es el partido aplazado).
Delta nunca es local: no tiene sede habitual.
"""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from gronestats.analysis import altitude
from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.web_inputs import SEASONS, make_web_inputs


def _world(root, venue_altitudes: dict[str, float | None]):
    inputs = make_web_inputs(root / "inputs")
    table = inputs.analytics_dir / "altitud_estadios_medida.csv"
    venues = pd.read_csv(table, encoding="utf-8-sig")
    venues["altitud_msnm"] = venues["estadio"].map(venue_altitudes)
    venues.to_csv(table, index=False, encoding="utf-8-sig")
    out = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    return {"client": TestClient(create_app(bundle_dir=out, images_dir=images)), "matches": pd.read_parquet(out / "current" / "matches.parquet")}


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    return _world(tmp_path_factory.mktemp("api_altitude"), {"Estadio Alfa": 100, "Estadio Beta": 3300, "Estadio Gama": 100, "Estadio Delta": 100})


@pytest.fixture(scope="module")
def holes(tmp_path_factory: pytest.TempPathFactory):
    """Gama sin altitud medida: sus partidos de local no son de llano ni de altura."""
    return _world(tmp_path_factory.mktemp("api_altitude_holes"), {"Estadio Alfa": 100, "Estadio Beta": 3300, "Estadio Gama": None, "Estadio Delta": 100})


def report(world, tournament: str = "Acumulada", season: int = 2026):
    return world["client"].get(f"/v1/seasons/{season}/altitude", params={"tournament": tournament})


def _record(matches: pd.DataFrame, team: int, rival_home: set[int], tournament: str | None = None) -> tuple[int, int, int]:
    """G-E-D que sale el equipo, de visita, en los partidos jugados de 2026 cuyo local está en ``rival_home``."""
    played = matches[(matches["season"] == 2026) & matches["home_score"].notna() & (matches["status"].fillna("") != "annulled") & (matches["away_id"] == team) & matches["home_id"].isin(rival_home)]
    if tournament:
        played = played[played["tournament"] == tournament]
    return int((played["away_score"] > played["home_score"]).sum()), int((played["away_score"] == played["home_score"]).sum()), int((played["away_score"] < played["home_score"]).sum())


def test_the_only_high_club_is_ranked_with_its_record_in_the_lowlands(world) -> None:
    body = report(world).json()
    (beta,) = body["high_clubs"]
    wins, draws, losses = _record(world["matches"], 2, {1})  # Beta de visita en Alfa, el único estadio de llano que visita

    assert body["season"] == 2026 and body["tournament"] == "Acumulada" and body["cuts"] == {"llano_max_m": 1500, "altura_min_m": 2000}
    assert beta["name"] == "Beta" and beta["base_altitude_m"] == 3300
    assert (beta["wins"], beta["draws"], beta["losses"], beta["played"]) == (wins, draws, losses, 2)
    assert beta["points"] == 3 * wins + draws and beta["pct"] == pytest.approx((3 * wins + draws) / 6)
    assert [match["rival"]["name"] for match in beta["matches"]] == ["Alfa", "Alfa"] and not any(match["home"] for match in beta["matches"])
    assert {match["altitude_m"] for match in beta["matches"]} == {100} and {match["estadio"] for match in beta["matches"]} == {"Estadio Alfa"}
    assert [match["result"] for match in beta["matches"]].count("G") == wins


def test_the_effect_compares_the_home_percentage_with_the_one_in_the_lowlands(world) -> None:
    (beta,) = report(world).json()["high_clubs"]
    matches = world["matches"]
    home = matches[(matches["season"] == 2026) & matches["home_score"].notna() & (matches["home_id"] == 2)]  # los dos en Beta, a 3.300 m
    expected = (3 * int((home["home_score"] > home["away_score"]).sum()) + int((home["home_score"] == home["away_score"]).sum())) / (3 * len(home))

    assert beta["home_played"] == len(home) and beta["home_pct"] == pytest.approx(expected)
    assert beta["effect"] == pytest.approx(expected - beta["pct"])


def test_low_clubs_are_those_of_the_lowlands_that_played_at_altitude(world) -> None:
    body = report(world, "Apertura").json()
    (gama,) = body["low_clubs"]

    assert gama["name"] == "Gama" and gama["base_altitude_m"] == 100 and gama["played"] == 1  # visitó Beta en la fecha 3 del Apertura
    assert gama["matches"][0]["rival"]["name"] == "Beta" and gama["matches"][0]["altitude_m"] == 3300 and gama["matches"][0]["round_number"] == 3
    assert [club["name"] for club in body["low_clubs"]] == ["Gama"]  # Alfa y Delta no visitan la altura (Delta no tiene sede habitual y Alfa siempre es local)


def test_the_postponed_match_does_not_count_and_the_tournaments_split_the_matches(world) -> None:
    assert report(world, "Clausura").json()["low_clubs"] == []  # Gama visitaba Beta en el partido aplazado
    apertura, clausura = (report(world, name).json()["high_clubs"][0] for name in ("Apertura", "Clausura"))

    assert apertura["played"] == 1 and clausura["played"] == 1
    assert (apertura["wins"], apertura["draws"], apertura["losses"]) == _record(world["matches"], 2, {1}, "Apertura")
    assert [match["tournament"] for match in report(world).json()["high_clubs"][0]["matches"]] == ["Apertura", "Clausura"]


def test_matches_without_the_venue_altitude_are_counted_apart_and_leave_that_club_without_a_usual_venue(holes) -> None:
    body = report(holes).json()

    assert body["unknown_matches"] == 2 and body["low_clubs"] == []  # los dos partidos de local de Gama (uno por torneo); sin sede habitual no es club de llano
    assert report(holes).json()["matches_considered"] == 11  # los 12 partidos menos el aplazado


def test_a_season_without_matches_is_404_and_bad_tournaments_are_422(world) -> None:
    assert world["client"].get("/v1/seasons/1999/altitude").status_code == 404
    assert world["client"].get("/v1/seasons/2026/altitude", params={"tournament": "Verano"}).status_code == 422


def test_the_report_uses_the_current_cuts(world, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(altitude, "ALTURA_MIN_M", 5000)  # nada llega a 5.000 m: ya no hay clubes de altura

    body = report(world).json()
    assert body["high_clubs"] == [] and body["cuts"]["altura_min_m"] == 5000
