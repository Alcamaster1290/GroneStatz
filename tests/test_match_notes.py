"""``partidos_motivos.csv``: el motivo y la fuente de cada walkover, anulación o adjudicación, y cómo llegan a ``matches.result_note``.

Se prueba el cargador y el validador del CSV, los dos adjuntadores (competiciones y Liga 1) y el conteo «sin motivo documentado».
"""

from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd
import pytest

from gronestats.web_bundle import match_notes as mn

HEADER = ["liga", "temporada", "partido", "motivo", "fuente", "url", "consultado"]


def _write(path: Path, rows: list[dict], header: list[str] = HEADER) -> Path:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=header, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return path


def _row(**over: object) -> dict:
    base = {
        "liga": "liga-2", "temporada": "2026", "partido": "w-o-a-b", "motivo": "El club se retiró el 16 abr 2026 y la liga le dio por perdidos 3-0 los partidos que le quedaban.",
        "fuente": "futbolperuano.com, consultado 2026-12-16", "url": "https://www.futbolperuano.com/x | https://es.wikipedia.org/y", "consultado": "2026-12-16",
    }
    return {**base, **over}


# --- cargador y validador ---------------------------------------------------

def test_sin_archivo_no_hay_notas_ni_errores(tmp_path: Path) -> None:
    assert mn.load_match_notes(tmp_path / "no-existe.csv") == ([], [])


def test_una_fila_valida_se_lee_y_arma_el_texto_con_la_fuente(tmp_path: Path) -> None:
    notes, errors = mn.load_match_notes(_write(tmp_path / "n.csv", [_row()]))
    assert errors == []
    (note,) = notes
    assert (note.liga, note.season, note.match) == ("liga-2", 2026, "w-o-a-b")
    assert note.text == "El club se retiró el 16 abr 2026 y la liga le dio por perdidos 3-0 los partidos que le quedaban. Fuente: futbolperuano.com, consultado 2026-12-16."
    assert note.url == "https://www.futbolperuano.com/x | https://es.wikipedia.org/y" and note.consultado == "2026-12-16"


def test_un_motivo_sin_punto_final_lo_recibe_en_el_texto() -> None:
    assert mn.note_text("Se retiró", "Wikipedia") == "Se retiró. Fuente: Wikipedia."
    assert mn.note_text("¿Se retiró?", "Wikipedia") == "¿Se retiró? Fuente: Wikipedia."


def test_el_texto_mas_largo_permitido_mide_exactamente_trescientos() -> None:
    text = mn.note_text("m" * (mn.MAX_MOTIVO - 1) + ".", "f" * mn.MAX_FUENTE)
    assert len(text) == mn.MAX_NOTE == 300


@pytest.mark.parametrize(
    ("column", "value", "needle"),
    [
        ("motivo", "x" * (mn.MAX_MOTIVO + 1), "motivo"),
        ("fuente", "y" * (mn.MAX_FUENTE + 1), "fuente"),
        ("motivo", "Según DeChalaca se retiró.", "dechalaca"),
        ("motivo", "Según SOFASCORE se retiró.", "sofascore"),
        ("fuente", "dechalaca.com, 2026-12-16", "dechalaca"),
        ("fuente", "SofaScore, 2026-12-16", "sofascore"),
        ("url", "https://www.sofascore.com/partido/1", "sofascore"),
        ("url", "https://dechalaca.com/fichas/1", "dechalaca"),
        ("motivo", "", "motivo"),
        ("fuente", "  ", "fuente"),
        ("liga", "liga-9", "liga"),
        ("temporada", "dos mil", "temporada"),
        ("partido", "", "partido"),
        ("consultado", "16-12-2026", "consultado"),
    ],
)
def test_una_fila_que_rompe_una_regla_se_rechaza_con_su_columna(tmp_path: Path, column: str, value: str, needle: str) -> None:
    notes, errors = mn.load_match_notes(_write(tmp_path / "n.csv", [_row(**{column: value})]))
    assert notes == [] and len(errors) == 1
    assert needle in errors[0].casefold() and "partidos_motivos.csv" in errors[0]


