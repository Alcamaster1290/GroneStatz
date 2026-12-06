"""``coach_matches`` de Liga 1: el entrenador de cada equipo en cada partido del release, desde las fichas curadas de DeChalaca; lo que falta va a ``known_gaps``."""

from __future__ import annotations

import pandas as pd

from gronestats.analysis.coach_matches import COACH_GAP_COLUMNS, COACH_MATCH_COLUMNS, coach_key, coach_matches_table, coaches_table

TEAMS = pd.DataFrame(
    [(1, "Universitario", "Club Universitario de Deportes"), (2, "Alianza Lima", "Club Alianza Lima"), (3, "Los Chankas", "Los Chankas CYC")],
    columns=["team_id", "name", "full_name"],
)


def _matches(*rows: tuple) -> pd.DataFrame:
    """(temporada, torneo, partido, estado, local, visita, goles local, goles visita, fecha)."""
    frame = pd.DataFrame(rows, columns=["season", "tournament", "match_id", "status", "home_id", "away_id", "home_score", "away_score", "date"])
    return frame.assign(date=pd.to_datetime(frame["date"]))


def _fichas(*rows: tuple) -> pd.DataFrame:
    """(slug, fecha, local, visitante, goles local, goles visitante, dt local, dt visitante)."""
    return pd.DataFrame(rows, columns=["match_uid", "fecha", "local", "visitante", "goles_local", "goles_visitante", "dt_local", "dt_visitante"])


def test_coach_key_une_las_variantes_ortograficas_conocidas() -> None:
    assert coach_key("Fossati, Jorge") == coach_key("Fosatti, Jorge") == coach_key("Fossatti, Jorge") == coach_key("Jorge Fossati")
    assert coach_key("Campagnucci, Carlos") == coach_key("Compagnucci, Carlos")
    assert coach_key("Pérez, Gregorio") == coach_key("Pérez, Gregorio Elso")
    assert coach_key("Comizzo, Franco") != coach_key("Comizzo, Ángel")   # otra persona: no se une sola
    assert coach_key("Rabanal, Javier") == "javier rabanal"
    assert coach_key("") is None and coach_key(None) is None and coach_key("  ") is None


def test_una_fila_por_equipo_y_partido_cruzado_con_su_entrenador() -> None:
    matches = _matches((2026, "Apertura", 10, None, 1, 2, 1, 0, "2026-02-07"))
    fichas = {2026: _fichas(("u-al", "Sábado 07/02/2026", "Universitario", "Alianza Lima", 1, 0, "Rabanal, Javier", "Guede, Pablo"))}

    table, gaps = coach_matches_table(fichas, matches, TEAMS)

    assert list(table.columns) == list(COACH_MATCH_COLUMNS)
    assert table[["season", "match_id", "team_id", "coach_key", "coach_name"]].values.tolist() == [
        [2026, 10, 1, "javier rabanal", "Javier Rabanal"], [2026, 10, 2, "guede pablo", "Pablo Guede"],
    ]
    assert table["match_rule"].tolist() == ["fecha", "fecha"]
    assert gaps.empty and list(gaps.columns) == list(COACH_GAP_COLUMNS)


def test_las_variantes_quedan_con_una_clave_y_el_nombre_mas_frecuente() -> None:
    matches = _matches((2023, "Apertura", 1, None, 1, 2, 1, 0, "2023-03-01"), (2023, "Apertura", 2, None, 2, 1, 0, 2, "2023-03-08"), (2023, "Apertura", 3, None, 1, 3, 2, 2, "2023-03-15"))
    fichas = {2023: _fichas(
        ("a", "01/03/2023", "Universitario", "Alianza Lima", 1, 0, "Fossati, Jorge", "Salas, Guillermo"),
        ("b", "08/03/2023", "Alianza Lima", "Universitario", 0, 2, "Salas, Guilllermo", "Fosatti, Jorge"),
        ("c", "15/03/2023", "Universitario", "Los Chankas", 2, 2, "Fossati, Jorge", "Pérez, Juan"),
    )}

    table, _ = coach_matches_table(fichas, matches, TEAMS)

    u = table[table["team_id"] == 1]
    assert set(u["coach_key"]) == {coach_key("Fossati, Jorge")} and set(u["coach_name"]) == {"Jorge Fossati"}
    assert set(table.loc[table["team_id"] == 2, "coach_name"]) == {"Guillermo Salas"}


def test_partido_sin_ficha_va_a_known_gaps_y_no_se_inventa() -> None:
    matches = _matches((2026, "Clausura", 20, None, 1, 3, 3, 0, "2026-08-23"), (2026, "Clausura", 21, None, 2, 1, 0, 1, "2026-08-30"))
    fichas = {2026: _fichas(("al-u", "30/08/2026", "Alianza Lima", "Universitario", 0, 1, "Guede, Pablo", "Cúper, Héctor"))}

    table, gaps = coach_matches_table(fichas, matches, TEAMS)

    assert 20 not in set(table["match_id"])
    assert sorted(table["match_id"]) == [21, 21]
    assert len(gaps) == 2   # un hueco por equipo (y temporada y motivo): Universitario y Los Chankas
    assert set(gaps["kind"]) == {"coach"} and set(gaps["season"]) == {2026}
    assert all("20" in scope for scope in gaps["scope"]) and all("sin ficha" in reason for reason in gaps["reason"])
    assert gaps["source"].str.contains("dechalaca").all()


def test_temporada_sin_fichas_deja_todos_sus_partidos_como_hueco() -> None:
    matches = _matches((2025, "Apertura", 5, None, 1, 2, 1, 1, "2025-02-01"))
    table, gaps = coach_matches_table({}, matches, TEAMS)
    assert table.empty and list(table.columns) == list(COACH_MATCH_COLUMNS)
    assert len(gaps) == 2 and set(gaps["season"]) == {2025}


