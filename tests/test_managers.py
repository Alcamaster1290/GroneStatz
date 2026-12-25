from __future__ import annotations

import pandas as pd

from gronestats.analysis.managers import stints, without_manager


def _games(*rows: tuple) -> pd.DataFrame:
    """(partido, equipo, fecha, goles a favor, goles en contra)."""
    return pd.DataFrame(rows, columns=["match", "team", "date", "gf", "gc"])


def _managers(*rows: tuple) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["match", "team", "manager"])


def test_un_tecnico_que_vuelve_deja_tres_tramos_en_orden_cronologico() -> None:
    games = _games(("m1", "Alfa", "2025-04-05", 1, 0), ("m2", "Alfa", "2025-04-12", 0, 0), ("m3", "Alfa", "2025-04-19", 0, 2), ("m4", "Alfa", "2025-04-26", 2, 2))
    managers = _managers(("m1", "Alfa", "Pérez"), ("m2", "Alfa", "Pérez"), ("m3", "Alfa", "Soto"), ("m4", "Alfa", "Pérez"))

    table = stints(games, managers)

    assert table[["manager", "stint", "partidos", "desde", "hasta"]].values.tolist() == [
        ["Pérez", 1, 2, "2025-04-05", "2025-04-12"], ["Soto", 1, 1, "2025-04-19", "2025-04-19"], ["Pérez", 2, 1, "2025-04-26", "2025-04-26"],
    ]
    assert list(table.columns) == ["team", "manager", "stint", "partidos", "g", "e", "p", "pts", "pct_pts", "desde", "hasta"]


def test_los_partidos_sin_tecnico_no_rompen_un_tramo_y_se_cuentan_aparte() -> None:
    games = _games(("m1", "Alfa", "2025-04-05", 1, 0), ("m2", "Alfa", "2025-04-12", 1, 1), ("m3", "Alfa", "2025-04-19", 0, 1))
    managers = _managers(("m1", "Alfa", "Pérez"), ("m3", "Alfa", "Pérez"))   # el m2 no tiene técnico

    table = stints(games, managers)

    assert table[["manager", "stint", "partidos"]].values.tolist() == [["Pérez", 1, 2]]
    assert without_manager(games, managers).to_dict("records") == [{"team": "Alfa", "partidos_sin_dato": 1}]


def test_un_tecnico_vacio_o_nulo_cuenta_como_sin_dato() -> None:
    games = _games(("m1", "Alfa", "2025-04-05", 1, 0), ("m2", "Alfa", "2025-04-12", 1, 1), ("m3", "Alfa", "2025-04-19", 0, 1))
    managers = _managers(("m1", "Alfa", ""), ("m2", "Alfa", None), ("m3", "Alfa", "Pérez"))

    assert stints(games, managers)["partidos"].tolist() == [1] and without_manager(games, managers)["partidos_sin_dato"].tolist() == [2]


def test_ganados_empatados_perdidos_y_puntos() -> None:
    games = _games(("m1", "Alfa", "2025-04-05", 2, 0), ("m2", "Alfa", "2025-04-12", 1, 1), ("m3", "Alfa", "2025-04-19", 0, 1))
    managers = _managers(("m1", "Alfa", "Pérez"), ("m2", "Alfa", "Pérez"), ("m3", "Alfa", "Pérez"))

    (row,) = stints(games, managers).to_dict("records")

    assert (row["g"], row["e"], row["p"], row["pts"], row["pct_pts"]) == (1, 1, 1, 4, 44)   # 4 de 9 puntos


def test_el_porcentaje_de_puntos_redondea_las_mitades_hacia_arriba() -> None:
    # 3 empates y 5 derrotas: 3 de 24 puntos = 12,5 %; el redondeo de Python daría 12
    results = [(0, 0)] * 3 + [(0, 1)] * 5
    games = _games(*[(f"m{i}", "Alfa", f"2025-04-{i + 1:02d}", gf, gc) for i, (gf, gc) in enumerate(results)])
    managers = _managers(*[(f"m{i}", "Alfa", "Pérez") for i in range(8)])

    assert stints(games, managers)["pct_pts"].tolist() == [13]


def test_cada_equipo_lleva_sus_propios_tramos_aunque_comparta_tecnico() -> None:
    games = _games(("m1", "Alfa", "2025-04-05", 1, 0), ("m1", "Beta", "2025-04-05", 0, 1), ("m2", "Alfa", "2025-04-12", 0, 0), ("m2", "Beta", "2025-04-12", 0, 0))
    managers = _managers(("m1", "Alfa", "Pérez"), ("m1", "Beta", "Soto"), ("m2", "Alfa", "Pérez"), ("m2", "Beta", "Pérez"))

    table = stints(games, managers)

    assert table[["team", "manager", "stint", "partidos"]].values.tolist() == [["Alfa", "Pérez", 1, 2], ["Beta", "Soto", 1, 1], ["Beta", "Pérez", 1, 1]]


def test_los_partidos_sin_marcador_no_cuentan() -> None:
    games = _games(("m1", "Alfa", "2025-04-05", 1, 0), ("m2", "Alfa", "2025-04-12", None, None))
    managers = _managers(("m1", "Alfa", "Pérez"), ("m2", "Alfa", "Pérez"))

    assert stints(games, managers)["partidos"].tolist() == [1] and without_manager(games, managers).empty


def test_sin_partidos_o_sin_tecnicos_devuelve_tablas_vacias_con_sus_columnas() -> None:
    games = _games(("m1", "Alfa", "2025-04-05", 1, 0))

    assert stints(games, _managers()).empty and list(stints(games, _managers()).columns) == ["team", "manager", "stint", "partidos", "g", "e", "p", "pts", "pct_pts", "desde", "hasta"]
    assert without_manager(games, _managers()).to_dict("records") == [{"team": "Alfa", "partidos_sin_dato": 1}]
