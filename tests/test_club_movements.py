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
        ("finished", None, None, False, "pending"),  # sin marcador y sin un estado que lo explique: aún sin jugar o sin dato
        (None, None, None, False, "pending"),
        (float("nan"), None, None, False, "pending"),
        ("notstarted", None, None, False, "pending"),
        ("inprogress", None, None, False, "pending"),
        ("canceled", None, None, False, "postponed"),
        ("cancelled", None, None, False, "postponed"),
        ("suspended", None, None, False, "postponed"),
        (" Postponed ", None, None, False, "postponed"),
        ("cancelled", 3, 0, False, "awarded"),
        (None, None, None, True, "awarded"),  # un W.O. no necesita marcador para estar adjudicado
    ],
)
def test_calendar_status_is_the_same_word_for_every_league_and_season(status, home, away, walkover, expected) -> None:
    assert normalize_calendar_status(status, home, away, walkover) == expected


from gronestats.analysis.club_movements import CALENDAR_STATUSES, build_club_seasons


def test_the_calendar_contract_has_five_statuses_and_pending_is_the_one_without_data() -> None:
    assert CALENDAR_STATUSES == ("played", "awarded", "annulled", "postponed", "pending")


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


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Ronda 2: convención de `temporada` y `momento`, identidad de clubes, validaciones de fila y casos directos de cada tipo
# ---------------------------------------------------------------------------------------------------------------------------------------------

from gronestats.analysis.club_movements import MOVEMENT_TABLE_COLUMNS


def _world(editions: dict[tuple[str, int], str]) -> pd.DataFrame:
    """Plantillas a mano: (liga, edición) -> ids de clubes separados por espacios."""
    rows: list[dict] = []
    for (liga, season), clubs in editions.items():
        rows += [_season_row(liga, season, club, f"{season}-02-01", f"{season}-11-30") for club in clubs.split()]
    return pd.DataFrame(rows)


def _scopes(findings) -> list[str]:
    return sorted(gap["scope"] for gap in findings.gaps if gap["kind"] == "movimiento_sin_explicar")


# --- A: una reposición explica también su salida de la liga de origen ------------------------------------------------------------------------

def test_a_reposicion_from_liga_2_explains_the_exit_from_liga_2_and_the_entry_into_liga_1() -> None:
    seasons = _world({("liga-1", 2025): "1 2 3", ("liga-1", 2026): "1 2 4", ("liga-2", 2025): "4 5", ("liga-2", 2026): "3 5"})
    reposicion = _movement(club_id="4", liga="liga-1", temporada=2026, tipo="reposicion", momento="antes_del_torneo", desde_liga="liga-2", hacia_liga="liga-1", motivo="Repuesto por la baja de otro club")

    without = validate_movements(seasons, _movements(_movement()))
    with_it = validate_movements(seasons, _movements(_movement(), reposicion))

    assert _scopes(without) == ["liga-1:4", "liga-2:4"]  # sin la fila, el club «salió de liga-2» y «entró a liga-1»
    assert with_it.errors == [] and with_it.gaps == []  # con ella, las dos cosas quedan explicadas


# --- A: antes_del_torneo = la edición que el club no juega -------------------------------------------------------------------------------------

def _juan_aurich(**changes) -> pd.DataFrame:
    return _movements(_movement(club_id="7", liga="liga-2", temporada=2024, tipo="descenso_administrativo", momento="antes_del_torneo", desde_liga="liga-2", hacia_liga="liga-3",
                                motivo="Descenso administrativo", **changes))


def test_a_before_the_tournament_move_explains_the_exit_between_the_previous_edition_and_its_own() -> None:
    seasons = _world({("liga-2", 2023): "7 8", ("liga-2", 2024): "8", ("liga-3", 2024): "7 10"})

    findings = validate_movements(seasons, _juan_aurich())

    assert findings.errors == [] and findings.gaps == []


def test_a_before_the_tournament_move_must_show_up_in_the_destination_in_its_own_edition_not_the_next_one() -> None:
    seasons = _world({("liga-2", 2023): "7 8", ("liga-2", 2024): "8", ("liga-3", 2024): "10"})

    errors = validate_movements(seasons, _juan_aurich()).errors

    assert any("no aparece en liga-3 2024" in error for error in errors)
    assert not any("2025" in error for error in errors)


def test_a_before_the_tournament_move_also_explains_the_entry_into_the_destination_in_its_own_edition() -> None:
    seasons = _world({("liga-2", 2024): "7 8", ("liga-2", 2025): "8", ("liga-3", 2024): "10", ("liga-3", 2025): "10 7"})
    row = _movements(_movement(club_id="7", liga="liga-2", temporada=2025, tipo="descenso_administrativo", momento="antes_del_torneo", desde_liga="liga-2", hacia_liga="liga-3", motivo="Descenso administrativo"))

    findings = validate_movements(seasons, row)

    assert findings.errors == [] and findings.gaps == []


def test_an_end_of_season_move_keeps_the_old_convention_the_edition_it_leaves() -> None:
    seasons = _world({("liga-2", 2023): "7 8", ("liga-2", 2024): "8", ("liga-3", 2024): "7 10"})
    row = _movements(_movement(club_id="7", liga="liga-2", temporada=2023, tipo="descenso", desde_liga="liga-2", hacia_liga="liga-3"))

    findings = validate_movements(seasons, row)

    assert findings.errors == [] and findings.gaps == []


