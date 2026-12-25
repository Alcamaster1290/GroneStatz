"""`/v1/movimientos`, `/v1/clubs/{id}/trayectoria` y `calendar_status`."""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from gronestats.analysis.club_movements import CALENDAR_STATUSES, CSV_COLUMNS, MOVEMENT_GROUPS
from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.competitions_bundle import write_competitions_bundle
from tests.fixtures.web_inputs import PNG, SEASONS, make_web_inputs


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    root = tmp_path_factory.mktemp("api_movements")
    inputs = make_web_inputs(root / "inputs")
    row = {"club_id": "3", "liga": "liga-1", "temporada": SEASONS[0], "tipo": "descenso", "momento": "fin_de_temporada", "fecha": "", "desde_liga": "liga-1", "hacia_liga": "liga-2",
           "motivo": "Último de la tabla acumulada", "partidos_afectados": "", "fuentes": "https://ejemplo.org (2026-12-16)", "confianza": "alta"}
    pd.DataFrame([row], columns=list(CSV_COLUMNS)).to_csv(inputs.analytics_dir / "movimientos_clubes.csv", index=False, encoding="utf-8-sig")
    bundle = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, bundle, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "teams").mkdir(parents=True)
    (images / "players").mkdir()
    (images / "teams" / "1.png").write_bytes(PNG)
    (images / "teams" / "3.webp").write_bytes(PNG)   # el escudo de Gama, el club del movimiento (la extensión no es siempre .png)
    return TestClient(create_app(bundle_dir=bundle, images_dir=images, competitions_dir=root / "sin-competiciones"))


def test_the_page_of_the_league_season_groups_the_movement(client: TestClient) -> None:
    body = client.get("/v1/movimientos", params={"liga": "liga-1", "season": SEASONS[0]}).json()

    assert body["count"] == 1 and [item["club_id"] for item in body["groups"]["descendieron"]] == ["3"]
    item = body["groups"]["descendieron"][0]
    assert item["name"] == "Gama" and item["motivo"] == "Último de la tabla acumulada" and item["hacia_liga"] == "liga-2"
    assert all(not body["groups"][key] for key in body["groups"] if key != "descendieron")


def test_each_movement_carries_the_crest_and_the_color_of_its_club(client: TestClient) -> None:
    item = client.get("/v1/movimientos", params={"liga": "liga-1", "season": SEASONS[0]}).json()["groups"]["descendieron"][0]

    assert item["team_id"] == 3 and item["crest"] == "/assets/teams/3.webp" and item["color"] == "#007a33"  # la web no adivina la ruta ni la extensión
    assert client.get(item["crest"]).status_code == 200  # y la ruta existe


def test_the_next_league_sees_the_arrival(client: TestClient) -> None:
    body = client.get("/v1/movimientos", params={"liga": "liga-2", "season": SEASONS[0] + 1}).json()

    assert [item["club_id"] for item in body["groups"]["llegaron_por_descenso"]] == ["3"]


def test_an_unknown_league_is_a_422_and_an_empty_season_is_not_an_error(client: TestClient) -> None:
    assert client.get("/v1/movimientos", params={"liga": "liga-9", "season": 2025}).status_code == 422
    empty = client.get("/v1/movimientos", params={"liga": "liga-1", "season": 1999}).json()
    assert empty["count"] == 0


def test_the_trajectory_lists_the_seasons_and_the_movements_of_a_club(client: TestClient) -> None:
    body = client.get("/v1/clubs/3/trayectoria").json()

    assert body["club_id"] == "3" and body["name"] == "Gama"
    assert [(row["liga"], row["season"]) for row in body["seasons"]] == [("liga-1", season) for season in SEASONS]
    assert [move["tipo"] for move in body["movements"]] == ["descenso"]
    assert client.get("/v1/clubs/no-existe/trayectoria").status_code == 404


def test_every_listed_match_carries_a_calendar_status(client: TestClient) -> None:
    rows = client.get(f"/v1/seasons/{SEASONS[-1]}/matches").json()["rows"]

    assert rows and {row["calendar_status"] for row in rows} <= set(CALENDAR_STATUSES)


def test_the_contract_of_the_movements_page_is_stable_and_blanks_are_null(client: TestClient) -> None:
    body = client.get("/v1/movimientos", params={"liga": "liga-1", "season": SEASONS[0]}).json()
    item = body["groups"]["descendieron"][0]

    assert set(body) == {"release_id", "liga", "season", "count", "groups"} and body["liga"] == "liga-1" and body["season"] == SEASONS[0]
    assert list(body["groups"]) == list(MOVEMENT_GROUPS) == [
        "ascendieron", "descendieron", "llegaron_por_ascenso", "llegaron_por_descenso", "salieron_en_torneo", "repuestos", "suspendidos",  # los seis de antes, en su orden, y el nuevo al final
    ]
    assert item["fecha"] is None and item["partidos_afectados"] is None  # el CSV las dejó vacías: la web espera null, no ""
    assert {"club_id", "name", "club_key", "team_id", "liga", "season", "tipo", "momento", "desde_liga", "hacia_liga", "motivo", "confianza"} <= set(item)
    assert "fuentes" not in item  # las fuentes viven en el CSV, no salen por la API


