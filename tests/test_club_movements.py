"""Movimientos de clubes: `gronestats/analysis/club_movements.py`."""

from __future__ import annotations

import pandas as pd
import pytest

from gronestats.analysis.club_movements import normalize_calendar_status


@pytest.mark.parametrize(
    "status, home, away, walkover, expected",
    [
        ("annulled", 1, 0, False, "annulled"),
        ("Annulled", None, None, False, "annulled"),
        ("awarded", 3, 0, False, "awarded"),
        (None, 3, 0, True, "awarded"),
        ("postponed", 3, 0, False, "awarded"),
        ("canceled", 3, 0, False, "awarded"),
        ("postponed", None, None, False, "postponed"),
        ("finished", 2, 1, False, "played"),
        (None, 2, 1, False, "played"),
        (float("nan"), 0, 0, False, "played"),
        ("finished", None, None, False, "postponed"),
    ],
)
def test_calendar_status_is_the_same_word_for_every_league_and_season(status, home, away, walkover, expected) -> None:
    assert normalize_calendar_status(status, home, away, walkover) == expected


from gronestats.analysis.club_movements import build_club_seasons


def test_liga_1_clubs_get_one_row_per_season_with_their_dates() -> None:
    matches = pd.DataFrame({"season": [2025, 2025, 2026], "home_id": [1, 2, 1], "away_id": [2, 3, 3], "date": pd.to_datetime(["2025-02-01", "2025-02-08", "2026-02-01"])})
    teams = pd.DataFrame({"team_id": [1, 2, 3], "name": ["Alfa", "Beta", "Gama"]})

    frame = build_club_seasons(matches, teams)

    row = frame[(frame["season"] == 2025) & (frame["club_id"] == "2")].iloc[0]
    assert (row["liga"], row["name"], row["n_matches"], row["first_date"], row["last_date"]) == ("liga-1", "Beta", 2, "2025-02-01", "2025-02-08")
    assert set(frame[frame["season"] == 2026]["club_id"]) == {"1", "3"}


def test_a_competition_club_uses_its_team_id_when_it_has_one_and_its_key_when_not() -> None:
    group_teams = pd.DataFrame({"liga": ["liga-2"] * 3, "season": [2026] * 3, "phase": ["fase-regional"] * 3, "group_key": ["g1"] * 3, "club_key": ["cusco", "pirata", "nuevo"]})
    teams = pd.DataFrame({"club_key": ["cusco", "pirata", "nuevo"], "name": ["Cusco FC", "Pirata FC", "Club Nuevo"], "team_id": [2301, 5000, pd.NA]})
    matches = pd.DataFrame({"liga": ["liga-2"], "season": [2026], "home_key": ["cusco"], "away_key": ["pirata"], "date": ["2026-03-01"]})
    empty = pd.DataFrame(columns=["season", "home_id", "away_id", "date"])

    frame = build_club_seasons(empty, pd.DataFrame(columns=["team_id", "name"]), matches, teams, group_teams)

    by_key = frame.set_index("club_key")
    assert by_key.loc["cusco", "club_id"] == "2301" and by_key.loc["cusco", "n_matches"] == 1
    assert by_key.loc["nuevo", "club_id"] == "nuevo" and by_key.loc["nuevo", "n_matches"] == 0 and by_key.loc["nuevo", "first_date"] is None


def test_the_same_club_keeps_its_id_when_it_changes_league() -> None:
    liga1 = pd.DataFrame({"season": [2025], "home_id": [2301], "away_id": [7], "date": pd.to_datetime(["2025-03-01"])})
    teams = pd.DataFrame({"team_id": [2301, 7], "name": ["Cusco FC", "Otro"]})
    group_teams = pd.DataFrame({"liga": ["liga-2"], "season": [2022], "phase": ["apertura"], "group_key": ["g"], "club_key": ["cusco"]})
    comp_teams = pd.DataFrame({"club_key": ["cusco"], "name": ["Cusco FC"], "team_id": [2301]})

    frame = build_club_seasons(liga1, teams, None, comp_teams, group_teams)

    assert sorted(frame[frame["club_id"] == "2301"]["liga"]) == ["liga-1", "liga-2"]