@pytest.mark.parametrize(
    "tipo, row_liga, row_season, hacia, liga, season, momento, expected",
    [
        ("descenso_administrativo", "liga-2", 2024, "liga-3", "liga-2", 2024, "antes_del_torneo", "descendieron"),  # la edición que el club no juega
        ("descenso_administrativo", "liga-2", 2024, "liga-3", "liga-3", 2024, "antes_del_torneo", "llegaron_por_descenso"),  # llega a la liga de destino en esa misma edición
        ("descenso_administrativo", "liga-2", 2024, "liga-3", "liga-3", 2025, "antes_del_torneo", None),  # no se cuenta dos veces
        ("descenso_administrativo", "liga-2", 2024, "liga-3", "liga-3", 2025, "fin_de_temporada", "llegaron_por_descenso"),  # el caso de siempre: llega al año siguiente
        ("descenso_administrativo", "liga-2", 2024, "liga-3", "liga-3", 2024, "fin_de_temporada", None),
        ("ascenso", "liga-2", 2025, "liga-1", "liga-1", 2025, "antes_del_torneo", "llegaron_por_ascenso"),
        ("ascenso", "liga-2", 2025, "liga-1", "liga-2", 2025, "antes_del_torneo", "ascendieron"),
        ("retiro", "liga-2", 2025, "fuera", "liga-2", 2025, "antes_del_torneo", "salieron_en_torneo"),
        ("reposicion", "liga-1", 2026, "liga-1", "liga-1", 2026, "antes_del_torneo", "repuestos"),
        ("ingreso", "liga-3", 2026, "liga-3", "liga-3", 2026, "antes_del_torneo", "repuestos"),
    ],
)
def test_movement_group_reads_the_moment_of_the_row(tipo, row_liga, row_season, hacia, liga, season, momento, expected) -> None:
    assert movement_group(tipo, row_liga, row_season, hacia, liga, season, momento=momento) == expected


# --- C: mapa de identidad de clubes ----------------------------------------------------------------------------------------------------------

def _renamed_club_squads(identity: pd.DataFrame | None) -> pd.DataFrame:
    """UCV Moquegua (sin team_id) juega Liga 2 2024; en 2025 es Deportivo Moquegua (team_id 5000). `Estable FC` tiene team_id 700 y no cambia."""
    group_teams = pd.DataFrame({"liga": ["liga-2"] * 4, "season": [2024, 2024, 2025, 2025], "phase": ["fase-regional"] * 4, "group_key": ["g"] * 4,
                                "club_key": ["ucv-moquegua", "estable-fc", "deportivo-moquegua", "estable-fc"]})
    teams = pd.DataFrame({"club_key": ["ucv-moquegua", "estable-fc", "deportivo-moquegua"], "name": ["UCV Moquegua", "Estable FC", "Deportivo Moquegua"], "team_id": [pd.NA, 700, 5000]})
    empty = pd.DataFrame(columns=["season", "home_id", "away_id", "date"])
    return build_club_seasons(empty, pd.DataFrame(columns=["team_id", "name"]), None, teams, group_teams, identity)


def _moquegua_identity() -> pd.DataFrame:
    return pd.DataFrame({"club_key": ["ucv-moquegua", "deportivo-moquegua"], "club_id": ["5000", "5000"], "nota": ["se llamaba UCV", "nombre actual"]})


def test_the_identity_map_gives_one_club_id_to_a_club_that_changed_name_and_keeps_each_seasons_key_and_name() -> None:
    frame = _renamed_club_squads(_moquegua_identity())

    moquegua = frame[frame["club_id"] == "5000"].sort_values("season")
    assert list(zip(moquegua["season"], moquegua["club_key"], moquegua["name"])) == [(2024, "ucv-moquegua", "UCV Moquegua"), (2025, "deportivo-moquegua", "Deportivo Moquegua")]


def test_the_identity_map_wins_over_the_team_id_the_club_already_had() -> None:
    identity = pd.DataFrame({"club_key": ["estable-fc"], "club_id": ["123"]})

    frame = _renamed_club_squads(identity)

    assert set(frame[frame["club_key"] == "estable-fc"]["club_id"]) == {"123"}
    assert set(frame[frame["club_key"] == "estable-fc"]["team_id"]) == {700}  # el team_id no se toca: solo cambia el club_id


def test_without_the_identity_map_the_renamed_club_is_an_unexplained_exit_and_an_unexplained_entry() -> None:
    frame = _renamed_club_squads(None)

    assert _scopes(validate_movements(frame, _movements())) == ["liga-2:5000", "liga-2:ucv-moquegua"]


def test_with_the_identity_map_the_renamed_club_is_no_longer_an_exit_plus_an_entry() -> None:
    frame = _renamed_club_squads(_moquegua_identity())

    assert validate_movements(frame, _movements()).gaps == []


@pytest.mark.parametrize(
    "identity",
    [
        pd.DataFrame(columns=["club_key", "club_id"]),  # mapa vacío
        pd.DataFrame({"club_key": ["otro-club"], "club_id": ["999"]}),  # una clave que ninguna plantilla usa
        pd.DataFrame({"club_key": ["", "ucv-moquegua", " "], "club_id": ["999", "", "888"]}),  # filas a medio llenar: se ignoran
    ],
)
def test_an_empty_unknown_or_half_filled_identity_map_changes_nothing(identity) -> None:
    assert _renamed_club_squads(identity).equals(_renamed_club_squads(None))


def test_the_identity_map_does_not_touch_liga_1_rows() -> None:
    liga1 = pd.DataFrame({"season": [2025], "home_id": [2301], "away_id": [7], "date": pd.to_datetime(["2025-03-01"])})
    teams = pd.DataFrame({"team_id": [2301, 7], "name": ["Cusco FC", "Otro"]})
    comp_teams = pd.DataFrame({"club_key": ["cusco"], "name": ["Cusco FC"], "team_id": [2301]})
    group_teams = pd.DataFrame({"liga": ["liga-2"], "season": [2024], "phase": ["g"], "group_key": ["g"], "club_key": ["cusco"]})
    identity = pd.DataFrame({"club_key": ["cusco"], "club_id": ["cusco-historico"]})

    frame = build_club_seasons(liga1, teams, None, comp_teams, group_teams, identity)

    assert sorted(zip(frame["liga"], frame["club_id"])) == [("liga-1", "2301"), ("liga-1", "7"), ("liga-2", "cusco-historico")]


def test_the_identity_csv_loads_as_text_with_a_bom_and_needs_its_two_columns(tmp_path) -> None:
    from gronestats.analysis.club_movements import load_identity

    path = tmp_path / "club_identidad.csv"
    pd.DataFrame({"club_key": ["ucv-moquegua"], "club_id": ["5000"], "nota": ["x"]}).to_csv(path, index=False, encoding="utf-8-sig")

    assert load_identity(path).to_dict("records") == [{"club_key": "ucv-moquegua", "club_id": "5000", "nota": "x"}]
    pd.DataFrame({"club_key": ["a"]}).to_csv(path, index=False)
    with pytest.raises(ValueError, match="faltan columnas"):
        load_identity(path)


