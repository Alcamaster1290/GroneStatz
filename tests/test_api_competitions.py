"""API de competiciones (Liga 2 y Liga 3) sobre un bundle escrito a mano: `tests/fixtures/competitions_bundle.py`."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gronestats.api.app import create_app
from gronestats.api.competitions_store import CompetitionStore
from gronestats.api.store import ReleaseError
from gronestats.web_bundle.build import build_web_bundle
from gronestats.web_bundle.competitions_schema import COMPETITIONS_SCHEMA_VERSION
from gronestats.web_bundle.schema import SCHEMA_VERSION
from tests.fixtures.competitions_bundle import write_competitions_bundle
from tests.fixtures.web_inputs import PNG, SEASONS, make_web_inputs


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("api_competitions")
    inputs = make_web_inputs(root / "inputs")
    liga1 = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, liga1, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    (images / "teams" / "1.png").write_bytes(PNG)
    competitions = root / "competiciones"
    write_competitions_bundle(competitions)
    return {"root": root, "liga1": liga1, "images": images, "competitions": competitions}


@pytest.fixture(scope="module")
def client(world) -> TestClient:
    return TestClient(create_app(bundle_dir=world["liga1"], images_dir=world["images"], competitions_dir=world["competitions"]))


@pytest.fixture(scope="module")
def penalties(world) -> TestClient:
    """La API sobre el bundle con Liga 2 2023, que trae las series de la tanda de penales (`PENALTY_SERIES` y `PENALTY_ODD_SERIES`)."""
    folder = world["root"] / "competiciones_penales"
    write_competitions_bundle(folder, penalties=True)
    return TestClient(create_app(bundle_dir=world["liga1"], images_dir=world["images"], competitions_dir=folder))


@pytest.fixture(scope="module")
def bare(world) -> TestClient:
    """La API sin bundle de competiciones."""
    return TestClient(create_app(bundle_dir=world["liga1"], images_dir=world["images"], competitions_dir=world["root"] / "no-existe"))


def test_index_lists_the_leagues_and_seasons_newest_first(client: TestClient) -> None:
    body = client.get("/v1/competiciones").json()

    assert body["schema_version"] == COMPETITIONS_SCHEMA_VERSION and body["release_id"] and body["draft"] is False
    assert body["fuente"] == {"nombre": "DeChalaca", "url": "https://dechalaca.com"}
    assert [liga["liga"] for liga in body["ligas"]] == ["liga-2", "liga-3"]
    liga2 = body["ligas"][0]
    assert liga2["nombre"] == "Liga 2" and [season["season"] for season in liga2["temporadas"]] == [2025, 2024]
    season = liga2["temporadas"][0]
    assert (season["n_matches"], season["n_with_sheet"], season["n_expected"], season["n_clubs"]) == (15, 13, 22, 7)
    assert [phase["phase"] for phase in season["phases"]] == ["fase-regional", "fase-grupos", "definiciones"]
    assert season["phases"][0] == {"phase": "fase-regional", "name": "Fase regional"}


def test_without_a_bundle_the_competitions_are_404_and_liga_1_is_unchanged(bare: TestClient, client: TestClient) -> None:
    missing = bare.get("/v1/competiciones")

    assert missing.status_code == 404 and missing.json()["detail"] == "competiciones no disponibles"
    assert "etag" not in missing.headers
    assert bare.get("/v1/release").json()["schema_version"] == SCHEMA_VERSION
    assert bare.get("/v1/release").headers["etag"] == client.get("/v1/release").headers["etag"]   # el ETag de Liga 1 no depende de las competiciones


def test_each_bundle_has_its_own_etag_and_answers_304(client: TestClient, world) -> None:
    liga1 = client.get("/v1/release")
    comp = client.get("/v1/competiciones")
    again = client.get("/v1/competiciones", headers={"If-None-Match": comp.headers["etag"]})
    cross = client.get("/v1/competiciones", headers={"If-None-Match": liga1.headers["etag"]})

    assert comp.headers["etag"].startswith('W/"20260101_000000:') and not liga1.headers["etag"].startswith('W/"20260101_000000:')
    assert comp.headers["cache-control"].startswith("public")
    assert again.status_code == 304 and cross.status_code == 200


def test_publishing_a_new_competitions_release_does_not_change_the_liga_1_etag(world) -> None:
    root = world["root"] / "etag"
    write_competitions_bundle(root / "c", release_id="r1")
    app = create_app(bundle_dir=world["liga1"], images_dir=world["images"], competitions_dir=root / "c")
    client = TestClient(app)
    before = client.get("/v1/seasons").headers["etag"], client.get("/v1/competiciones").headers["etag"]
    write_competitions_bundle(root / "c", release_id="r2")
    assert client.post("/internal/reload").status_code == 200
    after = client.get("/v1/seasons").headers["etag"], client.get("/v1/competiciones").headers["etag"]

    assert after[0] == before[0] and after[1] != before[1] and after[1].startswith('W/"r2:')


def test_reload_reloads_both_and_a_failure_in_one_leaves_the_other_intact(world) -> None:
    root = world["root"] / "reload"
    shutil.copytree(world["liga1"], root / "liga1")
    write_competitions_bundle(root / "c", release_id="r1")
    client = TestClient(create_app(bundle_dir=root / "liga1", images_dir=world["images"], competitions_dir=root / "c"))
    liga1_before = client.get("/v1/release").json()["release_id"]

    ok = client.post("/internal/reload")
    assert ok.status_code == 200 and ok.json()["reloaded"] is True
    assert ok.json()["competiciones"] == {"reloaded": True, "release_id": "r1"}

    # un release nuevo de competiciones al que le falta una tabla: 409, y sigue r1; Liga 1 se recarga igual
    release = write_competitions_bundle(root / "c", release_id="r2")
    (release / "goals.parquet").unlink()
    (root / "c" / "current" / "manifest.json").write_text(json.dumps({**json.loads((release / "manifest.json").read_text(encoding="utf-8"))}), encoding="utf-8")
    broken = client.post("/internal/reload")

    assert broken.status_code == 409
    assert broken.json()["reloaded"] is True and broken.json()["release_id"] == liga1_before   # Liga 1 no se tocó
    assert broken.json()["competiciones"]["reloaded"] is False and "goals" in broken.json()["competiciones"]["error"]
    assert broken.json()["competiciones"]["release_id"] == "r1"
    assert client.get("/v1/competiciones").json()["release_id"] == "r1"


def test_an_invalid_liga_1_release_does_not_stop_the_competitions_reload(world) -> None:
    root = world["root"] / "reload_liga1"
    shutil.copytree(world["liga1"], root / "liga1")
    write_competitions_bundle(root / "c", release_id="r1")
    client = TestClient(create_app(bundle_dir=root / "liga1", images_dir=world["images"], competitions_dir=root / "c"))
    good = next((root / "liga1" / "releases").iterdir())
    bad = root / "liga1" / "releases" / "bad"
    shutil.copytree(good, bad)
    (bad / "standings.parquet").unlink()
    manifest = json.loads((root / "liga1" / "current" / "manifest.json").read_text(encoding="utf-8"))
    (root / "liga1" / "current" / "manifest.json").write_text(json.dumps({**manifest, "release_id": "bad"}), encoding="utf-8")
    write_competitions_bundle(root / "c", release_id="r2")
    broken = client.post("/internal/reload")

    assert broken.status_code == 409 and broken.json()["reloaded"] is False and "standings" in broken.json()["error"]
    assert broken.json()["competiciones"] == {"reloaded": True, "release_id": "r2"}


def test_an_invalid_competitions_release_keeps_the_previous_one(world) -> None:
    root = world["root"] / "invalid"
    write_competitions_bundle(root, release_id="good")
    store = CompetitionStore(root)
    write_competitions_bundle(root, release_id="old_schema", schema_version="2.0.0")

    with pytest.raises(ReleaseError, match="incompatible"):
        store.reload()
    assert store.release is not None and store.release.release_id == "good"


def test_a_draft_is_rejected_unless_allowed(world, monkeypatch: pytest.MonkeyPatch) -> None:
    root = world["root"] / "draft"
    write_competitions_bundle(root, release_id="borrador", draft=True)

    with pytest.raises(ReleaseError, match="borrador"):
        from gronestats.api.competitions_store import CompetitionRelease
        CompetitionRelease(root / "releases" / "borrador")
    monkeypatch.delenv("GRONESTATS_COMPETITIONS_ALLOW_DRAFT", raising=False)
    rejected = TestClient(create_app(bundle_dir=world["liga1"], images_dir=world["images"], competitions_dir=root))
    assert rejected.get("/v1/competiciones").status_code == 404
    assert rejected.get("/v1/release").status_code == 200   # Liga 1 arranca igual
    assert "borrador" in (rejected.app.state.competitions_store.error or "")

    monkeypatch.setenv("GRONESTATS_COMPETITIONS_ALLOW_DRAFT", "1")
    allowed = TestClient(create_app(bundle_dir=world["liga1"], images_dir=world["images"], competitions_dir=root))
    response = allowed.get("/v1/competiciones")
    assert response.status_code == 200 and response.json()["draft"] is True


def test_a_bundle_that_appears_after_startup_is_opened_by_reload(world) -> None:
    root = world["root"] / "late"
    client = TestClient(create_app(bundle_dir=world["liga1"], images_dir=world["images"], competitions_dir=root / "c"))
    assert client.get("/v1/competiciones").status_code == 404
    nothing = client.post("/internal/reload")
    assert nothing.status_code == 200 and nothing.json()["competiciones"] == {"reloaded": False, "release_id": None}

    write_competitions_bundle(root / "c", release_id="aparece")
    appeared = client.post("/internal/reload")

    assert appeared.json()["competiciones"] == {"reloaded": True, "release_id": "aparece"}
    assert client.get("/v1/competiciones").status_code == 200


def test_the_bundle_directory_comes_from_the_environment(world, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GRONESTATS_COMPETITIONS_BUNDLE", str(world["competitions"]))
    client = TestClient(create_app(bundle_dir=world["liga1"], images_dir=world["images"]))

    assert client.get("/v1/competiciones").status_code == 200


# ---------------------------------------------------------------- temporada


def _group(body: dict, phase: str, group: str) -> dict:
    return next(g for p in body["phases"] if p["phase"] == phase for g in p["groups"] if g["group"] == group)


def test_season_lists_the_phases_in_order_with_their_groups(client: TestClient) -> None:
    body = client.get("/v1/competiciones/liga-2/2025").json()

    assert body["name"] == "Liga 2 2025" and "no incluye sanciones" in body["note"]
    assert [(p["phase"], p["name"]) for p in body["phases"]] == [("fase-regional", "Fase regional"), ("fase-grupos", "Fase de grupos"), ("definiciones", "Play-offs")]
    assert [g["group"] for g in body["phases"][0]["groups"]] == ["grupo-1", "grupo-2"]


def test_a_table_group_carries_positions_adjustments_and_gap_counts(client: TestClient) -> None:
    body = client.get("/v1/competiciones/liga-2/2025").json()
    campeonato = _group(body, "fase-grupos", "campeonato-a")

    assert campeonato["kind"] == "tabla" and campeonato["legs"] == 1 and (campeonato["n_matches"], campeonato["n_expected"]) == (3, 3)
    rows = campeonato["table"]
    assert [r["club"]["name"] for r in rows] == ["Alfa FC", "Épsilon FC", "Beta FC"] and [r["pos"] for r in rows] == [1, 2, 3]
    assert (rows[0]["pj"], rows[0]["pg"], rows[0]["pe"], rows[0]["gf"], rows[0]["gc"], rows[0]["dg"], rows[0]["pts"]) == (2, 1, 1, 3, 2, 1, 6)
    assert rows[0]["adj_pts"] == 2 and rows[0]["adj_note"].startswith("bonificación")   # el +2 ya está dentro de pts (4 de partidos + 2)
    assert rows[2]["adj_pts"] == -2 and rows[2]["pts"] == -2
    assert rows[1]["adj_pts"] is None and rows[1]["adj_note"] is None
    assert rows[0]["club"]["color"].startswith("#")
    grupo1 = _group(body, "fase-regional", "grupo-1")
    assert grupo1["gaps"] == 7 and grupo1["n_expected"] == 12   # 6 parejas de Delta + la hoja que falta
    delta = grupo1["table"][-1]
    assert delta["club"]["name"] == "Delta FC" and delta["pj"] == 0   # el retirado aparece con ceros


def test_a_complete_series_has_aggregate_and_leader(client: TestClient) -> None:
    final = _group(client.get("/v1/competiciones/liga-2/2025").json(), "definiciones", "final")

    assert final["kind"] == "serie" and "table" not in final and final["complete"] is True
    assert [(a["club"]["name"], a["goals"]) for a in final["aggregate"]] == [("Alfa FC", 1), ("Épsilon FC", 0)]
    assert final["leader"]["name"] == "Alfa FC" and final["definition"] is None
    assert [m["slug"] for m in final["matches"]] == ["2025-06-28-alfa-fc-epsilon-fc", "2025-07-05-epsilon-fc-alfa-fc"]
    assert [c["name"] for c in final["clubs"]] == ["Alfa FC", "Épsilon FC"]


def test_an_incomplete_series_has_no_leader(client: TestClient) -> None:
    semifinal = _group(client.get("/v1/competiciones/liga-2/2025").json(), "definiciones", "semifinal-b")

    assert (semifinal["n_matches"], semifinal["n_expected"]) == (1, 2)
    assert semifinal["complete"] is False and semifinal["leader"] is None and semifinal["definition"] is None
    assert [(a["club"]["name"], a["goals"]) for a in semifinal["aggregate"]] == [("Beta FC", 2), ("Zeta FC", 1)]


def test_a_tied_complete_series_says_the_definition_is_not_in_the_source(client: TestClient) -> None:
    final = _group(client.get("/v1/competiciones/liga-2/2024").json(), "definiciones", "final")

    assert final["complete"] is True and final["leader"] is None
    assert final["definition"] == "definición no registrada en el origen"
    assert sorted(a["goals"] for a in final["aggregate"]) == [1, 1]


# --- series decididas por penales -----------------------------------------------------------------------------------------------------------

PENALTIES_BASE = "/v1/competiciones/liga-2/2023"
TIE_UNDEFINED = "definición no registrada en el origen"


def test_a_series_tied_on_goals_goes_to_the_club_that_won_the_shootout_even_as_the_visitor(penalties: TestClient) -> None:
    """Ida 2-1 y vuelta 0-1 (global 2-2); la tanda 3-4 de la vuelta la gana su visitante, `Lambda FC`: pasa con «por penales (4–3)» y el global sigue siendo de goles."""
    serie = _group(penalties.get(PENALTIES_BASE).json(), "definiciones", "serie-con-tanda")

    assert serie["complete"] is True and serie["leader"]["name"] == "Lambda FC" and serie["definition"] == "por penales (4–3)"
    assert [(a["club"]["name"], a["goals"]) for a in serie["aggregate"]] == [("Lambda FC", 2), ("Mu FC", 2)]
    assert [(m["home"]["name"], m["home_score"], m["away_score"], m["home_pens"], m["away_pens"]) for m in serie["matches"]] == [("Lambda FC", 2, 1, None, None), ("Mu FC", 1, 0, 3, 4)]


def test_a_single_match_final_tied_on_goals_is_decided_by_its_shootout(penalties: TestClient) -> None:
    final = _group(penalties.get(PENALTIES_BASE).json(), "definiciones", "final-unica")

    assert (final["n_expected"], final["legs"], final["complete"]) == (1, 1, True)
    assert final["leader"]["name"] == "Nu FC" and final["definition"] == "por penales (5–4)"        # el que pasa primero: A–B con A los del que pasa
    assert [(a["club"]["name"], a["goals"]) for a in final["aggregate"]] == [("Nu FC", 1), ("Xi FC", 1)]


def test_a_tied_series_without_a_shootout_stays_undefined(penalties: TestClient) -> None:
    serie = _group(penalties.get(PENALTIES_BASE).json(), "definiciones", "serie-sin-tanda")

    assert serie["complete"] is True and serie["leader"] is None and serie["definition"] == TIE_UNDEFINED
    assert [(m["home_pens"], m["away_pens"]) for m in serie["matches"]] == [(None, None), (None, None)]


@pytest.mark.parametrize("group", ["tanda-empatada", "tanda-incompleta"])
def test_an_equal_or_one_sided_shootout_does_not_invent_a_winner(penalties: TestClient, group: str) -> None:
    serie = _group(penalties.get(PENALTIES_BASE).json(), "definiciones", group)

    assert serie["complete"] is True and serie["leader"] is None and serie["definition"] == TIE_UNDEFINED
    assert any(m["home_pens"] is not None or m["away_pens"] is not None for m in serie["matches"])      # sí trae el dato, pero no alcanza para decidir


def test_every_match_row_carries_the_shootout_as_integers_or_null(client: TestClient, penalties: TestClient) -> None:
    listed = penalties.get(f"{PENALTIES_BASE}/partidos", params={"fase": "definiciones", "limit": 20}).json()["rows"]
    with_shootout = {r["slug"]: (r["home_pens"], r["away_pens"]) for r in listed if r["home_pens"] is not None}

    assert with_shootout == {"2023-11-11-mu-fc-lambda-fc": (3, 4), "2023-11-18-nu-fc-xi-fc": (5, 4), "2023-12-16-sigma-fc-rho-fc": (3, 3), "2023-12-30-upsilon-fc-tau-fc": (4, None)}
    assert len(listed) == 9 and all("home_pens" in r and "away_pens" in r for r in listed)
    assert all(type(r["home_pens"]) is int for r in listed if r["home_pens"] is not None)
    plain = client.get(f"{BASE}/partidos", params={"limit": 100}).json()["rows"]                          # una temporada sin tanda: las claves están y valen None
    assert plain and all(r["home_pens"] is None and r["away_pens"] is None for r in plain)


def test_the_match_sheet_and_the_series_it_carries_expose_the_shootout(penalties: TestClient) -> None:
    leg = penalties.get(f"{PENALTIES_BASE}/partidos/2023-11-11-mu-fc-lambda-fc").json()

    assert (leg["home"]["score"], leg["away"]["score"], leg["home_pens"], leg["away_pens"]) == (1, 0, 3, 4)
    assert leg["series"]["leader"]["name"] == "Lambda FC" and leg["series"]["definition"] == "por penales (4–3)"
    assert [(m["home_pens"], m["away_pens"]) for m in leg["series"]["matches"]] == [(None, None), (3, 4)]
    first = penalties.get(f"{PENALTIES_BASE}/partidos/2023-11-04-lambda-fc-mu-fc").json()
    assert first["home_pens"] is None and first["away_pens"] is None and first["series"]["leader"]["name"] == "Lambda FC"   # la ida: la misma serie, sin tanda propia


def test_the_club_matches_carry_the_shootout_in_the_match_orientation(penalties: TestClient) -> None:
    rows = penalties.get(f"{PENALTIES_BASE}/clubes/lambda-fc").json()["matches"]
    vuelta = next(r for r in rows if r["slug"] == "2023-11-11-mu-fc-lambda-fc")

    assert (vuelta["condition"], vuelta["gf"], vuelta["gc"], vuelta["result"]) == ("visita", 0, 1, "P")     # el resultado sigue siendo por goles
    assert (vuelta["home_pens"], vuelta["away_pens"]) == (3, 4)                                            # la tanda va como en el partido: local primero (Mu FC)
    assert next(r for r in rows if r["slug"] == "2023-11-04-lambda-fc-mu-fc")["home_pens"] is None


def test_a_series_decided_on_goals_ignores_any_shootout_and_an_incomplete_one_has_no_leader() -> None:
    from types import SimpleNamespace as NS

    from gronestats.api import competitions as comp

    release = NS(club=lambda key: key)

    def leg(home: str, away: str, goals: tuple[int, int], pens: tuple[int | None, int | None] = (None, None)) -> NS:
        return NS(home_key=home, away_key=away, home_score=goals[0], away_score=goals[1], home_pens=pens[0], away_pens=pens[1])

    decided = comp._series(release, NS(n_expected=2), ["a", "b"], [leg("a", "b", (2, 0)), leg("b", "a", (1, 0), (5, 4))])      # global 2-1 para a: la tanda no cambia nada
    assert decided["leader"] == "a" and decided["definition"] is None and [(x["club"], x["goals"]) for x in decided["aggregate"]] == [("a", 2), ("b", 1)]
    incomplete = comp._series(release, NS(n_expected=2), ["a", "b"], [leg("a", "b", (1, 1), (4, 3))])                          # falta la vuelta: nada se decide
    assert incomplete["complete"] is False and incomplete["leader"] is None and incomplete["definition"] is None


def test_the_shootout_adds_up_per_club_across_the_legs_that_had_one() -> None:
    from types import SimpleNamespace as NS

    from gronestats.api import competitions as comp

    release = NS(club=lambda key: key)
    legs = [
        NS(home_key="a", away_key="b", home_score=1, away_score=1, home_pens=2, away_pens=1),
        NS(home_key="b", away_key="a", home_score=1, away_score=1, home_pens=3, away_pens=3),
    ]
    both = comp._series(release, NS(n_expected=2), ["a", "b"], legs)                                  # a: 2+3 = 5; b: 1+3 = 4
    assert both["leader"] == "a" and both["definition"] == "por penales (5–4)"
    flipped = comp._series(release, NS(n_expected=2), ["a", "b"], [legs[0], NS(**{**vars(legs[1]), "home_pens": 4, "away_pens": 3})])   # a: 2+3 = 5; b: 1+4 = 5
    assert flipped["leader"] is None and flipped["definition"] == TIE_UNDEFINED


def test_the_old_shape_of_a_match_without_shootout_columns_still_works() -> None:
    from types import SimpleNamespace as NS

    from gronestats.api import competitions as comp

    old = comp._series(NS(club=lambda key: key), NS(n_expected=1), ["a", "b"], [NS(home_key="a", away_key="b", home_score=0, away_score=0)])
    assert old["leader"] is None and old["definition"] == TIE_UNDEFINED


def test_unknown_season_is_404_and_an_invalid_league_or_season_is_422(client: TestClient) -> None:
    assert client.get("/v1/competiciones/liga-2/2030").status_code == 404
    assert client.get("/v1/competiciones/liga-3/2024").status_code == 404
    assert client.get("/v1/competiciones/liga-4/2025").status_code == 422
    assert client.get("/v1/competiciones/liga-2/abc").status_code == 422
    assert client.get("/v1/competiciones/liga-3/2025").status_code == 200


def test_no_text_mentions_the_old_source(client: TestClient) -> None:
    for url in ("/v1/competiciones", "/v1/competiciones/liga-2/2025", "/v1/competiciones/liga-3/2025"):
        assert "sofascore" not in client.get(url).text.lower()


# ---------------------------------------------------------------- partidos y ficha

BASE = "/v1/competiciones/liga-2/2025"


def test_matches_list_is_ordered_by_date_descending_and_paginated(client: TestClient) -> None:
    body = client.get(f"{BASE}/partidos", params={"limit": 4}).json()

    assert (body["total"], body["pag"], body["paginas"], body["limit"]) == (15, 1, 4, 4)
    assert [r["slug"] for r in body["rows"]][0] == "2025-07-12-beta-fc-zeta-fc"
    dates = [r["date"] for r in body["rows"]]
    assert dates == sorted(dates, reverse=True)
    first = body["rows"][0]
    assert first["home"]["name"] == "Beta FC" and first["away"]["name"] == "Zeta FC" and (first["home_score"], first["away_score"]) == (2, 1)
    assert first["phase"] == "definiciones" and first["group"] == "semifinal-b" and first["walkover"] is False and first["has_sheet"] is True
    last = client.get(f"{BASE}/partidos", params={"limit": 4, "pag": 4}).json()
    assert len(last["rows"]) == 3 and last["rows"][-1]["slug"] == "2025-04-05-alfa-fc-beta-fc"
    assert client.get(f"{BASE}/partidos", params={"limit": 4, "pag": 9}).json()["rows"] == []


def test_matches_filters_combine(client: TestClient) -> None:
    by_phase = client.get(f"{BASE}/partidos", params={"fase": "fase-regional"}).json()
    by_group = client.get(f"{BASE}/partidos", params={"fase": "fase-regional", "grupo": "grupo-1"}).json()
    by_club = client.get(f"{BASE}/partidos", params={"club": "alfa-fc"}).json()
    both = client.get(f"{BASE}/partidos", params={"fase": "fase-regional", "club": "alfa-fc"}).json()
    ranged = client.get(f"{BASE}/partidos", params={"desde": "2025-04-12", "hasta": "2025-04-26"}).json()

    assert by_phase["total"] == 9 and by_group["total"] == 6
    assert by_club["total"] == 8 and all("Alfa FC" in (r["home"]["name"], r["away"]["name"]) for r in by_club["rows"])
    assert both["total"] == 4
    assert [r["date"] for r in ranged["rows"]] == ["2025-04-26", "2025-04-19", "2025-04-12"]
    walkover = next(r for r in by_group["rows"] if r["walkover"])
    # el walkover del fixture lleva un resultado en mesa (se jugó 1-1, oficial 0-3): la lista muestra lo jugado y el result_override trae el oficial
    assert (walkover["home"]["name"], walkover["home_score"], walkover["away_score"], walkover["has_sheet"]) == ("Gamma FC", 1, 1, False)
    assert walkover["result_override"] == {"field": {"home": 1, "away": 1}, "official": {"home": 0, "away": 3}}


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0}, {"limit": 101}, {"pag": 0}, {"grupo": "grupo-1"}, {"desde": "2025-4-1"}, {"hasta": "ayer"}, {"desde": "2025-02-30"},
        {"desde": "2025-06-01", "hasta": "2025-05-01"}, {"club": "no-existe"}, {"fase": "no-existe"}, {"fase": "fase-regional", "grupo": "campeonato-a"},
        {"club": "pegaso-fc"},
    ],
)
def test_matches_rejects_malformed_filters_with_422(client: TestClient, params: dict) -> None:
    assert client.get(f"{BASE}/partidos", params=params).status_code == 422


def test_matches_of_an_unknown_season_or_league_fail(client: TestClient) -> None:
    assert client.get("/v1/competiciones/liga-2/2030/partidos").status_code == 404
    assert client.get("/v1/competiciones/liga-5/2025/partidos").status_code == 422


def test_match_sheet_has_score_coaches_goals_lineups_and_the_rating_scale(client: TestClient) -> None:
    body = client.get(f"{BASE}/partidos/2025-04-05-alfa-fc-beta-fc").json()

    assert body["nota_escala"] == "nota DeChalaca (0-20)" and body["date_ok"] is True and body["has_sheet"] is True and body["walkover"] is False
    assert body["phase"] == {"phase": "fase-regional", "name": "Fase regional"} and body["group"] == {"group": "grupo-1", "name": "Grupo 1", "kind": "tabla"}
    assert body["venue"] == "Estadio Alfa" and body["referee"] == "Uno, Árbitro" and body["source_url"].startswith("https://dechalaca.com/")
    assert (body["home"]["club"]["name"], body["home"]["score"], body["away"]["score"]) == ("Alfa FC", 2, 1)
    assert body["home"]["coach"]["name"] == "Juan Pérez" and body["away"]["coach"]["name"] == "Beta Entrenador"
    assert [(g["club"]["name"], g["minute"], g["own_goal"]) for g in body["goals"]] == [("Alfa FC", 15, False), ("Alfa FC", 25, False), ("Beta FC", 15, False)]
    home = body["lineups"]["home"]
    assert [p["starter"] for p in home] == [True, True, False, False] and [p["shirt"] for p in home] == [1, 2, 3, 4]   # titulares primero, por dorsal
    assert (home[1]["minute_out"], home[1]["minutes"], home[1]["rating"], home[1]["yellow"]) == (70, 70, 13.0, 1)
    assert (home[2]["minute_in"], home[2]["minutes"], home[2]["played"]) == (70, 20, True)
    assert (home[3]["played"], home[3]["minutes"], home[3]["rating"]) == (False, None, None)   # el suplente que no entró y sin nota: nulo, no 0
    assert home[0]["goals"] == 1 and home[1]["goals"] == 1 and body["series"] is None and body["gaps"] == []


def test_the_sheet_lineups_carry_their_place_in_the_list_and_no_estimated_position_without_eleven_starters(client: TestClient) -> None:
    """El detalle por HTTP: `seq` para todos y `est_x`/`est_y` nulos (el fixture trae 2 titulares por club; el caso de 11 está en `test_api_competitions_xi.py`)."""
    body = client.get(f"{BASE}/partidos/2025-04-05-alfa-fc-beta-fc").json()

    for side in ("home", "away"):
        players = body["lineups"][side]
        assert [p["seq"] for p in players] == [0, 1, 2, 3] and all(p["est_x"] is None and p["est_y"] is None for p in players)


def test_the_sheet_marks_own_goals_and_red_cards(client: TestClient) -> None:
    own = client.get(f"{BASE}/partidos/2025-04-19-alfa-fc-gamma-fc").json()
    goal = own["goals"][0]
    assert goal["own_goal"] is True and goal["club"]["name"] == "Alfa FC" and goal["scorer_club"]["name"] == "Gamma FC"
    gamma = own["lineups"]["away"][0]
    assert (gamma["own_goals"], gamma["goals"]) == (1, 0)

    red = client.get(f"{BASE}/partidos/2025-05-31-eta-fc-epsilon-fc").json()
    assert [(c["kind"], c["club"]["name"], c["minute"]) for c in red["cards"]] == [("amarilla", "Eta FC", 33), ("roja", "Épsilon FC", 80)]
    assert red["lineups"]["away"][0]["red"] == 1 and red["gaps"] == []


def test_a_walkover_and_a_match_without_sheet(client: TestClient) -> None:
    walkover = client.get(f"{BASE}/partidos/2025-05-10-gamma-fc-beta-fc").json()
    assert walkover["walkover"] is True and walkover["has_sheet"] is False and walkover["goals"] == [] and walkover["lineups"] == {"home": [], "away": []}
    assert (walkover["home"]["score"], walkover["away"]["score"]) == (0, 3) and walkover["gaps"] == []   # el de oficio no es un hueco

    nosheet = client.get(f"{BASE}/partidos/2025-05-03-beta-fc-gamma-fc").json()
    assert nosheet["has_sheet"] is False and nosheet["walkover"] is False and nosheet["goals"] == [] and nosheet["lineups"]["home"] == []
    assert [(g["kind"], g["category"], g["reason"]) for g in nosheet["gaps"]] == [("hoja_faltante", "no_disponible_en_origen", "la ficha no tiene hoja publicada")]


def test_a_missing_minute_stays_null_and_a_quality_error_shows_as_a_gap(client: TestClient) -> None:
    body = client.get(f"{BASE}/partidos/2025-05-24-zeta-fc-eta-fc").json()

    assert body["goals"][0]["minute"] is None and body["goals"][1]["minute"] == 25
    assert [(g["kind"], g["category"]) for g in body["gaps"]] == [("error_calidad", None)]


def test_a_series_leg_carries_the_series_and_the_other_leg(client: TestClient) -> None:
    leg = client.get(f"{BASE}/partidos/2025-06-28-alfa-fc-epsilon-fc").json()

    assert leg["group"]["kind"] == "serie" and leg["series"]["complete"] is True and leg["series"]["leader"]["name"] == "Alfa FC"
    assert [m["slug"] for m in leg["series"]["matches"]] == ["2025-06-28-alfa-fc-epsilon-fc", "2025-07-05-epsilon-fc-alfa-fc"]


def test_the_slug_of_another_season_or_an_unknown_slug_is_404(client: TestClient) -> None:
    assert client.get("/v1/competiciones/liga-2/2024/partidos/2025-04-05-alfa-fc-beta-fc").status_code == 404
    assert client.get("/v1/competiciones/liga-3/2025/partidos/2025-04-05-alfa-fc-beta-fc").status_code == 404
    assert client.get(f"{BASE}/partidos/no-existe").status_code == 404
    assert client.get("/v1/competiciones/liga-2/2030/partidos/x").status_code == 404
    assert client.get("/v1/competiciones/liga-2/2024/partidos/2024-06-01-alfa-fc-beta-fc").status_code == 200


# ---------------------------------------------------------------- club


def test_club_lists_its_groups_with_position_and_the_series_without(client: TestClient) -> None:
    body = client.get(f"{BASE}/clubes/alfa-fc").json()
    groups = {(g["phase"], g["group"]): g for g in body["groups"]}

    assert body["club"]["name"] == "Alfa FC" and body["nota_escala"] == "nota DeChalaca (0-20)"
    assert [(g["phase"], g["group"]) for g in body["groups"]] == [("fase-regional", "grupo-1"), ("fase-grupos", "campeonato-a"), ("definiciones", "final")]
    assert (groups[("fase-regional", "grupo-1")]["pos"], groups[("fase-regional", "grupo-1")]["pts"]) == (1, 10)
    assert groups[("fase-grupos", "campeonato-a")]["adj_pts"] == 2
    serie = groups[("definiciones", "final")]
    assert serie["kind"] == "serie" and serie["pos"] is None and serie["pj"] is None


def test_club_matches_are_listed_one_by_one_with_result_and_condition(client: TestClient) -> None:
    body = client.get(f"{BASE}/clubes/alfa-fc").json()
    rows = body["matches"]

    assert [r["date"] for r in rows] == sorted(r["date"] for r in rows) and len(rows) == 8
    assert (rows[0]["slug"], rows[0]["condition"], rows[0]["rival"]["name"], rows[0]["gf"], rows[0]["gc"], rows[0]["result"]) == ("2025-04-05-alfa-fc-beta-fc", "local", "Beta FC", 2, 1, "G")
    assert (rows[1]["condition"], rows[1]["result"]) == ("visita", "E") and rows[3]["result"] == "G" and rows[3]["gf"] == 3
    assert body["record"] == {"pj": 8, "g": 5, "e": 3, "p": 0, "gf": 10, "gc": 4, "pts": 18}


def test_club_walkover_counts_and_is_marked(client: TestClient) -> None:
    body = client.get(f"{BASE}/clubes/gamma-fc").json()
    walkover = next(r for r in body["matches"] if r["walkover"])

    # la fila muestra lo jugado (1-1) con su result_override; el balance del club sigue contando el 0-3 oficial del walkover (es lo que cuenta la tabla)
    assert (walkover["condition"], walkover["gf"], walkover["gc"], walkover["result"], walkover["has_sheet"]) == ("local", 1, 1, "E", False)
    assert walkover["result_override"] == {"field": {"home": 1, "away": 1}, "official": {"home": 0, "away": 3}}
    assert body["record"]["p"] >= 1 and body["record"]["gc"] >= 3


def test_squad_has_only_players_who_played_goals_without_own_goals_and_rating_n(client: TestClient) -> None:
    squad = client.get(f"{BASE}/clubes/alfa-fc").json()["squad"]

    assert [p["player"] for p in squad] == ["Jugador Alfa1", "Jugador Alfa2", "Jugador Alfa3"]   # Alfa4 nunca entró: no está
    first, second, third = squad
    assert (first["matches"], first["starts"], first["minutes"], first["goals"], first["rating_avg"], first["rating_n"]) == (8, 8, 720, 6, 12.0, 8)
    assert (second["minutes"], second["goals"], second["yellow"], second["rating_avg"]) == (560, 3, 4, 13.0)
    assert (third["starts"], third["matches"], third["minutes"], third["goals"]) == (0, 8, 160, 0)
    assert all(p["red"] == 0 and p["own_goals"] == 0 for p in squad)


def test_squad_counts_an_own_goal_apart_and_only_matches_with_a_sheet(client: TestClient) -> None:
    gamma = client.get(f"{BASE}/clubes/gamma-fc").json()["squad"]
    first = next(p for p in gamma if p["player"] == "Jugador Gamma1")
    assert (first["goals"], first["own_goals"], first["matches"]) == (1, 1, 2)   # el autogol no suma a goles; los dos partidos sin hoja no cuentan

    beta = client.get(f"{BASE}/clubes/beta-fc").json()["squad"]
    assert max(p["matches"] for p in beta) == 5 and all(p["rating_n"] == p["matches"] or p["rating_n"] == 0 for p in beta)


def test_coaches_come_with_their_stints_and_a_returning_coach_has_two(client: TestClient) -> None:
    body = client.get(f"{BASE}/clubes/alfa-fc").json()
    perez, soto = body["coaches"]

    assert (perez["name"], perez["partidos"], soto["name"], soto["partidos"]) == ("Juan Pérez", 6, "Ana Soto", 2)
    assert [(s["stint"], s["desde"], s["hasta"], s["partidos"], (s["g"], s["e"], s["p"]), s["pts"], s["pct_pts"]) for s in perez["stints"]] == [
        (1, "2025-04-05", "2025-04-19", 3, (2, 1, 0), 7, 78),
        (2, "2025-06-21", "2025-07-05", 3, (2, 1, 0), 7, 78),
    ]
    assert [(s["desde"], s["hasta"], s["pct_pts"]) for s in soto["stints"]] == [("2025-04-26", "2025-06-07", 67)]
    assert body["coach_unknown_matches"] == 0


def test_matches_without_a_coach_are_counted_and_do_not_break_a_stint(world) -> None:
    root = world["root"] / "unknown_coach"
    release = write_competitions_bundle(root, release_id="r1")
    import pandas as pd
    frame = pd.read_parquet(release / "coach_matches.parquet")
    frame[~((frame["match_id"] == 103) & (frame["club_key"] == "alfa-fc"))].to_parquet(release / "coach_matches.parquet", index=False)   # el primer partido de Soto sin técnico
    client = TestClient(create_app(bundle_dir=world["liga1"], images_dir=world["images"], competitions_dir=release))
    body = client.get(f"{BASE}/clubes/alfa-fc").json()
    perez, soto = body["coaches"]

    assert body["coach_unknown_matches"] == 1
    assert [s["partidos"] for s in soto["stints"]] == [1] and len(perez["stints"]) == 2


def test_unknown_club_or_club_of_another_season_is_404(client: TestClient) -> None:
    assert client.get(f"{BASE}/clubes/no-existe").status_code == 404
    assert client.get("/v1/competiciones/liga-2/2024/clubes/epsilon-fc").status_code == 404   # juega en 2025, no en 2024
    assert client.get(f"{BASE}/clubes/pegaso-fc").status_code == 404   # es de Liga 3
    assert client.get("/v1/competiciones/liga-2/2030/clubes/alfa-fc").status_code == 404
    assert client.get("/v1/competiciones/liga-3/2025/clubes/pegaso-fc").status_code == 200


# ---------------------------------------------------------------- estado


def test_status_reports_coverage_per_season_and_gaps_by_category(client: TestClient) -> None:
    body = client.get("/v1/competiciones/estado").json()
    seasons = {(s["liga"], s["season"]): s for s in body["seasons"]}

    assert body["release_id"] and body["draft"] is False and body["warnings"] == []
    assert [(s["liga"], s["season"]) for s in body["seasons"]] == [("liga-2", 2025), ("liga-2", 2024), ("liga-3", 2025)]
    liga2 = seasons[("liga-2", 2025)]
    assert (liga2["n_matches"], liga2["n_with_sheet"], liga2["n_expected"], liga2["n_missing"], liga2["open_quality_errors"]) == (15, 13, 22, 7, 1)
    assert liga2["missing_by_category"] == {"por_jugar": 1, "retiro": 6}
    assert liga2["n_matches"] + liga2["n_missing"] == liga2["n_expected"]
    clean = seasons[("liga-3", 2025)]
    assert (clean["n_missing"], clean["missing_by_category"], clean["open_quality_errors"], clean["n_with_sheet"]) == (0, {}, 0, 6)
    assert seasons[("liga-2", 2024)]["n_with_sheet"] == 0


def test_status_lists_every_gap_with_reason_and_source(client: TestClient) -> None:
    gaps = client.get("/v1/competiciones/estado").json()["gaps"]
    retiro = [g for g in gaps if g["category"] == "retiro"]
    sheet = next(g for g in gaps if g["kind"] == "hoja_faltante" and g["season"] == 2025)
    quality = next(g for g in gaps if g["kind"] == "error_calidad")

    assert len(gaps) == 11 and len(retiro) == 6 and all(g["reason"] == "se retiró antes de empezar" and g["slug"] is None for g in retiro)
    assert (sheet["slug"], sheet["home"]["name"], sheet["category"], sheet["source"]) == ("2025-05-03-beta-fc-gamma-fc", "Beta FC", "no_disponible_en_origen", "fixture")
    assert quality["category"] is None and quality["source"] == "quality_report.csv" and quality["phase"] == "fase-regional"


def test_a_draft_exposes_its_warnings_in_the_status(world, monkeypatch: pytest.MonkeyPatch) -> None:
    root = world["root"] / "status_draft"
    write_competitions_bundle(root, release_id="borrador", draft=True, warnings=["estructura sin verificar: liga-2 2023", "Eta sin alias"])
    monkeypatch.setenv("GRONESTATS_COMPETITIONS_ALLOW_DRAFT", "1")
    body = TestClient(create_app(bundle_dir=world["liga1"], images_dir=world["images"], competitions_dir=root)).get("/v1/competiciones/estado").json()

    assert body["draft"] is True and body["warnings"] == ["estructura sin verificar: liga-2 2023", "Eta sin alias"]


def test_status_without_a_bundle_is_404(bare: TestClient) -> None:
    assert bare.get("/v1/competiciones/estado").status_code == 404


def test_integers_with_nulls_come_out_as_integers_not_floats(client: TestClient) -> None:
    table = _group(client.get(f"{BASE}").json(), "fase-grupos", "campeonato-a")["table"]
    sheet = client.get(f"{BASE}/partidos/2025-04-05-alfa-fc-beta-fc").json()

    assert type(table[0]["adj_pts"]) is int and type(sheet["lineups"]["home"][1]["minute_out"]) is int and type(sheet["goals"][0]["minute"]) is int
    assert type(sheet["lineups"]["home"][1]["rating"]) is float


def test_grupo_sin_fase_dice_que_grupo_exige_fase(client: TestClient) -> None:
    response = client.get(f"{BASE}/partidos", params={"grupo": "grupo-1"})
    assert response.status_code == 422 and "grupo exige fase" in response.text


def test_aggregate_keeps_home_away_order_of_the_match_and_of_the_first_leg() -> None:
    from types import SimpleNamespace as NS

    from gronestats.api import competitions as comp

    release = NS(club=lambda key: key)
    single = comp._series(release, NS(n_expected=1), ["ada", "moquegua"], [NS(home_key="moquegua", away_key="ada", home_score=2, away_score=1)])
    assert [(a["club"], a["goals"]) for a in single["aggregate"]] == [("moquegua", 2), ("ada", 1)]   # local primero, aunque ada sea anterior por nombre
    legs = [NS(home_key="zeta", away_key="alfa", home_score=0, away_score=0), NS(home_key="alfa", away_key="zeta", home_score=1, away_score=0)]
    both = comp._series(release, NS(n_expected=2), ["alfa", "zeta"], legs)
    assert [(a["club"], a["goals"]) for a in both["aggregate"]] == [("zeta", 0), ("alfa", 1)]          # orden de aparición: local de la ida primero
    assert both["leader"] == "alfa"
    empty = comp._series(release, NS(n_expected=2), ["b", "a"], [])
    assert [a["club"] for a in empty["aggregate"]] == ["b", "a"]


def test_club_trae_su_escudo_si_hay_id_de_sofascore_y_archivo(client: TestClient) -> None:
    """`alfa-fc` tiene id 1 y `images/teams/1.png`; `beta-fc` tiene id 2 sin archivo; el resto no tiene id: solo el primero lleva URL de escudo."""
    release = client.app.state.competitions_store.release
    assert release.club("alfa-fc")["crest"] == "/assets/teams/1.png"
    assert release.club("beta-fc")["crest"] is None
    assert release.club("gamma-fc")["crest"] is None
    assert release.club(None) is None


def test_la_vuelta_pendiente_de_una_serie_trae_su_fecha_y_hora_de_lima(world, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`Semifinal B` tiene 1 de 2 partidos: si SofaScore ya programó la vuelta (Zeta FC y Beta FC), la API la entrega con hora de Lima; las series completas no traen pendientes."""
    import pandas as pd

    columns = ["liga", "season", "source_match_id", "kickoff_utc", "status", "home_id", "home_name", "away_id", "away_name", "round", "round_name", "tournament_name", "venue", "fetched_at"]
    row = ["liga-2", 2025, 99, "2026-12-06T20:00:00+00:00", "notstarted", 2, "Beta FC", 3, "Zeta FC", None, "Semifinal", "Liga 2", "Estadio Beta", "2026-12-04T12:00:00+00:00"]
    path = tmp_path / "fixtures.parquet"
    pd.DataFrame([row], columns=columns).astype({"season": "Int64"}).to_parquet(path, index=False)
    monkeypatch.setenv("GRONESTATS_UPCOMING_FIXTURES", str(path))
    app = TestClient(create_app(bundle_dir=world["liga1"], images_dir=world["images"], competitions_dir=world["competitions"]))

    body = app.get("/v1/competiciones/liga-2/2025").json()

    pending = _group(body, "definiciones", "semifinal-b")["pending"]
    assert len(pending) == 1 and pending[0]["kickoff"] == "2026-12-06T15:00:00-05:00" and pending[0]["status"] == "notstarted" and pending[0]["venue"] == "Estadio Beta"
    assert pending[0]["home"]["key"] == "beta-fc" and pending[0]["away"]["key"] == "zeta-fc"
    assert all(g.get("pending", []) == [] for phase in body["phases"] for g in phase["groups"] if g["kind"] == "serie" and g["group"] != "semifinal-b")


