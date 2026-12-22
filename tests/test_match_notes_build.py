"""``matches.result_note`` y el resultado en mesa (``field_*``/``official_*``, ``result_override``) en los dos constructores y en el detalle de la API (Liga 1 y Liga 2/3), y el conteo «sin motivo documentado».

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
from gronestats.web_bundle.competitions_schema import COLUMN_TYPES, COMPETITIONS_SCHEMA_VERSION
from gronestats.web_bundle.match_notes import MAX_NOTE, NOTES_FILE, SCORE_COLUMNS
from gronestats.web_bundle.schema import SCHEMA_VERSION, TABLES  # la versión sale de la constante: la 1.24.0 (líneas) no debe romper esta prueba
from gronestats.web_bundle.validate import validate_bundle
from tests.fixtures.competitions_bundle import OVERRIDE_PLAYED, OVERRIDE_WALKOVER, RESULT_NOTES, RESULT_OVERRIDES, write_competitions_bundle
from tests.fixtures.competitions_inputs import PENALTY_SEASON, SEASON, make_competition_inputs
from tests.fixtures.web_inputs import NOTE_TEXT, NOTED_MATCH, SEASONS, make_web_inputs

HEADER = ["liga", "temporada", "partido", "motivo", "fuente", "url", "consultado"]
HEADER_MESA = [*HEADER, "cancha", "oficial"]
BASE = "/v1/competiciones/liga-2/2025"
DATED = "2025-05-10-gamma-fc-beta-fc"          # el walkover con fecha del fixture (Gamma FC pierde 0-3 ante Beta FC)
SYNTHETIC = "w-o-delta-fc-alfa-fc"             # uno de los seis que se agregan por el retiro de Delta FC
SEVEN_WALKOVERS = {DATED, "w-o-alfa-fc-delta-fc", "w-o-beta-fc-delta-fc", SYNTHETIC, "w-o-delta-fc-beta-fc", "w-o-delta-fc-gamma-fc", "w-o-gamma-fc-delta-fc"}


def _notes_csv(path: Path, rows: list[list[str]], header: list[str] = HEADER) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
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
    assert manifest["schema_version"] == COMPETITIONS_SCHEMA_VERSION == "1.7.0" and manifest["result_notes"] == {"with_note": 1, "undocumented": 6} and manifest["result_overrides"] == 0
    assert str(matches["result_note"].dtype) == "string" and matches["result_note"].notna().sum() == 1 and "result_note" in COLUMN_TYPES["matches"]
    report = "\n".join(cb.gap_report(assembly))
    assert "sin motivo documentado: 6" in report and "w-o-delta-fc-alfa-fc" in report and DATED not in report


# --- competiciones: el resultado en mesa (cancha y oficial) ----------------------------------------------------------------------

def _played_match(assembly: cb.Assembly) -> pd.Series:
    """El primer partido que no es walkover de Liga 2 2025."""
    matches = assembly.tables["matches"]
    return matches[~matches["walkover"].astype(bool) & (matches["liga"] == "liga-2") & (matches["season"] == SEASON)].iloc[0]


def _mesa_rows(assembly: cb.Assembly) -> tuple[list[list[str]], pd.Series]:
    """Dos filas con resultado en mesa: el walkover con fecha (guardado 0-3 = oficial; se jugó 1-1) y un partido jugado (guardado = cancha; la resolución lo pasó a 9-0)."""
    played = _played_match(assembly)
    cancha = f"{int(played['home_score'])}-{int(played['away_score'])}"
    return [
        ["liga-2", "2025", DATED, "Gamma FC perdió 0-3 por walkover tras jugarse 1-1.", "Wikipedia", "", "", "1-1", "0-3"],
        ["liga-2", "2025", played["slug"], "La Comisión Disciplinaria cambió el resultado en mesa.", "Wikipedia", "", "", cancha, "9-0"],
    ], played


def test_el_resultado_en_mesa_llega_a_las_cuatro_columnas_de_los_dos_partidos_y_a_ninguno_mas(inputs) -> None:
    rows, played = _mesa_rows(_assemble(inputs))
    _notes_csv(inputs.support_dir / NOTES_FILE, rows, HEADER_MESA)
    assembly = _assemble(inputs)
    assert assembly.problems == []
    matches = assembly.tables["matches"]
    assert [str(matches[column].dtype) for column in SCORE_COLUMNS] == ["Int64"] * 4
    by_slug = matches.set_index("slug")
    assert [int(by_slug.loc[DATED, column]) for column in SCORE_COLUMNS] == [1, 1, 0, 3]
    assert [int(by_slug.loc[played["slug"], column]) for column in SCORE_COLUMNS] == [int(played["home_score"]), int(played["away_score"]), 9, 0]
    assert int(matches[list(SCORE_COLUMNS)].notna().any(axis=1).sum()) == 2 and int(matches[list(SCORE_COLUMNS)].notna().all(axis=1).sum()) == 2   # las cuatro juntas
    assert (by_slug.loc[played["slug"], "home_score"], by_slug.loc[played["slug"], "away_score"]) == (played["home_score"], played["away_score"])   # el guardado sigue siendo el de cancha
    assert by_slug.loc[DATED, "result_note"].startswith("Gamma FC perdió 0-3 por walkover tras jugarse 1-1.") and by_slug.loc[played["slug"], "result_note"].endswith("Fuente: Wikipedia.")


def test_el_release_con_resultado_en_mesa_lo_guarda_en_el_parquet_y_lo_cuenta_en_el_manifiesto(inputs, tmp_path: Path) -> None:
    rows, played = _mesa_rows(_assemble(inputs))
    _notes_csv(inputs.support_dir / NOTES_FILE, rows, HEADER_MESA)
    release = cb.write_release(_assemble(inputs), tmp_path / "out", release_id="r1", draft=True)
    manifest = json.loads((release / "manifest.json").read_text(encoding="utf-8"))
    matches = pd.read_parquet(release / "matches.parquet")
    assert manifest["result_overrides"] == 2 and manifest["result_notes"]["with_note"] == 2
    assert list(matches.columns)[-4:] == list(SCORE_COLUMNS) and [str(matches[column].dtype) for column in SCORE_COLUMNS] == ["Int64"] * 4
    assert int(matches["official_home_score"].notna().sum()) == 2


def test_un_resultado_en_mesa_que_no_cuadra_con_el_guardado_detiene_el_release_estricto(inputs, tmp_path: Path) -> None:
    _notes_csv(inputs.support_dir / NOTES_FILE, [["liga-2", "2025", DATED, "Motivo.", "Fuente", "", "", "3-2", "3-0"]], HEADER_MESA)   # el walkover guarda 0-3: no es ni 3-2 ni 3-0
    assembly = _assemble(inputs)
    assert any(DATED in problem and "liga-2" in problem and "2025" in problem and "ni con cancha" in problem for problem in assembly.problems)
    with pytest.raises(ValueError, match="ni con cancha"):
        cb.write_release(assembly, tmp_path / "out", release_id="r1")


def test_sin_las_columnas_nuevas_el_csv_de_siete_columnas_sigue_construyendo_y_las_cuatro_van_nulas(inputs) -> None:
    _notes_csv(inputs.support_dir / NOTES_FILE, [["liga-2", "2025", DATED, "Gamma FC perdió 0-3 por walkover.", "Wikipedia", "", ""]])
    assembly = _assemble(inputs)
    assert assembly.problems == [] and all(assembly.tables["matches"][column].isna().all() for column in SCORE_COLUMNS)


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


def test_el_detalle_de_liga_2_y_3_trae_result_override_con_cancha_y_oficial_y_el_marcador_no_cambia(world) -> None:
    client = world["client"]
    walkover = client.get(f"{BASE}/partidos/{OVERRIDE_WALKOVER}").json()
    assert walkover["result_override"] == {"field": {"home": 1, "away": 1}, "official": {"home": 0, "away": 3}}
    assert (walkover["home"]["score"], walkover["away"]["score"]) == (0, 3)            # el guardado de un walkover ya es el oficial
    played = client.get(f"{BASE}/partidos/{OVERRIDE_PLAYED}").json()
    (field_home, field_away), (official_home, official_away) = RESULT_OVERRIDES[OVERRIDE_PLAYED]
    assert played["result_override"] == {"field": {"home": field_home, "away": field_away}, "official": {"home": official_home, "away": official_away}}
    assert (played["home"]["score"], played["away"]["score"]) == (field_home, field_away)   # home.score/away.score no cambian de significado: son los de cancha
    assert isinstance(played["result_override"]["field"]["home"], int)


def test_un_partido_sin_resultado_en_mesa_trae_result_override_null_tambien_en_la_lista(world) -> None:
    client = world["client"]
    rows = client.get(f"{BASE}/partidos", params={"limit": 100}).json()["rows"]
    other = next(row["slug"] for row in rows if row["slug"] not in RESULT_OVERRIDES)
    plain = client.get(f"{BASE}/partidos/{other}").json()
    assert "result_override" in plain and plain["result_override"] is None
    assert all("result_override" in row for row in rows)                                # cada fila lo trae: el objeto o null, nunca ausente
    assert {row["slug"] for row in rows if row["result_override"] is not None} == set(RESULT_OVERRIDES)
    season = client.get(BASE).json()                                                    # las filas de las series de la temporada pasan por el mismo constructor de fila
    series = [row for phase in season["phases"] for group in phase["groups"] for row in group.get("matches", [])]
    assert series and all("result_override" in row for row in series)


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


# --- Liga 1: el resultado en mesa (cancha y oficial) ------------------------------------------------------------------------

@pytest.fixture(scope="module")
def awarded(world, tmp_path_factory: pytest.TempPathFactory):
    """El mundo de Liga 1 con el partido 2025030 ADJUDICADO 0-3 (en vez de anulado 0-0) y su fila de motivos con cancha 1-0 y oficial 0-3: el guardado ya es el oficial."""
    web = world["inputs"]
    root = tmp_path_factory.mktemp("awarded")
    shutil.copytree(web.data_dir, root / "data")
    shutil.copytree(web.analytics_dir, root / "analytics")
    path = root / "data" / "2025" / "dashboard" / "current" / "matches.parquet"
    frame = pd.read_parquet(path)
    mask = frame["match_id"] == NOTED_MATCH
    frame.loc[mask, "status"] = "awarded"
    frame.loc[mask, "home_score"] = 0
    frame.loc[mask, "away_score"] = 3
    frame.to_parquet(path, index=False)
    _notes_csv(root / "analytics" / NOTES_FILE, [["liga-1", "2025", str(NOTED_MATCH), "La FPF lo adjudicó 3-0 tras suspenderse el partido.", "Wikipedia", "", "", "1-0", "0-3"]], HEADER_MESA)
    out = root / "web"
    release = build_web_bundle(root / "data", root / "analytics", root / "analytics", out, seasons=SEASONS, images_dir=web.images_dir)
    return {"release": release, "client": TestClient(create_app(bundle_dir=out, images_dir=world["root"] / "images", competitions_dir=world["root"] / "competiciones"))}


def test_liga_1_un_adjudicado_con_resultado_en_mesa_lleva_cancha_y_oficial_en_el_parquet_y_ningun_otro_partido(awarded) -> None:
    release = awarded["release"]
    matches = pd.read_parquet(release / "matches.parquet")
    assert list(matches.columns) == list(TABLES["matches"].columns) and list(matches.columns)[-4:] == list(SCORE_COLUMNS)
    assert [str(matches[column].dtype) for column in SCORE_COLUMNS] == ["Int64"] * 4
    row = matches[matches["match_id"] == NOTED_MATCH].iloc[0]
    assert (row["status"], int(row["home_score"]), int(row["away_score"])) == ("awarded", 0, 3)       # el guardado sigue siendo el oficial
    assert [int(row[column]) for column in SCORE_COLUMNS] == [1, 0, 0, 3]                              # cancha 1-0 (anulada) y oficial 0-3 (copia del guardado)
    assert matches[matches["match_id"] != NOTED_MATCH][list(SCORE_COLUMNS)].isna().all().all()
    assert validate_bundle(release) == []
    manifest = json.loads((release / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["schema_version"] == SCHEMA_VERSION and manifest["result_overrides"] == 1 and manifest["result_notes"]["with_note"] == 1


def test_liga_1_sin_resultado_en_mesa_las_cuatro_columnas_van_nulas_en_todo_el_release(world) -> None:
    matches = pd.read_parquet(world["liga1"] / "current" / "matches.parquet")
    assert list(matches.columns)[-4:] == list(SCORE_COLUMNS) and matches[list(SCORE_COLUMNS)].isna().all().all()
    manifest = json.loads((world["liga1"] / "current" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["result_overrides"] == 0


def test_el_detalle_de_liga_1_trae_result_override_y_el_marcador_sigue_siendo_el_oficial(awarded, world) -> None:
    client = awarded["client"]
    match = client.get(f"/v1/matches/{NOTED_MATCH}").json()["match"]
    assert match["result_override"] == {"field": {"home": 1, "away": 0}, "official": {"home": 0, "away": 3}}
    assert (match["home"]["score"], match["away"]["score"]) == (0, 3) and match["status"] == "awarded"      # home.score/away.score no cambian de significado
    other = client.get(f"/v1/matches/{world['inputs'].played[2026][0]}").json()["match"]
    assert "result_override" in other and other["result_override"] is None


def test_el_detalle_de_liga_1_sin_resultado_en_mesa_trae_result_override_null(world) -> None:
    client = world["client"]
    assert client.get(f"/v1/matches/{NOTED_MATCH}").json()["match"]["result_override"] is None          # anulado con nota, pero sin cancha/oficial
    assert client.get(f"/v1/matches/{world['inputs'].played[2026][0]}").json()["match"]["result_override"] is None


@pytest.mark.parametrize(
    ("cancha", "oficial", "needle"),
    [
        ("1-0", "0-0", "no está adjudicado"),                    # el guardado (0-0, anulado) coincide con el oficial, pero no es un adjudicado
        ("0-0", "1-0", "marcador guardado ya es el oficial"),    # el guardado coincide con cancha: en Liga 1 el guardado es el oficial
        ("1-1", "0-3", "ni con cancha"),                         # el guardado no es ninguno de los dos
    ],
)
def test_liga_1_un_resultado_en_mesa_que_no_cuadra_detiene_el_release(world, tmp_path: Path, cancha: str, oficial: str, needle: str) -> None:
    web = world["inputs"]
    shutil.copytree(web.analytics_dir, tmp_path / "analytics")
    _notes_csv(tmp_path / "analytics" / NOTES_FILE, [["liga-1", "2025", str(NOTED_MATCH), "Motivo.", "Fuente", "", "", cancha, oficial]], HEADER_MESA)
    with pytest.raises(ValueError, match=needle):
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


def test_un_release_de_liga_1_anterior_a_la_1_25_0_se_rechaza_con_las_cuatro_columnas_que_faltan(world, tmp_path: Path) -> None:
    old = tmp_path / "old"
    shutil.copytree(world["liga1"] / "current", old)
    matches = pd.read_parquet(old / "matches.parquet").drop(columns=list(SCORE_COLUMNS))
    matches.to_parquet(old / "matches.parquet", index=False)
    assert validate_bundle(old) == [f"matches: faltan columnas {list(SCORE_COLUMNS)}"]      # hay que reconstruir antes de reiniciar la API


def test_un_release_de_competiciones_anterior_a_la_1_4_0_se_rechaza_con_la_columna_que_falta(tmp_path: Path) -> None:
    from gronestats.api.competitions_store import CompetitionStore, check_release

    release = write_competitions_bundle(tmp_path / "bundle")        # el release inmutable: la API abre ese y no la copia `current`
    assert check_release(release) == []
    matches = pd.read_parquet(release / "matches.parquet").drop(columns=["result_note"])
    matches.to_parquet(release / "matches.parquet", index=False)
    assert check_release(release) == ["matches: faltan columnas ['result_note']"]
    assert CompetitionStore(tmp_path / "bundle").release is None                       # la API arranca sin competiciones y Liga 1 sigue igual


def test_un_release_de_competiciones_anterior_a_la_1_5_0_se_rechaza_con_las_cuatro_columnas_que_faltan(tmp_path: Path) -> None:
    from gronestats.api.competitions_store import CompetitionStore, check_release

    release = write_competitions_bundle(tmp_path / "bundle")
    matches = pd.read_parquet(release / "matches.parquet").drop(columns=list(SCORE_COLUMNS))
    matches.to_parquet(release / "matches.parquet", index=False)
    assert check_release(release) == [f"matches: faltan columnas {list(SCORE_COLUMNS)}"]
    assert CompetitionStore(tmp_path / "bundle").release is None


# --- las listas partido a partido muestran lo JUGADO en cancha (con result_override); la tabla y los totales siguen con el oficial --------------------------------------

def _none(value):
    return None if pd.isna(value) else int(value)


def _stored(world) -> pd.DataFrame:
    """``matches`` del bundle de competiciones del fixture, indexado por slug: lo guardado (``home_score``/``away_score``)."""
    return pd.read_parquet(world["root"] / "competiciones" / "current" / "matches.parquet").set_index("slug")


def _row(body: dict, slug: str) -> dict:
    return next(row for row in body["matches"] if row["slug"] == slug)


def test_la_lista_de_liga_2_y_3_muestra_lo_jugado_con_su_result_override_y_el_resto_queda_como_estaba(world) -> None:
    rows = {row["slug"]: row for row in world["client"].get(f"{BASE}/partidos", params={"limit": 100}).json()["rows"]}
    walkover, played = rows[OVERRIDE_WALKOVER], rows[OVERRIDE_PLAYED]
    assert (walkover["home_score"], walkover["away_score"]) == (1, 1) and walkover["walkover"] is True       # guardado 0-3 (el oficial de un walkover); se jugó 1-1
    assert walkover["result_override"] == {"field": {"home": 1, "away": 1}, "official": {"home": 0, "away": 3}}
    assert (played["home_score"], played["away_score"]) == (2, 1)                                             # ni el oficial 0-3 ni el invertido 1-2
    assert played["result_override"] == {"field": {"home": 2, "away": 1}, "official": {"home": 0, "away": 3}}
    assert all(type(value) is int for row in (walkover, played) for value in (row["home_score"], row["away_score"]))
    stored = _stored(world)
    for slug, row in rows.items():
        if slug in RESULT_OVERRIDES:
            continue
        assert row["result_override"] is None, slug                                                           # sin resolución: nulo, no ausente
        assert (row["home_score"], row["away_score"]) == (_none(stored.loc[slug, "home_score"]), _none(stored.loc[slug, "away_score"])), slug   # idéntico a lo guardado


def test_las_filas_de_las_series_de_liga_2_comparten_el_mismo_constructor_de_fila(world) -> None:
    season = world["client"].get(BASE).json()
    series = [row for phase in season["phases"] for group in phase["groups"] for row in group.get("matches", [])]
    stored = _stored(world)
    assert series and all(row["result_override"] is None for row in series)                                   # ningún partido de las series del fixture cambió en mesa
    assert all((row["home_score"], row["away_score"]) == (_none(stored.loc[row["slug"], "home_score"]), _none(stored.loc[row["slug"], "away_score"])) for row in series)


def test_la_pagina_del_club_muestra_lo_jugado_en_cada_fila_con_el_marcador_del_lado_del_club(world) -> None:
    client = world["client"]
    alfa, beta, gamma = (client.get(f"{BASE}/clubes/{club}").json() for club in ("alfa-fc", "beta-fc", "gamma-fc"))
    override = {"field": {"home": 2, "away": 1}, "official": {"home": 0, "away": 3}}
    home, away = _row(alfa, OVERRIDE_PLAYED), _row(beta, OVERRIDE_PLAYED)
    assert (home["condition"], home["gf"], home["gc"], home["result"]) == ("local", 2, 1, "G")                # no el oficial 0-3 (P)
    assert (away["condition"], away["gf"], away["gc"], away["result"]) == ("visita", 1, 2, "P")               # el visitante ve el marcador invertido: 2-1 de local es 1-2 para él
    assert home["result_override"] == away["result_override"] == override                                    # el mismo objeto (local primero) en las dos filas
    lost, won = _row(gamma, OVERRIDE_WALKOVER), _row(beta, OVERRIDE_WALKOVER)
    assert (lost["gf"], lost["gc"], lost["result"], lost["walkover"]) == (1, 1, "E", True)                    # el guardado 0-3 (P) no se muestra: se jugó 1-1
    assert (won["gf"], won["gc"], won["result"]) == (1, 1, "E")
    assert lost["result_override"] == won["result_override"] == {"field": {"home": 1, "away": 1}, "official": {"home": 0, "away": 3}}
    stored = _stored(world)
    for body, club in ((alfa, "alfa-fc"), (beta, "beta-fc"), (gamma, "gamma-fc")):
        for row in body["matches"]:
            if row["slug"] in RESULT_OVERRIDES:
                continue
            is_home = stored.loc[row["slug"], "home_key"] == club
            gf, gc = (stored.loc[row["slug"], "home_score"], stored.loc[row["slug"], "away_score"]) if is_home else (stored.loc[row["slug"], "away_score"], stored.loc[row["slug"], "home_score"])
            assert row["result_override"] is None and (row["gf"], row["gc"]) == (_none(gf), _none(gc)), row["slug"]


def test_el_balance_y_los_tramos_de_los_tecnicos_del_club_siguen_contando_el_guardado(world) -> None:
    """Lo que se compara con la tabla no cambia: ``record`` y los tramos de técnico salen del marcador guardado, no del que muestran las filas."""
    stored = _stored(world).reset_index()
    season = stored[(stored["liga"] == "liga-2") & (stored["season"] == 2025) & stored["home_score"].notna() & stored["away_score"].notna()]
    for club in sorted(set(season["home_key"]) | set(season["away_key"])):
        mine = season[(season["home_key"] == club) | (season["away_key"] == club)]
        is_home = mine["home_key"] == club
        gf, gc = mine["home_score"].where(is_home, mine["away_score"]), mine["away_score"].where(is_home, mine["home_score"])
        wins, draws = int((gf > gc).sum()), int((gf == gc).sum())
        expected = {"pj": len(mine), "g": wins, "e": draws, "p": len(mine) - wins - draws, "gf": int(gf.sum()), "gc": int(gc.sum()), "pts": 3 * wins + draws}
        body = world["client"].get(f"{BASE}/clubes/{club}").json()
        assert body["record"] == expected, club
        stints = [stint for coach in body["coaches"] for stint in coach["stints"]]
        assert (sum(s["g"] for s in stints), sum(s["e"] for s in stints), sum(s["p"] for s in stints), sum(s["pts"] for s in stints)) == (wins, draws, expected["p"], expected["pts"]), club
    gamma = world["client"].get(f"{BASE}/clubes/gamma-fc").json()
    assert _row(gamma, OVERRIDE_WALKOVER)["result"] == "E" and gamma["record"]["p"] >= 1                       # la fila dice E (se jugó 1-1) y el balance sigue contando la derrota 0-3


def test_la_tabla_de_liga_2_y_3_no_cambia_con_las_filas_que_muestran_lo_jugado(world) -> None:
    season = world["client"].get(BASE).json()
    table = pd.read_parquet(world["root"] / "competiciones" / "current" / "standings.parquet")
    served = [(group["group"], row["club"]["key"], row["pj"], row["pg"], row["pe"], row["pp"], row["gf"], row["gc"], row["pts"])
              for phase in season["phases"] for group in phase["groups"] for row in group.get("table", [])]
    mine = table[(table["liga"] == "liga-2") & (table["season"] == 2025)]
    assert served and sorted(served) == sorted((r.group_key, r.club_key, r.pj, r.pg, r.pe, r.pp, r.gf, r.gc, r.pts) for r in mine.itertuples())


def test_el_catalogo_de_liga_1_muestra_lo_jugado_con_result_override_y_el_resto_queda_como_estaba(awarded) -> None:
    client = awarded["client"]
    rows = {row["match_id"]: row for row in client.get("/v1/seasons/2025/matches", params={"limit": 50}).json()["rows"]}
    noted = rows[NOTED_MATCH]
    assert (noted["home_score"], noted["away_score"], noted["status"]) == (1, 0, "awarded")                  # guardado 0-3 (oficial); se jugó 1-0 y se suspendió
    assert noted["result_override"] == {"field": {"home": 1, "away": 0}, "official": {"home": 0, "away": 3}}
    assert type(noted["home_score"]) is int and type(noted["away_score"]) is int
    stored = pd.read_parquet(awarded["release"] / "matches.parquet").set_index("match_id")
    assert len(rows) == 12
    for match_id, row in rows.items():
        if match_id != NOTED_MATCH:
            assert row["result_override"] is None, match_id
            assert (row["home_score"], row["away_score"]) == (_none(stored.loc[match_id, "home_score"]), _none(stored.loc[match_id, "away_score"])), match_id


def test_el_catalogo_de_liga_1_da_el_resultado_del_equipo_con_el_marcador_jugado(awarded) -> None:
    client = awarded["client"]

    def of(team: int, **params) -> dict:
        return {row["match_id"]: row["result"] for row in client.get("/v1/seasons/2025/matches", params={"team_id": team, "limit": 50, **params}).json()["rows"]}

    assert of(1)[NOTED_MATCH] == "G" and of(4)[NOTED_MATCH] == "P"                                           # Alfa (local) gana el 1-0 jugado y Delta (visita) lo pierde; con el 0-3 oficial sería al revés
    assert NOTED_MATCH in of(1, result="win") and NOTED_MATCH not in of(1, result="loss")                    # el filtro por resultado sigue lo que muestra la fila
    assert NOTED_MATCH in of(4, result="loss") and NOTED_MATCH not in of(4, result="win")


def test_el_resumen_del_catalogo_de_liga_1_sigue_siendo_el_oficial_como_la_tabla(awarded) -> None:
    """El resumen del equipo se compara con la tabla: cuenta el 0-3 oficial aunque la fila del partido muestre el 1-0 jugado."""
    client = awarded["client"]
    body = client.get("/v1/seasons/2025/matches", params={"team_id": 1, "tournament": "Apertura", "state": "played", "limit": 50}).json()
    table = next(row for row in client.get("/v1/seasons/2025/standings", params={"tournament": "Apertura"}).json()["rows"] if row["team_id"] == 1)
    assert body["summary"]["team"] == {"wins": table["pg"], "draws": table["pe"], "losses": table["pp"], "goals_for": table["gf"], "goals_against": table["gc"], "points": table["pts"]}
    assert body["summary"]["team"] == {"wins": 1, "draws": 1, "losses": 1, "goals_for": 3, "goals_against": 4, "points": 4}
    assert next(row for row in body["rows"] if row["match_id"] == NOTED_MATCH)["result"] == "G"              # la fila, en cambio, es la jugada
    assert body["summary"]["home_wins"] + body["summary"]["draws"] + body["summary"]["away_wins"] == body["summary"]["matches"] == 3


def test_el_catalogo_de_liga_1_ordena_por_los_goles_que_muestra(awarded) -> None:
    ascending = awarded["client"].get("/v1/seasons/2025/matches", params={"team_id": 1, "tournament": "Apertura", "sort": "goals", "order": "asc", "limit": 50}).json()["rows"]
    assert ascending[0]["match_id"] == NOTED_MATCH                                                           # muestra 1-0 (un gol); con el 0-3 oficial iría al final


def test_la_tira_del_equipo_de_liga_1_muestra_lo_jugado_con_el_marcador_del_lado_del_equipo(awarded) -> None:
    client = awarded["client"]
    alfa = client.get("/v1/teams/1/seasons/2025/matches").json()
    delta = client.get("/v1/teams/4/seasons/2025/matches").json()
    mine = next(game for game in alfa["tournaments"]["Apertura"] if game["match_id"] == NOTED_MATCH)
    theirs = next(game for game in delta["tournaments"]["Apertura"] if game["match_id"] == NOTED_MATCH)
    assert (mine["is_home"], mine["goals_for"], mine["goals_against"], mine["result"]) == (True, 1, 0, "G")
    assert (theirs["is_home"], theirs["goals_for"], theirs["goals_against"], theirs["result"]) == (False, 0, 1, "P")   # la visita ve 1-0 como 0-1 (el oficial 0-3 sería 3-0 y G)
    assert mine["result_override"] == theirs["result_override"] == {"field": {"home": 1, "away": 0}, "official": {"home": 0, "away": 3}}
    assert mine["status"] == "awarded" and mine["calendar_status"] == theirs["calendar_status"]
    stored = pd.read_parquet(awarded["release"] / "matches.parquet").set_index("match_id")
    for body in (alfa, delta):
        for game in (g for games in body["tournaments"].values() for g in games):
            if game["match_id"] == NOTED_MATCH:
                continue
            own, other = ("home_score", "away_score") if game["is_home"] else ("away_score", "home_score")
            assert game["result_override"] is None, game["match_id"]
            assert (game["goals_for"], game["goals_against"]) == (_none(stored.loc[game["match_id"], own]), _none(stored.loc[game["match_id"], other])), game["match_id"]


def test_los_totales_de_la_tira_de_liga_1_siguen_siendo_los_oficiales(awarded) -> None:
    """Los récords por altitud, nivel del rival e importancia (y el historial que los reutiliza) cuentan el 0-3 oficial, como la tabla, aunque la fila muestre el 1-0 jugado."""
    client = awarded["client"]
    body = client.get("/v1/teams/1/seasons/2025/matches").json()
    table = next(row for row in client.get("/v1/seasons/2025/standings", params={"tournament": "Apertura"}).json()["rows"] if row["team_id"] == 1)
    official = {"played": 3, "wins": table["pg"], "draws": table["pe"], "losses": table["pp"], "points": table["pts"], "goals_for": table["gf"], "goals_against": table["gc"]}
    llano = body["altitude"]["tournaments"]["Apertura"]["llano"]
    assert {key: llano[key] for key in official} == official == {"played": 3, "wins": 1, "draws": 1, "losses": 1, "points": 4, "goals_for": 3, "goals_against": 4}
    by_level = body["contexts"]["tournaments"]["Apertura"]["rival_level"]
    assert sum(group["wins"] for group in by_level) == 1 and sum(group["losses"] for group in by_level) == 1 and sum(group["goals_against"] for group in by_level) == 4
    history = client.get("/v1/teams/1/history", params={"tournament": "Apertura"}).json()
    season = next(entry for entry in history["seasons"] if entry["season"] == 2025)
    assert {key: season["altitude"]["llano"][key] for key in official} == official


def test_sin_resultado_en_mesa_las_listas_de_liga_1_traen_result_override_null_y_los_marcadores_guardados(world) -> None:
    client = world["client"]
    stored = pd.read_parquet(world["liga1"] / "current" / "matches.parquet").set_index("match_id")
    rows = client.get("/v1/seasons/2025/matches", params={"limit": 50}).json()["rows"]
    assert len(rows) == 12 and all(row["result_override"] is None for row in rows)
    assert all((row["home_score"], row["away_score"]) == (_none(stored.loc[row["match_id"], "home_score"]), _none(stored.loc[row["match_id"], "away_score"])) for row in rows)
    games = [game for games in client.get("/v1/teams/1/seasons/2025/matches").json()["tournaments"].values() for game in games]
    assert games and all("result_override" in game and game["result_override"] is None for game in games)
