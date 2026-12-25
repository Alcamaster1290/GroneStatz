"""El XI estimado de Liga 2 y 3: dónde dibujar a cada titular a partir del lugar que ocupa en la lista de su club en la ficha (`gronestats.analysis.xi_estimate`).

Las fichas de DeChalaca de Liga 2 y 3 no traen posición ni formación, pero su orden sigue la cancha (arquero, defensas, medios, delanteros). El estimador no estima ninguna formación: solo
pone al titular en la posición media de su lugar entre los titulares, medida en Liga 1 (`scripts/fit_xi_estimate.py`).
"""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from gronestats.analysis.xi_estimate import XI_TABLE, estimate_positions

ROOT = Path(__file__).resolve().parents[1]
LIGA1_WEB = ROOT / "gronestats" / "data" / "Liga 1 Peru" / "web"


# --- la tabla, por lo que devuelve el estimador ----------------------------

def _random_starters(trials: int = 200) -> list[list[int]]:
    """Listas de 11 `seq` distintos, desordenadas y con huecos, de una semilla fija."""
    rng = np.random.default_rng(20261221)
    return [[int(seq) for seq in rng.choice(60, size=11, replace=False)] for _ in range(trials)]


def test_para_cualquier_lista_de_once_la_respuesta_es_la_tabla_reordenada_por_seq() -> None:
    """Lo que antes comprobaban tres pruebas sobre la constante (once pares, un decimal, dentro de la cancha, arquero atrás, tupla inmutable), ahora sobre lo que se dibuja."""
    for seqs in _random_starters():
        found = estimate_positions(seqs)
        assert found is not None and set(found) == set(seqs) and len(found) == 11
        ordered = sorted(seqs)
        assert [found[seq] for seq in ordered] == list(XI_TABLE)                   # el de menor `seq` toma el primer par, y así hasta el décimo
        for pair in found.values():
            assert type(pair) is tuple and len(pair) == 2                          # un par inmutable: quien lo recibe no puede alterar la tabla compartida
            assert all(type(value) is float and 0.0 <= value <= 100.0 and round(value, 1) == value for value in pair)


def test_el_primero_de_la_lista_es_el_arquero_y_queda_el_mas_retrasado_y_solo() -> None:
    for seqs in _random_starters():
        found = estimate_positions(seqs)
        assert found is not None
        goalkeeper_x = found[min(seqs)][0]
        assert all(x > goalkeeper_x for seq, (x, _) in found.items() if seq != min(seqs))   # x pequeña: su propio arco; los de campo, por delante


# --- el estimador --------------------------------------------------------

def test_once_distintos_dan_once_puntos_y_cada_lugar_toma_su_fila_de_la_tabla() -> None:
    found = estimate_positions(list(range(11)))
    assert found is not None and list(found) == list(range(11))
    assert [found[i] for i in range(11)] == list(XI_TABLE)


def test_el_arquero_es_el_primero_de_la_lista_y_tiene_la_menor_x() -> None:
    found = estimate_positions(list(range(11)))
    assert found is not None
    assert found[0][0] == min(x for x, _ in found.values())
    assert sum(1 for x, _ in found.values() if x == found[0][0]) == 1


def test_la_entrada_desordenada_se_ordena_y_los_huecos_de_seq_no_mueven_a_nadie() -> None:
    # la lista de la ficha tuvo una fila repetida (seq 5) que se quitó: los titulares son 0-4, 6-11. El orden relativo es lo que cuenta, no el número
    scrambled = [11, 3, 0, 9, 1, 6, 8, 2, 10, 4, 7]
    found = estimate_positions(scrambled)
    assert found is not None and sorted(found) == sorted(scrambled)
    ordered = sorted(scrambled)
    assert [found[seq] for seq in ordered] == list(XI_TABLE)
    assert found[0] == XI_TABLE[0] and found[11] == XI_TABLE[10]


def test_un_titular_que_no_esta_entre_los_primeros_de_la_ficha_se_ubica_por_su_lugar_entre_los_titulares() -> None:
    # un suplente en medio de la lista (seq 3): los titulares son 0, 1, 2, 4, ..., 11
    seqs = [0, 1, 2, 4, 5, 6, 7, 8, 9, 10, 11]
    found = estimate_positions(seqs)
    assert found is not None
    assert found[4] == XI_TABLE[3] and found[11] == XI_TABLE[10]