def test_sin_partidos_programados_las_series_traen_pendientes_vacios(client: TestClient) -> None:
    body = client.get("/v1/competiciones/liga-2/2025").json()

    assert _group(body, "definiciones", "semifinal-b")["pending"] == []


def test_una_filial_muestra_el_escudo_del_club_principal_aunque_su_id_de_partidos_sea_otro(client: TestClient) -> None:
    """`zeta-fc` tiene id 3 (el de sus partidos, sin imagen) y `crest_id` 1 (el escudo de su club principal, que sí tiene imagen)."""
    release = client.app.state.competitions_store.release

    assert release.club("zeta-fc")["crest"] == "/assets/teams/1.png"


# --- puntos con el jugador en cancha y jugadores destacados ----------------------------------------------------------------------------------

def test_squad_trae_los_puntos_del_club_en_los_partidos_en_que_jugo_cada_uno(client: TestClient) -> None:
    """`points_on`: puntos que sumó el club (3, 1 o 0) en los partidos con resultado en que el jugador jugó; `ppm`, esos puntos por partido."""
    body = client.get(f"{BASE}/clubes/alfa-fc").json()
    points = {"G": 3, "E": 1, "P": 0}
    sheet = [row for row in body["matches"] if row["has_sheet"] and row["result"]]
    first = body["squad"][0]   # Jugador Alfa1 jugó los 8 partidos con hoja
    assert first["matches"] == len(sheet) == 8
    assert first["points_on"] == sum(points[row["result"]] for row in sheet)
    assert first["ppm"] == round(first["points_on"] / 8, 2)