def test_una_fila_de_liga_1_exige_un_match_id_numerico(tmp_path: Path) -> None:
    _, errors = mn.load_match_notes(_write(tmp_path / "n.csv", [_row(liga="liga-1", temporada="2025", partido="2025-08-19-binacional")]))
    assert len(errors) == 1 and "match_id" in errors[0]
    notes, errors = mn.load_match_notes(_write(tmp_path / "ok.csv", [_row(liga="liga-1", temporada="2025", partido="14088087")]))
    assert errors == [] and notes[0].match == "14088087"


def test_un_partido_repetido_en_el_csv_es_error(tmp_path: Path) -> None:
    notes, errors = mn.load_match_notes(_write(tmp_path / "n.csv", [_row(), _row(motivo="Otra versión del motivo.")]))
    assert len(errors) == 1 and "repetido" in errors[0] and "w-o-a-b" in errors[0]
    assert len(notes) == 1   # la primera queda; el error detiene el release de todos modos


def test_el_mismo_partido_en_otra_temporada_o_liga_no_es_repetido(tmp_path: Path) -> None:
    rows = [_row(), _row(temporada="2025"), _row(liga="liga-3")]
    notes, errors = mn.load_match_notes(_write(tmp_path / "n.csv", rows))
    assert errors == [] and len(notes) == 3


def test_faltan_columnas_y_url_o_consultado_pueden_ir_vacios(tmp_path: Path) -> None:
    _, errors = mn.load_match_notes(_write(tmp_path / "n.csv", [{"liga": "liga-2", "temporada": "2026", "partido": "x", "motivo": "m.", "fuente": "f"}], header=["liga", "temporada", "partido", "motivo", "fuente"]))
    assert len(errors) == 1 and "url" in errors[0] and "consultado" in errors[0]
    notes, errors = mn.load_match_notes(_write(tmp_path / "ok.csv", [_row(url="", consultado="")]))
    assert errors == [] and notes[0].url == "" and notes[0].consultado == ""


def test_cada_error_dice_la_fila_del_archivo(tmp_path: Path) -> None:
    _, errors = mn.load_match_notes(_write(tmp_path / "n.csv", [_row(), _row(partido="otro", motivo="x" * 300)]))
    assert len(errors) == 1 and "fila 3" in errors[0]


# --- competiciones -------------------------------------------------------------

def _competition_matches() -> pd.DataFrame:
    return pd.DataFrame({
        "liga": ["liga-2", "liga-2", "liga-3", "liga-2", "liga-2"], "season": [2026, 2026, 2026, 2025, 2026],
        "slug": ["w-o-a-b", "w-o-c-d", "w-o-a-b", "w-o-e-f", "jugado"], "walkover": [True, True, True, True, False],
    })


def _note(match: str, liga: str = "liga-2", season: int = 2026, motivo: str = "Motivo.", fuente: str = "Fuente corta") -> mn.MatchNote:
    return mn.MatchNote(liga, season, match, motivo, fuente, "", "")


def test_result_note_llega_solo_al_partido_de_su_liga_y_temporada() -> None:
    out, errors, undocumented = mn.attach_competition_notes(_competition_matches(), [_note("w-o-a-b")], {("liga-2", 2026), ("liga-3", 2026), ("liga-2", 2025)})
    assert errors == []
    assert list(out["result_note"].isna()) == [False, True, True, True, True]   # el w-o-a-b de liga-3 NO recibe la nota de liga-2
    assert out.loc[0, "result_note"] == "Motivo. Fuente: Fuente corta."
    assert str(out["result_note"].dtype) == "string"
    assert list(out.columns)[:4] == ["liga", "season", "slug", "walkover"]    # no reordena lo que ya había


def test_un_partido_del_csv_que_no_existe_en_el_release_es_error() -> None:
    _, errors, _ = mn.attach_competition_notes(_competition_matches(), [_note("w-o-no-existe")], {("liga-2", 2026)})
    assert len(errors) == 1 and "w-o-no-existe" in errors[0] and "no existe" in errors[0]


def test_una_nota_de_otra_temporada_o_de_liga_1_no_se_juzga_en_este_ensamblado() -> None:
    notes = [_note("w-o-e-f", season=2025), _note("14088087", liga="liga-1", season=2025)]
    out, errors, _ = mn.attach_competition_notes(_competition_matches(), notes, {("liga-2", 2026)})
    assert errors == [] and out["result_note"].isna().all()


