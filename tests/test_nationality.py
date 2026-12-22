"""Nacionalidad de los jugadores (``analysis/nationality.py``), la tabla opcional ``player_nationality`` del release (esquema 1.27.0) y el informe ``scripts/extranjeros_por_club.py``.

Todo es sintético: países genéricos (``PE`` es el único con significado, el resto son códigos de ejemplo) e ids inventados. Se prueban la regla del dueño (extranjero = sin ninguna
nacionalidad peruana entre las conocidas; desconocido si no hay ninguna), las reglas de validación, el constructor con y sin el país en el staging, y que un release con y sin la
tabla se valida y se sirve."""

from __future__ import annotations

import importlib.util
import json
import shutil
from pathlib import Path

import pandas as pd
import pytest

from gronestats.analysis.nationality import COLUMNS, nationality_coverage, nationality_errors, nationality_table, parse_country
from gronestats.web_bundle.schema import OPTIONAL_GROUPS, OPTIONAL_TABLES, TABLES
from gronestats.web_bundle.validate import validate_bundle

ROOT = Path(__file__).resolve().parents[1]


def country(code: str) -> str:
    return repr({"alpha2": code, "alpha3": code + "X", "name": f"País {code}", "slug": code.lower()})


def _row(table: pd.DataFrame, player_id: int) -> dict:
    return table.set_index("player_id").loc[player_id].to_dict()


# --- parseo ---------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("value, expected", [
    (country("PE"), "PE"),
    ({"alpha2": "aa"}, "AA"),  # ya leído; se normaliza a mayúsculas
    ("{}", None),
    ("{'alpha2': None}", None),
    ("{'alpha2': 'ABC'}", None),
    ("no es un dict {", None),
    ("['PE']", None),
    ("__import__('os')", None),  # literal_eval no ejecuta nada
    (None, None),
    (float("nan"), None),
])
def test_el_pais_se_lee_sin_lanzar_y_lo_ilegible_queda_ausente(value, expected) -> None:
    assert parse_country(value) == expected


# --- la regla -----------------------------------------------------------------------------------------------------------


def _rows(*items: tuple[int, int, object]) -> pd.DataFrame:
    return pd.DataFrame([{"player_id": player, "season": season, "country": value} for player, season, value in items])


def test_la_regla_del_dueno_en_cada_caso() -> None:
    table = nationality_table(_rows(
        (1, 2025, country("PE")), (1, 2026, country("PE")),          # un solo país, peruano
        (2, 2025, country("AA")), (2, 2025, country("AA")),          # extranjero puro
        (3, 2025, country("AA")), (3, 2025, country("PE")), (3, 2025, country("AA")),  # doble país con uno peruano: peruano
        (4, 2025, "{texto roto"), (4, 2026, country("BB")),          # una fila ilegible no borra la otra
        (5, 2025, "{}"), (5, 2026, None),                            # sin ningún dato: desconocido
        (6, 2025, country("BB")), (6, 2026, country("CC")), (6, 2026, country("CC")),  # cambia entre temporadas: unión
    ))

    assert list(table.columns) == list(COLUMNS) and table["player_id"].tolist() == [1, 2, 3, 4, 5, 6]
    assert _row(table, 1) == {"nationalities": "PE", "main_country": "PE", "is_foreign": False, "seasons": 2, "n_rows": 2}
    assert _row(table, 2) == {"nationalities": "AA", "main_country": "AA", "is_foreign": True, "seasons": 1, "n_rows": 2}
    assert _row(table, 3) == {"nationalities": "AA|PE", "main_country": "AA", "is_foreign": False, "seasons": 1, "n_rows": 3}
    assert _row(table, 4) == {"nationalities": "BB", "main_country": "BB", "is_foreign": True, "seasons": 2, "n_rows": 1}
    five = _row(table, 5)
    assert pd.isna(five["nationalities"]) and pd.isna(five["main_country"]) and pd.isna(five["is_foreign"]) and (five["seasons"], five["n_rows"]) == (2, 0)
    assert _row(table, 6) == {"nationalities": "BB|CC", "main_country": "CC", "is_foreign": True, "seasons": 2, "n_rows": 3}
    assert nationality_errors(table) == []


def test_un_empate_de_frecuencia_lo_gana_la_temporada_mas_reciente_y_luego_el_alfabeto() -> None:
    table = nationality_table(_rows((1, 2025, country("ZZ")), (1, 2026, country("AA")), (2, 2026, country("ZZ")), (2, 2026, country("AA"))))

    assert table.set_index("player_id")["main_country"].tolist() == ["AA", "AA"]