@pytest.fixture(scope="module")
def plain_client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    """Un release sin ``movimientos_clubes.csv``: las tablas de movimientos van vacías."""
    root = tmp_path_factory.mktemp("api_movements_plain")
    inputs = make_web_inputs(root / "inputs")
    bundle = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, bundle, seasons=SEASONS, images_dir=inputs.images_dir)
    return TestClient(create_app(bundle_dir=bundle, images_dir=root / "images", competitions_dir=root / "sin-competiciones"))


def test_without_a_csv_the_page_is_empty_but_keeps_all_its_groups(plain_client: TestClient) -> None:
    body = plain_client.get("/v1/movimientos", params={"liga": "liga-1", "season": SEASONS[0]})

    assert body.status_code == 200 and body.json()["count"] == 0 and list(body.json()["groups"]) == list(MOVEMENT_GROUPS)
    trajectory = plain_client.get("/v1/clubs/3/trayectoria").json()
    assert trajectory["movements"] == [] and [row["season"] for row in trajectory["seasons"]] == list(SEASONS)


@pytest.fixture(scope="module")
def competitions_client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    """Liga 1 más el release de competiciones (Liga 2 y 3): Gamma FC se retira de Liga 2 2025 con el torneo en marcha y cita uno de sus partidos."""
    root = tmp_path_factory.mktemp("api_movements_competitions")
    inputs = make_web_inputs(root / "inputs")
    competitions = root / "competiciones"
    write_competitions_bundle(competitions)
    slug = pd.read_parquet(competitions / "current" / "matches.parquet")["slug"].iloc[0]
    row = {"club_id": "gamma-fc", "liga": "liga-2", "temporada": 2025, "tipo": "retiro", "momento": "a_mitad_de_torneo", "fecha": "", "desde_liga": "liga-2", "hacia_liga": "fuera",
           "motivo": "Se retiró con el torneo en marcha", "partidos_afectados": slug, "fuentes": "https://ejemplo.org (2026-12-16)", "confianza": "alta"}
    pd.DataFrame([row], columns=list(CSV_COLUMNS)).to_csv(inputs.analytics_dir / "movimientos_clubes.csv", index=False, encoding="utf-8-sig")
    bundle = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, bundle, seasons=SEASONS, images_dir=inputs.images_dir, competitions_dir=competitions / "current")
    return TestClient(create_app(bundle_dir=bundle, images_dir=root / "images", competitions_dir=competitions))


@pytest.fixture(scope="module")
def reserve_client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    """Zeta FC es una filial: su id de SofaScore (3, el de sus partidos) no tiene imagen y su `crest_id` apunta al escudo de Alfa (1), que sí."""
    root = tmp_path_factory.mktemp("api_movements_reserve")
    inputs = make_web_inputs(root / "inputs")
    competitions = root / "competiciones"
    write_competitions_bundle(competitions)
    row = {"club_id": "3", "liga": "liga-2", "temporada": 2025, "tipo": "descenso", "momento": "fin_de_temporada", "fecha": "", "desde_liga": "liga-2", "hacia_liga": "liga-3",  # club_id 3: el id de SofaScore es su identidad
           "motivo": "Último de la tabla acumulada", "partidos_afectados": "", "fuentes": "https://ejemplo.org (2026-12-16)", "confianza": "alta"}
    pd.DataFrame([row], columns=list(CSV_COLUMNS)).to_csv(inputs.analytics_dir / "movimientos_clubes.csv", index=False, encoding="utf-8-sig")
    bundle = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, bundle, seasons=SEASONS, images_dir=inputs.images_dir, competitions_dir=competitions / "current")
    images = root / "images"
    (images / "teams").mkdir(parents=True)
    (images / "teams" / "1.png").write_bytes(PNG)
    return TestClient(create_app(bundle_dir=bundle, images_dir=images, competitions_dir=competitions))


def test_a_reserve_team_shows_the_crest_of_its_first_team_in_the_movements(reserve_client: TestClient) -> None:
    response = reserve_client.get("/v1/movimientos", params={"liga": "liga-2", "season": 2025})
    item = response.json()["groups"]["descendieron"][0]

    assert (item["club_key"], item["team_id"]) == ("zeta-fc", 3)  # el id real de sus partidos no tiene imagen
    assert item["crest"] == "/assets/teams/1.png"  # el escudo es el de su club principal, como en las páginas de competiciones
    assert reserve_client.get(item["crest"]).status_code == 200
    competitions_release = reserve_client.get("/v1/competiciones").json()["release_id"]
    assert competitions_release in response.headers["etag"]  # la caché también depende del release de competiciones, de donde sale ese escudo