def test_el_conteo_sin_motivo_documentado_solo_cuenta_walkovers_sin_nota() -> None:
    out, errors, undocumented = mn.attach_competition_notes(_competition_matches(), [_note("w-o-a-b")], {("liga-2", 2026), ("liga-3", 2026), ("liga-2", 2025)})
    assert errors == []
    assert undocumented == ["liga-2 2025 w-o-e-f", "liga-2 2026 w-o-c-d", "liga-3 2026 w-o-a-b"]    # ordenado; el partido jugado sin nota no cuenta


def test_sin_notas_todos_los_walkovers_quedan_sin_motivo_y_la_columna_existe_igual() -> None:
    out, errors, undocumented = mn.attach_competition_notes(_competition_matches(), [], {("liga-2", 2026), ("liga-3", 2026), ("liga-2", 2025)})
    assert errors == [] and len(undocumented) == 4
    assert "result_note" in out.columns and out["result_note"].isna().all() and str(out["result_note"].dtype) == "string"


def test_una_nota_de_texto_demasiado_largo_se_rechaza_tambien_al_adjuntar() -> None:
    long_note = _note("w-o-a-b", motivo="m" * 280)
    _, errors, _ = mn.attach_competition_notes(_competition_matches(), [long_note], {("liga-2", 2026)})
    assert any("300" in error for error in errors)


# --- Liga 1 --------------------------------------------------------------------

def _liga1_matches() -> pd.DataFrame:
    return pd.DataFrame({
        "season": [2025, 2025, 2025, 2023, 2023, 2026, 2025],
        "match_id": [1, 2, 3, 4, 5, 6, 7],
        "status": ["annulled", "awarded", "finished", "canceled", "postponed", "postponed", pd.NA],
        "home_score": [0, 0, 2, 3, 3, pd.NA, 1], "away_score": [0, 3, 1, 0, 0, pd.NA, 1],
    })


def test_liga_1_result_note_llega_por_match_id_y_el_texto_se_arma_igual() -> None:
    out, errors, undocumented = mn.attach_liga1_notes(_liga1_matches(), [_note("1", "liga-1", 2025, "Anulado por la FPF.", "Wikipedia")], {2023, 2025, 2026})
    assert errors == []
    assert out.set_index("match_id").loc[1, "result_note"] == "Anulado por la FPF. Fuente: Wikipedia."
    assert out["result_note"].notna().sum() == 1 and str(out["result_note"].dtype) == "string"


def test_liga_1_cuenta_sin_motivo_anulados_adjudicados_y_administrativos_con_marcador() -> None:
    out, errors, undocumented = mn.attach_liga1_notes(_liga1_matches(), [_note("1", "liga-1", 2025)], {2023, 2025, 2026})
    # 2 adjudicado, 4 y 5 son 3-0 administrativos de 2023; el 6 está aplazado SIN marcador (aún no se juega: no es un resultado) y el 3 y el 7 se jugaron
    assert undocumented == [2, 4, 5]


def test_liga_1_un_partido_inexistente_o_de_otra_temporada_es_error() -> None:
    _, errors, _ = mn.attach_liga1_notes(_liga1_matches(), [_note("999", "liga-1", 2025)], {2025})
    assert len(errors) == 1 and "999" in errors[0] and "no existe" in errors[0]
    _, errors, _ = mn.attach_liga1_notes(_liga1_matches(), [_note("1", "liga-1", 2024)], {2024, 2025})
    assert len(errors) == 1 and "2025" in errors[0] and "2024" in errors[0]    # el partido 1 es de 2025, no de 2024


def test_liga_1_ignora_las_notas_de_temporadas_que_no_se_construyen_y_de_liga_2_y_3() -> None:
    notes = [_note("1", "liga-1", 2025), _note("w-o-a-b", "liga-2", 2026)]
    out, errors, _ = mn.attach_liga1_notes(_liga1_matches(), notes, {2023})
    assert errors == [] and out["result_note"].isna().all()


def test_liga_1_sin_la_columna_status_no_cuenta_nada() -> None:
    frame = _liga1_matches().drop(columns=["status"])
    out, errors, undocumented = mn.attach_liga1_notes(frame, [], {2025})
    assert errors == [] and undocumented == [] and "result_note" in out.columns