def test_sin_filas_la_tabla_sale_vacia_con_sus_columnas() -> None:
    table = nationality_table(pd.DataFrame(columns=["player_id", "season", "country"]))

    assert table.empty and list(table.columns) == list(COLUMNS)


# --- validación y cobertura -----------------------------------------------------------------------------------------------


def _valid() -> pd.DataFrame:
    return nationality_table(_rows((1, 2026, country("PE")), (2, 2026, country("AA")), (3, 2026, "{}")))


@pytest.mark.parametrize("change, message", [
    (lambda t: t.assign(is_foreign=pd.array([True, True, None], dtype="boolean")), "is_foreign no coincide"),
    (lambda t: t.assign(is_foreign=pd.array([False, True, False], dtype="boolean")), "is_foreign no coincide"),  # sin nacionalidades no puede ser falso
    (lambda t: t.assign(nationalities=pd.array(["pe", "AA", None], dtype="string")), "alpha2"),
    (lambda t: t.assign(nationalities=pd.array(["PE", "BB|AA", None], dtype="string"), main_country=pd.array(["PE", "AA", None], dtype="string")), "alpha2"),
    (lambda t: t.assign(main_country=pd.array(["PE", "BB", None], dtype="string")), "main_country"),
    (lambda t: t.assign(n_rows=[1, 0, 0]), "n_rows"),
    (lambda t: pd.concat([t, t.head(1)], ignore_index=True), "repetidos"),
    (lambda t: t.assign(is_foreign=pd.array(["no", "si", None], dtype=object)), "booleanos"),   # un texto no es un booleano aunque sea «coherente»
])
def test_las_reglas_de_contenido_nombran_lo_roto(change, message) -> None:
    errors = nationality_errors(change(_valid()))

    assert any(message in error for error in errors), errors


def test_la_cobertura_cuenta_solo_jugadores_con_minutos_y_separa_sin_dato_y_sin_fila() -> None:
    player_match = pd.DataFrame({"player_id": [1, 1, 2, 3, 4, 9], "minutesplayed": [90, 10, 45, 30, 0, 12]})  # 4 no jugó; 9 no tiene fila

    assert nationality_coverage(_valid(), player_match) == {"players_with_minutes": 4, "with_data": 2, "without_data": 2, "without_row": 1, "foreign": 1}
    assert nationality_coverage(None, player_match)["without_data"] == 4


# --- el informe por club -------------------------------------------------------------------------------------------------


