"""`build_club_tables`: las plantillas y los movimientos que entran al bundle web."""

from __future__ import annotations

import pandas as pd
import pytest

from gronestats.analysis.club_movements import CSV_COLUMNS
from gronestats.web_bundle.build import build_club_tables

MATCH_COLUMNS = ["season", "match_id", "home_id", "away_id", "date"]


def _liga1() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    matches = pd.DataFrame({"season": [2025, 2026], "match_id": [10, 11], "home_id": [1, 1], "away_id": [3, 4], "date": pd.to_datetime(["2025-03-01", "2026-03-01"])})
    finals = pd.DataFrame(columns=MATCH_COLUMNS)
    teams = pd.DataFrame({"team_id": [1, 3, 4], "name": ["Alfa", "Gama", "Delta"]})
    return matches, finals, teams


def _csv(path, *rows: dict) -> None:
    pd.DataFrame(list(rows), columns=list(CSV_COLUMNS)).to_csv(path, index=False, encoding="utf-8-sig")


def _row(**changes) -> dict:
    base = {"club_id": "3", "liga": "liga-1", "temporada": 2025, "tipo": "descenso", "momento": "fin_de_temporada", "fecha": "", "desde_liga": "liga-1", "hacia_liga": "liga-2",
            "motivo": "Último de la tabla acumulada", "partidos_afectados": "", "fuentes": "https://ejemplo.org (2026-12-16)", "confianza": "alta"}
    return base | changes


def test_without_the_csv_the_tables_exist_but_nothing_is_validated(tmp_path) -> None:
    matches, finals, teams = _liga1()

    seasons, movements, gaps = build_club_tables(matches, finals, teams, None, tmp_path / "no-existe.csv")

    assert len(seasons) == 4 and movements.empty and gaps.empty


def test_a_valid_csv_publishes_its_rows_and_reports_what_it_does_not_explain(tmp_path) -> None:
    matches, finals, teams = _liga1()
    path = tmp_path / "movimientos_clubes.csv"
    _csv(path, _row())

    seasons, movements, gaps = build_club_tables(matches, finals, teams, None, path)

    assert list(movements["club_id"]) == ["3"] and list(movements["season"]) == [2025]
    assert [gap["scope"] for gap in gaps.to_dict("records")] == ["liga-1:4"]  # Delta entró en 2026 y nadie lo explica


def test_a_rule_failure_stops_the_release(tmp_path) -> None:
    matches, finals, teams = _liga1()
    path = tmp_path / "movimientos_clubes.csv"
    _csv(path, _row(club_id="999"))

    with pytest.raises(ValueError, match="no cumple las reglas"):
        build_club_tables(matches, finals, teams, None, path)