# --- D: validaciones de fila ----------------------------------------------------------------------------------------------------------------

def _errors(*rows: dict, seasons: pd.DataFrame | None = None, refs: set[str] | None = None) -> list[str]:
    return validate_movements(_seasons() if seasons is None else seasons, _movements(*rows), refs).errors


def test_a_level_move_starts_in_its_own_league_and_changes_league() -> None:
    assert any("liga «liga-2»" in error and "desde_liga «liga-1»" in error for error in _errors(_movement(liga="liga-2")))
    assert any("hacia_liga debe ser distinta de desde_liga" in error for error in _errors(_movement(hacia_liga="liga-1")))


def test_an_ascenso_goes_to_a_lower_numbered_league_and_a_descenso_to_a_higher_one_or_out() -> None:
    assert any("un ascenso va a una liga de número menor" in error for error in _errors(_movement(club_id="4", liga="liga-2", tipo="ascenso", desde_liga="liga-2", hacia_liga="liga-3")))
    assert any("un ascenso va a una liga de número menor" in error for error in _errors(_movement(club_id="4", liga="liga-2", tipo="ascenso", desde_liga="liga-2", hacia_liga="fuera")))
    for tipo in ("descenso", "descenso_administrativo"):
        assert any("un descenso va a una liga de número mayor o a «fuera»" in error for error in _errors(_movement(club_id="4", liga="liga-2", tipo=tipo, desde_liga="liga-2", hacia_liga="liga-1")))
    assert _errors(_movement(hacia_liga="fuera")) == []  # un descenso a «fuera» es válido


def test_a_level_move_needs_the_club_in_the_league_it_leaves_when_that_edition_has_data() -> None:
    assert any("no estaba en liga-1 2025" in error for error in _errors(_movement(club_id="5")))  # el club 5 solo jugó Liga 2
    assert _errors(_movement(liga="liga-3", desde_liga="liga-3", hacia_liga="fuera")) == []  # no hay datos de Liga 3 2025: no se puede contrastar
    assert _errors(_movement(temporada=2026, momento="antes_del_torneo")) == []  # antes del torneo mira la edición anterior (2025), donde el club 3 sí estaba


@pytest.mark.parametrize("fecha", ["2025-13-01", "2025-02-30", "14/07/2025", "2025-7-4", "ayer", " ", "20250714"])
def test_every_row_needs_an_empty_or_valid_date(fecha) -> None:
    assert any("fecha" in error and fecha in error for error in _errors(_movement(fecha=fecha)))


def test_an_empty_or_iso_date_is_accepted_in_any_row() -> None:
    assert _errors(_movement(fecha="")) == [] and _errors(_movement(fecha="2025-11-30")) == []


@pytest.mark.parametrize("season", ["abc", "", "2025.5", "1899", "-2025"])
def test_a_bad_season_in_the_csv_names_the_row(tmp_path, season) -> None:
    path = tmp_path / "movimientos_clubes.csv"
    pd.DataFrame([_movement(club_id="3"), _movement(club_id="4", temporada=season)]).to_csv(path, index=False, encoding="utf-8-sig")

    with pytest.raises(ValueError) as caught:
        load_movements(path)
    message = str(caught.value)
    assert f"línea 3: temporada «{season}»" in message and "club 4 · liga-1 · descenso" in message  # nombra la fila (línea del archivo, club, liga y tipo)
    assert "línea 2" not in message  # la fila buena no se acusa


def test_a_season_before_1900_is_a_validation_error_not_a_crash() -> None:
    errors = _errors(_movement(temporada=1800))

    assert any("temporada" in error and "1800" in error for error in errors)


def test_the_cited_matches_are_split_trimmed_and_joined_and_a_lone_separator_cites_nothing(tmp_path) -> None:
    path = tmp_path / "movimientos_clubes.csv"
    rows = [_movement(club_id="2", partidos_afectados="10 ;; 11 ;"), _movement(club_id="1", partidos_afectados=";"), _movement(club_id="3", partidos_afectados="  ")]
    pd.DataFrame(rows).to_csv(path, index=False, encoding="utf-8-sig")

    frame = load_movements(path)

    assert list(frame["partidos_afectados"]) == ["10; 11", "", ""]
    bare = _errors(_movement(club_id="2", tipo="retiro", momento="a_mitad_de_torneo", hacia_liga="fuera", partidos_afectados=";"))
    assert any("debe citar los partidos afectados" in error for error in bare)  # aunque el marcador llegue sin normalizar


@pytest.mark.parametrize(
    "motivo",
    ["Dato de SofaScore", "según DeChalaca", "SOFASCORE y otros", "fuente: dechalaca.com", "Sofa Score lo marca", "según De Chalaca", "sofa-score", "sofa.score", "De  Chalaca", "SOFA SCORE"],
)
def test_the_reason_cannot_name_the_data_source_because_the_web_publishes_it(motivo) -> None:
    assert any("nombra la fuente de los datos" in error for error in _errors(_movement(motivo=motivo)))


def test_a_neutral_reason_passes() -> None:
    assert _errors(_movement(motivo="Terminó en los últimos puestos de la tabla acumulada")) == []


def test_the_sources_column_may_name_the_data_source_because_only_the_reason_is_published() -> None:
    assert _errors(_movement(fuentes="https://www.sofascore.com/es/torneo (2026-12-16); https://dechalaca.com/fichas (2026-12-16)")) == []


def test_a_before_the_tournament_destination_edition_without_data_is_not_an_error() -> None:
    seasons = _world({("liga-2", 2023): "7 8", ("liga-2", 2024): "8"})  # no hay datos de Liga 3 2024: no se puede contrastar el destino

    assert validate_movements(seasons, _juan_aurich()).errors == []