from gronestats.analysis.club_movements import CSV_COLUMNS, load_movements, movement_group, public_movements, validate_movements


def _season_row(liga: str, season: int, club: str, first: str = "2025-02-01", last: str = "2025-11-30") -> dict:
    return {"liga": liga, "season": season, "club_id": club, "club_key": None, "team_id": int(club), "name": f"C{club}", "n_matches": 30, "first_date": first, "last_date": last}


def _seasons() -> pd.DataFrame:
    rows = [_season_row("liga-1", 2025, club) for club in "123"] + [_season_row("liga-1", 2026, club, "2026-02-01", "2026-11-30") for club in "124"]
    rows += [_season_row("liga-2", 2025, club) for club in "45"] + [_season_row("liga-2", 2026, club, "2026-02-01", "2026-11-30") for club in "35"]
    return pd.DataFrame(rows)


def _movement(**changes) -> dict:
    base = {"club_id": "3", "liga": "liga-1", "temporada": 2025, "tipo": "descenso", "momento": "fin_de_temporada", "fecha": "", "desde_liga": "liga-1", "hacia_liga": "liga-2",
            "motivo": "Terminó entre los últimos de la tabla acumulada", "partidos_afectados": "", "fuentes": "https://es.wikipedia.org/wiki/Liga_1_2025_(Perú) (2026-12-16)", "confianza": "alta"}
    return base | changes


def _movements(*rows: dict) -> pd.DataFrame:
    return pd.DataFrame(list(rows), columns=list(CSV_COLUMNS))


def _both_moves() -> pd.DataFrame:
    return _movements(_movement(), _movement(club_id="4", liga="liga-2", tipo="ascenso", desde_liga="liga-2", hacia_liga="liga-1", motivo="Campeón de la Liga 2"))


def test_a_complete_set_of_movements_has_no_errors_and_no_gaps() -> None:
    findings = validate_movements(_seasons(), _both_moves())

    assert findings.errors == [] and findings.gaps == []


def test_every_entry_or_exit_without_a_movement_is_reported_not_hidden() -> None:
    findings = validate_movements(_seasons(), _movements(_movement(club_id="4", liga="liga-2", tipo="ascenso", desde_liga="liga-2", hacia_liga="liga-1")))

    assert findings.errors == []
    assert sorted(gap["scope"] for gap in findings.gaps) == ["liga-1:3", "liga-2:3"]
    assert {gap["kind"] for gap in findings.gaps} == {"movimiento_sin_explicar"}


def test_a_promotion_must_show_up_in_the_destination_league_next_season() -> None:
    seasons = _seasons()
    seasons = seasons[~((seasons["liga"] == "liga-1") & (seasons["season"] == 2026) & (seasons["club_id"] == "4"))]

    findings = validate_movements(seasons, _both_moves())

    assert any("no aparece en liga-1 2026" in error for error in findings.errors)


def test_a_withdrawal_needs_the_affected_matches_and_a_date_inside_the_season() -> None:
    bare = _movements(_movement(club_id="2", tipo="retiro", momento="a_mitad_de_torneo", desde_liga="liga-1", hacia_liga="fuera", partidos_afectados=""))
    early = _movements(_movement(club_id="2", tipo="retiro", momento="a_mitad_de_torneo", hacia_liga="fuera", partidos_afectados="10", fecha="2024-01-01"))

    assert any("debe citar los partidos afectados" in error for error in validate_movements(_seasons(), bare, {"10"}).errors)
    assert any("fuera de la temporada" in error for error in validate_movements(_seasons(), early, {"10"}).errors)


