"""`build_club_tables`: las plantillas y los movimientos que entran al bundle web."""

from __future__ import annotations

import pandas as pd
import pytest

from gronestats.analysis.club_movements import CSV_COLUMNS
from gronestats.web_bundle.build import build_club_tables
from tests.fixtures.competitions_bundle import write_competitions_bundle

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


def _competitions(tmp_path):
    write_competitions_bundle(tmp_path / "comp")
    folder = tmp_path / "comp" / "current"
    return folder, pd.read_parquet(folder / "matches.parquet")["slug"].iloc[0]


def _withdrawal(slug: str) -> dict:
    return _row(club_id="delta-fc", liga="liga-2", temporada=2025, tipo="retiro", momento="antes_del_torneo", desde_liga="liga-2", hacia_liga="fuera", motivo="Se retiró antes de empezar", partidos_afectados=slug)


def test_the_competitions_release_adds_the_squads_of_liga_2_and_3_and_its_slugs_are_valid_references(tmp_path) -> None:
    matches, finals, teams = _liga1()
    folder, slug = _competitions(tmp_path)
    path = tmp_path / "movimientos_clubes.csv"
    _csv(path, _withdrawal(slug))

    seasons, movements, _ = build_club_tables(matches, finals, teams, folder, path)

    assert set(seasons["liga"]) == {"liga-1", "liga-2", "liga-3"}
    assert "delta-fc" in set(seasons["club_id"]) and "1" in set(seasons[seasons["liga"] == "liga-2"]["club_id"])  # sin team_id manda el club_key; con team_id, el mismo club de Liga 1
    assert list(movements["club_id"]) == ["delta-fc"] and movements.loc[0, "partidos_afectados"] == slug


def test_a_slug_that_does_not_exist_in_the_competitions_release_stops_the_build(tmp_path) -> None:
    matches, finals, teams = _liga1()
    folder, _ = _competitions(tmp_path)
    path = tmp_path / "movimientos_clubes.csv"
    _csv(path, _withdrawal("2025-01-01-no-existe"))

    with pytest.raises(ValueError, match="no existe"):
        build_club_tables(matches, finals, teams, folder, path)


def test_a_folder_without_group_teams_is_ignored(tmp_path) -> None:
    matches, finals, teams = _liga1()
    (tmp_path / "vacia").mkdir()

    seasons, movements, _ = build_club_tables(matches, finals, teams, tmp_path / "vacia", tmp_path / "no-existe.csv")

    assert set(seasons["liga"]) == {"liga-1"} and movements.empty