def test_a_reserve_team_that_arrives_in_a_league_it_has_not_played_yet_still_shows_its_first_team_crest(reserve_client: TestClient) -> None:
    """Zeta FC baja a la Liga 3 y no tiene fila en Liga 3 2026: en esa página no se le conoce la clave de la edición (no hay ficha a la que enlazar), pero su escudo es el del club principal."""
    response = reserve_client.get("/v1/movimientos", params={"liga": "liga-3", "season": 2026})
    item = response.json()["groups"]["llegaron_por_descenso"][0]

    assert item["club_id"] == "3" and item["club_key"] is None  # sin clave de la edición: la web no enlaza
    assert item["crest"] == "/assets/teams/1.png"  # y el escudo sigue siendo el del club principal
    assert "latest_key" not in item  # el dato auxiliar no sale por la API


def test_a_club_of_liga_2_leaves_during_the_tournament_and_its_trajectory_shows_it(competitions_client: TestClient) -> None:
    page = competitions_client.get("/v1/movimientos", params={"liga": "liga-2", "season": 2025}).json()
    left = page["groups"]["salieron_en_torneo"]

    assert page["count"] == 1 and [(item["club_id"], item["name"], item["hacia_liga"]) for item in left] == [("gamma-fc", "Gamma FC", "fuera")]
    assert left[0]["team_id"] is None and left[0]["club_key"] == "gamma-fc" and left[0]["partidos_afectados"]
    trajectory = competitions_client.get("/v1/clubs/gamma-fc/trayectoria").json()
    assert [(row["liga"], row["season"]) for row in trajectory["seasons"]] == [("liga-2", 2025)] and [move["tipo"] for move in trajectory["movements"]] == ["retiro"]
    shared = competitions_client.get("/v1/clubs/1/trayectoria").json()  # Alfa tiene el mismo team_id en Liga 1 y en Liga 2: una sola trayectoria
    assert {row["liga"] for row in shared["seasons"]} == {"liga-1", "liga-2"}


def test_the_matches_of_liga_2_carry_a_calendar_status_and_a_walkover_is_awarded(competitions_client: TestClient) -> None:
    base = "/v1/competiciones/liga-2/2025"
    rows = competitions_client.get(f"{base}/partidos", params={"limit": 50}).json()["rows"]
    sheet = competitions_client.get(f"{base}/partidos/2025-05-10-gamma-fc-beta-fc").json()
    club = competitions_client.get(f"{base}/clubes/gamma-fc").json()["matches"]

    assert rows and {row["calendar_status"] for row in rows} <= set(CALENDAR_STATUSES)
    assert {row["calendar_status"] for row in rows if row["walkover"]} == {"awarded"} and {row["calendar_status"] for row in rows if not row["walkover"]} == {"played"}
    assert sheet["walkover"] is True and sheet["calendar_status"] == "awarded"
    assert {(row["walkover"], row["calendar_status"]) for row in club} == {(True, "awarded"), (False, "played")}


@pytest.fixture(scope="module")
def identity_client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    """Como `competitions_client`, pero `club_identidad.csv` renombra a `gamma-fc` como `gamma-historico`: el CSV de movimientos y la API hablan del club con ese id."""
    root = tmp_path_factory.mktemp("api_movements_identity")
    inputs = make_web_inputs(root / "inputs")
    competitions = root / "competiciones"
    write_competitions_bundle(competitions)
    slug = pd.read_parquet(competitions / "current" / "matches.parquet")["slug"].iloc[0]
    row = {"club_id": "gamma-historico", "liga": "liga-2", "temporada": 2025, "tipo": "retiro", "momento": "a_mitad_de_torneo", "fecha": "", "desde_liga": "liga-2", "hacia_liga": "fuera",
           "motivo": "Se retiró con el torneo en marcha", "partidos_afectados": slug, "fuentes": "https://ejemplo.org (2026-12-16)", "confianza": "alta"}
    pd.DataFrame([row], columns=list(CSV_COLUMNS)).to_csv(inputs.analytics_dir / "movimientos_clubes.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame({"club_key": ["gamma-fc"], "club_id": ["gamma-historico"], "nota": ["id estable del club"]}).to_csv(inputs.analytics_dir / "club_identidad.csv", index=False, encoding="utf-8-sig")
    bundle = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, bundle, seasons=SEASONS, images_dir=inputs.images_dir, competitions_dir=competitions / "current")
    return TestClient(create_app(bundle_dir=bundle, images_dir=root / "images", competitions_dir=competitions))