def _script():
    spec = importlib.util.spec_from_file_location("extranjeros_por_club", ROOT / "scripts" / "extranjeros_por_club.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_el_informe_por_club_pondera_por_minutos_y_cuenta_desconocidos() -> None:
    report = _script()
    player_match = pd.DataFrame([
        {"season": 2026, "team_id": 1, "player_id": 1, "minutesplayed": 90},   # peruano
        {"season": 2026, "team_id": 1, "player_id": 2, "minutesplayed": 60},   # extranjero
        {"season": 2026, "team_id": 1, "player_id": 2, "minutesplayed": 30},   # otro partido del mismo
        {"season": 2026, "team_id": 1, "player_id": 3, "minutesplayed": 0},    # sin minutos: no cuenta
        {"season": 2026, "team_id": 2, "player_id": 3, "minutesplayed": 90},   # sin país: desconocido
        {"season": 2026, "team_id": 2, "player_id": 8, "minutesplayed": 90},   # sin fila: desconocido
    ])
    table = report.foreign_by_club(player_match, _valid(), pd.DataFrame({"team_id": [1, 2], "name": ["Club Uno", "Club Dos"]})).set_index("club")

    assert table.loc["Club Uno", ["players", "foreign", "unknown"]].tolist() == [2, 1, 0]
    assert table.loc["Club Uno", "pct_foreign"] == 50.0  # 90 de 180 minutos
    assert table.loc["Club Dos", ["players", "foreign", "unknown"]].tolist() == [2, 0, 2] and table.loc["Club Dos", "pct_foreign"] == 0.0
    assert "Club Uno" in report.format_report(table.reset_index())


def test_la_fila_de_la_liga_cuenta_una_sola_vez_a_quien_paso_por_dos_clubes() -> None:
    report = _script()
    player_match = pd.DataFrame([
        {"season": 2026, "team_id": 1, "player_id": 2, "minutesplayed": 90},   # extranjero en el club 1...
        {"season": 2026, "team_id": 2, "player_id": 2, "minutesplayed": 45},   # ...y en el club 2
        {"season": 2026, "team_id": 2, "player_id": 1, "minutesplayed": 90},   # peruano
        {"season": 2026, "team_id": 2, "player_id": 3, "minutesplayed": 90},   # sin país
    ])
    teams = pd.DataFrame({"team_id": [1, 2], "name": ["Club Uno", "Club Dos"]})
    clubs, league = report.foreign_by_club(player_match, _valid(), teams), report.foreign_by_season(player_match, _valid())

    assert int(clubs["foreign"].sum()) == 2   # por club, el extranjero cuenta en cada uno
    assert league.loc[0, ["players", "foreign", "unknown"]].tolist() == [3, 1, 1]   # en la liga, una sola vez
    assert league.loc[0, "pct_foreign"] == pytest.approx(100 * 135 / 315, abs=0.05)
    row = next(line for line in report.format_report(clubs, league).splitlines() if line.strip().startswith("(liga)"))
    assert row.split()[:4] == ["(liga)", "3", "1", "1"], row


def test_la_nota_de_la_estimacion_dice_que_la_union_es_retroactiva_y_que_main_country_no_decide() -> None:
    from gronestats.analysis.nationality import ESTIMATE_NOTE

    assert "retroactiv" in ESTIMATE_NOTE and "main_country" in ESTIMATE_NOTE and "doble nacional" in ESTIMATE_NOTE
    assert not any(name in ESTIMATE_NOTE.lower() for name in ("sofascore", "dechalaca", "transfermarkt"))


def test_el_informe_avisa_si_el_release_no_trae_la_tabla(tmp_path: Path) -> None:
    assert _script().main(["--release-dir", str(tmp_path)]) == 2


# --- el release: sin la tabla y con ella -----------------------------------------------------------------------------------


def _minimal_bundle(path: Path, *, schema_version: str) -> None:
    path.mkdir(parents=True, exist_ok=True)
    for index, (name, spec) in enumerate(TABLES.items()):
        pd.DataFrame([{column: index for column in spec.columns}]).to_parquet(path / f"{name}.parquet", index=False)
    (path / "manifest.json").write_text(json.dumps({"schema_version": schema_version, "release_id": "test"}), encoding="utf-8")


def test_la_tabla_va_en_su_propio_grupo_opcional() -> None:
    assert OPTIONAL_GROUPS["nationality"] == ("player_nationality",) and OPTIONAL_TABLES["player_nationality"].key == ("player_id",)
    assert "player_nationality" not in OPTIONAL_GROUPS["preseason"]


def test_un_release_126_sin_la_tabla_valida_y_con_ella_tambien(tmp_path: Path) -> None:
    _minimal_bundle(tmp_path, schema_version="1.26.0")
    assert validate_bundle(tmp_path) == []

    _valid().to_parquet(tmp_path / "player_nationality.parquet", index=False)
    assert validate_bundle(tmp_path) == []

    _valid().assign(is_foreign=pd.array([True, True, None], dtype="boolean")).to_parquet(tmp_path / "player_nationality.parquet", index=False)
    assert any("player_nationality" in error and "is_foreign" in error for error in validate_bundle(tmp_path))

    _valid().drop(columns="main_country").to_parquet(tmp_path / "player_nationality.parquet", index=False)
    assert any("player_nationality" in error and "main_country" in error for error in validate_bundle(tmp_path))


# --- de punta a punta: constructor, validador y API -------------------------------------------------------------------------

from gronestats.web_bundle.build import build_web_bundle  # noqa: E402
from tests.fixtures.web_inputs import PNG, SEASONS, make_web_inputs  # noqa: E402


def _add_countries(data_dir: Path, seasons) -> None:
    """Pone el país en el staging de ``seasons``: el jugador 11 es peruano, el 12 cambia de país entre temporadas, el 21 tiene doble país con uno peruano, el 22 no trae dato
    y el resto es extranjero."""
    for season in seasons:
        path = data_dir / str(season) / "staging" / "player_stats_raw.parquet"
        frame = pd.read_parquet(path)

        def pick(player_id: int, index: int) -> str:
            if player_id == 11:
                return country("PE")
            if player_id == 12:
                return country("AA" if season == SEASONS[0] else "BB")
            if player_id == 21:  # su primera fila de cada temporada dice otro país; las demás, peruano
                return country("PE" if (frame["id"].iloc[:index] == 21).any() else "CC")
            if player_id == 22:
                return "{}"
            return country("DD")

        frame["country"] = [pick(int(player_id), index) for index, player_id in enumerate(frame["id"])]
        frame.to_parquet(path, index=False)


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    root = tmp_path_factory.mktemp("nationality")
    inputs = make_web_inputs(root / "inputs")
    plain = build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, root / "plain", seasons=SEASONS, images_dir=inputs.images_dir, release_id="sin_pais")
    _add_countries(inputs.data_dir, SEASONS)
    full = build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, root / "web", seasons=SEASONS, images_dir=inputs.images_dir, release_id="con_pais")
    (inputs.data_dir / str(SEASONS[0]) / "staging" / "player_stats_raw.parquet").unlink()
    partial = build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, root / "partial", seasons=SEASONS, images_dir=inputs.images_dir, release_id="parcial")
    images = root / "images"
    (images / "teams").mkdir(parents=True)
    (images / "players").mkdir()
    (images / "teams" / "1.png").write_bytes(PNG)
    return {"root": root, "plain": plain, "full": full, "partial": partial, "images": images}


