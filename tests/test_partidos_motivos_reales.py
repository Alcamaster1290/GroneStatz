"""``partidos_motivos.csv`` con los datos reales del repo: qué cubre y qué deja pendiente.

El CSV y la lista de pendientes (``partidos_motivos_pendientes.md``) están versionados; los releases (``gronestats/data/.../web/current``) no (están en .gitignore),
así que las pruebas que los leen se omiten donde no existen (por ejemplo, en CI).
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import pandas as pd
import pytest

from gronestats.web_bundle.match_notes import MAX_FUENTE, MAX_MOTIVO, MAX_NOTE, NOTES_FILE, attach_competition_notes, attach_liga1_notes, load_match_notes

ROOT = Path(__file__).resolve().parents[1]
SUPPORT = ROOT / "docs" / "recursos-dashboard" / "datos-de-apoyo"
CSV = SUPPORT / NOTES_FILE
PENDING = SUPPORT / "partidos_motivos_pendientes.md"
COMPETITIONS = ROOT / "gronestats" / "data" / "competiciones" / "web" / "current"
LIGA1 = ROOT / "gronestats" / "data" / "Liga 1 Peru" / "web" / "current"

# Cobertura esperada del CSV: (liga, temporada) -> partidos con nota
COVERAGE = {("liga-1", 2023): 6, ("liga-1", 2025): 6, ("liga-2", 2023): 5, ("liga-2", 2024): 10, ("liga-2", 2026): 20, ("liga-3", 2025): 24, ("liga-3", 2026): 29}
# Los resultados cambiados en mesa (columnas `cancha` y `oficial`, local primero): (liga, temporada, partido) -> (cancha, oficial). Los 9 primeros son de Liga 2 y 3 con el guardado = cancha
# (no son walkover); el décimo es un walkover de Liga 2/3 y el undécimo un adjudicado de Liga 1, ambos con el guardado = oficial.
OVERRIDES = {
    ("liga-2", 2026, "2026-04-19-sport-huancayo-b-alianza-universidad"): ("1-1", "0-3"),
    ("liga-2", 2026, "2026-08-02-bentin-tacna-heroica-ayacucho-fc"): ("2-0", "0-3"),
    ("liga-2", 2023, "2023-09-13-alfonso-ugarte-ayacucho-fc"): ("1-1", "0-3"),
    ("liga-3", 2025, "2025-07-19-ecosem-pasco-deportivo-ucrania"): ("2-2", "0-3"),
    ("liga-3", 2025, "2025-04-26-cultural-volante-sport-bolognesi"): ("2-1", "0-3"),
    ("liga-3", 2025, "2025-07-12-sport-bolognesi-carlos-stein"): ("4-0", "0-3"),
    ("liga-3", 2025, "2025-06-07-union-huaral-juventud-santo-domingo"): ("0-0", "0-3"),
    ("liga-3", 2026, "2026-10-24-juan-aurich-juventud-cautivo"): ("0-0", "0-3"),
    ("liga-3", 2026, "2026-07-05-ad-tahuishco-uda"): ("4-0", "0-3"),
    ("liga-3", 2025, "2025-04-27-union-huaral-centro-social-pariacoto"): ("3-2", "3-0"),
    ("liga-1", 2025, "14935675"): ("1-0", "0-3"),
}
OVERRIDE_WALKOVER = ("liga-3", 2025, "2025-04-27-union-huaral-centro-social-pariacoto")   # guardado = oficial (walkover)
OVERRIDE_LIGA1 = ("liga-1", 2025, "14935675")                                              # guardado = oficial (adjudicado)
# Con nota, pero la nota dice que las fuentes no informan la causa (partidos_motivos_pendientes.md)
NO_CAUSE = {"2026-10-10-deportivo-ucrania-municipal-de-pangoa", "2026-10-10-juventus-huamachuco-carlos-stein", "2026-10-17-juventus-huamachuco-juventud-cautivo", "2025-04-26-cultural-volante-sport-bolognesi"}


def _pending_lines() -> list[str]:
    return [line for line in PENDING.read_text(encoding="utf-8").splitlines() if line.startswith("- `")]


def test_el_csv_se_lee_sin_errores_y_cubre_lo_esperado() -> None:
    notes, errors = load_match_notes(CSV)
    assert errors == []
    assert CSV.read_bytes().startswith(b"\xef\xbb\xbf")                                  # UTF-8 con BOM, como los demás CSV de apoyo
    assert dict(Counter((note.liga, note.season) for note in notes)) == COVERAGE and len(notes) == 100


def test_el_csv_trae_los_11_resultados_en_mesa_con_su_cancha_y_su_oficial_y_ninguna_fila_mas() -> None:
    notes, errors = load_match_notes(CSV)
    assert errors == []
    found = {(note.liga, note.season, note.match): (note.cancha, note.oficial) for note in notes if note.has_override}
    assert found == OVERRIDES
    assert all(note.field_score != note.official_score for note in notes if note.has_override)    # una resolución cambia el resultado
    assert len([note for note in notes if note.has_override]) == 11 and all(not note.cancha and not note.oficial for note in notes if not note.has_override)


def test_las_9_notas_nuevas_de_partidos_jugados_traen_url_y_se_consultaron_el_2026_12_20() -> None:
    notes, _ = load_match_notes(CSV)
    new = [note for note in notes if note.has_override and (note.liga, note.season, note.match) not in (OVERRIDE_WALKOVER, OVERRIDE_LIGA1)]
    assert len(new) == 9 and all(note.liga != "liga-1" for note in new)
    assert all(note.consultado == "2026-12-20" and note.url and note.motivo.endswith(".") for note in new)
    assert all(re.search(r"\d-\d", note.motivo) for note in new)                       # cada nota dice con números qué se cambió; los marcadores estructurados van aparte


def test_cada_nota_cumple_los_limites_y_no_nombra_a_dechalaca_ni_sofascore() -> None:
    notes, _ = load_match_notes(CSV)
    for note in notes:
        assert len(note.motivo) <= MAX_MOTIVO and len(note.fuente) <= MAX_FUENTE and len(note.text) <= MAX_NOTE, note.match
        assert not re.search(r"dechalaca|sofascore", f"{note.motivo} {note.fuente} {note.url} {note.text}", re.IGNORECASE), note.match
        assert note.consultado.startswith("2026-"), note.match      # todas se leyeron en esta ronda de verificación
        assert note.text.endswith(".") and " Fuente: " in note.text


def test_cada_nota_trae_sus_url_y_nombra_una_fuente_conocida() -> None:
    notes, _ = load_match_notes(CSV)
    for note in notes:
        assert note.url, note.match                                              # todas traen sus URL (también la de Diablos Rojos, de su fila de movimientos)
        assert re.search(r"Wikipedia|futbolperuano|La República|RPP|Infobae|Correo|Líbero|Depor|Diario de Chimbote|Ovación|Tu Diario Huánuco|SegundaPerú|TodoDXT|Enfoque Real|ahora\.com\.pe|Diario Voces|FPF", note.fuente), note.match


def test_la_lista_de_pendientes_coincide_con_las_notas_que_no_informan_la_causa() -> None:
    notes, _ = load_match_notes(CSV)
    lines = _pending_lines()
    listed = {re.match(r"- `([^`]+)`", line).group(1) for line in lines}
    assert len(lines) == 4 and listed == NO_CAUSE
    uncaused = {note.match for note in notes if "no informan el motivo" in note.motivo}
    assert uncaused == NO_CAUSE                                                   # la lista y las notas que lo admiten son las mismas
    assert all(len(line) > 80 for line in lines)                                  # cada línea dice qué haría falta para cerrarlo


@pytest.mark.skipif(not (COMPETITIONS / "matches.parquet").exists(), reason="no hay release de competiciones en este árbol")
def test_el_csv_cubre_los_79_walkovers_de_liga_2_y_3_sin_dejar_ninguno_sin_nota() -> None:
    matches = pd.read_parquet(COMPETITIONS / "matches.parquet")
    notes, _ = load_match_notes(CSV)
    scope = {(liga, int(season)) for liga, season in matches[["liga", "season"]].drop_duplicates().itertuples(index=False)}
    out, errors, undocumented = attach_competition_notes(matches, notes, scope)
    assert errors == []                                                          # ningún partido del CSV falta en el release y cada cancha/oficial cuadra con el marcador guardado
    assert int(matches["walkover"].astype(bool).sum()) == 79
    # 79 walkovers con nota + 9 partidos jugados cuyo resultado cambió una resolución (la nota va también en ellos): 88 notas en total
    assert int(out["result_note"].notna().sum()) == 88 and int((out["walkover"].astype(bool) & out["result_note"].notna()).sum()) == 79
    assert undocumented == []
    assert (out["result_note"].dropna().str.len() <= MAX_NOTE).all()


@pytest.mark.skipif(not (COMPETITIONS / "matches.parquet").exists(), reason="no hay release de competiciones en este árbol")
def test_los_10_resultados_en_mesa_de_liga_2_y_3_llevan_sus_cuatro_marcadores_y_el_guardado_no_cambia() -> None:
    matches = pd.read_parquet(COMPETITIONS / "matches.parquet")
    notes, _ = load_match_notes(CSV)
    scope = {(liga, int(season)) for liga, season in matches[["liga", "season"]].drop_duplicates().itertuples(index=False)}
    out, errors, _ = attach_competition_notes(matches, notes, scope)
    assert errors == []
    mesa = out[out["official_home_score"].notna()].set_index(["liga", "season", "slug"])
    expected = {key: value for key, value in OVERRIDES.items() if key[0] != "liga-1"}
    assert set(mesa.index) == set(expected) and len(mesa) == 10
    for key, (cancha, oficial) in expected.items():
        row = mesa.loc[key]
        assert f"{int(row['field_home_score'])}-{int(row['field_away_score'])}" == cancha and f"{int(row['official_home_score'])}-{int(row['official_away_score'])}" == oficial, key
        stored = f"{int(row['home_score'])}-{int(row['away_score'])}"
        assert stored == (oficial if key == OVERRIDE_WALKOVER else cancha), key             # modo guardado = oficial solo en el walkover; en los otros 9 el guardado es el de cancha
        assert bool(row["walkover"]) is (key == OVERRIDE_WALKOVER), key
    assert out[list(("field_home_score", "field_away_score", "official_home_score", "official_away_score"))].notna().all(axis=1).sum() == 10   # las cuatro juntas
    assert (out["home_score"].astype("Int64").fillna(-1) == matches["home_score"].astype("Int64").fillna(-1)).all()                              # home_score/away_score no se tocan


@pytest.mark.skipif(not (LIGA1 / "matches.parquet").exists(), reason="no hay release de Liga 1 en este árbol")
def test_el_csv_cubre_los_12_resultados_administrativos_de_liga_1_sin_dejar_ninguno_sin_nota() -> None:
    matches = pd.read_parquet(LIGA1 / "matches.parquet")
    notes, _ = load_match_notes(CSV)
    out, errors, undocumented = attach_liga1_notes(matches, notes, set(matches["season"].astype(int)))
    assert errors == []
    noted = out[out["result_note"].notna()]
    assert len(noted) == 12 and Counter(noted["status"]) == {"annulled": 5, "awarded": 1, "canceled": 3, "postponed": 3}
    assert set(noted.loc[noted["season"] == 2023, "round_number"]) == {3} and len(noted[noted["season"] == 2023]) == 6   # la fecha 3 del Apertura 2023
    assert undocumented == []
    mesa = out[out["official_home_score"].notna()]
    assert list(mesa["match_id"]) == [int(OVERRIDE_LIGA1[2])] and list(mesa["status"]) == ["awarded"]                  # el único: Ayacucho 1-0 Comerciantes Unidos adjudicado 3-0
    row = mesa.iloc[0]
    assert [int(row[column]) for column in ("field_home_score", "field_away_score", "official_home_score", "official_away_score")] == [1, 0, 0, 3]
    assert (int(row["home_score"]), int(row["away_score"])) == (0, 3)                                                  # en Liga 1 el guardado ya es el oficial


def _by_match() -> dict[tuple[str, str], str]:
    notes, _ = load_match_notes(CSV)
    return {(note.liga, note.match): note.text for note in notes}


@pytest.mark.parametrize(
    ("slugs", "must_say"),
    [
        (("w-o-corazon-de-leon-fbc-melgar-b", "w-o-fbc-melgar-b-corazon-de-leon"), ("Uno de los dos partidos", "FBC Melgar B", "primer walkover", "12 jul 2026", "falta de ambulancia")),
        (("w-o-uda-rauker-fc", "w-o-rauker-fc-uda"), ("Uno de los dos partidos", "UDA", "fecha 3")),
    ],
)
def test_los_dos_partidos_que_las_fuentes_no_distinguen_llevan_el_mismo_texto_neutro(slugs: tuple[str, str], must_say: tuple[str, ...]) -> None:
    """Corazón de León (primer walkover ante Melgar, 12 jul) y Rauker FC (walkover de la fecha 3 ante UDA): cada club tiene dos partidos con ese rival y las fuentes no dicen cuál es cuál."""
    texts = _by_match()
    first, second = (texts[("liga-3", slug)] for slug in slugs)
    assert first == second
    for phrase in must_say:
        assert phrase in first, phrase
    assert "tras su segundo walkover" not in first                      # lo falso para el del 12 jul, que fue anterior a la exclusión
    assert "los partidos desde la fecha 4" not in first.split(";")[0]    # y lo falso para el de la fecha 3 de Rauker


def test_el_resto_de_los_partidos_de_esos_dos_clubes_conserva_su_texto_general() -> None:
    texts = _by_match()
    assert "tras su segundo walkover" in texts[("liga-3", "w-o-anba-peru-corazon-de-leon")]
    assert "desde la fecha 4" in texts[("liga-3", "w-o-adt-b-rauker-fc")] and "Uno de los dos" not in texts[("liga-3", "w-o-adt-b-rauker-fc")]
    assert "segundo walkover de Corazón de León" in texts[("liga-3", "2026-08-02-corazon-de-leon-sporting-company")]


def test_cada_texto_tiene_tono_de_nota_publica_y_no_de_investigacion() -> None:
    for (liga, match), text in _by_match().items():
        assert not re.search(r"se halló|No se halla|única fuente|cuenta dos\b|Este fue de la fecha", text), (liga, match, text)
