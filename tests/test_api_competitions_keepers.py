"""Arqueros con más porterías a cero de una temporada de Liga 2 o Liga 3: `GET /v1/competiciones/{liga}/{temporada}/porterias-a-cero`.

Esas ligas no registran la posición de nadie, pero el primer titular de la ficha es el arquero (99,9 % en Liga 2 y 100 % en Liga 3 de los casos que se pueden comprobar con las posiciones de
Liga 1). Mismo mundo sintético que `test_api_competitions.py`; para los casos de borde se reescribe la tabla `lineups` con alineaciones a mano (11 titulares con su `seq`), de modo que cada cifra
esperada se lee en el propio test. Marcadores del mundo sintético que se usan (local-visita): 100 alfa 2-1 beta, 101 beta 0-0 alfa, 102 alfa 1-0 gamma, 105 gamma 0-3 beta (walkover),
106 epsilon 1-0 zeta, 107 zeta 2-1 eta, 108 eta 0-2 epsilon, 109 alfa 1-1 epsilon, 110 epsilon 3-0 beta, 112 alfa 1-0 epsilon, 113 epsilon 0-0 alfa, 114 beta 2-1 zeta;
Liga 3: 200 pegaso 1-0 quimera, 201 quimera 2-2 ranger, 202 ranger 0-1 pegaso, 203 pegaso 3-1 sirena, 204 pegaso 2-0 quimera, 205 quimera 1-1 sirena.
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

LINEUP_COLUMNS = list(COLUMN_TYPES["lineups"])


def _side(match_id: int, club: str, keeper: str, name: str, *, starters: int = 11, keeper_out: int | None = None, null_seq: bool = False, sub_keeper: bool = False) -> list[dict]:
    """La lista de un club en un partido: el arquero es el primero de la ficha (`seq` 0) y los demás titulares siguen en orden; `starters` baja a 10 para una lista incompleta,
    `keeper_out` es el minuto en que se va el arquero (un cambio) y `null_seq` deja sin lugar a un titular. Con `sub_keeper` hay un suplente portero que entra en el 70."""
    def row(place: int, key: str, label: str, *, starter: bool = True, m_in: int | None = None, m_out: int | None = None, seq: int | None = None) -> dict:
        return {
            "match_id": match_id, "club_key": club, "player_key": key, "player": label, "shirt": place + 1, "starter": starter, "played": True, "minute_in": m_in, "minute_out": m_out,
            "minutes": 90, "rating": None, "seq": place if seq is None else seq,
        }

    rows = [row(0, keeper, name, m_out=keeper_out)]
    rows += [row(place, f"{club}-j{place}", f"Jugador {club} {place}") for place in range(1, starters)]
    if null_seq:
        rows[-1]["seq"] = None
    if sub_keeper:
        rows.append(row(11, f"{club}-suplente", "Sub Portero", starter=False, m_in=70, seq=11))
    return rows


def _rows() -> list[dict]:
    rows: list[dict] = []
    # Raúl Arce (Alfa FC): 3 porterías a cero en 5 partidos. 100 recibió 1 gol; 101, 102 y 113 sin gol; en el 112 el club no recibió gol pero lo cambiaron en el 60: no cuenta.
    # En el 102 su nombre viene sin tilde: la grafía más frecuente («Raúl Arce») es la que se muestra.
    rows += _side(100, "alfa-fc", "raul arce", "Raúl Arce") + _side(101, "alfa-fc", "raul arce", "Raúl Arce") + _side(102, "alfa-fc", "raul arce", "Raul Arce")
    rows += _side(112, "alfa-fc", "raul arce", "Raúl Arce", keeper_out=60) + _side(113, "alfa-fc", "raul arce", "Raúl Arce")
    # Tomás Vidal (Epsilon FC): 3 en 4 partidos (106, 110 y 113); el 108 (sin gol) trae solo 10 titulares: no se sabe quién es el arquero y no cuenta ni como partido. Un suplente portero no cuenta.
    rows += _side(106, "epsilon-fc", "tomas vidal", "Tomás Vidal", sub_keeper=True) + _side(108, "epsilon-fc", "tomas vidal", "Tomás Vidal", starters=10)
    rows += _side(109, "epsilon-fc", "tomas vidal", "Tomás Vidal") + _side(110, "epsilon-fc", "tomas vidal", "Tomás Vidal") + _side(113, "epsilon-fc", "tomas vidal", "Tomás Vidal")
    # Iván Soto (Beta FC): 1 en 2 partidos. El 105 es un walkover (3-0 de mesa) y no cuenta aunque haya lista.
    rows += _side(101, "beta-fc", "ivan soto", "Iván Soto") + _side(105, "beta-fc", "ivan soto", "Iván Soto") + _side(114, "beta-fc", "ivan soto", "Iván Soto")
    # Zeta FC recibió gol en todos sus partidos: su arquero tiene 0 y no aparece.
    rows += _side(107, "zeta-fc", "zacarias paz", "Zacarías Paz") + _side(114, "zeta-fc", "zacarias paz", "Zacarías Paz")
    # Liga 3: Pedro Gil (Pegaso FC) 2 en 3 partidos; en el 204 un titular sin `seq`: el orden de esa lista no es fiable y el partido no cuenta.
    rows += _side(200, "pegaso-fc", "pedro gil", "Pedro Gil") + _side(202, "pegaso-fc", "pedro gil", "Pedro Gil") + _side(203, "pegaso-fc", "pedro gil", "Pedro Gil")
    rows += _side(204, "pegaso-fc", "pedro gil", "Pedro Gil", null_seq=True)
    # Quimera FC no tuvo ninguna a cero
    rows += _side(201, "quimera-fc", "quino lara", "Quino Lara") + _side(205, "quimera-fc", "quino lara", "Quino Lara")
    return rows


def _write_world(folder: Path, rows: list[dict]) -> Path:
    """El bundle sintético con la tabla `lineups` reemplazada por `rows` (en el release inmutable y en `current`)."""
    release = write_competitions_bundle(folder)
    frame = pd.DataFrame(rows, columns=LINEUP_COLUMNS).astype({column: kind for column, kind in COLUMN_TYPES["lineups"].items()})
    for target in (release, folder / "current"):
        frame.to_parquet(target / "lineups.parquet", index=False)
    return folder


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("api_competitions_keepers")
    inputs = make_web_inputs(root / "inputs")
    liga1 = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, liga1, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    (images / "teams" / "1.png").write_bytes(PNG)
    custom = _write_world(root / "custom", _rows())
    return {"root": root, "liga1": liga1, "images": images, "custom": custom}


@pytest.fixture(scope="module")
def client(world) -> TestClient:
    return TestClient(create_app(bundle_dir=world["liga1"], images_dir=world["images"], competitions_dir=world["custom"]))


@pytest.fixture(scope="module")
def bare(world) -> TestClient:
    return TestClient(create_app(bundle_dir=world["liga1"], images_dir=world["images"], competitions_dir=world["root"] / "no-existe"))


@pytest.fixture(scope="module")
def release(world) -> CompetitionRelease:
    return CompetitionRelease(world["custom"] / "current", images_dir=world["images"])


def _summary(body: dict) -> list[tuple]:
    return [(row["rank"], row["player"], row["club"]["name"], row["clean_sheets"], row["matches"]) for row in body["rows"]]


def test_the_keepers_are_ordered_by_clean_sheets_then_fewer_matches(client: TestClient) -> None:
    body = client.get("/v1/competiciones/liga-2/2025/porterias-a-cero").json()

    assert body["liga"] == "liga-2" and body["season"] == 2025
    assert _summary(body) == [
        (1, "Tomás Vidal", "Épsilon FC", 3, 4),   # 3 a cero en 4 partidos: antes que Raúl, que tiene las mismas 3 en 5
        (2, "Raúl Arce", "Alfa FC", 3, 5),
        (3, "Iván Soto", "Beta FC", 1, 2),
    ]


def test_each_row_carries_the_keys_the_scorers_rows_carry_plus_the_matches_he_kept_goal(client: TestClient) -> None:
    row = client.get("/v1/competiciones/liga-2/2025/porterias-a-cero").json()["rows"][0]

    assert set(row) == {"rank", "player", "player_key", "club", "clean_sheets", "matches"} and row["player_key"] == "tomas vidal"
    assert row["club"]["key"] == "epsilon-fc" and row["club"]["name"] == "Épsilon FC"


def test_the_keeper_is_only_the_first_starter_of_the_list_never_a_defender_or_a_substitute(client: TestClient) -> None:
    names = {row["player"] for row in client.get("/v1/competiciones/liga-2/2025/porterias-a-cero", params={"limit": 100}).json()["rows"]}

    assert names == {"Tomás Vidal", "Raúl Arce", "Iván Soto"}   # ni los 'Jugador ...' que comparten la portería a cero del club, ni el 'Sub Portero'


def test_a_clean_sheet_needs_the_keeper_to_play_the_whole_match(client: TestClient) -> None:
    arce = next(row for row in client.get("/v1/competiciones/liga-2/2025/porterias-a-cero").json()["rows"] if row["player_key"] == "raul arce")

    assert (arce["clean_sheets"], arce["matches"]) == (3, 5)   # el 112 (cambio en el 60) cuenta como partido pero no como portería a cero


def test_a_walkover_and_a_list_without_eleven_distinct_places_count_for_nothing(client: TestClient) -> None:
    rows = {row["player_key"]: row for row in client.get("/v1/competiciones/liga-2/2025/porterias-a-cero").json()["rows"]}

    assert rows["ivan soto"]["matches"] == 2        # el 105 es un walkover
    assert rows["tomas vidal"]["matches"] == 4      # el 108, con 10 titulares, no cuenta ni como partido


def test_a_keeper_that_never_kept_a_clean_sheet_is_absent(client: TestClient) -> None:
    names = {row["player"] for row in client.get("/v1/competiciones/liga-2/2025/porterias-a-cero", params={"limit": 100}).json()["rows"]}

    assert "Zacarías Paz" not in names


def test_the_most_frequent_spelling_of_a_name_is_shown(client: TestClient) -> None:
    names = [row["player"] for row in client.get("/v1/competiciones/liga-2/2025/porterias-a-cero").json()["rows"] if row["player_key"] == "raul arce"]

    assert names == ["Raúl Arce"]   # «Raul Arce» solo aparece en un partido


def test_each_league_season_is_apart_and_a_list_with_a_null_place_does_not_count(client: TestClient) -> None:
    liga3 = client.get("/v1/competiciones/liga-3/2025/porterias-a-cero").json()
    empty = client.get("/v1/competiciones/liga-2/2024/porterias-a-cero")

    assert _summary(liga3) == [(1, "Pedro Gil", "Pegaso FC", 2, 3)]   # el 204 (2-0) trae un titular sin lugar: no cuenta
    assert empty.status_code == 200 and empty.json() == {"liga": "liga-2", "season": 2024, "rows": []}


def test_limit_changes_only_the_length_and_the_default_is_five(client: TestClient) -> None:
    full = client.get("/v1/competiciones/liga-2/2025/porterias-a-cero", params={"limit": 100}).json()["rows"]
    two = client.get("/v1/competiciones/liga-2/2025/porterias-a-cero", params={"limit": 2}).json()["rows"]
    default = client.get("/v1/competiciones/liga-2/2025/porterias-a-cero").json()["rows"]

    assert two == full[:2] and default == full[:5]


@pytest.mark.parametrize("path", ["/v1/competiciones/liga-2/2030/porterias-a-cero", "/v1/competiciones/liga-3/2024/porterias-a-cero"])
def test_a_season_that_does_not_exist_in_that_league_is_404(client: TestClient, path: str) -> None:
    missing = client.get(path)

    assert missing.status_code == 404 and "no hay datos" in missing.json()["detail"]


def test_an_unknown_league_or_a_malformed_season_or_limit_is_422_like_the_neighbours(client: TestClient) -> None:
    assert client.get("/v1/competiciones/liga-4/2025/porterias-a-cero").status_code == 422
    assert client.get("/v1/competiciones/liga-2/abc/porterias-a-cero").status_code == 422
    for limit in (0, -1, 101, "x"):
        assert client.get("/v1/competiciones/liga-2/2025/porterias-a-cero", params={"limit": limit}).status_code == 422


def test_without_a_competitions_bundle_the_endpoint_is_404(bare: TestClient) -> None:
    missing = bare.get("/v1/competiciones/liga-2/2025/porterias-a-cero")

    assert missing.status_code == 404 and missing.json()["detail"] == "competiciones no disponibles"


def test_the_endpoint_is_cached_per_release_like_its_neighbours(client: TestClient) -> None:
    first = client.get("/v1/competiciones/liga-2/2025/porterias-a-cero")
    again = client.get("/v1/competiciones/liga-2/2025/porterias-a-cero", headers={"If-None-Match": first.headers["etag"]})

    assert first.headers["etag"].startswith('W/"20260101_000000:') and first.headers["cache-control"].startswith("public") and again.status_code == 304


def test_the_pure_function_rejects_a_limit_out_of_range_and_an_unknown_season(release: CompetitionRelease) -> None:
    with pytest.raises(Invalid, match="limit"):
        competitions.top_clean_sheets(release, "liga-2", 2025, 0)
    with pytest.raises(Invalid, match="limit"):
        competitions.top_clean_sheets(release, "liga-2", 2025, competitions.MAX_LIMIT + 1)
    with pytest.raises(NotFound):
        competitions.top_clean_sheets(release, "liga-2", 2030, 5)
