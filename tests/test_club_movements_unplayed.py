"""Casos reales que el validador de movimientos tuvo que aprender: un club inscrito que no jugó nada (Juan Aurich y Unión Huaral en la Liga 2 2024) y una baja anunciada antes de empezar el torneo (Deportivo Municipal en la Liga 3 2026)."""

from __future__ import annotations

import pandas as pd

from gronestats.analysis.club_movements import CSV_COLUMNS, validate_movements


def _row(liga: str, season: int, club: str, n_matches: int = 30, first: str | None = None, last: str | None = None) -> dict:
    first = first or f"{season}-02-01"
    last = last or f"{season}-11-30"
    return {"liga": liga, "season": season, "club_id": club, "club_key": None, "team_id": int(club), "name": f"C{club}", "n_matches": n_matches, "first_date": first, "last_date": last}


def _movement(**changes) -> dict:
    base = {"club_id": "7", "liga": "liga-2", "temporada": 2024, "tipo": "descenso_administrativo", "momento": "antes_del_torneo", "fecha": "", "desde_liga": "liga-2", "hacia_liga": "liga-3",
            "motivo": "Perdió la categoría y no jugó el torneo", "partidos_afectados": "", "fuentes": "https://es.wikipedia.org/wiki/Liga2_2024_(Perú) (2026-12-16)", "confianza": "alta"}
    return base | changes


def _movements(*rows: dict) -> pd.DataFrame:
    return pd.DataFrame(list(rows), columns=list(CSV_COLUMNS))


def test_a_club_listed_in_the_groups_that_played_no_match_is_not_a_member_of_that_edition() -> None:
    # Juan Aurich figura en la Liga 2 2024 (el grupo lo lista) pero tiene 0 partidos: no jugó. El movimiento `antes_del_torneo 2024` explica que no esté, y 2024 no es una salida «tras 2024».
    seasons = pd.DataFrame([_row("liga-2", 2023, "7"), _row("liga-2", 2023, "8"), _row("liga-2", 2024, "7", n_matches=0, first=None, last=None), _row("liga-2", 2024, "8"), _row("liga-2", 2025, "8")])
    seasons.loc[(seasons["club_id"] == "7") & (seasons["season"] == 2024), ["first_date", "last_date"]] = None

    findings = validate_movements(seasons, _movements(_movement()))

    assert findings.errors == [] and findings.gaps == []


def test_a_club_that_played_nothing_and_has_no_movement_is_still_reported_as_an_exit() -> None:
    seasons = pd.DataFrame([_row("liga-2", 2023, "7"), _row("liga-2", 2023, "8"), _row("liga-2", 2024, "7", n_matches=0), _row("liga-2", 2024, "8")])

    findings = validate_movements(seasons, _movements())

    assert [gap["scope"] for gap in findings.gaps] == ["liga-2:7"]  # sin la fila, el club «salió de liga-2 tras 2023»: no se esconde por tener 0 partidos


def test_a_before_the_tournament_date_may_come_before_the_first_match_of_the_season() -> None:
    # Deportivo Municipal fue descalificado de la Liga 3 2026 el 2026-03-26; el torneo empezó el 2026-05-30.
    seasons = pd.DataFrame([_row("liga-3", 2025, "9"), _row("liga-3", 2025, "8"), _row("liga-3", 2026, "8", first="2026-05-30", last="2026-11-29")])
    move = _movement(club_id="9", liga="liga-3", temporada=2026, tipo="descalificacion", desde_liga="liga-3", hacia_liga="fuera", fecha="2026-03-26", motivo="Descalificado por deudas")

    findings = validate_movements(seasons, _movements(move))

    assert findings.errors == []


def test_a_mid_tournament_date_still_has_to_fall_inside_the_season() -> None:
    seasons = pd.DataFrame([_row("liga-3", 2026, "8", first="2026-05-30", last="2026-11-29"), _row("liga-3", 2026, "9", first="2026-05-30", last="2026-11-29")])
    move = _movement(club_id="9", liga="liga-3", temporada=2026, tipo="descalificacion", momento="a_mitad_de_torneo", desde_liga="liga-3", hacia_liga="fuera", fecha="2026-03-26", partidos_afectados="a")

    errors = validate_movements(seasons, _movements(move), {"a"}).errors

    assert any("fuera de la temporada" in error for error in errors)


def test_an_edition_without_a_single_match_yet_counts_its_registered_clubs() -> None:
    # Temporada recién inscrita (antes de la primera fecha): nadie tiene partidos, y los ascendidos y descendidos deben poder verse entre los inscritos.
    seasons = pd.DataFrame([_row("liga-1", 2026, "1"), _row("liga-1", 2026, "2"), _row("liga-2", 2026, "3"), _row("liga-2", 2026, "4"),
                            _row("liga-1", 2027, "1", n_matches=0), _row("liga-1", 2027, "3", n_matches=0), _row("liga-2", 2027, "2", n_matches=0), _row("liga-2", 2027, "4", n_matches=0)])
    moves = _movements(_movement(club_id="2", liga="liga-1", temporada=2026, tipo="descenso", momento="fin_de_temporada", desde_liga="liga-1", hacia_liga="liga-2", motivo="Último de la tabla"),
                       _movement(club_id="3", liga="liga-2", temporada=2026, tipo="ascenso", momento="fin_de_temporada", desde_liga="liga-2", hacia_liga="liga-1", motivo="Campeón"))

    findings = validate_movements(seasons, moves)

    assert findings.errors == [] and findings.gaps == []