# --- la nota solo va en un resultado administrativo, y el archivo es obligatorio para construir -------------------------------

def test_una_nota_sobre_un_partido_normal_de_liga_2_o_3_es_error() -> None:
    _, errors, _ = mn.attach_competition_notes(_competition_matches(), [_note("jugado")], {("liga-2", 2026)})
    assert len(errors) == 1 and "jugado" in errors[0] and "walkover" in errors[0]


def test_una_nota_sobre_un_walkover_vale_y_sobre_uno_normal_no_deja_pasar_el_texto() -> None:
    out, errors, _ = mn.attach_competition_notes(_competition_matches(), [_note("w-o-a-b"), _note("jugado")], {("liga-2", 2026)})
    assert len(errors) == 1 and out["result_note"].notna().sum() == 1    # la del walkover entra y la otra no


@pytest.mark.parametrize("match_id", [3, 6, 7])
def test_una_nota_sobre_un_partido_de_liga_1_que_no_es_administrativo_es_error(match_id: int) -> None:
    """3 se jugó (finished), 6 está aplazado sin marcador (aún no es un resultado) y 7 no tiene estado."""
    season = int(_liga1_matches().set_index("match_id").loc[match_id, "season"])
    _, errors, _ = mn.attach_liga1_notes(_liga1_matches(), [_note(str(match_id), "liga-1", season)], {2023, 2025, 2026})
    assert len(errors) == 1 and str(match_id) in errors[0] and "administrativo" in errors[0]


@pytest.mark.parametrize("match_id", [1, 2, 4, 5])
def test_una_nota_sobre_un_anulado_un_adjudicado_o_un_3_0_administrativo_de_liga_1_vale(match_id: int) -> None:
    season = int(_liga1_matches().set_index("match_id").loc[match_id, "season"])
    out, errors, _ = mn.attach_liga1_notes(_liga1_matches(), [_note(str(match_id), "liga-1", season)], {2023, 2025, 2026})
    assert errors == [] and out["result_note"].notna().sum() == 1


def test_sin_archivo_y_con_required_es_un_error_claro_y_sin_required_sigue_vacio(tmp_path: Path) -> None:
    missing = tmp_path / "partidos_motivos.csv"
    notes, errors = mn.load_match_notes(missing, required=True)
    assert notes == [] and len(errors) == 1 and "partidos_motivos.csv" in errors[0] and "no existe" in errors[0] and str(tmp_path) in errors[0]
    assert mn.load_match_notes(missing) == ([], [])
    _write(missing, [])                                                       # solo la cabecera: vale, no hay notas
    assert mn.load_match_notes(missing, required=True) == ([], [])


# --- resultado en mesa: ``cancha`` y ``oficial`` (marcador de cancha anulado y marcador oficial) -----------------------------

HEADER_MESA = [*HEADER, "cancha", "oficial"]
SCORES = ("field_home_score", "field_away_score", "official_home_score", "official_away_score")


def test_un_csv_de_siete_columnas_sigue_valiendo_y_sus_notas_no_traen_resultado_en_mesa(tmp_path: Path) -> None:
    notes, errors = mn.load_match_notes(_write(tmp_path / "n.csv", [_row()]))
    assert errors == [] and notes[0].cancha == "" and notes[0].oficial == "" and notes[0].has_override is False
    assert notes[0].field_score is None and notes[0].official_score is None


def test_las_columnas_cancha_y_oficial_vacias_son_una_fila_sin_resultado_en_mesa(tmp_path: Path) -> None:
    notes, errors = mn.load_match_notes(_write(tmp_path / "n.csv", [_row(cancha="", oficial="")], header=HEADER_MESA))
    assert errors == [] and notes[0].has_override is False and notes[0].field_score is None


def test_una_fila_con_cancha_y_oficial_trae_los_dos_marcadores_local_primero(tmp_path: Path) -> None:
    notes, errors = mn.load_match_notes(_write(tmp_path / "n.csv", [_row(cancha=" 1-1 ", oficial="0-3")], header=HEADER_MESA))
    assert errors == []
    (note,) = notes
    assert note.has_override and note.cancha == "1-1" and note.oficial == "0-3"
    assert note.field_score == (1, 1) and note.official_score == (0, 3)


