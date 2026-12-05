"""Ejes del radar de jugadores: qué métricas entran en cada eje, cómo se promedian y qué pasa cuando faltan datos."""

from __future__ import annotations

import pytest

from gronestats.analysis.player_axes import AXES, AXIS_METRICS, axis_metrics, axis_score, build_radar, load_percentiles
from gronestats.analysis.player_metrics import PROFILES


def test_there_are_six_axes_in_a_fixed_order() -> None:
    assert [key for key, _ in AXES] == ["tiro", "pase", "regate", "defensa", "intensidad", "resistencia"]


def test_every_profile_metric_is_assigned_to_exactly_one_axis_or_left_out_on_purpose() -> None:
    assigned = [metric for metrics in AXIS_METRICS.values() for metric in metrics]
    assert len(assigned) == len(set(assigned)), "una métrica no puede contar en dos ejes"
    unknown = set(assigned) - {metric for profile in PROFILES.values() for metric in profile}
    assert not unknown, f"métricas que no están en ningún perfil: {unknown}"


def test_an_axis_only_uses_the_metrics_of_the_role_profile() -> None:
    assert "tackles_p90" not in axis_metrics("defensa", "F")
    assert "tackles_p90" in axis_metrics("defensa", "D")
    assert axis_metrics("tiro", "G") == ()  # el arquero no tiene métricas de tiro


def test_axis_score_is_the_mean_of_the_available_percentiles() -> None:
    percentiles = {"goals_p90": 80.0, "npxg_p90": 60.0, "shots_p90": None, "sot_pct": 40.0}
    assert axis_score("tiro", "F", percentiles) == pytest.approx(60.0)


def test_axis_score_is_none_when_no_metric_has_a_percentile_never_zero() -> None:
    assert axis_score("tiro", "F", {}) is None
    assert axis_score("defensa", "F", {"tackles_p90": 90.0}) is None  # tackles no está en el perfil F


def test_load_percentiles_rank_minutes_and_minutes_per_appearance_inside_the_pool() -> None:
    pool = [(900.0, 10), (1800.0, 20), (2700.0, 30), (900.0, 20)]  # minutos, partidos
    rank = load_percentiles(pool)
    # 2700 min: el mayor de 4 -> (3 + 0.5)/4 = 87.5; 90 min por partido: empatado con otros dos en lo más alto -> (1 + 0.5*3)/4 = 62.5
    assert rank[2]["minutes"] == pytest.approx(87.5)
    assert rank[2]["per_match"] == pytest.approx(62.5)
    assert rank[3]["per_match"] == pytest.approx(12.5)  # 45 min por partido, el menor


def test_load_percentiles_need_a_minimum_pool() -> None:
    assert load_percentiles([(900.0, 10), (1800.0, 20)]) == {}


def _pool(count: int = 6):
    return {pid: {"goals_p90": 10.0 * pid, "npxg_p90": 10.0 * pid} for pid in range(1, count + 1)}


def test_radar_gives_player_values_and_the_pool_average_per_axis() -> None:
    players = [{"player_id": 1, "eligible": True}, {"player_id": 6, "eligible": True}]
    loads = {1: (900.0, 10), 2: (1000.0, 11), 3: (1500.0, 17), 4: (1800.0, 20), 5: (2200.0, 25), 6: (2700.0, 30)}
    radar = build_radar("F", "Delantero", players, _pool(), loads)
    tiro = next(axis for axis in radar["axes"] if axis["key"] == "tiro")
    assert tiro["available"] is True
    assert tiro["average"] == pytest.approx(35.0)  # media de los puntajes del pool: 10..60
    assert radar["average_label"] == "Promedio de delanteros"
    by_id = {entry["player_id"]: entry["values"] for entry in radar["players"]}
    assert by_id[1]["tiro"] == pytest.approx(10.0)
    assert by_id[6]["tiro"] == pytest.approx(60.0)
    assert by_id[6]["resistencia"] is not None and by_id[6]["resistencia"] > by_id[1]["resistencia"]
    assert next(axis for axis in radar["axes"] if axis["key"] == "resistencia")["average"] == pytest.approx(50.0, abs=1.0)


def test_axis_without_metrics_for_the_role_is_unavailable_and_has_no_average() -> None:
    radar = build_radar("G", "Arquero", [], _pool(), {})
    tiro = next(axis for axis in radar["axes"] if axis["key"] == "tiro")
    assert tiro["available"] is False
    assert tiro["average"] is None
    assert tiro["metrics"] == []


def test_an_ineligible_player_has_no_values_at_all() -> None:
    radar = build_radar("F", "Delantero", [{"player_id": 9, "eligible": False}], _pool(), {})
    assert radar["players"] == [{"player_id": 9, "values": {key: None for key, _ in AXES}}]


def test_los_perfiles_de_campo_cubren_los_seis_ejes_y_el_arquero_al_menos_cuatro() -> None:
    from gronestats.analysis.player_axes import AXES, axis_metrics

    for role in ("F", "M", "D"):
        assert [key for key, _ in AXES if not axis_metrics(key, role) and key != "resistencia"] == [], role
    assert len([key for key, _ in AXES if axis_metrics(key, "G") or key == "resistencia"]) >= 4