def test_the_bundle_reads_club_identidad_csv_from_the_analytics_folder(identity_client: TestClient) -> None:
    page = identity_client.get("/v1/movimientos", params={"liga": "liga-2", "season": 2025}).json()
    trajectory = identity_client.get("/v1/clubs/gamma-historico/trayectoria").json()

    assert [item["club_id"] for item in page["groups"]["salieron_en_torneo"]] == ["gamma-historico"]
    assert [(row["liga"], row["season"], row["club_key"], row["name"]) for row in trajectory["seasons"]] == [("liga-2", 2025, "gamma-fc", "Gamma FC")]
    assert identity_client.get("/v1/clubs/gamma-fc/trayectoria").json()["club_id"] == "gamma-historico"  # la clave del club también abre su ficha: la web de Liga 2 y 3 conoce la clave, no el id unificado
    assert identity_client.get("/v1/clubs/no-existe/trayectoria").status_code == 404


@pytest.fixture(scope="module")
def renamed_client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    """Gamma FC jugó Liga 2 2024 como `UCV FC` (otra clave, sin team_id) y 2025 como `Gamma FC`: `club_identidad.csv` los junta bajo `gamma-historico`.
    Para construir se parchea una copia del release de competiciones (UCV FC en el grupo final 2024); la API sirve la copia intacta."""
    root = tmp_path_factory.mktemp("api_movements_renamed")
    inputs = make_web_inputs(root / "inputs")
    served, patched = root / "competiciones", root / "para-construir"
    write_competitions_bundle(served)
    write_competitions_bundle(patched)
    for path in patched.glob("**/group_teams.parquet"):
        frame = pd.read_parquet(path)
        old = frame[frame["club_key"] == "gamma-fc"].iloc[[0]].assign(season=2024, phase="definiciones", group_key="final", club_key="ucv-fc")
        pd.concat([frame, old], ignore_index=True).to_parquet(path, index=False)
    for path in patched.glob("**/teams.parquet"):
        frame = pd.read_parquet(path)
        old = frame[frame["club_key"] == "gamma-fc"].iloc[[0]].assign(club_key="ucv-fc", name="UCV FC")
        pd.concat([frame, old], ignore_index=True).to_parquet(path, index=False)
    slug = pd.read_parquet(patched / "current" / "matches.parquet")["slug"].iloc[0]
    rows = [
        {"club_id": "gamma-historico", "liga": "liga-2", "temporada": 2024, "tipo": "retiro", "momento": "antes_del_torneo", "fecha": "", "desde_liga": "liga-2", "hacia_liga": "fuera",
         "motivo": "No se inscribió", "partidos_afectados": "", "fuentes": "https://ejemplo.org (2026-12-16)", "confianza": "alta"},
        {"club_id": "gamma-historico", "liga": "liga-2", "temporada": 2025, "tipo": "retiro", "momento": "a_mitad_de_torneo", "fecha": "", "desde_liga": "liga-2", "hacia_liga": "fuera",
         "motivo": "Se retiró con el torneo en marcha", "partidos_afectados": slug, "fuentes": "https://ejemplo.org (2026-12-16)", "confianza": "alta"},
    ]
    pd.DataFrame(rows, columns=list(CSV_COLUMNS)).to_csv(inputs.analytics_dir / "movimientos_clubes.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame({"club_key": ["gamma-fc", "ucv-fc"], "club_id": ["gamma-historico"] * 2, "nota": ["nombre actual", "se llamaba UCV FC"]}).to_csv(inputs.analytics_dir / "club_identidad.csv", index=False, encoding="utf-8-sig")
    bundle = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, bundle, seasons=SEASONS, images_dir=inputs.images_dir, competitions_dir=patched / "current")
    return TestClient(create_app(bundle_dir=bundle, images_dir=root / "images", competitions_dir=served))


def test_a_renamed_club_is_called_and_linked_by_the_name_and_key_of_the_edition_of_the_page(renamed_client: TestClient) -> None:
    def item(season: int) -> dict:
        return renamed_client.get("/v1/movimientos", params={"liga": "liga-2", "season": season}).json()["groups"]["salieron_en_torneo"][0]

    assert (item(2024)["name"], item(2024)["club_key"]) == ("UCV FC", "ucv-fc")  # el nombre y la ficha de ese año, no los del año más reciente
    assert (item(2025)["name"], item(2025)["club_key"]) == ("Gamma FC", "gamma-fc")
    assert item(2024)["club_id"] == item(2025)["club_id"] == "gamma-historico"