def test_the_csv_tolerates_spaces_around_the_season_and_an_empty_file(tmp_path) -> None:
    path = tmp_path / "movimientos_clubes.csv"
    pd.DataFrame([_movement(temporada=" 2025 ")]).to_csv(path, index=False, encoding="utf-8-sig")
    assert list(load_movements(path)["temporada"]) == [2025]

    pd.DataFrame(columns=list(CSV_COLUMNS)).to_csv(path, index=False, encoding="utf-8-sig")
    empty = load_movements(path)
    assert empty.empty and list(empty.columns) == list(CSV_COLUMNS)
    assert validate_movements(_seasons(), empty).errors == []


# --- F: casos directos que faltaban ---------------------------------------------------------------------------------------------------------

def test_an_ingreso_from_outside_explains_the_entry_into_liga_3() -> None:
    seasons = _world({("liga-3", 2025): "20 21", ("liga-3", 2026): "20 21 22"})
    row = _movements(_movement(club_id="22", liga="liga-3", temporada=2026, tipo="ingreso", momento="antes_del_torneo", desde_liga="fuera", hacia_liga="liga-3", motivo="Llegó desde la Copa Perú"))

    assert _scopes(validate_movements(seasons, _movements())) == ["liga-3:22"]
    findings = validate_movements(seasons, row)
    assert findings.errors == [] and findings.gaps == []
    assert list(public_movements(row)[["club_id", "season", "tipo"]].iloc[0]) == ["22", 2026, "ingreso"]


@pytest.mark.parametrize("tipo", ["retiro", "expulsion", "descalificacion", "licencia_revocada"])
def test_every_mid_tournament_exit_type_is_explained_cited_and_dated_inside_the_season(tipo) -> None:
    seasons = _world({("liga-2", 2025): "4 5 6", ("liga-2", 2026): "5 6"})
    base = dict(club_id="4", liga="liga-2", tipo=tipo, momento="a_mitad_de_torneo", desde_liga="liga-2", hacia_liga="fuera", fecha="2025-06-01", partidos_afectados="10; 11")

    ok = validate_movements(seasons, _movements(_movement(**base)), {"10", "11"})
    assert ok.errors == [] and ok.gaps == []
    assert any("no ocurre al fin de la temporada" in e for e in validate_movements(seasons, _movements(_movement(**base | {"momento": "fin_de_temporada"})), {"10", "11"}).errors)
    assert any("debe citar los partidos afectados" in e for e in validate_movements(seasons, _movements(_movement(**base | {"partidos_afectados": ""})), {"10", "11"}).errors)
    assert any("fuera de la temporada" in e for e in validate_movements(seasons, _movements(_movement(**base | {"fecha": "2027-01-01"})), {"10", "11"}).errors)


def test_a_medium_confidence_row_is_published_and_is_not_a_gap() -> None:
    rows = _movements(_movement(confianza="media"))

    assert list(public_movements(rows)["confianza"]) == ["media"]
    assert "movimiento_baja_confianza" not in {gap["kind"] for gap in validate_movements(_seasons(), rows).gaps}


@pytest.mark.parametrize("column, value", [("momento", "durante"), ("liga", "liga-9"), ("liga", "fuera"), ("desde_liga", "liga-9"), ("hacia_liga", "liga-9"), ("confianza", "segura"), ("confianza", "")])
def test_an_invalid_value_in_a_closed_column_is_an_error_that_names_it(column, value) -> None:
    errors = _errors(_movement(**{column: value}))

    assert any(f"{column} «{value}» no es válido" in error for error in errors)


def test_a_gap_names_the_club_and_its_id() -> None:
    findings = validate_movements(_seasons(), _movements(_movement(club_id="4", liga="liga-2", tipo="ascenso", desde_liga="liga-2", hacia_liga="liga-1")))

    reasons = {gap["scope"]: gap["reason"] for gap in findings.gaps}
    assert "C3" in reasons["liga-1:3"] and "(3)" in reasons["liga-1:3"]  # nombre (id)
    low = validate_movements(_seasons(), _movements(_movement(confianza="baja")))
    assert any("C3" in gap["reason"] for gap in low.gaps if gap["kind"] == "movimiento_baja_confianza")


def test_the_public_table_keeps_the_column_order_of_the_bundle() -> None:
    assert list(public_movements(_movements(_movement())).columns) == list(MOVEMENT_TABLE_COLUMNS)


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Ronda 3: falsos negativos del validador (cada regla con un CSV incorrecto que antes pasaba) y llegadas de los tipos que salen con el torneo en marcha
# ---------------------------------------------------------------------------------------------------------------------------------------------

MID_TYPES = ["retiro", "expulsion", "descalificacion", "licencia_revocada"]


def _mid(**changes) -> dict:
    """Un retiro a mitad de torneo válido del club 3 en Liga 1 2025 (cita el partido «10»); cada prueba cambia lo que quiere romper."""
    base = dict(club_id="3", liga="liga-1", temporada=2025, tipo="retiro", momento="a_mitad_de_torneo", fecha="2025-06-01", desde_liga="liga-1", hacia_liga="fuera", motivo="Se retiró", partidos_afectados="10")
    return _movement(**base | changes)


def _mid_errors(*rows: dict, seasons: pd.DataFrame | None = None) -> list[str]:
    return _errors(*rows, seasons=seasons, refs={"10"})


def test_the_valid_mid_tournament_base_row_has_no_errors() -> None:
    assert _mid_errors(_mid()) == []


@pytest.mark.parametrize("tipo", MID_TYPES)
def test_an_exit_during_the_tournament_starts_in_its_own_league(tipo) -> None:
    errors = _mid_errors(_mid(tipo=tipo, liga="liga-2"))

    assert any("liga «liga-2» y desde_liga «liga-1» deben ser la misma" in error for error in errors)


@pytest.mark.parametrize("tipo", ["reposicion", "ingreso"])
def test_an_entry_is_filed_under_the_league_it_arrives_in(tipo) -> None:
    wrong = _movement(club_id="4", liga="liga-2", temporada=2026, tipo=tipo, momento="antes_del_torneo", desde_liga="fuera", hacia_liga="liga-1")
    right = _movement(club_id="4", liga="liga-1", temporada=2026, tipo=tipo, momento="antes_del_torneo", desde_liga="fuera", hacia_liga="liga-1")

    assert any("liga «liga-2» y hacia_liga «liga-1» deben ser la misma" in error for error in _errors(wrong))
    assert not any("deben ser la misma" in error for error in _errors(right))


