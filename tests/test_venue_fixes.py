from __future__ import annotations

import pandas as pd
import pytest

from gronestats.web_bundle import venue_fixes


def _matches(rows: list[tuple]) -> pd.DataFrame:
    """(temporada, partido, local, visitante, estadio, ciudad)"""
    return pd.DataFrame(rows, columns=["season", "match_id", "home_id", "away_id", "estadio", "ciudad"])


def _league() -> pd.DataFrame:
    """Club 1 (Moquegua) juega en su estadio; en el partido 5 figura con la sede del visitante (club 2, Cusco). El club 3 tiene su sede y nunca se equivoca."""
    return _matches(
        [
            (2026, 1, 1, 3, "Estadio Moquegua", "Moquegua"), (2026, 2, 1, 3, "Estadio Moquegua", "Moquegua"), (2026, 3, 1, 2, "Estadio Moquegua", "Moquegua"),
            (2026, 4, 1, 3, "Estadio Moquegua", "Moquegua"), (2026, 5, 1, 2, "Estadio Cusco", "Cusco"),  # sede del visitante
            (2026, 6, 2, 3, "Estadio Cusco", "Cusco"), (2026, 7, 2, 1, "Estadio Cusco", "Cusco"), (2026, 8, 2, 3, "Estadio Cusco", "Cusco"),
            (2026, 9, 3, 1, "Estadio Lima", "Lima"), (2026, 10, 3, 2, "Estadio Lima", "Lima"),
        ]
    )


def test_the_usual_venue_of_a_club_is_each_stadium_with_enough_of_its_home_matches() -> None:
    habitual = venue_fixes.habitual_venues(_league())

    assert habitual[(2026, 1)] == ["Estadio Moquegua|Moquegua"]  # 4 de 5 partidos; el de Cusco (20 %) no es habitual
    assert habitual[(2026, 2)] == ["Estadio Cusco|Cusco"]
    shared = venue_fixes.habitual_venues(_matches([(2026, i, 7, 8, "A", "x") for i in range(1, 6)] + [(2026, i, 7, 8, "B", "y") for i in range(6, 10)]))
    assert shared[(2026, 7)] == ["A|x", "B|y"]  # un club con dos sedes habituales las tiene las dos


def test_a_home_match_at_the_away_clubs_stadium_is_suspect_and_a_real_neutral_venue_is_not() -> None:
    assert venue_fixes.suspect_matches(_league())["match_id"].tolist() == [5]
    neutral = pd.concat([_league(), _matches([(2026, 11, 1, 3, "Estadio Nacional", "Lima")])], ignore_index=True)  # una sede neutral que no es habitual de nadie
    assert venue_fixes.suspect_matches(neutral)["match_id"].tolist() == [5]


def test_a_season_is_judged_on_its_own_habits() -> None:
    other = _matches([(2025, 20, 1, 2, "Estadio Cusco", "Cusco"), (2025, 21, 1, 3, "Estadio Cusco", "Cusco"), (2025, 22, 2, 1, "Estadio Cusco", "Cusco")])
    assert 20 not in venue_fixes.suspect_matches(pd.concat([_league(), other], ignore_index=True))["match_id"].tolist()  # en 2025 el club 1 sí jugaba en Cusco


def test_the_correction_is_the_usual_venue_of_the_home_club_or_nothing_for_the_declared_pairs() -> None:
    frame = pd.concat([_league(), _matches([(2026, 12, 1, 3, "Estadio Lima", "Lima")])], ignore_index=True)  # el 12: otro «local» con la sede del visitante
    rows = venue_fixes.correction_rows(frame, unknown_pairs=[(1, 3)])

    assert rows["match_id"].tolist() == [5, 12] and list(rows.columns) == venue_fixes.CORRECTION_COLUMNS
    habitual, unknown = rows.iloc[0], rows.iloc[1]
    assert (habitual["estadio"], habitual["ciudad"], habitual["regla"], habitual["estadio_fuente"]) == ("Estadio Moquegua", "Moquegua", venue_fixes.RULE_HABITUAL, "Estadio Cusco")
    assert pd.isna(unknown["estadio"]) and pd.isna(unknown["ciudad"]) and unknown["regla"] == venue_fixes.RULE_UNKNOWN


def test_applying_the_corrections_replaces_the_venue_leaves_the_rest_and_ignores_unknown_matches() -> None:
    frame = _league().astype({"estadio": "string", "ciudad": "string"})
    corrections = pd.DataFrame(
        [
            {"season": 2026, "match_id": 5, "home": 1, "away": 2, "estadio_fuente": "Estadio Cusco", "ciudad_fuente": "Cusco", "estadio": "Estadio Moquegua", "ciudad": "Moquegua", "regla": venue_fixes.RULE_HABITUAL},
            {"season": 2026, "match_id": 9, "home": 3, "away": 1, "estadio_fuente": "Estadio Lima", "ciudad_fuente": "Lima", "estadio": None, "ciudad": None, "regla": venue_fixes.RULE_UNKNOWN},
            {"season": 2026, "match_id": 999, "home": 1, "away": 2, "estadio_fuente": "x", "ciudad_fuente": "y", "estadio": "z", "ciudad": "w", "regla": venue_fixes.RULE_HABITUAL},
        ]
    )
    fixed = venue_fixes.apply_corrections(frame, corrections).set_index("match_id")

    assert (fixed.loc[5, "estadio"], fixed.loc[5, "ciudad"]) == ("Estadio Moquegua", "Moquegua")
    assert pd.isna(fixed.loc[9, "estadio"]) and pd.isna(fixed.loc[9, "ciudad"])  # sin dato
    assert fixed.loc[1, "estadio"] == "Estadio Moquegua" and len(fixed) == 10  # lo demás queda igual
    assert frame.set_index("match_id").loc[5, "estadio"] == "Estadio Cusco"  # no toca el original
    assert venue_fixes.apply_corrections(frame, corrections.iloc[0:0]) is frame


def test_a_missing_corrections_file_is_an_empty_table(tmp_path) -> None:
    assert venue_fixes.load_corrections(tmp_path / "no_existe.csv").empty
    path = tmp_path / "correcciones_sede.csv"
    pd.DataFrame([{"season": 2026, "match_id": 5, "home": "A", "away": "B", "estadio_fuente": "x", "ciudad_fuente": "y", "estadio": "z", "ciudad": "w", "regla": "r"}]).to_csv(path, index=False, encoding="utf-8-sig")
    assert venue_fixes.load_corrections(path)["match_id"].tolist() == [5]