def test_the_trajectory_opens_with_the_id_or_with_any_key_of_the_club(renamed_client: TestClient) -> None:
    by_id = renamed_client.get("/v1/clubs/gamma-historico/trayectoria").json()

    assert [(row["season"], row["club_key"]) for row in by_id["seasons"]] == [(2024, "ucv-fc"), (2025, "gamma-fc")]
    for key in ("ucv-fc", "gamma-fc"):
        assert renamed_client.get(f"/v1/clubs/{key}/trayectoria").json() == by_id
    assert renamed_client.get("/v1/clubs/nadie/trayectoria").status_code == 404


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Ronda 2 (API): ids enteros, nombres nulos, desempates estables y orden por fecha. Un release en memoria: solo lo que leen `movements` y `club_trajectory`.
# ---------------------------------------------------------------------------------------------------------------------------------------------

import duckdb

from gronestats.analysis.club_movements import MOVEMENT_TABLE_COLUMNS, REGISTRY_TABLE_COLUMNS, SEASON_COLUMNS
from gronestats.api import queries


class _MemoryRelease:
    release_id = "memoria"

    def __init__(self, seasons: list[tuple], moves: list[tuple], registry: list[tuple] | None = None) -> None:
        frame = pd.DataFrame(seasons, columns=list(SEASON_COLUMNS)).astype({"team_id": "Int64", "n_matches": "int64", "season": "int64"})
        self._con = duckdb.connect()
        self._con.register("club_seasons", frame)
        self._con.register("club_movements", pd.DataFrame(moves, columns=list(MOVEMENT_TABLE_COLUMNS)).astype({"season": "int64"}))
        self._con.register("club_registry", pd.DataFrame(registry or [], columns=list(REGISTRY_TABLE_COLUMNS)).astype(object))

    def q(self, sql: str, params: list | tuple = ()) -> pd.DataFrame:
        return self._con.execute(sql, list(params)).df()

    crests: dict[int, str] = {}   # id de club -> URL del escudo; el color solo lo tienen los equipos de Liga 1 (``colors``)
    colors: dict[int, str] = {}

    def crest(self, team_id: int | None) -> str | None:
        return self.crests.get(int(team_id)) if team_id is not None else None

    def team(self, team_id: int | None) -> dict | None:
        return {"color": self.colors[int(team_id)]} if team_id is not None and int(team_id) in self.colors else None


def _s(liga: str, season: int, club: str, key: str | None, team: int | None, name: str | None) -> tuple:
    return (liga, season, club, key, team, name, 30, f"{season}-02-01", f"{season}-11-30")


def _m(club: str, fecha: str = "", liga: str = "liga-1", season: int = 2026, tipo: str = "retiro", hacia: str = "fuera") -> tuple:
    return (club, liga, season, tipo, "a_mitad_de_torneo", fecha, liga, hacia, "Se retiró", "", "alta")


SEASON_ROWS = [
    _s("liga-1", 2025, "10", None, 10, "Viejo FC"), _s("liga-1", 2026, "10", None, 10, None),  # su nombre más reciente es nulo: vale el anterior
    _s("liga-2", 2026, "20", "veinte", None, None),  # nunca tuvo nombre ni team_id
    _s("liga-1", 2026, "30", None, 30, "Treinta Uno"), _s("liga-2", 2026, "30", "treinta", 30, "Treinta Dos"),  # dos nombres en la misma temporada
    _s("liga-1", 2026, "41", None, 41, "Mismo"), _s("liga-1", 2026, "42", None, 42, "Mismo"),  # mismo nombre: manda el id
    _s("liga-2", 2025, "50", "cincuenta", None, "Cincuenta"), _s("liga-1", 2026, "50", None, 50, "Cincuenta FC"),  # un año sin team_id y otro con él
]


def _release(reverse: bool = False, moves: list[tuple] | None = None) -> _MemoryRelease:
    rows = SEASON_ROWS[::-1] if reverse else SEASON_ROWS
    return _MemoryRelease(rows, moves if moves is not None else [_m("42"), _m("10"), _m("41"), _m("30"), _m("20"), _m("50")])


@pytest.mark.parametrize("reverse", [False, True])
def test_the_movements_page_has_integer_team_ids_a_name_for_every_club_and_a_stable_order(reverse) -> None:
    page = queries.movements(_release(reverse), "liga-1", 2026)
    items = page["groups"]["salieron_en_torneo"]

    assert [(item["club_id"], item["name"]) for item in items] == [("20", "20"), ("50", "Cincuenta FC"), ("41", "Mismo"), ("42", "Mismo"), ("30", "Treinta Uno"), ("10", "Viejo FC")]
    assert {item["club_id"]: item["team_id"] for item in items} == {"20": None, "50": 50, "41": 41, "42": 42, "30": 30, "10": 10}
    assert all(isinstance(item["team_id"], int) for item in items if item["team_id"] is not None)  # 50, no 50.0
    assert all(item["name"] not in ("None", "nan") for item in items)