def test_featured_elige_tres_por_goles_y_puntos_en_cancha_sin_usar_la_nota() -> None:
    from gronestats.api.competitions import featured_players

    def row(name: str, minutes: int, goals: int, ppm: float, rating: float | None = None) -> dict:
        return {"player_key": name, "player": name, "matches": 10, "minutes": minutes, "goals": goals, "ppm": ppm, "points_on": round(ppm * 10), "rating_avg": rating}

    squad = [row("Goleador", 900, 10, 1.0, 5.0), row("Ganador", 900, 0, 2.5, 5.0), row("Completo", 900, 8, 2.2, 1.0), row("Suplente", 90, 5, 3.0, 20.0), row("Gris", 900, 1, 1.0, 20.0)]

    top = featured_players(squad, club_matches=10)

    assert [p["player"] for p in top] == ["Completo", "Goleador", "Ganador"]   # la nota (20 para «Gris») no cuenta; «Suplente» no tiene minutos suficientes
    assert top[0]["score"] > top[1]["score"] > top[2]["score"] and all(0 <= p["score"] <= 1 for p in top)


def test_featured_sin_nadie_con_minutos_suficientes_o_sin_goles_ni_puntos_no_inventa_destacados() -> None:
    from gronestats.api.competitions import featured_players

    assert featured_players([], club_matches=10) == []
    poco = [{"player_key": "a", "player": "A", "matches": 1, "minutes": 20, "goals": 1, "ppm": 3.0, "points_on": 3, "rating_avg": None}]
    assert featured_players(poco, club_matches=10) == []


