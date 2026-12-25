"""`build_club_tables`: las plantillas y los movimientos que entran al bundle web."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from gronestats.analysis.club_movements import CSV_COLUMNS
from gronestats.web_bundle import build
from gronestats.web_bundle.build import build_club_tables, build_web_bundle
from tests.fixtures.competitions_bundle import write_competitions_bundle
from tests.fixtures.web_inputs import SEASONS, make_web_inputs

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
    return _row(club_id="gamma-fc", liga="liga-2", temporada=2025, tipo="retiro", momento="a_mitad_de_torneo", desde_liga="liga-2", hacia_liga="fuera", motivo="Se retiró con el torneo en marcha", partidos_afectados=slug)


def test_the_competitions_release_adds_the_squads_of_liga_2_and_3_and_its_slugs_are_valid_references(tmp_path) -> None:
    matches, finals, teams = _liga1()
    folder, slug = _competitions(tmp_path)
    path = tmp_path / "movimientos_clubes.csv"
    _csv(path, _withdrawal(slug))

    seasons, movements, _ = build_club_tables(matches, finals, teams, folder, path)

    assert set(seasons["liga"]) == {"liga-1", "liga-2", "liga-3"}
    assert "gamma-fc" in set(seasons["club_id"]) and "1" in set(seasons[seasons["liga"] == "liga-2"]["club_id"])  # sin team_id manda el club_key; con team_id, el mismo club de Liga 1
    assert list(movements["club_id"]) == ["gamma-fc"] and movements.loc[0, "partidos_afectados"] == slug


def test_a_slug_that_does_not_exist_in_the_competitions_release_stops_the_build(tmp_path) -> None:
    matches, finals, teams = _liga1()
    folder, _ = _competitions(tmp_path)
    path = tmp_path / "movimientos_clubes.csv"
    _csv(path, _withdrawal("2025-01-01-no-existe"))

    with pytest.raises(ValueError, match="no existe"):
        build_club_tables(matches, finals, teams, folder, path)


def _renamed_squads(folder):
    """Liga 2 sin el fixture grande: UCV Moquegua (2025) pasa a ser Deportivo Moquegua (2026, team_id 5000); `gama-fc` es el club 3 de Liga 1 que baja."""
    folder.mkdir(parents=True)
    members = [("liga-2", 2025, "ucv-moquegua"), ("liga-2", 2025, "estable-fc"), ("liga-2", 2026, "deportivo-moquegua"), ("liga-2", 2026, "estable-fc"), ("liga-2", 2026, "gama-fc")]
    pd.DataFrame({"liga": [m[0] for m in members], "season": [m[1] for m in members], "phase": "fase-regional", "group_key": "g", "club_key": [m[2] for m in members]}).to_parquet(folder / "group_teams.parquet", index=False)
    keys = ["ucv-moquegua", "estable-fc", "deportivo-moquegua", "gama-fc"]
    pd.DataFrame({"club_key": keys, "name": ["UCV Moquegua", "Estable FC", "Deportivo Moquegua", "Gama FC"], "team_id": pd.array([None, None, 5000, 3], dtype="Int64")}).to_parquet(folder / "teams.parquet", index=False)
    pd.DataFrame({"liga": ["liga-2"], "season": [2025], "home_key": ["ucv-moquegua"], "away_key": ["estable-fc"], "date": ["2025-03-01"], "slug": ["2025-03-01-ucv-moquegua-estable-fc"]}).to_parquet(folder / "matches.parquet", index=False)
    return folder


def _identity_csv(path, *pairs: tuple[str, str]) -> None:
    pd.DataFrame({"club_key": [key for key, _ in pairs], "club_id": [club for _, club in pairs], "nota": "se llamaba distinto"}).to_csv(path, index=False, encoding="utf-8-sig")


def test_the_identity_csv_unifies_a_renamed_club_and_removes_its_exit_and_entry_gaps(tmp_path) -> None:
    matches, finals, teams = _liga1()
    folder = _renamed_squads(tmp_path / "comp")
    path = tmp_path / "movimientos_clubes.csv"
    _csv(path, _row())  # el club 3 de Liga 1 baja a Liga 2
    identity = tmp_path / "club_identidad.csv"
    _identity_csv(identity, ("ucv-moquegua", "5000"))

    _, _, without = build_club_tables(matches, finals, teams, folder, path)
    _, _, missing = build_club_tables(matches, finals, teams, folder, path, identity_path=tmp_path / "no-existe.csv")
    seasons, _, with_map = build_club_tables(matches, finals, teams, folder, path, identity_path=identity)

    assert sorted(gap["scope"] for gap in without.to_dict("records")) == ["liga-1:4", "liga-2:5000", "liga-2:ucv-moquegua"]  # sin mapa: una salida y una entrada sin explicar
    assert sorted(gap["scope"] for gap in missing.to_dict("records")) == ["liga-1:4", "liga-2:5000", "liga-2:ucv-moquegua"]  # un mapa que no existe es como no tenerlo
    assert [gap["scope"] for gap in with_map.to_dict("records")] == ["liga-1:4"]
    moquegua = seasons[seasons["club_id"] == "5000"].sort_values("season")
    assert list(zip(moquegua["season"], moquegua["club_key"], moquegua["name"])) == [(2025, "ucv-moquegua", "UCV Moquegua"), (2026, "deportivo-moquegua", "Deportivo Moquegua")]


def test_an_identity_csv_without_its_columns_stops_the_build(tmp_path) -> None:
    matches, finals, teams = _liga1()
    identity = tmp_path / "club_identidad.csv"
    pd.DataFrame({"clave": ["a"]}).to_csv(identity, index=False)

    with pytest.raises(ValueError, match="faltan columnas"):
        build_club_tables(matches, finals, teams, None, tmp_path / "no-existe.csv", identity_path=identity)


def test_a_folder_without_group_teams_is_ignored(tmp_path) -> None:
    matches, finals, teams = _liga1()
    (tmp_path / "vacia").mkdir()

    seasons, movements, _ = build_club_tables(matches, finals, teams, tmp_path / "vacia", tmp_path / "no-existe.csv")

    assert set(seasons["liga"]) == {"liga-1"} and movements.empty


# --- ronda 2: sin avisos de pandas (solo el de concatenar vacíos, no los ajenos) y un aviso claro de `main` ----------------------------------------

CONCAT_WARNING = "error:The behavior of DataFrame concatenation with empty or all-NA entries:FutureWarning"


@pytest.mark.filterwarnings(CONCAT_WARNING)
def test_the_club_tables_do_not_concatenate_empty_frames_with_the_final_stage_empty(tmp_path) -> None:
    matches, finals, teams = _liga1()  # sin llaves de fin de año: ``finals`` va vacío
    folder = _renamed_squads(tmp_path / "comp")
    path = tmp_path / "movimientos_clubes.csv"
    _csv(path, _row())

    seasons, movements, gaps = build_club_tables(matches, finals, teams, folder, path)

    assert set(seasons["liga"]) == {"liga-1", "liga-2"} and len(movements) == 1 and len(gaps) == 3


@pytest.mark.filterwarnings(CONCAT_WARNING)
def test_the_club_tables_of_a_league_with_only_the_final_stage_matches_still_build() -> None:
    matches, finals, teams = _liga1()

    seasons, _, _ = build_club_tables(matches.iloc[0:0], matches, teams, None, Path("no-existe.csv"))  # sin partidos de fase regular: solo vale lo que traiga la fase final

    assert set(seasons["season"]) == {2025, 2026} and set(seasons["club_id"]) == {"1", "3", "4"}


@pytest.mark.filterwarnings(CONCAT_WARNING)
def test_a_whole_bundle_builds_without_the_concatenation_warning(tmp_path) -> None:
    inputs = make_web_inputs(tmp_path / "inputs")

    release = build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, tmp_path / "web", seasons=SEASONS, images_dir=inputs.images_dir)

    assert (release / "known_gaps.parquet").exists()


def _fake_build(tmp_path, monkeypatch) -> list[dict]:
    """Sustituye el constructor del release: `main` solo imprime su manifiesto."""
    calls: list[dict] = []

    def fake(*args, **kwargs):
        calls.append(kwargs)
        release = tmp_path / "release"
        release.mkdir(exist_ok=True)
        (release / "manifest.json").write_text(json.dumps({"release_id": "x", "data_as_of": None, "tables": {}}), encoding="utf-8")
        return release

    monkeypatch.setattr(build, "build_web_bundle", fake)
    return calls


def _main(tmp_path, competitions) -> int:
    return build.main(["--data-dir", str(tmp_path / "datos"), "--out", str(tmp_path / "web"), "--analytics-dir", str(tmp_path / "apoyo"), "--competitions-dir", str(competitions)])


def test_main_warns_clearly_when_the_competitions_folder_does_not_exist_and_still_builds(tmp_path, monkeypatch, capsys) -> None:
    calls = _fake_build(tmp_path, monkeypatch)

    code = _main(tmp_path, tmp_path / "no-existe")

    captured = capsys.readouterr()
    assert code == 0 and len(calls) == 1  # es un aviso, no un error
    assert "AVISO" in captured.err and "no existe" in captured.err and "Liga 2 y 3" in captured.err and str(tmp_path / "no-existe") in captured.err


def test_main_warns_when_the_competitions_folder_has_no_squads(tmp_path, monkeypatch, capsys) -> None:
    _fake_build(tmp_path, monkeypatch)
    (tmp_path / "vacia").mkdir()

    assert _main(tmp_path, tmp_path / "vacia") == 0

    assert "AVISO" in capsys.readouterr().err


def test_main_is_silent_about_competitions_when_the_folder_has_its_squads(tmp_path, monkeypatch, capsys) -> None:
    _fake_build(tmp_path, monkeypatch)
    folder = _renamed_squads(tmp_path / "comp")

    assert _main(tmp_path, folder) == 0

    assert "AVISO" not in capsys.readouterr().err