@pytest.mark.parametrize("reverse", [False, True])
def test_the_trajectory_has_integer_team_ids_and_a_name_even_when_the_latest_one_is_null(reverse) -> None:
    release = _release(reverse)

    old = queries.club_trajectory(release, "10")
    nameless = queries.club_trajectory(release, "20")
    two = queries.club_trajectory(release, "30")
    mixed = queries.club_trajectory(release, "50")

    assert old["name"] == "Viejo FC" and [row["name"] for row in old["seasons"]] == ["Viejo FC", None]  # el nombre de la ficha es el más reciente que existe; cada año conserva el suyo
    assert nameless["name"] == "20" and nameless["seasons"][0]["team_id"] is None  # sin ningún nombre: el id, nunca «None» ni «nan»
    assert two["name"] == "Treinta Uno"  # el mismo año en dos ligas: gana la de mayor categoría, en cualquier orden de entrada
    assert [row["team_id"] for row in mixed["seasons"]] == [None, 50] and isinstance(mixed["seasons"][1]["team_id"], int)


def test_the_page_lists_by_date_with_the_undated_last_and_ties_by_name_then_id() -> None:
    moves = [_m("41", ""), _m("10", "2026-09-01"), _m("20", "2026-05-01"), _m("42", ""), _m("30", "2026-05-01")]

    items = queries.movements(_release(moves=moves), "liga-1", 2026)["groups"]["salieron_en_torneo"]

    assert [(item["club_id"], item["fecha"]) for item in items] == [("20", "2026-05-01"), ("30", "2026-05-01"), ("10", "2026-09-01"), ("41", None), ("42", None)]


def test_a_club_without_a_crest_file_or_a_team_id_has_a_null_crest_and_only_liga_1_clubs_have_a_color() -> None:
    release = _release(moves=[_m("10"), _m("20"), _m("30")])
    release.crests, release.colors = {10: "/assets/teams/10.webp", 30: "/assets/teams/30.png"}, {10: "#112233"}  # 30 tiene escudo de Liga 2 pero no color; 20 no tiene team_id

    items = {item["club_id"]: item for item in queries.movements(release, "liga-1", 2026)["groups"]["salieron_en_torneo"]}

    assert (items["10"]["crest"], items["10"]["color"]) == ("/assets/teams/10.webp", "#112233")
    assert (items["30"]["crest"], items["30"]["color"]) == ("/assets/teams/30.png", None)
    assert (items["20"]["team_id"], items["20"]["crest"], items["20"]["color"]) == (None, None, None)


RENAMED_ROWS = [
    _s("liga-2", 2024, "60", "ucv-moquegua", None, "UCV Moquegua"), _s("liga-2", 2025, "60", "deportivo-moquegua", 60, "Deportivo Moquegua"), _s("liga-1", 2026, "60", None, 60, "Deportivo Moquegua"),
    _s("liga-1", 2026, "70", None, 70, "Setenta"),
]
RENAMED_MOVES = [
    _m("60", liga="liga-2", season=2024),  # retiro de UCV Moquegua en Liga 2 2024
    _m("60", liga="liga-2", season=2025, tipo="ascenso", hacia="liga-1"),  # ascenso de Deportivo Moquegua en 2025
    _m("60", liga="liga-1", season=2026, tipo="descenso", hacia="liga-2"),  # y baja otra vez: llega a Liga 2 2027, edición que no tiene su fila
]


def _renamed_page(liga: str, season: int) -> dict[str, list[dict]]:
    release = _MemoryRelease(RENAMED_ROWS, RENAMED_MOVES)
    return queries.movements(release, liga, season)["groups"]


def test_each_item_takes_its_name_and_key_from_the_row_of_the_league_and_season_of_the_page() -> None:
    old = _renamed_page("liga-2", 2024)["salieron_en_torneo"][0]
    new = _renamed_page("liga-2", 2025)["ascendieron"][0]
    liga_1 = _renamed_page("liga-1", 2026)["llegaron_por_ascenso"][0]

    assert (old["name"], old["club_key"]) == ("UCV Moquegua", "ucv-moquegua")
    assert (new["name"], new["club_key"]) == ("Deportivo Moquegua", "deportivo-moquegua")
    assert (liga_1["name"], liga_1["club_key"]) == ("Deportivo Moquegua", None)  # la fila de Liga 1 no tiene clave


def test_a_page_without_the_clubs_row_uses_its_latest_name_and_no_key_so_the_web_links_to_nothing() -> None:
    arrived = _renamed_page("liga-2", 2027)["llegaron_por_descenso"][0]

    assert arrived["name"] == "Deportivo Moquegua" and arrived["club_key"] is None  # el más reciente; sin fila en Liga 2 2027 no hay ficha a la que enlazar
    assert arrived["team_id"] == 60


def test_the_trajectory_accepts_a_club_key_when_no_club_has_that_id() -> None:
    release = _release()

    by_key = queries.club_trajectory(release, "veinte")

    assert by_key["club_id"] == "20" and [(row["liga"], row["season"]) for row in by_key["seasons"]] == [("liga-2", 2026)]
    assert queries.club_trajectory(release, "20")["seasons"] == by_key["seasons"]
    with pytest.raises(queries.NotFound):
        queries.club_trajectory(release, "no-existe")