@pytest.mark.parametrize("tipo", MID_TYPES)
def test_an_exit_during_the_tournament_needs_the_club_in_the_league_it_leaves(tipo) -> None:
    assert any("no estaba en liga-1 2025" in error for error in _mid_errors(_mid(tipo=tipo, club_id="5")))  # el club 5 solo jugó Liga 2
    assert _mid_errors(_mid(tipo=tipo, liga="liga-3", desde_liga="liga-3")) == []  # no hay datos de Liga 3 2025: no se puede contrastar


def test_an_exit_before_the_tournament_looks_at_the_previous_edition() -> None:
    before = dict(momento="antes_del_torneo", temporada=2026, fecha="")

    assert _mid_errors(_mid(club_id="3", **before)) == []  # el club 3 jugó Liga 1 2025 y no la 2026
    assert any("no estaba en liga-1 2025" in error for error in _mid_errors(_mid(club_id="4", **before)))  # el club 4 llegó a Liga 1 en 2026: en 2025 no estaba


@pytest.mark.parametrize("tipo", ["reposicion", "ingreso"])
def test_an_entry_needs_the_club_in_the_destination_edition_when_it_has_data(tipo) -> None:
    arriving = dict(liga="liga-1", temporada=2026, tipo=tipo, momento="antes_del_torneo", desde_liga="fuera", hacia_liga="liga-1")
    nothing = dict(arriving, liga="liga-3", hacia_liga="liga-3")

    assert any("no aparece en liga-1 2026" in error for error in _errors(_movement(club_id="5", **arriving)))  # el club 5 no está en Liga 1 2026
    assert not any("no aparece" in error for error in _errors(_movement(club_id="4", **arriving)))
    assert not any("no aparece" in error for error in _errors(_movement(club_id="5", **nothing)))  # sin datos de Liga 3 2026 no se puede contrastar


@pytest.mark.parametrize("tipo", MID_TYPES)
def test_an_exit_during_the_tournament_goes_out_or_to_a_league_of_higher_number(tipo) -> None:
    seasons = _world({("liga-1", 2025): "3", ("liga-2", 2025): "3", ("liga-2", 2026): "3", ("liga-3", 2026): "3"})
    row = dict(tipo=tipo, club_id="3", desde_liga="liga-2", liga="liga-2")

    def errors(target: str) -> list[str]:
        return [error for error in _mid_errors(_mid(**row, hacia_liga=target), seasons=seasons) if "va a «fuera» o a una liga de número mayor" in error]

    assert errors("liga-1") and errors("liga-2")  # a una superior o a la misma
    assert not errors("liga-3") and not errors("fuera")


@pytest.mark.parametrize("fuentes", ["Wikipedia (2026-12-16)", "es.wikipedia.org/wiki/Liga_1 (2026-12-16)", "ftp://ejemplo.org (2026-12-16)", "http:// ", "www.ejemplo.org"])
def test_the_sources_need_at_least_one_http_link(fuentes) -> None:
    assert any("URL" in error for error in _errors(_movement(fuentes=fuentes)))


@pytest.mark.parametrize("fuentes", ["https://ejemplo.org (2026-12-16)", "http://ejemplo.org", "Wikipedia; https://es.wikipedia.org/wiki/Liga_1_2025 (2026-12-16)"])
def test_a_source_with_an_http_or_https_link_passes(fuentes) -> None:
    assert _errors(_movement(fuentes=fuentes)) == []


@pytest.mark.parametrize("fecha, valid", [("2023-12-31", False), ("2024-01-01", True), ("2025-06-01", True), ("2026-12-31", True), ("2027-01-01", False), ("2019-05-05", False)])
def test_a_date_stays_within_a_year_of_the_season_in_every_row(fecha, valid) -> None:
    errors = _errors(_movement(fecha=fecha))  # un descenso de fin de temporada 2025: la regla vale para todas las filas

    assert (not any("más de un año" in error for error in errors)) is valid


def test_a_date_that_far_from_the_season_in_a_mid_tournament_row_is_also_flagged() -> None:
    assert any("más de un año" in error for error in _mid_errors(_mid(fecha="2021-06-01")))


def test_an_exit_to_a_league_also_explains_the_entry_there() -> None:
    seasons = _world({("liga-2", 2024): "7 8", ("liga-2", 2025): "8", ("liga-3", 2024): "10", ("liga-3", 2025): "10 7"})
    row = _movement(club_id="7", liga="liga-2", temporada=2024, tipo="licencia_revocada", momento="a_mitad_de_torneo", fecha="2024-06-01", desde_liga="liga-2", hacia_liga="liga-3", partidos_afectados="10", motivo="Perdió la licencia")

    findings = validate_movements(seasons, _movements(row), {"10"})

    assert findings.errors == [] and findings.gaps == []


@pytest.mark.parametrize(
    "tipo, row_liga, row_season, hacia, liga, season, momento, expected",
    [
        ("licencia_revocada", "liga-2", 2024, "liga-3", "liga-3", 2025, "a_mitad_de_torneo", "llegaron_por_descenso"),  # el caso de Municipal
        ("licencia_revocada", "liga-2", 2024, "liga-3", "liga-2", 2024, "a_mitad_de_torneo", "salieron_en_torneo"),
        ("licencia_revocada", "liga-2", 2024, "liga-3", "liga-3", 2024, "a_mitad_de_torneo", None),  # todavía no llegó
        ("licencia_revocada", "liga-2", 2024, "liga-3", "liga-3", 2026, "a_mitad_de_torneo", None),  # ni se cuenta dos años
        ("descalificacion", "liga-2", 2024, "liga-3", "liga-3", 2024, "antes_del_torneo", "llegaron_por_descenso"),
        ("expulsion", "liga-3", 2026, "liga-2", "liga-2", 2027, "a_mitad_de_torneo", "llegaron_por_ascenso"),  # a una liga de número menor
        ("retiro", "liga-2", 2026, "fuera", "liga-3", 2027, "a_mitad_de_torneo", None),  # «fuera» no llega a ninguna página
        ("expulsion", "liga-1", 2025, "liga-2", "liga-1", 2025, "a_mitad_de_torneo", "salieron_en_torneo"),
        ("expulsion", "liga-1", 2025, "liga-2", "liga-2", 2026, "a_mitad_de_torneo", "llegaron_por_descenso"),
    ],
)
def test_a_mid_tournament_exit_to_a_league_arrives_there_the_next_edition(tipo, row_liga, row_season, hacia, liga, season, momento, expected) -> None:
    assert movement_group(tipo, row_liga, row_season, hacia, liga, season, momento=momento) == expected


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Ronda 4: la llegada se comprueba contra los INSCRITOS de la edición (también los que aún no jugaron); lo que ya había sigue usando a quien jugó
# ---------------------------------------------------------------------------------------------------------------------------------------------