def test_a_withdrawal_cannot_happen_at_the_end_of_the_season() -> None:
    wrong = _movements(_movement(club_id="2", tipo="expulsion", momento="fin_de_temporada", hacia_liga="fuera", partidos_afectados="10"))

    assert any("no ocurre al fin de la temporada" in error for error in validate_movements(_seasons(), wrong, {"10"}).errors)


def test_unknown_values_missing_sources_unknown_clubs_and_repeats_are_errors() -> None:
    rows = _movements(_movement(tipo="inventado"), _movement(club_id="999"), _movement(club_id="1", fuentes="  "), _movement(club_id="1", fuentes="x"), _movement(club_id="1", fuentes="x"))
    errors = validate_movements(_seasons(), rows).errors

    assert any("tipo «inventado»" in error for error in errors)
    assert any("999" in error and "no existe en club_seasons" in error for error in errors)
    assert any("falta fuentes" in error for error in errors)
    assert any("fila repetida" in error for error in errors)


def test_cited_matches_must_exist() -> None:
    rows = _movements(_movement(club_id="2", tipo="retiro", momento="a_mitad_de_torneo", hacia_liga="fuera", partidos_afectados="10; 99"))

    errors = validate_movements(_seasons(), rows, {"10"}).errors

    assert errors == [e for e in errors if "99" in e] and len(errors) == 1


def test_low_confidence_rows_leave_the_public_table_and_become_a_gap() -> None:
    rows = _movements(_movement(), _movement(club_id="4", liga="liga-2", tipo="ascenso", desde_liga="liga-2", hacia_liga="liga-1", confianza="baja"))

    assert list(public_movements(rows)["club_id"]) == ["3"] and "season" in public_movements(rows).columns and "fuentes" not in public_movements(rows).columns
    assert "movimiento_baja_confianza" in {gap["kind"] for gap in validate_movements(_seasons(), rows).gaps}


def test_the_csv_loads_as_text_with_an_integer_season(tmp_path) -> None:
    path = tmp_path / "movimientos_clubes.csv"
    pd.DataFrame([_movement()]).to_csv(path, index=False, encoding="utf-8-sig")

    frame = load_movements(path)

    assert list(frame.columns) == list(CSV_COLUMNS) and frame.loc[0, "temporada"] == 2025 and frame.loc[0, "fecha"] == ""
    with pytest.raises(ValueError, match="faltan columnas"):
        pd.DataFrame({"club_id": ["1"]}).to_csv(path, index=False)
        load_movements(path)


@pytest.mark.parametrize(
    "tipo, row_liga, row_season, hacia, expected",
    [
        ("ascenso", "liga-2", 2025, "liga-1", None),  # visto desde liga-1 2025: aún no llegó
        ("descenso", "liga-1", 2024, "liga-2", None),  # de otro año y hacia otra liga
    ],
)
def test_movement_group_ignores_rows_that_do_not_touch_the_page(tipo, row_liga, row_season, hacia, expected) -> None:
    assert movement_group(tipo, row_liga, row_season, hacia, "liga-1", 2025) is expected


@pytest.mark.parametrize(
    "tipo, row_liga, row_season, hacia, liga, season, expected",
    [
        ("ascenso", "liga-2", 2025, "liga-1", "liga-2", 2025, "ascendieron"),
        ("ascenso", "liga-2", 2025, "liga-1", "liga-1", 2026, "llegaron_por_ascenso"),
        ("descenso", "liga-1", 2025, "liga-2", "liga-1", 2025, "descendieron"),
        ("descenso_administrativo", "liga-1", 2025, "liga-2", "liga-2", 2026, "llegaron_por_descenso"),
        ("retiro", "liga-3", 2026, "fuera", "liga-3", 2026, "salieron_en_torneo"),
        ("reposicion", "liga-1", 2025, "liga-1", "liga-1", 2025, "repuestos"),
    ],
)
def test_movement_group_is_relative_to_the_league_and_season_of_the_page(tipo, row_liga, row_season, hacia, liga, season, expected) -> None:
    assert movement_group(tipo, row_liga, row_season, hacia, liga, season) == expected