def _manifest(release: Path) -> dict:
    return json.loads((release / "manifest.json").read_text(encoding="utf-8"))


def test_sin_pais_en_el_staging_el_release_sale_sin_la_tabla_y_lo_dice(world) -> None:
    assert not (world["plain"] / "player_nationality.parquet").exists()
    assert validate_bundle(world["plain"]) == []
    info = _manifest(world["plain"])["nationality"]
    assert info["published"] is False and info["seasons_read"] == [] and info["seasons_missing"] == list(SEASONS)


def test_con_pais_la_tabla_aplica_la_regla_valida_y_cuenta_la_cobertura(world) -> None:
    release = world["full"]
    assert validate_bundle(release) == []
    table = pd.read_parquet(release / "player_nationality.parquet").set_index("player_id")
    assert bool(table.loc[11, "is_foreign"]) is False
    assert table.loc[12, "nationalities"] == "AA|BB" and bool(table.loc[12, "is_foreign"]) is True
    assert table.loc[21, "nationalities"] == "CC|PE" and bool(table.loc[21, "is_foreign"]) is False
    assert pd.isna(table.loc[22, "is_foreign"]) and table.loc[22, "n_rows"] == 0
    manifest = _manifest(release)
    info = manifest["nationality"]
    assert info["published"] is True and info["seasons_read"] == list(SEASONS) and info["seasons_missing"] == []
    with_minutes = pd.read_parquet(release / "player_match.parquet").query("minutesplayed > 0")["player_id"].nunique()
    assert info["players_with_minutes"] == with_minutes == info["with_data"] + info["without_data"]
    assert info["without_data"] == 1 and info["foreign"] == with_minutes - 3  # 11 y 21 peruanos, 22 desconocido
    assert "estimación" in info["note"] and manifest["tables"]["player_nationality"] == len(table)
    assert not any(word in json.dumps(info, ensure_ascii=False).lower() for word in ("sofascore", "dechalaca", "transfermarkt"))


def test_si_falta_el_staging_de_una_temporada_la_tabla_sale_con_las_demas(world) -> None:
    info = _manifest(world["partial"])["nationality"]
    assert info["published"] is True and info["seasons_read"] == list(SEASONS[1:]) and info["seasons_missing"] == [SEASONS[0]]
    table = pd.read_parquet(world["partial"] / "player_nationality.parquet").set_index("player_id")
    assert table.loc[12, "nationalities"] == "BB" and (table["seasons"] == 1).all()


def test_la_api_abre_el_release_con_y_sin_la_tabla(world) -> None:
    from fastapi.testclient import TestClient

    from gronestats.api.app import create_app
    from gronestats.api.store import Release

    with_table, without = Release(world["full"]), Release(world["plain"])
    assert "player_nationality" in with_table.optional and "player_nationality" not in without.optional
    assert int(with_table.q("SELECT count(*) AS n FROM player_nationality WHERE is_foreign IS NULL")["n"].iloc[0]) == 1
    for bundle in (world["root"] / "web", world["root"] / "plain"):
        client = TestClient(create_app(bundle_dir=bundle, images_dir=world["images"], competitions_dir=world["root"] / "sin-competiciones"))
        assert client.get("/v1/release").status_code == 200
        assert client.get("/v1/teams").status_code == 200


def test_el_release_126_copiado_sin_la_tabla_sigue_abriendose(world, tmp_path: Path) -> None:
    from gronestats.api.store import Release

    old = tmp_path / "old"
    shutil.copytree(world["full"], old)
    (old / "player_nationality.parquet").unlink()
    manifest = _manifest(old)
    manifest["schema_version"] = "1.26.0"
    (old / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    assert validate_bundle(old) == [] and "player_nationality" not in Release(old).optional