def _unplayed(frame: pd.DataFrame, liga: str, season: int, *clubs: str) -> pd.DataFrame:
    """Los mismos inscritos, pero esos clubes todavía sin partidos en esa edición (un torneo con grupos que empiezan en días distintos)."""
    frame = frame.copy()
    frame.loc[(frame["liga"] == liga) & (frame["season"] == season) & frame["club_id"].isin(clubs), "n_matches"] = 0
    return frame


def _running_edition() -> pd.DataFrame:
    """Liga 1 2027 ya empezó: 1 y 2 jugaron; 4 está inscrito y aún no. El club 4 jugó Liga 2 2026."""
    seasons = _world({("liga-2", 2026): "4 5", ("liga-1", 2026): "1 2", ("liga-1", 2027): "1 2 4"})
    return _unplayed(seasons, "liga-1", 2027, "4")


def test_a_promotion_to_a_running_edition_passes_with_an_enrolled_club_that_has_not_played_yet() -> None:
    row = _movements(_movement(club_id="4", liga="liga-2", temporada=2026, tipo="ascenso", desde_liga="liga-2", hacia_liga="liga-1"))

    assert validate_movements(_running_edition(), row).errors == []


@pytest.mark.parametrize("tipo", ["reposicion", "ingreso"])
def test_an_entry_into_a_running_edition_passes_with_an_enrolled_club_that_has_not_played_yet(tipo) -> None:
    row = _movements(_movement(club_id="4", liga="liga-1", temporada=2027, tipo=tipo, momento="antes_del_torneo", desde_liga="fuera", hacia_liga="liga-1"))

    assert validate_movements(_running_edition(), row).errors == []


def test_a_club_that_is_not_enrolled_in_the_destination_edition_is_still_an_error() -> None:
    promotion = _movements(_movement(club_id="5", liga="liga-2", temporada=2026, tipo="ascenso", desde_liga="liga-2", hacia_liga="liga-1"))
    entry = _movements(_movement(club_id="5", liga="liga-1", temporada=2027, tipo="reposicion", momento="antes_del_torneo", desde_liga="fuera", hacia_liga="liga-1"))

    assert any("no aparece en liga-1 2027" in error for error in validate_movements(_running_edition(), promotion).errors)
    assert any("no aparece en liga-1 2027" in error for error in validate_movements(_running_edition(), entry).errors)


def _two_administrative_relegations() -> tuple[pd.DataFrame, pd.DataFrame]:
    """El caso real que motivó contar solo a quien jugó: Juan Aurich (7) y Unión Huaral (9) figuran inscritos en Liga 2 2024 con 0 partidos y bajan antes del torneo."""
    seasons = _world({("liga-2", 2023): "7 8 9", ("liga-2", 2024): "7 8 9", ("liga-3", 2024): "7 9 10"})
    rows = [_movement(club_id=club, liga="liga-2", temporada=2024, tipo="descenso_administrativo", momento="antes_del_torneo", desde_liga="liga-2", hacia_liga="liga-3", motivo="Descenso administrativo") for club in ("7", "9")]
    return _unplayed(seasons, "liga-2", 2024, "7", "9"), _movements(*rows)


def test_the_two_administrative_relegations_with_zero_matches_in_the_edition_still_have_no_gap_and_no_error() -> None:
    seasons, rows = _two_administrative_relegations()

    findings = validate_movements(seasons, rows)

    assert findings.errors == [] and findings.gaps == []


def test_an_enrolled_club_without_matches_still_counts_as_an_exit_when_nothing_explains_it() -> None:
    seasons, _ = _two_administrative_relegations()

    assert _scopes(validate_movements(seasons, _movements())) == ["liga-2:7", "liga-2:9"]  # `_unexplained` sigue contando a quien jugó


def test_an_exit_during_the_tournament_still_needs_the_club_to_have_played_that_edition() -> None:
    seasons = _unplayed(_world({("liga-2", 2025): "4 5 6"}), "liga-2", 2025, "4")
    row = _movements(_movement(club_id="4", liga="liga-2", temporada=2025, tipo="retiro", momento="a_mitad_de_torneo", fecha="2025-06-01", desde_liga="liga-2", hacia_liga="fuera", partidos_afectados="10"))

    assert any("no estaba en liga-2 2025" in error for error in validate_movements(seasons, row, {"10"}).errors)


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Ronda 3: «suspendido» (plaza en disputa), registro de clubes sin plantilla y la Copa Perú como origen
# ---------------------------------------------------------------------------------------------------------------------------------------------

from gronestats.analysis.club_movements import MOVEMENT_GROUPS, MOVEMENT_TYPES, ORIGINS, load_registry, public_registry


def _suspended(**changes) -> dict:
    """Sport Boys (aquí el club 1): jugó Liga 1 2026 y su plaza de Liga 1 2027 queda en suspenso mientras apela."""
    return _movement(club_id="1", liga="liga-1", temporada=2027, tipo="suspendido", momento="antes_del_torneo", desde_liga="liga-1", hacia_liga="liga-1",
                     motivo="Le negaron la licencia; apeló y su plaza queda en suspenso") | changes