@pytest.mark.parametrize(
    ("cancha", "oficial", "needle"),
    [
        ("1-1", "", "oficial"),                   # van las dos o ninguna
        ("", "0-3", "cancha"),
        ("1:1", "0-3", "cancha"),                 # formato G-G
        ("1-1", "0 - 3", "oficial"),
        ("uno-1", "0-3", "cancha"),
        ("1-", "0-3", "cancha"),
        ("1-1", "-3", "oficial"),
        ("1-1", "0-3-1", "oficial"),
        ("١-١", "0-3", "cancha"),                 # dígitos que no son ASCII
        ("1-1", "1-1", "iguales"),                # una resolución cambia el resultado: deben diferir
        ("01-1", "1-1", "cancha"),                # canónico: sin ceros a la izquierda
        ("1-1", "00-3", "oficial"),
        ("1-1", "0-03", "oficial"),
        ("1-1", "0-1000", "oficial"),             # hasta tres cifras: «99999999999999999999-3» no es un marcador
        ("99999999999999999999-3", "0-3", "cancha"),
        ("1 -1", "0-3", "cancha"),                # sin espacios dentro (los de los bordes el cargador los recorta)
    ],
)
def test_cancha_y_oficial_se_rechazan_si_falta_una_tienen_otro_formato_o_son_iguales(tmp_path: Path, cancha: str, oficial: str, needle: str) -> None:
    notes, errors = mn.load_match_notes(_write(tmp_path / "n.csv", [_row(cancha=cancha, oficial=oficial)], header=HEADER_MESA))
    assert notes == [] and len(errors) == 1
    assert needle in errors[0] and "partidos_motivos.csv fila 2" in errors[0]


def test_un_encabezado_con_solo_una_de_las_dos_columnas_es_error(tmp_path: Path) -> None:
    _, errors = mn.load_match_notes(_write(tmp_path / "n.csv", [_row(cancha="1-1")], header=[*HEADER, "cancha"]))
    assert len(errors) == 1 and "oficial" in errors[0] and "cancha" in errors[0]


def test_una_fila_con_resultado_en_mesa_sigue_sujeta_a_las_reglas_de_la_nota(tmp_path: Path) -> None:
    rows = [_row(cancha="1-1", oficial="0-3", motivo="Según DeChalaca se cambió."), _row(partido="otro", cancha="1-1", oficial="0-3", motivo="x" * 231)]
    notes, errors = mn.load_match_notes(_write(tmp_path / "n.csv", rows, header=HEADER_MESA))
    assert notes == [] and len(errors) == 2


def test_el_helper_de_la_api_arma_el_objeto_o_devuelve_null() -> None:
    assert mn.result_override(1, 1, 0, 3) == {"field": {"home": 1, "away": 1}, "official": {"home": 0, "away": 3}}
    assert mn.result_override(None, None, None, None) is None
    assert mn.result_override(1, 1, None, None) is None           # las cuatro juntas o ninguna
    assert mn.result_override(float("nan"), 1, 0, 3) is None
    assert mn.result_override(pd.NA, 1, 0, 3) is None


# --- resultado en mesa: Liga 2 y 3 ----------------------------------------------------------------------------------------

SCOPE_MESA = {("liga-3", 2025)}


def _mesa_matches() -> pd.DataFrame:
    return pd.DataFrame({
        "liga": ["liga-3"] * 5, "season": [2025] * 5,
        "slug": ["cancha-2-2", "walkover-3-0", "walkover-sin-fila", "jugado-1-0", "sin-marcador"],
        "walkover": [False, True, True, False, False],
        "home_score": pd.array([2, 3, 0, 1, pd.NA], dtype="Int64"), "away_score": pd.array([2, 0, 3, 0, pd.NA], dtype="Int64"),
    })


def _mesa(match: str, cancha: str, oficial: str, **over: str) -> mn.MatchNote:
    return mn.MatchNote("liga-3", 2025, match, over.get("motivo", "Resolución de la Comisión Disciplinaria."), over.get("fuente", "Fuente corta"), "", "", cancha, oficial)


