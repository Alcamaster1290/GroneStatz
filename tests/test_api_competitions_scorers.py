"""Goleadores de una temporada de Liga 2 o Liga 3: `GET /v1/competiciones/{liga}/{temporada}/goleadores`.

Mismo mundo sintético que `test_api_competitions.py` (`tests/fixtures/competitions_bundle.py`). Para los casos de borde se reescribe la tabla `goals` del bundle con filas a mano: así cada
cifra esperada se lee en el propio test y no sale de repetir el cálculo del código.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from gronestats.api import competitions
from gronestats.api.app import create_app
from gronestats.api.competitions_store import CompetitionRelease
from gronestats.api.queries import Invalid, NotFound
from gronestats.web_bundle.build import build_web_bundle
from gronestats.web_bundle.competitions_schema import COLUMN_TYPES
from tests.fixtures.competitions_bundle import write_competitions_bundle
from tests.fixtures.web_inputs import PNG, SEASONS, make_web_inputs

GOAL_COLUMNS = list(COLUMN_TYPES["goals"])


def _goal(match_id: int, seq: int, club: str, key: str, name: str, *, own: bool = False, scorer_club: str | None = None) -> dict:
    """Una fila de `goals`. En un autogol `club` es el club al que se le acredita y `scorer_club` el del jugador."""
    return {"match_id": match_id, "seq": seq, "club_key": club, "scorer_club_key": scorer_club or club, "player_key": key, "player": name, "minute": 10 * seq, "own_goal": own}


def _rows() -> list[dict]:
    """Liga 2 2025 y Liga 3 2025 con goleadores pensados: cada partido sale de `competitions_bundle` (100-114 son de Liga 2 2025, 200-205 de Liga 3 2025)."""
    rows: list[dict] = []
    # Elena Soto (Zeta FC, filial: escudo del club principal): 4 goles en 2 partidos
    rows += [_goal(107, 1, "zeta-fc", "elena soto", "Elena Soto"), _goal(107, 2, "zeta-fc", "elena soto", "Elena Soto")]
    rows += [_goal(114, 1, "zeta-fc", "elena soto", "Elena Soto"), _goal(114, 2, "zeta-fc", "elena soto", "Elena Soto")]
    # Ana Pérez (Alfa FC): 3 goles en 3 partidos, uno con otra grafía del nombre; además un autogol que NO cuenta
    rows += [_goal(100, 3, "alfa-fc", "ana perez", "Ana Pérez"), _goal(102, 1, "alfa-fc", "ana perez", "Ana Perez"), _goal(103, 1, "alfa-fc", "ana perez", "Ana Pérez")]
    rows += [_goal(109, 1, "epsilon-fc", "ana perez", "Ana Pérez", own=True, scorer_club="alfa-fc")]
    # Bruno Díaz (Beta FC) y Carlos Ríos (Gamma FC): 3 goles cada uno, los dos en un solo partido -> empatan en goles y en partidos con gol
    rows += [_goal(111, n, "beta-fc", "bruno diaz", "Bruno Díaz") for n in (1, 2, 3)]
    rows += [_goal(103, n + 1, "gamma-fc", "carlos rios", "Carlos Ríos") for n in (1, 2, 3)]
    # Mara Vega (Eta FC): 2 goles en 1 partido
    rows += [_goal(108, n, "eta-fc", "mara vega", "Mara Vega") for n in (1, 2)]
    # «Luis Gómez» en dos clubes distintos (homónimos o traspaso): 2 goles en 2 partidos cada uno, sin mezclarse
    rows += [_goal(100, 4, "alfa-fc", "gomez luis", "Luis Gómez"), _goal(109, 2, "alfa-fc", "gomez luis", "Luis Gómez")]
    rows += [_goal(106, 1, "epsilon-fc", "gomez luis", "Luis Gómez"), _goal(110, 1, "epsilon-fc", "gomez luis", "Luis Gómez")]
    # Fabio Lima: 1 gol; Darío Mora: solo un autogol -> no aparece
    rows += [_goal(108, 3, "eta-fc", "fabio lima", "Fabio Lima")]
    rows += [_goal(102, 2, "alfa-fc", "dario mora", "Darío Mora", own=True, scorer_club="gamma-fc")]
    # Liga 3 2025
    rows += [_goal(200, 1, "pegaso-fc", "pepe rojas", "Pepe Rojas"), _goal(203, 1, "pegaso-fc", "pepe rojas", "Pepe Rojas"), _goal(205, 1, "quimera-fc", "quique vela", "Quique Vela")]
    return rows


def _write_world(folder: Path, rows: list[dict]) -> Path:
    """El bundle sintético con la tabla `goals` reemplazada por `rows` (en el release inmutable y en `current`)."""
    release = write_competitions_bundle(folder)
    frame = pd.DataFrame(rows, columns=GOAL_COLUMNS).astype({column: kind for column, kind in COLUMN_TYPES["goals"].items()})
    for target in (release, folder / "current"):
        frame.to_parquet(target / "goals.parquet", index=False)
    return folder


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("api_competitions_scorers")
    inputs = make_web_inputs(root / "inputs")
    liga1 = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, liga1, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    (images / "teams" / "1.png").write_bytes(PNG)
    plain = root / "plain"
    write_competitions_bundle(plain)
    custom = _write_world(root / "custom", _rows())
    return {"root": root, "liga1": liga1, "images": images, "plain": plain, "custom": custom}


@pytest.fixture(scope="module")
def client(world) -> TestClient:
    """La API sobre el bundle con los goleadores escritos a mano."""
    return TestClient(create_app(bundle_dir=world["liga1"], images_dir=world["images"], competitions_dir=world["custom"]))


@pytest.fixture(scope="module")
def plain(world) -> TestClient:
    """La API sobre el mismo bundle que usan las pruebas vecinas, sin tocar sus goles."""
    return TestClient(create_app(bundle_dir=world["liga1"], images_dir=world["images"], competitions_dir=world["plain"]))


@pytest.fixture(scope="module")
def bare(world) -> TestClient:
    return TestClient(create_app(bundle_dir=world["liga1"], images_dir=world["images"], competitions_dir=world["root"] / "no-existe"))


@pytest.fixture(scope="module")
def release(world) -> CompetitionRelease:
    return CompetitionRelease(world["custom"] / "current", images_dir=world["images"])


def _summary(body: dict) -> list[tuple]:
    return [(row["rank"], row["player"], row["club"]["name"], row["goals"]) for row in body["rows"]]


def test_the_top_five_orders_by_goals_then_fewer_matches_with_a_goal_then_name(client: TestClient) -> None:
    body = client.get("/v1/competiciones/liga-2/2025/goleadores").json()

    assert body["liga"] == "liga-2" and body["season"] == 2025
    assert _summary(body) == [
        (1, "Elena Soto", "Zeta FC", 4),
        (2, "Bruno Díaz", "Beta FC", 3),    # 3 goles en 1 partido
        (3, "Carlos Ríos", "Gamma FC", 3),  # igual que Bruno en goles y en partidos con gol: decide el nombre
        (4, "Ana Pérez", "Alfa FC", 3),     # 3 goles en 3 partidos
        (5, "Mara Vega", "Eta FC", 2),      # 2 goles en 1 partido: antes que los Luis Gómez (2 goles en 2 partidos)
    ]


def test_each_row_carries_the_player_key_and_the_club_as_the_api_shows_it(client: TestClient) -> None:
    rows = client.get("/v1/competiciones/liga-2/2025/goleadores").json()["rows"]
    elena, bruno = rows[0], rows[1]

    assert elena["player_key"] == "elena soto" and set(elena) == {"rank", "player", "player_key", "club", "goals"}
    assert elena["club"] == {"key": "zeta-fc", "name": "Zeta FC", "color": elena["club"]["color"], "crest": "/assets/teams/1.png"}   # la filial lleva el escudo del club principal
    assert bruno["club"]["crest"] is None   # Beta FC no tiene imagen de escudo en la carpeta de pruebas
    assert type(elena["goals"]) is int and type(elena["rank"]) is int


def test_an_own_goal_does_not_count_and_a_player_with_only_own_goals_is_absent(client: TestClient) -> None:
    rows = client.get("/v1/competiciones/liga-2/2025/goleadores", params={"limit": 20}).json()["rows"]
    by_name = {(row["player"], row["club"]["key"]): row["goals"] for row in rows}

    assert by_name[("Ana Pérez", "alfa-fc")] == 3   # tiene un autogol más en la tabla: 3, no 4
    assert "Darío Mora" not in {row["player"] for row in rows}


def test_two_clubs_with_a_namesake_are_two_rows_not_one(client: TestClient) -> None:
    rows = client.get("/v1/competiciones/liga-2/2025/goleadores", params={"limit": 20}).json()["rows"]
    luis = [(row["rank"], row["club"]["key"], row["goals"]) for row in rows if row["player_key"] == "gomez luis"]

    assert luis == [(6, "alfa-fc", 2), (7, "epsilon-fc", 2)]   # empate total: desempata la clave del club, siempre igual


def test_the_cut_at_fifth_place_is_deterministic_and_limit_changes_only_the_length(client: TestClient) -> None:
    def names(limit: int) -> list[str]:
        return [f"{row['player']}/{row['club']['key']}" for row in client.get("/v1/competiciones/liga-2/2025/goleadores", params={"limit": limit}).json()["rows"]]

    five, seven = names(5), names(7)
    assert seven[:5] == five and len(five) == 5 and len(seven) == 7
    assert names(6)[-1] == "Luis Gómez/alfa-fc" and seven[-1] == "Luis Gómez/epsilon-fc"
    assert names(5) == five   # misma petición, mismo resultado
    assert len(names(100)) == 8   # Elena, Bruno, Carlos, Ana, Mara, Luis×2 y Fabio: Darío Mora (solo autogol) no está


def test_the_default_limit_is_five(client: TestClient) -> None:
    assert len(client.get("/v1/competiciones/liga-2/2025/goleadores").json()["rows"]) == 5


def test_the_most_frequent_spelling_of_a_name_is_shown(client: TestClient) -> None:
    ana = next(row for row in client.get("/v1/competiciones/liga-2/2025/goleadores").json()["rows"] if row["player_key"] == "ana perez")

    assert ana["player"] == "Ana Pérez"   # dos filas con tilde y una sin ella


def test_a_season_without_goals_has_no_rows_and_each_league_season_is_apart(client: TestClient) -> None:
    empty = client.get("/v1/competiciones/liga-2/2024/goleadores")
    liga3 = client.get("/v1/competiciones/liga-3/2025/goleadores").json()

    assert empty.status_code == 200 and empty.json() == {"liga": "liga-2", "season": 2024, "rows": []}   # 2024 no tiene hojas de partido
    assert _summary(liga3) == [(1, "Pepe Rojas", "Pegaso FC", 2), (2, "Quique Vela", "Quimera FC", 1)]


@pytest.mark.parametrize("path", ["/v1/competiciones/liga-2/2030/goleadores", "/v1/competiciones/liga-3/2024/goleadores"])
def test_a_season_that_does_not_exist_in_that_league_is_404(client: TestClient, path: str) -> None:
    missing = client.get(path)

    assert missing.status_code == 404 and "no hay datos" in missing.json()["detail"]


def test_an_unknown_league_or_a_malformed_season_or_limit_is_422_like_the_neighbours(client: TestClient) -> None:
    assert client.get("/v1/competiciones/liga-4/2025/goleadores").status_code == 422
    assert client.get("/v1/competiciones/liga-2/abc/goleadores").status_code == 422
    for limit in (0, -1, 101, "x"):
        assert client.get("/v1/competiciones/liga-2/2025/goleadores", params={"limit": limit}).status_code == 422


def test_without_a_competitions_bundle_the_endpoint_is_404(bare: TestClient) -> None:
    missing = bare.get("/v1/competiciones/liga-2/2025/goleadores")

    assert missing.status_code == 404 and missing.json()["detail"] == "competiciones no disponibles"


def test_the_endpoint_is_cached_per_release_like_its_neighbours(client: TestClient) -> None:
    first = client.get("/v1/competiciones/liga-2/2025/goleadores")
    again = client.get("/v1/competiciones/liga-2/2025/goleadores", headers={"If-None-Match": first.headers["etag"]})
    other = client.get("/v1/competiciones/liga-2/2025/goleadores", params={"limit": 3})

    assert first.headers["etag"].startswith('W/"20260101_000000:') and first.headers["cache-control"].startswith("public")
    assert again.status_code == 304 and other.status_code == 200 and other.headers["etag"] != first.headers["etag"]


def test_the_pure_function_rejects_a_limit_out_of_range_and_an_unknown_season(release: CompetitionRelease) -> None:
    with pytest.raises(Invalid, match="limit"):
        competitions.top_scorers(release, "liga-2", 2025, 0)
    with pytest.raises(Invalid, match="limit"):
        competitions.top_scorers(release, "liga-2", 2025, competitions.MAX_LIMIT + 1)
    with pytest.raises(NotFound):
        competitions.top_scorers(release, "liga-2", 2030, 5)


def test_on_the_untouched_synthetic_world_the_scorers_come_from_the_real_tables(plain: TestClient) -> None:
    """Sin reescribir `goals`: cada gol del fixture va al titular 1 o 2 del club (`Alfa1`, `Alfa2`...); el autogol de Alfa-Gamma lo marca `Gamma1` y no cuenta."""
    body = plain.get("/v1/competiciones/liga-2/2025/goleadores", params={"limit": 50}).json()

    assert body["rows"][0]["goals"] >= body["rows"][-1]["goals"] >= 1
    assert all(a["goals"] >= b["goals"] for a, b in zip(body["rows"], body["rows"][1:]))
    assert sum(row["goals"] for row in body["rows"]) == 26 - 1   # 26 filas de gol en Liga 2 2025, una es el autogol
    gamma1 = [(row["club"]["key"], row["goals"]) for row in body["rows"] if row["player_key"] == "gamma1 jugador"]
    assert gamma1 == [("gamma-fc", 1)]   # su gol en la 103; el autogol de la 102 (acreditado a Alfa) no suma ni a él ni a Alfa
    assert [row["rank"] for row in body["rows"]] == list(range(1, len(body["rows"]) + 1))