def test_suspendido_is_a_movement_type_with_its_own_group() -> None:
    assert "suspendido" in MOVEMENT_TYPES and "suspendidos" in MOVEMENT_GROUPS
    assert MOVEMENT_GROUPS[:6] == ("ascendieron", "descendieron", "llegaron_por_ascenso", "llegaron_por_descenso", "salieron_en_torneo", "repuestos")  # los seis de antes, en su orden


@pytest.mark.parametrize(
    "liga, season, expected",
    [("liga-1", 2027, "suspendidos"), ("liga-1", 2026, None), ("liga-1", 2028, None), ("liga-2", 2027, None)],
)
def test_a_suspended_club_only_shows_up_in_the_league_and_season_of_the_disputed_place(liga, season, expected) -> None:
    assert movement_group("suspendido", "liga-1", 2027, "liga-1", liga, season, "antes_del_torneo") == expected


def test_a_suspended_club_from_another_league_is_still_only_in_the_disputed_league() -> None:
    # Binacional: viene de Liga 2 y reclama una plaza de Liga 1 2027; en la página de Liga 2 no aparece como suspendido
    assert movement_group("suspendido", "liga-1", 2027, "liga-1", "liga-2", 2027, "antes_del_torneo", "liga-2") is None
    assert movement_group("suspendido", "liga-1", 2027, "liga-1", "liga-1", 2027, "antes_del_torneo", "liga-2") == "suspendidos"


def test_a_suspension_explains_no_exit() -> None:
    seasons = _world({("liga-1", 2026): "1 2", ("liga-1", 2027): "2"})  # el club 1 no figura en 2027: su salida sigue sin explicar

    findings = validate_movements(seasons, _movements(_suspended()))

    assert findings.errors == []
    assert _scopes(findings) == ["liga-1:1"]


def test_a_suspension_explains_no_entry_either() -> None:
    seasons = _world({("liga-1", 2026): "2", ("liga-1", 2027): "1 2", ("liga-2", 2026): "1 9", ("liga-2", 2027): "9"})  # Binacional (1) termina jugando Liga 1 2027: hace falta otro movimiento que lo diga

    findings = validate_movements(seasons, _movements(_suspended(desde_liga="liga-2")))

    assert findings.errors == []
    assert _scopes(findings) == ["liga-1:1", "liga-2:1"]


def test_a_suspension_raises_no_direction_errors_from_the_same_or_another_league() -> None:
    seasons = _world({("liga-1", 2026): "1 2", ("liga-2", 2026): "3"})

    assert validate_movements(seasons, _movements(_suspended(), _suspended(club_id="3", desde_liga="liga-2"))).errors == []


def test_a_suspension_is_filed_under_the_disputed_league_before_the_tournament() -> None:
    seasons = _world({("liga-1", 2026): "1 2"})

    assert any("suspendido" in error and "hacia_liga" in error for error in validate_movements(seasons, _movements(_suspended(liga="liga-2", hacia_liga="liga-1"))).errors)
    assert any("suspendido" in error and "antes_del_torneo" in error for error in validate_movements(seasons, _movements(_suspended(momento="fin_de_temporada"))).errors)


# --- registro de clubes sin plantilla ---------------------------------------------------------------------------------------------------------

def _ada(**changes) -> dict:
    """ADA Cajabamba: campeón de la Copa Perú 2026, sube a la Liga 2 2027 y aún no tiene ningún partido en los datos."""
    return _movement(club_id="ada-cajabamba", liga="liga-2", temporada=2027, tipo="ingreso", momento="antes_del_torneo", desde_liga="copa-peru", hacia_liga="liga-2",
                     motivo="Campeón de la Copa Perú 2026; sube a la Liga 2 2027") | changes


def test_a_club_of_the_registry_without_any_season_passes_and_one_missing_from_it_is_still_an_error() -> None:
    rows = _movements(_ada())

    assert any("ada-cajabamba" in error and "no existe en club_seasons" in error for error in validate_movements(_seasons(), rows).errors)
    assert validate_movements(_seasons(), rows, registry={"ada-cajabamba"}).errors == []
    other = _movements(_ada(club_id="otro-club"))
    assert any("otro-club" in error and "ni en clubes_registro" in error for error in validate_movements(_seasons(), other, registry={"ada-cajabamba"}).errors)


def _registry_csv(path, text: str) -> None:
    path.write_bytes(("﻿" + text).replace("\n", "\r\n").encode("utf-8"))


def test_the_registry_loads_as_text_with_a_bom_and_crlf_and_publishes_only_id_name_and_crest(tmp_path) -> None:
    path = tmp_path / "clubes_registro.csv"
    _registry_csv(path, "club_id,nombre,crest_id,fuente,consultado\nada-cajabamba,ADA Cajabamba,,https://ejemplo.org,2026-12-19\notro,Otro FC,1234,https://ejemplo.org,2026-12-19\n")

    frame = load_registry(path)

    assert list(frame["club_id"]) == ["ada-cajabamba", "otro"] and list(frame["crest_id"]) == ["", "1234"]
    published = public_registry(frame)
    assert list(published.columns) == ["club_id", "nombre", "crest_id"]
    assert published["crest_id"].iloc[0] is None and published["crest_id"].iloc[1] == "1234"  # sin escudo: nulo, la web pinta el monograma


@pytest.mark.parametrize(
    "line, message",
    [
        ("ada-cajabamba,,,https://ejemplo.org,2026-12-19", "falta nombre"),
        (",ADA Cajabamba,,https://ejemplo.org,2026-12-19", "falta club_id"),
        ("ada-cajabamba,ADA Cajabamba,abc,https://ejemplo.org,2026-12-19", "crest_id"),
        ("ada-cajabamba,ADA Cajabamba,,sin enlace,2026-12-19", "fuente"),
        ("ada-cajabamba,ADA Cajabamba,,https://ejemplo.org,19/12/2026", "consultado"),
    ],
)
def test_a_bad_registry_row_stops_the_load_and_names_the_problem(tmp_path, line, message) -> None:
    path = tmp_path / "clubes_registro.csv"
    _registry_csv(path, f"club_id,nombre,crest_id,fuente,consultado\n{line}\n")

    with pytest.raises(ValueError, match=message):
        load_registry(path)