@pytest.mark.parametrize("seqs", [list(range(10)), list(range(12)), [], [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9], [0] * 11, list(range(10)) + [None], list(range(10)) + [float("nan")], list(range(10)) + [pd.NA]])
def test_si_no_son_exactamente_once_enteros_distintos_no_se_dibuja(seqs: list) -> None:
    assert estimate_positions(seqs) is None


def test_un_numero_no_entero_o_un_texto_tampoco_se_dibuja() -> None:
    assert estimate_positions(list(range(10)) + [10.5]) is None
    assert estimate_positions(list(range(10)) + ["10"]) is None
    assert estimate_positions(list(range(10)) + [True]) is None


def test_acepta_enteros_de_numpy_y_de_pandas_y_decimales_sin_parte_fraccionaria() -> None:
    for seqs in ([np.int64(i) for i in range(11)], list(pd.array(range(11), dtype="Int64")), [float(i) for i in range(11)], (i for i in range(11)), set(range(11)), tuple(range(11))):
        found = estimate_positions(seqs)
        assert found is not None and [found[i] for i in range(11)] == list(XI_TABLE)
        assert all(type(key) is int for key in found)             # las claves son int de Python (la API las usa para buscar)


def test_no_muta_la_entrada_ni_deja_modificar_la_tabla() -> None:
    seqs = [4, 1, 3, 0, 2, 10, 9, 8, 7, 6, 5]
    before = list(seqs)
    found = estimate_positions(seqs)
    assert seqs == before and found is not None
    found[0] = (-1.0, -1.0)                                        # lo devuelto es de quien llama: tocarlo no cambia la tabla ni la siguiente respuesta
    assert estimate_positions(seqs)[0] == XI_TABLE[0]              # type: ignore[index]


def test_todos_los_pares_devueltos_estan_dentro_de_la_cancha() -> None:
    found = estimate_positions(list(range(100, 111)))
    assert found is not None
    for x, y in found.values():
        assert 0.0 <= x <= 100.0 and 0.0 <= y <= 100.0 and not math.isnan(x) and not math.isnan(y)


def test_la_respuesta_son_pares_de_floats_de_python_listos_para_json() -> None:
    found = estimate_positions(list(range(11)))
    assert found is not None
    assert all(type(x) is float and type(y) is float for x, y in found.values())


# --- el guion de ajuste --------------------------------------------------

