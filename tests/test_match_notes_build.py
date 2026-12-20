"""``matches.result_note`` en los dos constructores y en el detalle de la API (Liga 1 y Liga 2/3), y el conteo «sin motivo documentado».

Competiciones: ``assemble_competitions`` sobre el mundo sintético de ``tests/fixtures/competitions_inputs.py`` (siete walkovers en Liga 2 2025: el de oficio con fecha
y los seis del retirado Delta FC). Liga 1: ``build_web_bundle`` sobre ``tests/fixtures/web_inputs.py`` (el anulado 2025030 trae su fila en ``partidos_motivos.csv``).
"""

from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from gronestats.api.app import create_app
from gronestats.web_bundle import competitions_build as cb
from gronestats.web_bundle.build import NOTES_REPORT_FILE, build_web_bundle
from gronestats.web_bundle.competitions_schema import COLUMN_TYPES
from gronestats.web_bundle.match_notes import MAX_NOTE, NOTES_FILE
from gronestats.web_bundle.schema import SCHEMA_VERSION, TABLES  # la versión sale de la constante: la 1.24.0 (líneas) no debe romper esta prueba
from gronestats.web_bundle.validate import validate_bundle
from tests.fixtures.competitions_bundle import RESULT_NOTES, write_competitions_bundle
from tests.fixtures.competitions_inputs import PENALTY_SEASON, SEASON, make_competition_inputs
from tests.fixtures.web_inputs import NOTE_TEXT, NOTED_MATCH, SEASONS, make_web_inputs

HEADER = ["liga", "temporada", "partido", "motivo", "fuente", "url", "consultado"]
BASE = "/v1/competiciones/liga-2/2025"
DATED = "2025-05-10-gamma-fc-beta-fc"          # el walkover con fecha del fixture (Gamma FC pierde 0-3 ante Beta FC)
SYNTHETIC = "w-o-delta-fc-alfa-fc"             # uno de los seis que se agregan por el retiro de Delta FC
SEVEN_WALKOVERS = {DATED, "w-o-alfa-fc-delta-fc", "w-o-beta-fc-delta-fc", SYNTHETIC, "w-o-delta-fc-beta-fc", "w-o-delta-fc-gamma-fc", "w-o-gamma-fc-delta-fc"}