def test_a_repeated_registry_id_stops_the_load(tmp_path) -> None:
    path = tmp_path / "clubes_registro.csv"
    _registry_csv(path, "club_id,nombre,crest_id,fuente,consultado\nx,X,,https://e.org,2026-12-19\nx,X bis,,https://e.org,2026-12-19\n")

    with pytest.raises(ValueError, match="repetido"):
        load_registry(path)


# --- la Copa Perú como origen -----------------------------------------------------------------------------------------------------------------

def test_copa_peru_is_a_valid_origin_but_not_a_destination() -> None:
    assert "copa-peru" in ORIGINS
    errors = validate_movements(_seasons(), _movements(_movement(hacia_liga="copa-peru"))).errors
    assert any("hacia_liga «copa-peru» no es válido" in error for error in errors)


@pytest.mark.parametrize("liga, season, expected", [("liga-2", 2027, "llegaron_por_ascenso"), ("liga-2", 2026, None), ("liga-1", 2027, None)])
def test_an_arrival_from_copa_peru_falls_under_arrived_by_promotion(liga, season, expected) -> None:
    assert movement_group("ingreso", "liga-2", 2027, "liga-2", liga, season, "antes_del_torneo", "copa-peru") == expected


def test_an_arrival_from_outside_is_still_replaced_or_admitted() -> None:
    assert movement_group("ingreso", "liga-2", 2027, "liga-2", "liga-2", 2027, "antes_del_torneo", "fuera") == "repuestos"
    assert movement_group("ingreso", "liga-2", 2027, "liga-2", "liga-2", 2027, "antes_del_torneo") == "repuestos"  # sin origen: como antes


def test_an_arrival_from_copa_peru_explains_the_entry_and_has_no_errors() -> None:
    seasons = _world({("liga-2", 2026): "4 5", ("liga-2", 2027): "4 5 6"})
    row = _movements(_ada(club_id="6"))

    assert _scopes(validate_movements(seasons, _movements())) == ["liga-2:6"]
    findings = validate_movements(seasons, row)
    assert findings.errors == [] and findings.gaps == []


def test_an_ascenso_from_copa_peru_is_rejected_with_a_message_that_says_how_to_file_it() -> None:
    # (club_id, liga, season, tipo) es la llave: FC Cajamarca 2025 entró desde la Copa Perú y ascendió de Liga 2 el mismo año; como «ascenso» las dos filas chocarían
    errors = validate_movements(_seasons(), _movements(_ada(tipo="ascenso")), registry={"ada-cajabamba"}).errors

    assert any("desde la Copa Perú" in error and "ingreso" in error for error in errors)


# --- ronda 4: endurecer el registro, la Copa Perú y los suspendidos ---------------------------------------------------------------------------

@pytest.mark.parametrize("tipo", ["reposicion"])
def test_copa_peru_as_origin_is_only_valid_for_an_ingreso(tipo) -> None:
    seasons = _world({("liga-2", 2026): "4 5", ("liga-2", 2027): "4 5 6"})

    errors = validate_movements(seasons, _movements(_ada(club_id="6", tipo=tipo))).errors

    assert any("Copa Perú" in error and "ingreso" in error for error in errors)
    assert validate_movements(seasons, _movements(_ada(club_id="6"))).errors == []


@pytest.mark.parametrize("tipo, changes", [
    ("ascenso", dict(liga="liga-2", desde_liga="liga-2", hacia_liga="liga-1", temporada=2026, momento="fin_de_temporada")),
    ("descenso", dict(liga="liga-1", desde_liga="liga-1", hacia_liga="liga-2", temporada=2026, momento="fin_de_temporada")),
    ("descenso_administrativo", dict(liga="liga-1", desde_liga="liga-1", hacia_liga="liga-2", temporada=2026, momento="antes_del_torneo")),
    ("retiro", dict(liga="liga-1", desde_liga="liga-1", hacia_liga="fuera", temporada=2026, momento="antes_del_torneo")),
    ("expulsion", dict(liga="liga-1", desde_liga="liga-1", hacia_liga="fuera", temporada=2026, momento="antes_del_torneo")),
    ("descalificacion", dict(liga="liga-1", desde_liga="liga-1", hacia_liga="fuera", temporada=2026, momento="antes_del_torneo")),
    ("licencia_revocada", dict(liga="liga-1", desde_liga="liga-1", hacia_liga="fuera", temporada=2026, momento="antes_del_torneo")),
])
def test_a_club_only_in_the_registry_cannot_leave_a_league_it_never_played(tipo, changes) -> None:
    row = _movement(club_id="ada-cajabamba", tipo=tipo, **changes)

    errors = validate_movements(_seasons(), _movements(row), registry={"ada-cajabamba"}).errors

    assert any("ada-cajabamba" in error and "el club no tiene temporadas en los datos" in error for error in errors)


@pytest.mark.parametrize("row", [
    _ada(),
    _ada(tipo="reposicion", desde_liga="fuera"),
    _suspended(club_id="ada-cajabamba", desde_liga="liga-2", hacia_liga="liga-1", liga="liga-1"),
])
def test_a_club_only_in_the_registry_may_enter_or_be_suspended(row) -> None:
    assert validate_movements(_seasons(), _movements(row), registry={"ada-cajabamba"}).errors == []


def test_a_suspension_must_come_from_the_league_the_club_played_the_edition_before() -> None:
    seasons = _world({("liga-1", 2026): "1 2", ("liga-2", 2026): "3 4"})

    wrong = validate_movements(seasons, _movements(_suspended(desde_liga="liga-2"))).errors  # el club 1 jugó Liga 1 2026, no Liga 2
    assert any("suspendido" in error and "no estaba en liga-2 2026" in error for error in wrong)
    assert validate_movements(seasons, _movements(_suspended(club_id="3", desde_liga="liga-2"))).errors == []  # Binacional: jugó Liga 2 2026
    no_data = _world({("liga-1", 2026): "1 2"})  # no hay datos de Liga 3 2026: no se puede contrastar
    assert validate_movements(no_data, _movements(_suspended(club_id="1", desde_liga="liga-3"))).errors == []

