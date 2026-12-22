"""Las listas partido a partido con lo JUGADO en cancha y su ``result_override``, sobre los releases reales (``gronestats/data/.../web/current``).

Los releases no están versionados (``.gitignore``): sin ellos, o con uno anterior a las columnas ``field_*``/``official_*``, las pruebas se omiten. El release de competiciones puede ser
un borrador: la API lo sirve aquí porque la prueba declara ``GRONESTATS_COMPETITIONS_ALLOW_DRAFT=1`` solo para este cliente.

Los 10 resultados en mesa de Liga 2 y 3 y el único de Liga 1 (Ayacucho 1-0 Comerciantes Unidos, adjudicado 0-3) vienen de ``docs/recursos-dashboard/datos-de-apoyo/partidos_motivos.csv``.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from gronestats.analysis import altitude as elevation
from gronestats.api.app import create_app
from gronestats.api.competitions_store import check_release

ROOT = Path(__file__).resolve().parents[1]
LIGA1_WEB = ROOT / "gronestats" / "data" / "Liga 1 Peru" / "web"
COMPETITIONS_WEB = ROOT / "gronestats" / "data" / "competiciones" / "web"
SCORES = ("field_home_score", "field_away_score", "official_home_score", "official_away_score")


def _has_columns(path: Path) -> bool:
    return (path / "matches.parquet").exists() and set(SCORES) <= set(pd.read_parquet(path / "matches.parquet").columns)


LIGA1_OK = _has_columns(LIGA1_WEB / "current")
COMPETITIONS_OK = _has_columns(COMPETITIONS_WEB / "current") and not check_release(COMPETITIONS_WEB / "current")
needs_liga1 = pytest.mark.skipif(not LIGA1_OK, reason="no hay release de Liga 1 con field_*/official_* en este árbol")
needs_competitions = pytest.mark.skipif(not COMPETITIONS_OK, reason="no hay release de competiciones con field_*/official_* y compatible con el esquema actual en este árbol")

CLAUSURA_MATCH = 14935675                                    # Ayacucho FC 1-0 Comerciantes Unidos, adjudicado 0-3
AYACUCHO, COMERCIANTES = 33894, 213609
HUANCAYO_B = "2026-04-19-sport-huancayo-b-alianza-universidad"
HUARAL = "2025-04-27-union-huaral-centro-social-pariacoto"   # walkover: guardado 3-0 (oficial), cancha 3-2


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    patch = pytest.MonkeyPatch()
    patch.setenv("GRONESTATS_COMPETITIONS_ALLOW_DRAFT", "1")
    try:
        yield TestClient(create_app(bundle_dir=LIGA1_WEB, competitions_dir=COMPETITIONS_WEB, images_dir=tmp_path_factory.mktemp("images")))
    finally:
        patch.undo()


@pytest.fixture(scope="module")
def stored() -> pd.DataFrame:
    return pd.read_parquet(COMPETITIONS_WEB / "current" / "matches.parquet")


def _override(row: pd.Series) -> dict:
    return {"field": {"home": int(row["field_home_score"]), "away": int(row["field_away_score"])}, "official": {"home": int(row["official_home_score"]), "away": int(row["official_away_score"])}}


def _list(client: TestClient, liga: str, season: int, club: str) -> dict[str, dict]:
    body = client.get(f"/v1/competiciones/{liga}/{season}/partidos", params={"club": club, "limit": 100}).json()
    assert body["total"] <= 100
    return {row["slug"]: row for row in body["rows"]}


def _club_row(client: TestClient, liga: str, season: int, club: str, slug: str) -> dict:
    return next(row for row in client.get(f"/v1/competiciones/{liga}/{season}/clubes/{club}").json()["matches"] if row["slug"] == slug)


@needs_competitions
def test_liga_2_sport_huancayo_b_alianza_universidad_muestra_1_1_con_override_y_la_vuelta_no_lo_lleva(client: TestClient, stored: pd.DataFrame) -> None:
    rows = _list(client, "liga-2", 2026, "sport-huancayo-b")
    played = rows[HUANCAYO_B]
    assert (played["home_score"], played["away_score"]) == (1, 1)
    assert played["result_override"] == {"field": {"home": 1, "away": 1}, "official": {"home": 0, "away": 3}}
    return_leg = rows["2026-07-31-alianza-universidad-sport-huancayo-b"]
    assert return_leg["result_override"] is None
    row = stored.set_index("slug").loc[return_leg["slug"]]
    assert (return_leg["home_score"], return_leg["away_score"]) == (int(row["home_score"]), int(row["away_score"]))
    for club in ("sport-huancayo-b", "alianza-universidad"):
        game = _club_row(client, "liga-2", 2026, club, HUANCAYO_B)
        assert (game["gf"], game["gc"], game["result"]) == (1, 1, "E"), club                                    # no el 0-3 oficial: P para el que perdió en mesa
        assert game["result_override"] == played["result_override"], club
    assert _club_row(client, "liga-2", 2026, "alianza-universidad", "2026-07-31-alianza-universidad-sport-huancayo-b")["result_override"] is None


@needs_competitions
def test_liga_3_union_huaral_centro_social_pariacoto_muestra_3_2_jugado_con_override_3_0_oficial(client: TestClient) -> None:
    row = _list(client, "liga-3", 2025, "union-huaral")[HUARAL]
    assert (row["home_score"], row["away_score"], row["walkover"]) == (3, 2, True)                              # el guardado es el 3-0 del walkover
    assert row["result_override"] == {"field": {"home": 3, "away": 2}, "official": {"home": 3, "away": 0}}
    home, away = _club_row(client, "liga-3", 2025, "union-huaral", HUARAL), _club_row(client, "liga-3", 2025, "centro-social-pariacoto", HUARAL)
    assert (home["condition"], home["gf"], home["gc"], home["result"]) == ("local", 3, 2, "G")
    assert (away["condition"], away["gf"], away["gc"], away["result"]) == ("visita", 2, 3, "P")                 # la visita ve el 3-2 como 2-3
    assert home["result_override"] == away["result_override"] == row["result_override"]


@needs_competitions
def test_el_balance_del_club_y_las_tablas_de_liga_2_y_3_siguen_con_el_marcador_guardado(client: TestClient, stored: pd.DataFrame) -> None:
    """Union Huaral: las filas dicen 3-2, pero su balance sigue contando el 3-0 oficial del walkover (lo que cuenta la tabla)."""
    season = stored[(stored["liga"] == "liga-3") & (stored["season"] == 2025) & stored["home_score"].notna() & stored["away_score"].notna()]
    for club in ("union-huaral", "centro-social-pariacoto"):
        mine = season[(season["home_key"] == club) | (season["away_key"] == club)]
        is_home = mine["home_key"] == club
        gf, gc = mine["home_score"].where(is_home, mine["away_score"]), mine["away_score"].where(is_home, mine["home_score"])
        wins, draws = int((gf > gc).sum()), int((gf == gc).sum())
        expected = {"pj": len(mine), "g": wins, "e": draws, "p": len(mine) - wins - draws, "gf": int(gf.sum()), "gc": int(gc.sum()), "pts": 3 * wins + draws}
        assert client.get(f"/v1/competiciones/liga-3/2025/clubes/{club}").json()["record"] == expected, club
    table = pd.read_parquet(COMPETITIONS_WEB / "current" / "standings.parquet")
    for liga, year in (("liga-2", 2026), ("liga-3", 2025)):
        served = [(group["group"], row["club"]["key"], row["pj"], row["pg"], row["pe"], row["pp"], row["gf"], row["gc"], row["pts"])
                  for phase in client.get(f"/v1/competiciones/{liga}/{year}").json()["phases"] for group in phase["groups"] for row in group.get("table", [])]
        mine = table[(table["liga"] == liga) & (table["season"] == year)]
        assert served and sorted(served) == sorted((r.group_key, r.club_key, r.pj, r.pg, r.pe, r.pp, r.gf, r.gc, r.pts) for r in mine.itertuples()), liga


@needs_competitions
def test_los_10_resultados_en_mesa_de_liga_2_y_3_muestran_la_cancha_en_la_lista_y_en_las_dos_paginas_de_club(client: TestClient, stored: pd.DataFrame) -> None:
    mesa = stored[stored["official_home_score"].notna()]
    assert len(mesa) >= 10   # los 10 de 2026-12-20; una resolución nueva se suma y no rompe la prueba
    for _, match in mesa.iterrows():
        slug, liga, season = match["slug"], match["liga"], int(match["season"])
        field = (int(match["field_home_score"]), int(match["field_away_score"]))
        row = _list(client, liga, season, match["home_key"])[slug]
        assert (row["home_score"], row["away_score"]) == field and row["result_override"] == _override(match), slug
        for club, (gf, gc) in ((match["home_key"], field), (match["away_key"], field[::-1])):
            game = _club_row(client, liga, season, club, slug)
            assert (game["gf"], game["gc"], game["result"]) == (gf, gc, "G" if gf > gc else "E" if gf == gc else "P") and game["result_override"] == _override(match), (slug, club)


@needs_liga1
def test_liga_1_ayacucho_comerciantes_unidos_muestra_1_0_jugado_en_la_tira_y_en_el_catalogo(client: TestClient) -> None:
    expected_override = {"field": {"home": 1, "away": 0}, "official": {"home": 0, "away": 3}}
    ayacucho = next(g for games in client.get(f"/v1/teams/{AYACUCHO}/seasons/2025/matches").json()["tournaments"].values() for g in games if g["match_id"] == CLAUSURA_MATCH)
    comerciantes = next(g for games in client.get(f"/v1/teams/{COMERCIANTES}/seasons/2025/matches").json()["tournaments"].values() for g in games if g["match_id"] == CLAUSURA_MATCH)
    assert (ayacucho["is_home"], ayacucho["goals_for"], ayacucho["goals_against"], ayacucho["result"]) == (True, 1, 0, "G")                    # el oficial 0-3 sería P
    assert (comerciantes["is_home"], comerciantes["goals_for"], comerciantes["goals_against"], comerciantes["result"]) == (False, 0, 1, "P")   # el oficial sería G
    assert ayacucho["result_override"] == comerciantes["result_override"] == expected_override and ayacucho["status"] == "awarded"
    for team, result in ((AYACUCHO, "G"), (COMERCIANTES, "P")):
        body = client.get("/v1/seasons/2025/matches", params={"team_id": team, "tournament": "Clausura", "limit": 100}).json()
        row = next(item for item in body["rows"] if item["match_id"] == CLAUSURA_MATCH)
        assert (row["home_score"], row["away_score"], row["result"], row["result_override"]) == (1, 0, result, expected_override)
        assert all(item["result_override"] is None for item in body["rows"] if item["match_id"] != CLAUSURA_MATCH)


@needs_liga1
def test_liga_1_la_tabla_y_los_totales_de_la_tira_siguen_con_el_0_3_oficial(client: TestClient) -> None:
    standings = client.get("/v1/seasons/2025/standings", params={"tournament": "Clausura"}).json()["rows"]
    for team in (AYACUCHO, COMERCIANTES):
        table = next(row for row in standings if row["team_id"] == team)
        summary = client.get("/v1/seasons/2025/matches", params={"team_id": team, "tournament": "Clausura", "state": "played", "limit": 100}).json()["summary"]["team"]
        assert (summary["wins"], summary["draws"], summary["losses"], summary["goals_for"], summary["goals_against"]) == (table["pg"], table["pe"], table["pp"], table["gf"], table["gc"]), team
    page = client.get(f"/v1/teams/{AYACUCHO}/seasons/2025/matches").json()
    shown = [g for g in page["tournaments"]["Clausura"] if elevation.band(g["altitude_m"]) == "altura" and g["result"] is not None]
    split = page["altitude"]["tournaments"]["Clausura"]["altura"]
    game = next(g for g in shown if g["match_id"] == CLAUSURA_MATCH)
    assert (game["goals_for"], game["goals_against"]) == (1, 0)
    # la suma de las filas que se muestran (1-0 jugado) difiere del récord por altitud (0-3 oficial) exactamente en ese partido
    assert split["goals_against"] - sum(g["goals_against"] for g in shown) == 3 and split["goals_for"] - sum(g["goals_for"] for g in shown) == -1
    assert split["wins"] - sum(g["result"] == "G" for g in shown) == -1 and split["losses"] - sum(g["result"] == "P" for g in shown) == 1
