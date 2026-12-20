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
COVERAGE = {("liga-1", 2025): 6, ("liga-2", 2023): 4, ("liga-2", 2024): 10, ("liga-2", 2026): 18, ("liga-3", 2025): 17, ("liga-3", 2026): 23}
PENDING_COMPETITIONS = {
    "2025-04-26-diablos-rojos-de-juliaca-cienciano-b", "2025-04-27-union-huaral-centro-social-pariacoto", "2025-06-11-fbc-melgar-b-diablos-rojos-de-juliaca",
    "2026-08-16-centro-social-pariacoto-pacifico-fc", "2026-10-10-deportivo-ucrania-municipal-de-pangoa", "2026-10-10-juventus-huamachuco-carlos-stein",
    "2026-10-17-juventus-huamachuco-juventud-cautivo",
}
PENDING_LIGA1 = {11018862, 11018863, 11018866, 11018869, 11018870, 11034403}


def _pending_lines() -> list[str]:
    return [line for line in PENDING.read_text(encoding="utf-8").splitlines() if line.startswith("- `")]


def test_el_csv_se_lee_sin_errores_y_cubre_lo_esperado() -> None:
    notes, errors = load_match_notes(CSV)
    assert errors == []
    assert CSV.read_bytes().startswith(b"\xef\xbb\xbf")                                  # UTF-8 con BOM, como los demás CSV de apoyo
    assert dict(Counter((note.liga, note.season) for note in notes)) == COVERAGE and len(notes) == 78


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
        assert re.search(r"Wikipedia|futbolperuano|La República|RPP|Infobae|Correo", note.fuente), note.match


def test_la_lista_de_pendientes_coincide_con_el_csv() -> None:
    notes, _ = load_match_notes(CSV)
    documented = {note.match for note in notes}
    lines = _pending_lines()
    listed = {re.match(r"- `([^`]+)`", line).group(1) for line in lines}
    assert len(lines) == 13 and listed == PENDING_COMPETITIONS | {str(i) for i in PENDING_LIGA1}
    assert not listed & documented                                                # un partido o tiene nota o está pendiente, nunca los dos
    assert all(len(line) > 80 for line in lines)                                  # cada línea dice qué haría falta para cerrarlo


@pytest.mark.skipif(not (COMPETITIONS / "matches.parquet").exists(), reason="no hay release de competiciones en este árbol")
def test_el_csv_cubre_72_walkovers_de_liga_2_y_3_y_deja_exactamente_7_sin_nota() -> None:
    matches = pd.read_parquet(COMPETITIONS / "matches.parquet")
    notes, _ = load_match_notes(CSV)
    scope = {(liga, int(season)) for liga, season in matches[["liga", "season"]].drop_duplicates().itertuples(index=False)}
    out, errors, undocumented = attach_competition_notes(matches, notes, scope)
    assert errors == []                                                          # ningún partido del CSV falta en el release
    assert int(matches["walkover"].astype(bool).sum()) == 79
    assert int(out["result_note"].notna().sum()) == 72 and int((out["walkover"].astype(bool) & out["result_note"].notna()).sum()) == 72   # la nota solo cae en walkovers
    assert len(undocumented) == 7 and {item.split(" ", 2)[2] for item in undocumented} == PENDING_COMPETITIONS
    assert (out["result_note"].dropna().str.len() <= MAX_NOTE).all()


@pytest.mark.skipif(not (LIGA1 / "matches.parquet").exists(), reason="no hay release de Liga 1 en este árbol")
def test_el_csv_cubre_los_6_resultados_de_liga_1_con_motivo_y_deja_exactamente_6_sin_nota() -> None:
    matches = pd.read_parquet(LIGA1 / "matches.parquet")
    notes, _ = load_match_notes(CSV)
    out, errors, undocumented = attach_liga1_notes(matches, notes, set(matches["season"].astype(int)))
    assert errors == []
    noted = out[out["result_note"].notna()]
    assert len(noted) == 6 and set(noted["status"]) == {"annulled", "awarded"} and Counter(noted["status"]) == {"annulled": 5, "awarded": 1}
    assert set(undocumented) == PENDING_LIGA1 and len(undocumented) == 6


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
