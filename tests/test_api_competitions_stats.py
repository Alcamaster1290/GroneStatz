"""Estadísticas de Torneo de Liga 2 o Liga 3 por club: `GET /v1/competiciones/{liga}/{temporada}/estadisticas`.

Mismo mundo sintético que `test_api_competitions.py` (`tests/fixtures/competitions_bundle.py`), con la tabla `matches` reescrita a mano: cada cifra esperada se lee en el
propio test y no sale de repetir el cálculo del código. Solo cuentan los partidos jugados: los walkovers (de oficio) y los partidos sin marcador quedan fuera y se cuentan aparte.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from gronestats.web_bundle.competitions_schema import COLUMN_TYPES
from tests.fixtures.competitions_bundle import write_competitions_bundle
from tests.fixtures.web_inputs import PNG, SEASONS, make_web_inputs


def _match(match_id: int, liga: str, season: int, home: str, away: str, hg: int | None, ag: int | None, *, walkover: bool = False) -> dict:
    slug = f"m{match_id}-{home}-{away}"
    return {
        "match_id": match_id, "slug": slug, "liga": liga, "season": season, "phase": "fase-1", "group_key": "grupo-a", "match_key": slug, "date": f"{season}-05-{10 + match_id % 15:02d}",
        "home_key": home, "away_key": away, "home_score": hg, "away_score": ag, "home_pens": None, "away_pens": None, "walkover": walkover, "has_sheet": False, "date_ok": True,
        "venue": None, "referee": None, "source_id": slug, "source_url": None, "result_note": None,
    }


def _rows() -> list[dict]:
    """Liga 2 2025: Alfa, Beta y Gamma; Liga 3 2025: Pegaso y Quimera. Liga 2 2024 queda sin partidos jugados (solo un walkover)."""
    return [
        _match(1, "liga-2", 2025, "alfa-fc", "beta-fc", 2, 0),    # Alfa imbatido
        _match(2, "liga-2", 2025, "beta-fc", "gamma-fc", 1, 1),
        _match(3, "liga-2", 2025, "gamma-fc", "alfa-fc", 0, 0),   # los dos imbatidos
        _match(4, "liga-2", 2025, "alfa-fc", "gamma-fc", 3, 0, walkover=True),   # de oficio: no cuenta
        _match(5, "liga-2", 2025, "beta-fc", "alfa-fc", None, None),             # sin marcador: no cuenta
        _match(6, "liga-2", 2025, "beta-fc", "gamma-fc", 0, 2),   # Gamma imbatido
        _match(7, "liga-3", 2025, "pegaso-fc", "quimera-fc", 4, 1),
        _match(8, "liga-2", 2024, "alfa-fc", "beta-fc", 3, 0, walkover=True),
    ]


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    root = tmp_path_factory.mktemp("api_competitions_stats")
    inputs = make_web_inputs(root / "inputs")
    liga1 = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, liga1, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    (images / "teams" / "1.png").write_bytes(PNG)
    folder = root / "custom"
    release = write_competitions_bundle(folder)
    frame = pd.DataFrame(_rows(), columns=list(COLUMN_TYPES["matches"])).astype(dict(COLUMN_TYPES["matches"]))
    for target in (release, folder / "current"):
        frame.to_parquet(target / "matches.parquet", index=False)
    return TestClient(create_app(bundle_dir=liga1, images_dir=images, competitions_dir=folder))


def _summary(body: dict) -> list[tuple]:
    return [(row["club"]["key"], row["played"], row["gf"], row["ga"], row["clean_sheets"]) for row in body["clubs"]]


def test_counts_only_played_matches_and_orders_by_clean_sheets_then_goals_against(client: TestClient) -> None:
    body = client.get("/v1/competiciones/liga-2/2025/estadisticas").json()

    assert body["liga"] == "liga-2" and body["season"] == 2025
    assert body["excluded"] == {"walkovers": 1, "sin_marcador": 1}
    # Alfa: 2-0 y 0-0 -> 2 PJ, 2 GF, 0 GC, 2 imbatidas; Gamma: 1-1, 0-0 y 2-0 -> 3 PJ, 3 GF, 1 GC, 2 imbatidas; Beta: 0-2, 1-1 y 0-2 -> 3 PJ, 1 GF, 5 GC, 0
    assert _summary(body) == [("alfa-fc", 2, 2, 0, 2), ("gamma-fc", 3, 3, 1, 2), ("beta-fc", 3, 1, 5, 0)]


def test_shares_and_per_match_rates(client: TestClient) -> None:
    gamma = next(row for row in client.get("/v1/competiciones/liga-2/2025/estadisticas").json()["clubs"] if row["club"]["key"] == "gamma-fc")

    assert set(gamma) == {"club", "played", "gf", "ga", "clean_sheets", "clean_sheet_share", "gf_pg", "ga_pg"}
    assert gamma["clean_sheet_share"] == pytest.approx(2 / 3) and gamma["gf_pg"] == pytest.approx(1.0) and gamma["ga_pg"] == pytest.approx(1 / 3)
    assert type(gamma["played"]) is int and type(gamma["clean_sheets"]) is int
    assert gamma["club"]["name"] == "Gamma FC"


def test_each_league_season_is_apart_and_a_season_without_played_matches_has_no_clubs(client: TestClient) -> None:
    liga3 = client.get("/v1/competiciones/liga-3/2025/estadisticas").json()
    empty = client.get("/v1/competiciones/liga-2/2024/estadisticas")

    assert _summary(liga3) == [("pegaso-fc", 1, 4, 1, 0), ("quimera-fc", 1, 1, 4, 0)]   # sin imbatidas: decide quien recibe menos
    assert empty.status_code == 200 and empty.json() == {"liga": "liga-2", "season": 2024, "clubs": [], "excluded": {"walkovers": 1, "sin_marcador": 0}}


def test_a_missing_season_is_404_and_bad_input_is_422(client: TestClient) -> None:
    assert client.get("/v1/competiciones/liga-2/2030/estadisticas").status_code == 404
    assert client.get("/v1/competiciones/liga-4/2025/estadisticas").status_code == 422
    assert client.get("/v1/competiciones/liga-2/abc/estadisticas").status_code == 422


def test_without_a_competitions_bundle_the_endpoint_is_404(tmp_path: Path) -> None:
    inputs = make_web_inputs(tmp_path / "inputs")
    liga1 = tmp_path / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, liga1, seasons=SEASONS, images_dir=inputs.images_dir)
    bare = TestClient(create_app(bundle_dir=liga1, images_dir=tmp_path, competitions_dir=tmp_path / "no-existe"))

    missing = bare.get("/v1/competiciones/liga-2/2025/estadisticas")
    assert missing.status_code == 404 and missing.json()["detail"] == "competiciones no disponibles"