def test_ficha_con_fecha_corrida_cruza_solo_si_el_marcador_coincide() -> None:
    matches = _matches((2023, "Apertura", 7, None, 3, 1, 1, 2, "2023-03-13"), (2023, "Apertura", 8, None, 2, 3, 0, 0, "2023-03-20"))
    fichas = {2023: _fichas(
        ("ch-u", "Viernes 10/03/2023", "Los Chankas", "Universitario", 1, 2, "Pérez, Juan", "Fossati, Jorge"),   # la ficha trae la fecha original; se jugó tres días después
        ("al-ch", "16/03/2023", "Alianza Lima", "Los Chankas", 1, 0, "Salas, Guillermo", "Pérez, Juan"),       # cuatro días y otro marcador: no es ese partido
    )}

    table, gaps = coach_matches_table(fichas, matches, TEAMS)

    assert table.loc[table["match_id"] == 7, "match_rule"].tolist() == ["fecha_corrida", "fecha_corrida"]
    assert 8 not in set(table["match_id"])
    assert any("8" in scope for scope in gaps["scope"])
    assert any("al-ch" in scope or "Alianza Lima - Los Chankas" in scope for scope in gaps["scope"])   # la ficha sin pareja también se declara


def test_ficha_con_fecha_errada_cruza_por_pareja_y_marcador_solo_si_hay_un_unico_candidato() -> None:
    matches = _matches(
        (2022, "Clausura", 30, None, 1, 3, 2, 0, "2022-09-03"),   # la ficha dice 03/08 (mes errado)
        (2022, "Apertura", 31, None, 2, 3, 1, 1, "2022-03-01"),
        (2022, "Clausura", 32, None, 2, 3, 1, 1, "2022-09-10"),  # dos candidatos con la misma pareja y marcador: no se elige
    )
    fichas = {2022: _fichas(
        ("u-ch", "Sábado 03/08/2022", "Universitario", "Los Chankas", 2, 0, "Compagnucci, Carlos", "Pérez, Juan"),
        ("al-ch", "Sábado 10/12/2022", "Alianza Lima", "Los Chankas", 1, 1, "Salas, Guillermo", "Pérez, Juan"),
    )}

    table, gaps = coach_matches_table(fichas, matches, TEAMS)

    assert table.loc[table["match_id"] == 30, "match_rule"].tolist() == ["pareja_marcador", "pareja_marcador"]
    assert not {31, 32} & set(table["match_id"])
    assert any("al-ch" in scope for scope in gaps["scope"])


def test_sin_fecha_y_otro_marcador_no_cruza() -> None:
    matches = _matches((2024, "Apertura", 40, None, 1, 3, 1, 0, "2024-04-01"))
    fichas = {2024: _fichas(("u-ch", None, "Universitario", "Los Chankas", 2, 0, "Bustos, Fabián", "Pérez, Juan"))}
    table, gaps = coach_matches_table(fichas, matches, TEAMS)
    assert table.empty and len(gaps) == 3   # la ficha sin pareja y un hueco por equipo


def test_ficha_sin_tecnico_de_un_lado_es_un_hueco_de_ese_lado() -> None:
    matches = _matches((2024, "Apertura", 3, None, 1, 2, 2, 1, "2024-04-01"))
    fichas = {2024: _fichas(("u-al", "01/04/2024", "Universitario", "Alianza Lima", 2, 1, "Bustos, Fabián", "  "))}

    table, gaps = coach_matches_table(fichas, matches, TEAMS)

    assert table["team_id"].tolist() == [1]
    assert len(gaps) == 1 and "Alianza Lima" in gaps.iloc[0]["scope"] and "sin técnico" in gaps.iloc[0]["reason"]


def test_los_partidos_anulados_o_sin_marcador_no_piden_entrenador() -> None:
    matches = _matches((2025, "Apertura", 1, "annulled", 1, 2, 1, 0, "2025-02-01"), (2025, "Apertura", 2, "postponed", 2, 1, None, None, "2025-02-08"))
    table, gaps = coach_matches_table({2025: _fichas()}, matches, TEAMS)
    assert table.empty and gaps.empty


def test_los_alias_de_club_de_la_carpeta_de_referencia_se_aplican() -> None:
    matches = _matches((2026, "Apertura", 1, None, 1, 2, 1, 0, "2026-02-07"))
    fichas = {2026: _fichas(("u-al", "07/02/2026", "U", "Alianza Lima", 1, 0, "Rabanal, Javier", "Guede, Pablo"))}
    table, gaps = coach_matches_table(fichas, matches, TEAMS, team_aliases={"u": 1})
    assert len(table) == 2 and gaps.empty


def test_coaches_table_da_el_nombre_de_cada_clave_como_liga_2_y_3() -> None:
    matches = _matches((2026, "Apertura", 10, None, 1, 2, 1, 0, "2026-02-07"))
    fichas = {2026: _fichas(("u-al", "07/02/2026", "Universitario", "Alianza Lima", 1, 0, "Rabanal, Javier", "Guede, Pablo"))}
    table, _ = coach_matches_table(fichas, matches, TEAMS)
    coaches = coaches_table(table)
    assert list(coaches.columns) == ["coach_key", "name"]
    assert coaches.values.tolist() == [["guede pablo", "Pablo Guede"], ["javier rabanal", "Javier Rabanal"]]


def test_a_typo_of_a_first_name_in_one_sheet_joins_the_same_coach() -> None:
    from gronestats.analysis.coach_matches import coach_key

    assert coach_key("Eduardo Rabanal") == coach_key("Javier Rabanal")