def test_modo_cancha_el_guardado_es_el_de_cancha_en_un_partido_que_no_es_walkover() -> None:
    frame = _mesa_matches()
    out, errors, _ = mn.attach_competition_notes(frame, [_mesa("cancha-2-2", "2-2", "0-3")], SCOPE_MESA)
    assert errors == []
    row = out.set_index("slug").loc["cancha-2-2"]
    assert [int(row[column]) for column in SCORES] == [2, 2, 0, 3]
    assert row["result_note"] == "Resolución de la Comisión Disciplinaria. Fuente: Fuente corta."   # la nota entra aunque el partido no sea walkover
    assert list(out["home_score"]) == list(frame["home_score"]) and list(out["away_score"]) == list(frame["away_score"])   # home_score/away_score siguen siendo los de cancha


def test_modo_guardado_oficial_el_guardado_es_el_oficial_en_un_walkover() -> None:
    out, errors, undocumented = mn.attach_competition_notes(_mesa_matches(), [_mesa("walkover-3-0", "3-2", "3-0")], SCOPE_MESA)
    assert errors == []
    row = out.set_index("slug").loc["walkover-3-0"]
    assert [int(row[column]) for column in SCORES] == [3, 2, 3, 0]
    assert undocumented == ["liga-3 2025 walkover-sin-fila"]        # el otro walkover sigue sin motivo; este ya tiene
    assert (out["home_score"].iloc[1], out["away_score"].iloc[1]) == (3, 0)


def test_los_partidos_sin_resultado_en_mesa_quedan_con_las_cuatro_columnas_nulas_y_dtype_int64() -> None:
    out, errors, _ = mn.attach_competition_notes(_mesa_matches(), [_mesa("cancha-2-2", "2-2", "0-3")], SCOPE_MESA)
    assert errors == []
    assert all(str(out[column].dtype) == "Int64" for column in SCORES)
    assert int(out[list(SCORES)].notna().all(axis=1).sum()) == 1 and int(out[list(SCORES)].notna().any(axis=1).sum()) == 1   # las cuatro juntas, solo en ese partido
    plain, errors, _ = mn.attach_competition_notes(_mesa_matches(), [], SCOPE_MESA)
    assert errors == [] and all(str(plain[column].dtype) == "Int64" and plain[column].isna().all() for column in SCORES)


def test_si_la_tabla_ya_traia_las_columnas_se_reemplazan_sin_duplicarlas() -> None:
    frame = _mesa_matches().assign(**{column: pd.array([pd.NA] * 5, dtype="Int64") for column in SCORES}, result_note=pd.array([pd.NA] * 5, dtype="string"))
    out, errors, _ = mn.attach_competition_notes(frame, [_mesa("walkover-3-0", "3-2", "3-0")], SCOPE_MESA)
    assert errors == [] and list(out.columns) == list(frame.columns) and int(out["official_home_score"].notna().sum()) == 1


@pytest.mark.parametrize(
    ("match", "cancha", "oficial", "needle"),
    [
        ("cancha-2-2", "1-1", "0-3", "ni con cancha"),            # el guardado (2-2) no es ninguno de los dos
        ("walkover-3-0", "3-2", "0-3", "ni con cancha"),          # el guardado (3-0) no es ninguno de los dos
        ("cancha-2-2", "0-3", "2-2", "partido no es un walkover"),   # el guardado es el oficial, pero el partido no es walkover
        ("jugado-1-0", "0-0", "1-0", "partido no es un walkover"),
        ("walkover-3-0", "3-0", "0-3", "partido es un walkover"),     # el guardado es el de cancha, pero en un walkover el guardado ya es el oficial
        ("sin-marcador", "1-1", "0-3", "sin marcador"),           # no hay marcador guardado que comparar
    ],
)
def test_un_resultado_en_mesa_que_no_cuadra_con_el_marcador_guardado_es_error_claro_y_no_se_adjunta_nada(match: str, cancha: str, oficial: str, needle: str) -> None:
    out, errors, _ = mn.attach_competition_notes(_mesa_matches(), [_mesa(match, cancha, oficial)], SCOPE_MESA)
    assert len(errors) == 1
    assert "liga-3" in errors[0] and "2025" in errors[0] and match in errors[0] and needle in errors[0]
    assert out["result_note"].isna().all() and out[list(SCORES)].isna().all().all()


def test_un_partido_que_no_existe_con_resultado_en_mesa_es_el_mismo_error_de_siempre() -> None:
    _, errors, _ = mn.attach_competition_notes(_mesa_matches(), [_mesa("no-existe", "1-1", "0-3")], SCOPE_MESA)
    assert len(errors) == 1 and "no-existe" in errors[0] and "no existe" in errors[0]