def _notes_csv(path: Path, rows: list[list[str]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(HEADER)
        writer.writerows(rows)


def _seasons() -> dict[str, tuple[int, ...]]:
    return {"liga-2": (SEASON, PENALTY_SEASON), "liga-3": (SEASON,)}


# --- competiciones: el constructor ---------------------------------------------------------------------------------------

@pytest.fixture()
def inputs(tmp_path: Path):
    return make_competition_inputs(tmp_path, penalties=True)


def _assemble(inputs) -> cb.Assembly:
    return cb.assemble_competitions(inputs.data_root, inputs.support_dir, seasons=_seasons())


def test_sin_partidos_motivos_la_columna_existe_y_los_siete_walkovers_quedan_sin_motivo(inputs) -> None:
    assembly = _assemble(inputs)
    matches = assembly.tables["matches"]
    assert "result_note" in matches.columns and str(matches["result_note"].dtype) == "string" and matches["result_note"].isna().all()
    assert {item.split(" ", 2)[2] for item in assembly.undocumented_results} == SEVEN_WALKOVERS and len(assembly.undocumented_results) == 7
    assert assembly.problems == []                       # la falta de motivo no detiene nada


def test_cada_nota_llega_solo_a_su_partido_y_el_resto_queda_sin_motivo(inputs) -> None:
    _notes_csv(inputs.support_dir / NOTES_FILE, [
        ["liga-2", "2025", DATED, "Gamma FC perdió 0-3 por walkover.", "futbolperuano.com, consultado 2026-12-16", "https://www.futbolperuano.com/x", "2026-12-16"],
        ["liga-2", "2025", SYNTHETIC, "Delta FC se retiró y la liga le dio por perdidos 3-0 los partidos que le quedaban.", "Wikipedia, consultado 2026-12-16", "", ""],
    ])
    assembly = _assemble(inputs)
    matches = assembly.tables["matches"].set_index("slug")
    assert matches.loc[DATED, "result_note"] == "Gamma FC perdió 0-3 por walkover. Fuente: futbolperuano.com, consultado 2026-12-16."
    assert matches.loc[SYNTHETIC, "result_note"] == "Delta FC se retiró y la liga le dio por perdidos 3-0 los partidos que le quedaban. Fuente: Wikipedia, consultado 2026-12-16."
    assert matches["result_note"].notna().sum() == 2
    assert len(assembly.undocumented_results) == 5 and not any(DATED in item or SYNTHETIC in item for item in assembly.undocumented_results)
    assert assembly.problems == []


def test_el_hash_del_csv_va_en_las_entradas_del_manifiesto(inputs) -> None:
    assert NOTES_FILE in cb.SUPPORT_FILES and len(_assemble(inputs).inputs[NOTES_FILE]) == 8       # también el de solo cabecera que escribe el fixture
    _notes_csv(inputs.support_dir / NOTES_FILE, [["liga-2", "2025", DATED, "Motivo.", "Fuente", "", ""]])
    first = _assemble(inputs).inputs[NOTES_FILE]
    _notes_csv(inputs.support_dir / NOTES_FILE, [["liga-2", "2025", DATED, "Otro motivo.", "Fuente", "", ""]])
    assert _assemble(inputs).inputs[NOTES_FILE] != first


def test_sin_partidos_motivos_csv_el_release_estricto_falla_con_un_mensaje_claro(inputs, tmp_path: Path) -> None:
    (inputs.support_dir / NOTES_FILE).unlink()
    assembly = _assemble(inputs)
    assert any(NOTES_FILE in problem and "no existe" in problem for problem in assembly.problems)
    with pytest.raises(ValueError, match="partidos_motivos.csv: no existe"):
        cb.write_release(assembly, tmp_path / "out", release_id="r1")


def test_una_nota_sobre_un_partido_que_no_es_walkover_detiene_el_release_estricto(inputs, tmp_path: Path) -> None:
    matches = _assemble(inputs).tables["matches"]
    row = matches[~matches["walkover"].astype(bool) & (matches["liga"] == "liga-2") & (matches["season"] == SEASON)].iloc[0]
    _notes_csv(inputs.support_dir / NOTES_FILE, [["liga-2", str(SEASON), row["slug"], "Motivo.", "Fuente", "", ""]])
    assembly = _assemble(inputs)
    assert any(row["slug"] in problem and "no es un walkover" in problem for problem in assembly.problems)
    with pytest.raises(ValueError, match="no es un walkover"):
        cb.write_release(assembly, tmp_path / "out", release_id="r1")


def test_un_partido_del_csv_que_no_existe_en_el_release_detiene_el_release_estricto(inputs, tmp_path: Path) -> None:
    _notes_csv(inputs.support_dir / NOTES_FILE, [["liga-2", "2025", "w-o-no-existe", "Motivo.", "Fuente", "", ""]])
    assembly = _assemble(inputs)
    assert any("w-o-no-existe" in problem and "no existe" in problem for problem in assembly.problems)
    with pytest.raises(ValueError, match="no existe"):
        cb.write_release(assembly, tmp_path / "out", release_id="r1")


def test_una_fila_con_dechalaca_o_demasiado_larga_detiene_el_release_estricto(inputs) -> None:
    _notes_csv(inputs.support_dir / NOTES_FILE, [
        ["liga-2", "2025", DATED, "Lo dice DeChalaca.", "Fuente", "", ""],
        ["liga-2", "2025", SYNTHETIC, "m" * 231, "Fuente", "", ""],
    ])
    problems = _assemble(inputs).problems
    assert len(problems) == 2 and any("dechalaca" in problem.casefold() for problem in problems) and any("231" in problem for problem in problems)


def test_las_notas_de_temporadas_que_no_se_construyen_no_se_juzgan(inputs) -> None:
    _notes_csv(inputs.support_dir / NOTES_FILE, [["liga-3", "2030", "w-o-x-y", "Motivo.", "Fuente", "", ""], ["liga-1", "2025", "14088087", "Motivo.", "Fuente", "", ""]])
    assert _assemble(inputs).problems == []


def test_el_release_borrador_lleva_la_columna_el_conteo_en_el_manifiesto_y_el_informe(inputs, tmp_path: Path) -> None:
    _notes_csv(inputs.support_dir / NOTES_FILE, [["liga-2", "2025", DATED, "Gamma FC perdió 0-3 por walkover.", "Wikipedia", "", ""]])
    assembly = _assemble(inputs)
    release = cb.write_release(assembly, tmp_path / "out", release_id="r1", draft=True)
    manifest = json.loads((release / "manifest.json").read_text(encoding="utf-8"))
    matches = pd.read_parquet(release / "matches.parquet")
    assert manifest["schema_version"] == "1.4.0" and manifest["result_notes"] == {"with_note": 1, "undocumented": 6}
    assert str(matches["result_note"].dtype) == "string" and matches["result_note"].notna().sum() == 1 and "result_note" in COLUMN_TYPES["matches"]
    report = "\n".join(cb.gap_report(assembly))
    assert "sin motivo documentado: 6" in report and "w-o-delta-fc-alfa-fc" in report and DATED not in report


# --- competiciones: el detalle de la API ---------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("result_notes")
    web = make_web_inputs(root / "inputs")
    liga1 = root / "web"
    build_web_bundle(web.data_dir, web.analytics_dir, web.analytics_dir, liga1, seasons=SEASONS, images_dir=web.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    competitions = root / "competiciones"
    write_competitions_bundle(competitions)
    return {"root": root, "inputs": web, "liga1": liga1, "client": TestClient(create_app(bundle_dir=liga1, images_dir=images, competitions_dir=competitions))}


def test_el_detalle_de_liga_2_y_3_trae_result_note_o_null(world) -> None:
    client = world["client"]
    noted = client.get(f"{BASE}/partidos/{DATED}").json()
    assert noted["result_note"] == RESULT_NOTES[DATED]
    other = next(row["slug"] for row in client.get(f"{BASE}/partidos", params={"limit": 100}).json()["rows"] if row["slug"] != DATED)
    plain = client.get(f"{BASE}/partidos/{other}").json()
    assert "result_note" in plain and plain["result_note"] is None


def test_las_listas_de_liga_2_y_3_no_llevan_result_note(world) -> None:
    client = world["client"]
    rows = client.get(f"{BASE}/partidos", params={"limit": 100}).json()["rows"]
    assert any(row["slug"] == DATED for row in rows) and all("result_note" not in row for row in rows)
    assert "result_note" not in json.dumps(client.get(BASE).json())   # la temporada con sus grupos y partidos


# --- Liga 1: el constructor ----------------------------------------------------------------------------------------------

def test_liga_1_result_note_llega_al_partido_anulado_y_a_ningun_otro(world) -> None:
    release = world["liga1"] / "current"
    matches = pd.read_parquet(release / "matches.parquet")
    assert list(matches.columns) == list(TABLES["matches"].columns) and str(matches["result_note"].dtype) == "string"
    noted = matches[matches["result_note"].notna()]
    assert list(noted["match_id"]) == [NOTED_MATCH] and noted.iloc[0]["result_note"] == NOTE_TEXT and noted.iloc[0]["status"] == "annulled"
    assert validate_bundle(release) == []
    manifest = json.loads((release / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["schema_version"] == SCHEMA_VERSION and manifest["result_notes"] == {"with_note": 1, "undocumented": 0}
    assert len(pd.read_csv(release / NOTES_REPORT_FILE, encoding="utf-8-sig")) == 0


def test_liga_1_con_el_csv_sin_filas_el_anulado_cuenta_como_sin_motivo_y_el_aplazado_sin_marcador_no(world, tmp_path: Path) -> None:
    web = world["inputs"]
    shutil.copytree(web.analytics_dir, tmp_path / "analytics")
    _notes_csv(tmp_path / "analytics" / NOTES_FILE, [])                      # solo la cabecera
    release = build_web_bundle(web.data_dir, tmp_path / "analytics", tmp_path / "analytics", tmp_path / "web", seasons=SEASONS, images_dir=web.images_dir)
    manifest = json.loads((release / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["result_notes"] == {"with_note": 0, "undocumented": 1}
    report = pd.read_csv(release / NOTES_REPORT_FILE, encoding="utf-8-sig")
    assert list(report["match_id"]) == [NOTED_MATCH] and list(report["status"]) == ["annulled"]
    assert pd.read_parquet(release / "matches.parquet")["result_note"].isna().all()


def test_liga_1_sin_el_csv_el_release_no_sale_y_el_mensaje_es_claro(world, tmp_path: Path) -> None:
    web = world["inputs"]
    shutil.copytree(web.analytics_dir, tmp_path / "analytics")
    (tmp_path / "analytics" / NOTES_FILE).unlink()
    with pytest.raises(ValueError, match="partidos_motivos.csv: no existe"):
        build_web_bundle(web.data_dir, tmp_path / "analytics", tmp_path / "analytics", tmp_path / "web", seasons=SEASONS, images_dir=web.images_dir)


def test_liga_1_una_nota_sobre_un_partido_jugado_detiene_el_release(world, tmp_path: Path) -> None:
    web = world["inputs"]
    shutil.copytree(web.analytics_dir, tmp_path / "analytics")
    _notes_csv(tmp_path / "analytics" / NOTES_FILE, [["liga-1", "2026", str(web.played[2026][0]), "Motivo.", "Fuente", "", ""]])
    with pytest.raises(ValueError, match="no es un resultado administrativo"):
        build_web_bundle(web.data_dir, tmp_path / "analytics", tmp_path / "analytics", tmp_path / "web", seasons=SEASONS, images_dir=web.images_dir)


def test_liga_1_un_match_id_que_no_existe_detiene_el_release(world, tmp_path: Path) -> None:
    web = world["inputs"]
    shutil.copytree(web.analytics_dir, tmp_path / "analytics")
    _notes_csv(tmp_path / "analytics" / NOTES_FILE, [["liga-1", "2025", "999", "Motivo.", "Fuente", "", ""]])
    with pytest.raises(ValueError, match="999"):
        build_web_bundle(web.data_dir, tmp_path / "analytics", tmp_path / "analytics", tmp_path / "web", seasons=SEASONS, images_dir=web.images_dir)


# --- Liga 1: el detalle de la API -----------------------------------------------------------------------------------------

def test_el_detalle_de_liga_1_trae_result_note_o_null(world) -> None:
    client = world["client"]
    annulled = client.get(f"/v1/matches/{NOTED_MATCH}").json()["match"]
    assert annulled["result_note"] == NOTE_TEXT and len(annulled["result_note"]) <= MAX_NOTE
    other = client.get(f"/v1/matches/{world['inputs'].played[2026][0]}").json()["match"]
    assert "result_note" in other and other["result_note"] is None


def test_las_listas_de_liga_1_no_llevan_result_note(world) -> None:
    client = world["client"]
    catalog = client.get("/v1/seasons/2025/matches", params={"limit": 50}).json()
    assert "result_note" not in json.dumps(catalog) and json.dumps(catalog).count("match_id") > 3
    assert "result_note" not in json.dumps(client.get("/v1/teams/1/seasons/2025/matches").json())


# --- un release anterior (sin la columna) falla con el mensaje de siempre -----------------------------------------------------

def test_un_release_de_liga_1_anterior_a_la_1_23_0_se_rechaza_con_la_columna_que_falta(world, tmp_path: Path) -> None:
    old = tmp_path / "old"
    shutil.copytree(world["liga1"] / "current", old)
    matches = pd.read_parquet(old / "matches.parquet").drop(columns=["result_note"])
    matches.to_parquet(old / "matches.parquet", index=False)
    assert validate_bundle(old) == ["matches: faltan columnas ['result_note']"]      # hay que reconstruir antes de reiniciar la API


def test_un_release_de_competiciones_anterior_a_la_1_4_0_se_rechaza_con_la_columna_que_falta(tmp_path: Path) -> None:
    from gronestats.api.competitions_store import CompetitionStore, check_release

    release = write_competitions_bundle(tmp_path / "bundle")        # el release inmutable: la API abre ese y no la copia `current`
    assert check_release(release) == []
    matches = pd.read_parquet(release / "matches.parquet").drop(columns=["result_note"])
    matches.to_parquet(release / "matches.parquet", index=False)
    assert check_release(release) == ["matches: faltan columnas ['result_note']"]
    assert CompetitionStore(tmp_path / "bundle").release is None                       # la API arranca sin competiciones y Liga 1 sigue igual