def test_a_club_id_wins_over_a_key_that_looks_the_same_and_two_clubs_sharing_a_key_resolve_to_the_lowest_id() -> None:
    rows = [_s("liga-1", 2026, "9", None, 9, "Nueve"), _s("liga-2", 2026, "88", "9", None, "Ochenta y ocho"), _s("liga-2", 2026, "77", "compartida", None, "Setenta y siete"), _s("liga-2", 2026, "66", "compartida", None, "Sesenta y seis")]
    release = _MemoryRelease(rows, [])

    assert queries.club_trajectory(release, "9")["club_id"] == "9"
    assert queries.club_trajectory(release, "compartida")["club_id"] == "66"


def test_a_before_the_tournament_descent_reaches_the_destination_page_in_its_own_edition() -> None:
    moves = [("10", "liga-2", 2024, "descenso_administrativo", "antes_del_torneo", "", "liga-2", "liga-3", "Descenso administrativo", "", "alta")]
    release = _release(moves=moves)

    def group(liga: str, season: int) -> dict[str, list[str]]:
        return {key: [item["club_id"] for item in items] for key, items in queries.movements(release, liga, season)["groups"].items() if items}

    assert group("liga-2", 2024) == {"descendieron": ["10"]}
    assert group("liga-3", 2024) == {"llegaron_por_descenso": ["10"]}
    assert group("liga-3", 2025) == {}


def test_the_trajectory_lists_its_movements_by_season_then_date() -> None:
    moves = [_m("10", "2026-09-01", season=2026), _m("10", "", season=2025, liga="liga-1"), _m("10", "2026-03-01", season=2026, tipo="expulsion")]

    trajectory = queries.club_trajectory(_release(moves=moves), "10")

    assert [(move["season"], move["fecha"]) for move in trajectory["movements"]] == [(2025, None), (2026, "2026-03-01"), (2026, "2026-09-01")]


def test_the_trajectory_lists_the_moves_of_one_season_in_the_order_they_happen() -> None:
    # Binacional 2025: vuelve por reposición antes del torneo (sin fecha), lo expulsan a mitad (con fecha) y, de seguir, descendería al final.
    moves = [("10", "liga-1", 2026, "expulsion", "a_mitad_de_torneo", "2026-08-19", "liga-1", "liga-2", "Excluido", "", "alta"),
             ("10", "liga-1", 2026, "descenso", "fin_de_temporada", "2026-11-20", "liga-1", "liga-2", "Descendió", "", "alta"),
             ("10", "liga-1", 2026, "reposicion", "antes_del_torneo", "", "liga-2", "liga-1", "Repuesto", "", "alta")]

    trajectory = queries.club_trajectory(_release(moves=moves), "10")

    assert [move["tipo"] for move in trajectory["movements"]] == ["reposicion", "expulsion", "descenso"]


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Ronda 3: suspendidos, clubes del registro (sin plantilla) y llegadas desde la Copa Perú
# ---------------------------------------------------------------------------------------------------------------------------------------------

ADA = ("ada-cajabamba", "liga-2", 2027, "ingreso", "antes_del_torneo", "", "copa-peru", "liga-2", "Campeón de la Copa Perú 2026", "", "alta")
SUSPENDED = ("10", "liga-1", 2027, "suspendido", "antes_del_torneo", "", "liga-1", "liga-1", "Licencia negada; apeló", "", "media")


def test_a_club_of_the_registry_has_its_name_no_key_and_no_crest_and_arrives_by_promotion() -> None:
    release = _MemoryRelease(SEASON_ROWS, [ADA], registry=[("ada-cajabamba", "ADA Cajabamba", None)])

    groups = queries.movements(release, "liga-2", 2027)["groups"]

    assert [item["club_id"] for item in groups["llegaron_por_ascenso"]] == ["ada-cajabamba"] and not groups["repuestos"]
    item = groups["llegaron_por_ascenso"][0]
    assert (item["name"], item["club_key"], item["team_id"], item["crest"], item["color"]) == ("ADA Cajabamba", None, None, None, None)
    assert "registry_crest" not in item  # el dato auxiliar no sale por la API


def test_a_club_of_the_registry_with_a_crest_id_shows_that_crest() -> None:
    release = _MemoryRelease(SEASON_ROWS, [ADA], registry=[("ada-cajabamba", "ADA Cajabamba", "77")])
    release.crests = {77: "/assets/teams/77.png"}

    item = queries.movements(release, "liga-2", 2027)["groups"]["llegaron_por_ascenso"][0]

    assert item["crest"] == "/assets/teams/77.png"