def test_sin_resultado_en_mesa_una_nota_sobre_un_partido_normal_sigue_siendo_error() -> None:
    plain = mn.MatchNote("liga-3", 2025, "jugado-1-0", "Motivo.", "Fuente", "", "")
    _, errors, _ = mn.attach_competition_notes(_mesa_matches(), [plain], SCOPE_MESA)
    assert len(errors) == 1 and "no es un walkover" in errors[0]


def test_las_reglas_de_la_nota_valen_tambien_con_resultado_en_mesa() -> None:
    out, errors, _ = mn.attach_competition_notes(_mesa_matches(), [_mesa("cancha-2-2", "2-2", "0-3", motivo="m" * 280)], SCOPE_MESA)
    assert any("300" in error for error in errors) and out[list(SCORES)].isna().all().all()


# --- resultado en mesa: Liga 1 -----------------------------------------------------------------------------------------------

def _awards() -> pd.DataFrame:
    return pd.DataFrame({
        "season": [2025] * 5, "match_id": [10, 11, 12, 13, 14],
        "status": ["awarded", "awarded", "annulled", "finished", "awarded"],
        "home_score": [0, 0, 0, 2, 3], "away_score": [3, 3, 0, 1, 0],
    })


def _liga1_mesa(match: int, cancha: str, oficial: str) -> mn.MatchNote:
    return mn.MatchNote("liga-1", 2025, str(match), "La FPF lo adjudicó.", "Wikipedia", "", "", cancha, oficial)


def test_liga_1_un_adjudicado_cuyo_guardado_es_el_oficial_trae_cancha_y_oficial() -> None:
    frame = _awards()
    out, errors, _ = mn.attach_liga1_notes(frame, [_liga1_mesa(10, "1-0", "0-3")], {2025})
    assert errors == []
    row = out.set_index("match_id").loc[10]
    assert [int(row[column]) for column in SCORES] == [1, 0, 0, 3]             # official_* es la copia del marcador guardado (0-3)
    assert row["result_note"] == "La FPF lo adjudicó. Fuente: Wikipedia."
    assert list(out["home_score"]) == list(frame["home_score"]) and list(out["away_score"]) == list(frame["away_score"])   # el guardado sigue siendo el oficial
    assert all(str(out[column].dtype) == "Int64" for column in SCORES)
    assert int(out[list(SCORES)].notna().any(axis=1).sum()) == 1


@pytest.mark.parametrize(
    ("match", "cancha", "oficial", "needle"),
    [
        (11, "0-3", "1-0", "marcador guardado ya es el oficial"),   # el guardado (0-3) coincide con cancha: en Liga 1 el guardado es el oficial
        (12, "1-0", "0-0", "adjudicado"),                          # el guardado coincide con el oficial pero el partido es un anulado
        (14, "1-1", "0-3", "ni con cancha"),                       # el guardado (3-0) no es ninguno
    ],
)
def test_liga_1_un_resultado_en_mesa_que_no_cuadra_es_error_claro_y_no_se_adjunta_nada(match: int, cancha: str, oficial: str, needle: str) -> None:
    out, errors, _ = mn.attach_liga1_notes(_awards(), [_liga1_mesa(match, cancha, oficial)], {2025})
    assert len(errors) == 1
    assert "liga-1" in errors[0] and "2025" in errors[0] and str(match) in errors[0] and needle in errors[0]
    assert out["result_note"].isna().all() and out[list(SCORES)].isna().all().all()


def test_liga_1_un_partido_jugado_con_resultado_en_mesa_sigue_sin_ser_administrativo() -> None:
    _, errors, _ = mn.attach_liga1_notes(_awards(), [_liga1_mesa(13, "2-1", "0-3")], {2025})
    assert len(errors) == 1 and "administrativo" in errors[0]


def test_liga_1_sin_resultado_en_mesa_las_columnas_existen_y_son_nulas() -> None:
    out, errors, _ = mn.attach_liga1_notes(_awards(), [], {2025})
    assert errors == [] and all(str(out[column].dtype) == "Int64" and out[column].isna().all() for column in SCORES)