def _fit_module():
    spec = importlib.util.spec_from_file_location("fit_xi_estimate_under_test", ROOT / "scripts" / "fit_xi_estimate.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_el_guion_de_ajuste_se_importa_sin_leer_datos_ni_imprimir() -> None:
    module = _fit_module()
    assert callable(module.fit_table) and callable(module.evaluate) and module.TRAIN_SEASONS == (2022, 2023, 2024) and module.TEST_SEASONS == (2025, 2026)


def test_fit_table_es_la_media_de_cada_lugar_con_un_decimal() -> None:
    module = _fit_module()
    frame = pd.DataFrame({"rank": [0, 0, 1, 1, 1], "average_x": [4.0, 6.0, 20.0, 21.0, 22.04], "average_y": [50.0, 52.0, 10.0, 11.0, 12.0]})
    assert module.fit_table(frame, ranks=2) == ((5.0, 51.0), (21.0, 11.0))


def _synthetic(test_offsets: dict[int, tuple[float, float]]) -> pd.DataFrame:
    """Dos club-partidos de 2022 con cada lugar exactamente en su par de la tabla (la media de entrenamiento) y uno de 2025 con cada lugar desplazado `test_offsets[lugar]` unidades."""
    table = [(5.0 + 5 * place, 50.0 + place) for place in range(11)]
    rows = [{"season": 2022, "match_id": team, "team_id": team, "rank": place, "average_x": x, "average_y": y} for team in (1, 2) for place, (x, y) in enumerate(table)]
    rows += [{"season": 2025, "match_id": 9, "team_id": 9, "rank": place, "average_x": x + test_offsets.get(place, (0.0, 0.0))[0], "average_y": y + test_offsets.get(place, (0.0, 0.0))[1]} for place, (x, y) in enumerate(table)]
    return pd.DataFrame(rows)


def test_evaluate_mide_la_distancia_al_sitio_real_en_metros_y_no_solo_el_error_por_eje() -> None:
    """Un jugador a 7 unidades a lo largo (7,35 m) y 10 a lo ancho (6,8 m) acierta «por eje» (los dos a menos de 10 m) pero está a 10,01 m del sitio real: no acierta en distancia."""
    module = _fit_module()
    result = module.evaluate(_synthetic({place: (7.0, 10.0) for place in range(1, 11)}), (2022,), (2025,))
    field = result["field"]

    assert field["within_x"] == field["within_y"] == 1.0 and field["dist_within"] == 0.0
    expected = math.hypot(7.0 * module.METERS_X, 10.0 * module.METERS_Y)
    assert expected > 10.0 and all(field[key] == pytest.approx(expected) for key in ("dist_mean", "dist_median", "dist_p75"))
    assert field["mean_x"] == pytest.approx(7.0 * module.METERS_X) and field["mean_y"] == pytest.approx(10.0 * module.METERS_Y)   # por eje: lo mismo de antes
    assert result["goalkeeper"]["dist_mean"] == pytest.approx(0.0) and result["goalkeeper"]["dist_within"] == 1.0


def test_evaluate_da_media_mediana_p75_y_porcentaje_de_la_distancia_sobre_los_jugadores_de_campo_y_sobre_los_once() -> None:
    module = _fit_module()
    offsets = {place: (float(place), 0.0) for place in range(1, 11)}   # desplazamientos solo a lo largo, de 1 a 10 unidades: la distancia es el eje x
    result = module.evaluate(_synthetic(offsets), (2022,), (2025,))
    meters = np.array([place * module.METERS_X for place in range(1, 11)])

    assert result["field"]["dist_mean"] == pytest.approx(meters.mean()) and result["field"]["dist_median"] == pytest.approx(np.median(meters))
    assert result["field"]["dist_p75"] == pytest.approx(np.percentile(meters, 75)) and result["field"]["dist_within"] == pytest.approx((meters <= 10.0).mean())
    assert result["all"]["dist_mean"] == pytest.approx(np.concatenate([[0.0], meters]).mean()) and result["all"]["n"] == 11
    assert set(result) == {"field", "field_baseline", "goalkeeper", "all", "sizes"} and result["field_baseline"]["dist_mean"] > 0


def test_el_informe_rotula_la_distancia_y_los_errores_por_eje() -> None:
    module = _fit_module()
    metrics = module.evaluate(_synthetic({place: (3.0, 4.0) for place in range(1, 11)}), (2022,), (2025,))["field"]
    text = module.format_metrics("de campo", metrics)

    assert "distancia" in text and "por eje" in text and "p75" in text and "a menos de 10 m" in text


def test_fit_table_exige_los_once_lugares() -> None:
    module = _fit_module()
    frame = pd.DataFrame({"rank": [0, 1], "average_x": [4.0, 20.0], "average_y": [50.0, 10.0]})
    with pytest.raises(ValueError):
        module.fit_table(frame)


@pytest.mark.skipif(not (LIGA1_WEB / "current" / "manifest.json").exists(), reason="no hay release de Liga 1 en este árbol")
def test_la_constante_sigue_a_lo_que_ajusta_el_guion_con_liga_1_2022_2026() -> None:
    """`XI_TABLE` es lo que imprime `scripts/fit_xi_estimate.py` con 2022-2026. Liga 1 2026 sigue creciendo, así que se admite hasta 1 punto (≈1 m) de deriva: más es una tabla vieja."""
    module = _fit_module()
    fitted = module.fit_table(module.load_starters(module.SEASONS))
    assert len(fitted) == 11
    for (fx, fy), (cx, cy) in zip(fitted, XI_TABLE):
        assert abs(fx - cx) <= 1.0 and abs(fy - cy) <= 1.0, (fitted, XI_TABLE)
