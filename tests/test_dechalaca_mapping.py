from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

from gronestats.scrapers.dechalaca.mapping import (
    bundle_aliases,
    display_name,
    load_aliases,
    manager_table,
    match_to_bundle,
    norm_team,
    parse_fecha,
    suggest_aliases,
)

TEAMS = pd.DataFrame(
    {
        "team_id": [10, 20, 30],
        "name": ["Club A", "Sporting Cristal", "Universitario"],
        "full_name": ["Club A", "Sporting Cristal", "Club Universitario de Deportes"],
    }
)


def test_parse_fecha_lee_fechas_con_dia_de_la_semana() -> None:
    assert parse_fecha("Domingo 03/08/2025") == date(2025, 8, 3)
    assert parse_fecha("14/09/2025") == date(2025, 9, 14)
    assert parse_fecha("") is None
    assert parse_fecha(None) is None
    assert parse_fecha("Lunes 31/02/2025") is None


def test_norm_team_ignora_tildes_mayusculas_y_puntuacion() -> None:
    assert norm_team(" Sport  Huancayo ") == norm_team("sport huancayo")
    assert norm_team("Alianza Atlético") == norm_team("ALIANZA ATLETICO")
    assert norm_team(None) == ""


def test_display_name_pasa_de_apellido_coma_nombre_a_nombre_apellido() -> None:
    assert display_name("Aparicio, Kenji") == "Kenji Aparicio"
    assert display_name("Kenji Aparicio") == "Kenji Aparicio"
    assert display_name("  ") is None and display_name(None) is None


def test_los_nombres_del_bundle_valen_como_alias() -> None:
    aliases = bundle_aliases(TEAMS)
    assert aliases[norm_team("Sporting Cristal")] == 20
    assert aliases[norm_team("Club Universitario de Deportes")] == 30


def test_load_aliases_lee_el_csv_revisado_y_tolera_que_no_exista(tmp_path: Path) -> None:
    assert load_aliases(None) == {} and load_aliases(tmp_path / "no.csv") == {}
    csv = tmp_path / "a.csv"
    csv.write_text("dechalaca_nombre,team_id\nUniversitario de Deportes,30\nSin id,\n", encoding="utf-8")
    assert load_aliases(csv) == {norm_team("Universitario de Deportes"): 30}


def test_suggest_aliases_ordena_por_parecido_sin_aplicar_nada() -> None:
    rows = suggest_aliases(["Sporting Cristal FBC", "Sporting Cristal FBC"], TEAMS)
    assert len(rows) == 1 and rows[0]["sugerencias"].startswith("Sporting Cristal (20)")


def _bundle() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "match_id": [1, 2],
            "date": pd.to_datetime(["2026-02-01 15:00", "2026-02-08 15:00"]),
            "home_id": [10, 20],
            "away_id": [20, 10],
        }
    )


def _ficha(*rows: dict) -> pd.DataFrame:
    return pd.DataFrame(list(rows))


def test_match_to_bundle_une_por_fecha_y_alias_y_devuelve_lo_que_no_cruza() -> None:
    ficha = _ficha(
        {"slug": "a", "fecha": "Domingo 01/02/2026", "local": "Club A", "visitante": "Sporting Cristal", "dt_local": "Pérez, Juan", "dt_visitante": "Soto, Ana"},
        {"slug": "z", "fecha": "Sábado 14/02/2026", "local": "Club A", "visitante": "Sporting Cristal", "dt_local": "x", "dt_visitante": "y"},
    )

    rows, unmatched = match_to_bundle(ficha, _bundle(), bundle_aliases(TEAMS))

    assert [(r["match_id"], r["team_id"], r["manager"]) for r in rows] == [(1, 10, "Pérez, Juan"), (1, 20, "Soto, Ana")]
    assert [(u["slug"], u["motivo"]) for u in unmatched] == [("z", "0 partidos en el bundle")]


def test_match_to_bundle_tolera_un_dia_de_diferencia() -> None:
    ficha = _ficha({"slug": "a", "fecha": "Lunes 02/02/2026", "local": "Club A", "visitante": "Sporting Cristal", "dt_local": "x", "dt_visitante": "y"})

    rows, unmatched = match_to_bundle(ficha, _bundle(), bundle_aliases(TEAMS))

    assert len(rows) == 2 and unmatched == []


def test_match_to_bundle_no_adivina_si_hay_dos_candidatos_o_falta_alias() -> None:
    doble = pd.concat([_bundle(), _bundle().assign(match_id=[3, 4])], ignore_index=True)
    ficha = _ficha(
        {"slug": "a", "fecha": "01/02/2026", "local": "Club A", "visitante": "Sporting Cristal", "dt_local": "x", "dt_visitante": "y"},
        {"slug": "b", "fecha": "01/02/2026", "local": "Club Desconocido", "visitante": "Sporting Cristal", "dt_local": "x", "dt_visitante": "y"},
    )

    rows, unmatched = match_to_bundle(ficha, doble, bundle_aliases(TEAMS))

    assert rows == []
    motivos = {u["slug"]: u["motivo"] for u in unmatched}
    assert motivos["a"].startswith("2 partidos") and "Club Desconocido" in motivos["b"]


def test_manager_table_descarta_tecnicos_vacios_y_partidos_repetidos() -> None:
    rows = [
        {"match_id": 1, "team_id": 10, "manager": "Pérez, Juan", "slug": "a"},
        {"match_id": 1, "team_id": 20, "manager": "", "slug": "a"},
        {"match_id": 1, "team_id": 10, "manager": "Otro, Dt", "slug": "b"},
    ]

    table, dropped = manager_table(rows, TEAMS, 2026)

    assert table.to_dict("records") == [
        {"season": 2026, "match_id": 1, "team_id": 10, "team": "Club A", "manager": "Pérez, Juan", "manager_key": "juan perez", "manager_display": "Juan Pérez", "source_slug": "a"}
    ]
    assert [d["motivo"] for d in dropped] == ["técnico vacío", "partido emparejado con dos fichas"]


def test_manager_table_usa_la_clave_y_el_nombre_normalizados_de_la_ficha_si_los_trae() -> None:
    rows = [{"match_id": 1, "team_id": 10, "manager": "Perez, Juan", "manager_key": "juan perez", "manager_display": "Juan Pérez", "slug": "a"}]

    table, _ = manager_table(rows, TEAMS, 2026)

    assert table.iloc[0]["manager_key"] == "juan perez" and table.iloc[0]["manager_display"] == "Juan Pérez"


def test_match_to_bundle_arrastra_las_claves_de_tecnico_de_la_ficha() -> None:
    ficha = _ficha(
        {"slug": "a", "fecha": "Domingo 01/02/2026", "local": "Club A", "visitante": "Sporting Cristal", "dt_local": "Perez, Juan", "dt_visitante": "Soto, Ana",
         "dt_local_key": "juan perez", "dt_local_display": "Juan Pérez", "dt_visitante_key": "ana soto", "dt_visitante_display": "Ana Soto"}
    )

    rows, _ = match_to_bundle(ficha, _bundle(), bundle_aliases(TEAMS))

    assert [(r["manager_key"], r["manager_display"]) for r in rows] == [("juan perez", "Juan Pérez"), ("ana soto", "Ana Soto")]