def test_the_club_squad_does_not_count_a_walkover_that_was_not_played(tmp_path: Path) -> None:
    """Un walkover con alineación pero sin marcador de cancha no se jugó: la plantilla del club no le suma partidos, minutos, goles ni tarjetas (como en Estadísticas de Torneo)."""
    import pandas as pd

    from gronestats.api import competitions
    from gronestats.api.competitions_store import CompetitionRelease

    path = write_competitions_bundle(tmp_path / "competiciones")
    squad = lambda: {row["player_key"]: row for row in competitions.club_view(CompetitionRelease(path), "liga-2", 2025, "alfa-fc")["squad"]}   # noqa: E731
    before = squad()
    matches = pd.read_parquet(path / "matches.parquet")
    matches.loc[matches["match_id"] == 100, "walkover"] = True   # el partido 100 trae lista y un gol de Alfa1, y deja de contar como jugado
    matches.loc[matches["match_id"] == 100, ["field_home_score", "field_away_score"]] = float("nan")
    matches.to_parquet(path / "matches.parquet", index=False)

    after = squad()

    assert after["alfa1 jugador"]["matches"] == before["alfa1 jugador"]["matches"] - 1
    assert after["alfa1 jugador"]["minutes"] < before["alfa1 jugador"]["minutes"]
    assert after["alfa1 jugador"]["goals"] == before["alfa1 jugador"]["goals"] - 1