def test_the_name_of_the_season_row_wins_over_the_registry() -> None:
    moves = [_m("10", tipo="retiro")]
    release = _MemoryRelease(SEASON_ROWS, moves, registry=[("10", "Nombre del registro", None)])

    assert queries.movements(release, "liga-1", 2026)["groups"]["salieron_en_torneo"][0]["name"] == "Viejo FC"


def test_the_trajectory_of_a_club_of_the_registry_is_empty_not_a_404() -> None:
    release = _MemoryRelease(SEASON_ROWS, [ADA], registry=[("ada-cajabamba", "ADA Cajabamba", None)])

    trajectory = queries.club_trajectory(release, "ada-cajabamba")

    assert (trajectory["club_id"], trajectory["name"], trajectory["seasons"]) == ("ada-cajabamba", "ADA Cajabamba", [])
    assert [move["tipo"] for move in trajectory["movements"]] == ["ingreso"]
    with pytest.raises(queries.NotFound):
        queries.club_trajectory(release, "no-existe")


def test_a_suspended_club_is_listed_only_in_the_disputed_league_and_season() -> None:
    release = _MemoryRelease(SEASON_ROWS, [SUSPENDED])

    def present(liga: str, season: int) -> dict[str, list[str]]:
        return {key: [item["club_id"] for item in items] for key, items in queries.movements(release, liga, season)["groups"].items() if items}

    assert present("liga-1", 2027) == {"suspendidos": ["10"]}
    assert present("liga-1", 2026) == {} and present("liga-2", 2027) == {}


@pytest.fixture(scope="module")
def registry_client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    """El bundle de verdad con `clubes_registro.csv`: ADA Cajabamba (sin escudo) sube desde la Copa Perú, Delta Copa (escudo 1) sube a Liga 1 y Gama queda suspendido."""
    root = tmp_path_factory.mktemp("api_movements_registry")
    inputs = make_web_inputs(root / "inputs")
    base = {"fecha": "", "partidos_afectados": "", "fuentes": "https://ejemplo.org (2026-12-19)", "momento": "antes_del_torneo"}
    rows = [
        base | {"club_id": "ada-cajabamba", "liga": "liga-2", "temporada": 2027, "tipo": "ingreso", "desde_liga": "copa-peru", "hacia_liga": "liga-2", "motivo": "Campeón de la Copa Perú 2026", "confianza": "alta"},
        base | {"club_id": "delta-copa", "liga": "liga-1", "temporada": 2027, "tipo": "ingreso", "desde_liga": "copa-peru", "hacia_liga": "liga-1", "motivo": "Campeón de la Copa Perú", "confianza": "alta"},
        base | {"club_id": "3", "liga": "liga-1", "temporada": 2027, "tipo": "suspendido", "desde_liga": "liga-1", "hacia_liga": "liga-1", "motivo": "Licencia negada, apeló", "confianza": "media"},
    ]
    pd.DataFrame(rows, columns=list(CSV_COLUMNS)).to_csv(inputs.analytics_dir / "movimientos_clubes.csv", index=False, encoding="utf-8-sig")
    (inputs.analytics_dir / "clubes_registro.csv").write_bytes(
        "﻿club_id,nombre,crest_id,fuente,consultado\r\nada-cajabamba,ADA Cajabamba,,https://ejemplo.org,2026-12-19\r\ndelta-copa,Delta Copa,1,https://ejemplo.org,2026-12-19\r\n".encode("utf-8")
    )
    bundle = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, bundle, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "teams").mkdir(parents=True)
    (images / "teams" / "1.png").write_bytes(PNG)
    return TestClient(create_app(bundle_dir=bundle, images_dir=images, competitions_dir=root / "sin-competiciones"))


def test_the_bundle_publishes_the_registry_and_the_api_names_its_clubs(registry_client: TestClient) -> None:
    liga_2 = registry_client.get("/v1/movimientos", params={"liga": "liga-2", "season": 2027}).json()["groups"]
    liga_1 = registry_client.get("/v1/movimientos", params={"liga": "liga-1", "season": 2027}).json()["groups"]

    ada = liga_2["llegaron_por_ascenso"][0]
    assert (ada["club_id"], ada["name"], ada["club_key"], ada["crest"]) == ("ada-cajabamba", "ADA Cajabamba", None, None)  # sin crest_id: la web pinta el monograma
    delta = liga_1["llegaron_por_ascenso"][0]
    assert (delta["name"], delta["crest"]) == ("Delta Copa", "/assets/teams/1.png")
    assert [(item["club_id"], item["name"]) for item in liga_1["suspendidos"]] == [("3", "Gama")]
    trajectory = registry_client.get("/v1/clubs/ada-cajabamba/trayectoria")
    assert trajectory.status_code == 200 and trajectory.json()["seasons"] == [] and trajectory.json()["name"] == "ADA Cajabamba"
