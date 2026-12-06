"""Totales por temporada, percentiles por rol y jugadores parecidos, con tablas armadas a mano."""

from __future__ import annotations

import pandas as pd
import pytest

from gronestats.analysis.player_metrics import MIN_POOL_MINUTES, PROFILES
from gronestats.analysis.player_scouting import build_player_season, compute_percentiles, compute_similarity, shooter_totals

NAN = float("nan")


def stat_rows(*rows: dict) -> pd.DataFrame:
    base = {"teamId": 1, "position": "F", "substitute": False, "minutesPlayed": 90.0, "rating": 7.0, "dateOfBirthTimestamp": 946684800.0, "height": 180.0, "touches": 40.0}  # nació el 2000-01-01
    return pd.DataFrame([{**base, **row} for row in rows])


def test_player_season_fills_omitted_zeros_only_where_the_match_has_detail() -> None:
    rows = stat_rows(
        {"id": 1, "match_id": 10, "goals": 1.0, "goalAssist": NAN, "totalTackle": 3.0},
        {"id": 1, "match_id": 11, "goals": NAN, "goalAssist": NAN, "totalTackle": NAN},  # con detalle: la entrada omitida es 0
        {"id": 1, "match_id": 12, "goals": NAN, "goalAssist": NAN, "totalTackle": NAN, "touches": NAN},  # sin detalle: la entrada es un dato ausente
        {"id": 2, "match_id": 10, "goals": NAN, "goalAssist": 1.0, "totalTackle": 2.0},
        {"id": 2, "match_id": 11, "goals": NAN, "goalAssist": NAN, "totalTackle": 4.0},
        {"id": 3, "match_id": 10, "minutesPlayed": NAN, "goals": NAN, "totalTackle": NAN},  # no jugó
    )
    result = build_player_season(rows, pd.DataFrame(), 2026).set_index("player_id")
    assert list(result.index) == [1, 2]
    assert result.loc[1, ["matches", "minutes", "minutes_detail"]].tolist() == [3, 270, 180]
    assert result.loc[1, "goals"] == 1 and result.loc[1, "assists"] == 0
    assert result.loc[1, "tackles"] == 3  # 3 + 0 + (ausente)
    assert result.loc[2, "assists"] == 1 and result.loc[2, "tackles"] == 6


def test_a_goal_without_recorded_minutes_counts_in_the_total_but_not_in_the_per_90_numerator() -> None:
    rows = stat_rows(
        {"id": 1, "match_id": 10, "goals": 1.0},
        {"id": 1, "match_id": 11, "minutesPlayed": NAN, "touches": NAN, "goals": 2.0},  # SofaScore trae el gol pero no los minutos
        {"id": 2, "match_id": 11, "minutesPlayed": NAN, "touches": NAN, "goals": NAN},  # sin minutos ni goles: no cuenta como jugador
        {"id": 3, "match_id": 11, "minutesPlayed": NAN, "touches": NAN, "goals": NAN, "goalAssist": 1.0},  # solo una asistencia sin minutos: aparece con 0 minutos
    )
    result = build_player_season(rows, pd.DataFrame(), 2026).set_index("player_id")
    assert list(result.index) == [1, 3]
    assert result.loc[1, ["goals", "goals_timed", "matches", "minutes"]].tolist() == [3, 1, 1, 90]
    assert result.loc[3, ["assists", "assists_timed", "matches", "minutes"]].tolist() == [1, 0, 0, 0]


def test_a_statistic_that_was_not_recorded_is_null_not_zero() -> None:
    rows = stat_rows(*({"id": n, "match_id": 100 + n, "goals": NAN, "totalTackle": NAN, "keyPass": 1.0 if n == 1 else NAN} for n in range(1, 21)))
    result = build_player_season(rows, pd.DataFrame(), 2026)
    assert result["tackles"].isna().all()  # ninguna fila la trae: no se registró
    assert result["xa"].isna().all()  # la columna ni existe en ese año
    assert result["key_passes"].isna().all()  # 1 de 20 filas (5 %) está por debajo del mínimo: tampoco se considera registrada
    assert result["goals"].eq(0).all()  # goles: siempre registrados


def test_a_statistic_that_is_tracked_enough_counts_missing_as_zero() -> None:
    rows = stat_rows(*({"id": n, "match_id": 100 + n, "goals": NAN, "keyPass": 2.0 if n <= 6 else NAN} for n in range(1, 21)))  # 6 de 20 = 30 %
    result = build_player_season(rows, pd.DataFrame(), 2026).set_index("player_id")
    assert result.loc[1, "key_passes"] == 2 and result.loc[20, "key_passes"] == 0


def test_role_and_team_are_where_the_player_spent_most_minutes_and_age_is_mid_season() -> None:
    rows = stat_rows(
        {"id": 1, "match_id": 10, "position": "M", "teamId": 7, "minutesPlayed": 30.0},
        {"id": 1, "match_id": 11, "position": "D", "teamId": 8, "minutesPlayed": 90.0},
        {"id": 1, "match_id": 12, "position": "D", "teamId": 8, "minutesPlayed": 45.0},
    )
    result = build_player_season(rows, pd.DataFrame(), 2026).iloc[0]
    assert result["role"] == "D" and result["team_id"] == 8
    assert result["age"] == pytest.approx(26.5, abs=0.1)  # 2000-01-01 → 2026-07-01
    assert result["height"] == 180 and result["starts"] == 3


def test_an_unknown_position_gives_no_role() -> None:
    result = build_player_season(stat_rows({"id": 1, "match_id": 10, "position": None}), pd.DataFrame(), 2026)
    assert pd.isna(result["role"].iloc[0])


def shot(player: int, match: int, kind: str, xg: float, source: str = "modelo") -> dict:
    return {"player_id": player, "match_id": match, "shot_type": kind, "xg": xg, "xg_source": source}


def test_shooter_totals_skip_own_goals_and_shootouts_and_split_penalties() -> None:
    shots = pd.DataFrame(
        [shot(1, 10, "goal", 0.3), shot(1, 10, "save", 0.2), shot(1, 10, "miss", 0.1), shot(1, 11, "goal", 0.76, "penal (constante)"), shot(1, 11, "goal", 0.0, "autogol (0)"), shot(1, 12, "goal", 0.0, "tanda (excluida)")]
    )
    result = shooter_totals(shots).loc[1]
    assert (result["shots"], result["shots_on_target"]) == (4, 3)
    assert result["xg"] == pytest.approx(1.36) and result["npxg"] == pytest.approx(0.6)


def test_shot_minutes_leave_out_matches_without_a_shot_map() -> None:
    rows = stat_rows({"id": 1, "match_id": 10}, {"id": 1, "match_id": 11}, {"id": 2, "match_id": 11})
    shots = pd.DataFrame([shot(1, 10, "goal", 0.5), shot(1, 10, "miss", 0.1)])  # el partido 11 no tiene mapa de tiros
    result = build_player_season(rows, shots, 2026).set_index("player_id")
    assert result.loc[1, ["minutes", "minutes_shots", "shots"]].tolist() == [180, 90, 2] and result.loc[1, "xg"] == pytest.approx(0.6)
    assert pd.isna(result.loc[2, "shots"])  # su único partido no tiene tiros registrados: dato ausente, no 0


def pool(**columns: list[float]) -> pd.DataFrame:
    size = len(next(iter(columns.values())))
    frame = pd.DataFrame({"season": 2026, "player_id": range(1, size + 1), "role": "F", "minutes": 900.0, "minutes_detail": 900.0, "minutes_shots": 900.0, **columns})
    for name in ("goals", "assists"):  # sin filas sin minutos: el total y el de partidos con minutos coinciden
        if name in frame:
            frame[f"{name}_timed"] = frame[name]
    return frame.astype({"player_id": int})


def test_percentile_orders_players_and_inverts_the_ones_where_less_is_better() -> None:
    frame = pool(goals=[0, 2, 4, 6, 8], dispossessed=[10, 20, 30, 40, 50])
    percentiles = compute_percentiles(frame)
    goals = percentiles[percentiles["metric"] == "goals_p90"].set_index("player_id")
    assert goals["percentile"].is_monotonic_increasing and goals.loc[5, "percentile"] == 90 and goals.loc[1, "percentile"] == 10
    assert goals["pool"].eq(5).all() and goals.loc[3, "value"] == pytest.approx(4 / 900 * 90)
    lost = percentiles[percentiles["metric"] == "dispossessed_p90"].set_index("player_id")
    assert lost.loc[1, "percentile"] == 90 and lost.loc[5, "percentile"] == 10  # perder menos balones es mejor
    assert lost.loc[5, "value"] == pytest.approx(50 / 900 * 90)  # el valor mostrado no se invierte
    assert set(percentiles["metric"]) == {"goals_p90", "dispossessed_p90"}  # el resto no tiene sus columnas: no se registró


def test_equal_values_share_the_middle_rank() -> None:
    percentiles = compute_percentiles(pool(goals=[0, 0, 0, 0, 5]))
    assert percentiles.set_index("player_id").loc[1, "percentile"] == 40  # (0 menores + ½ × 4 iguales) / 5


def test_percentiles_leave_out_short_minutes_other_roles_and_small_pools() -> None:
    frame = pool(goals=[1, 2, 3, 4, 5, 6])
    frame.loc[0, "minutes"] = MIN_POOL_MINUTES - 1  # no llega al mínimo
    frame.loc[1, "role"] = "D"  # otro rol: su grupo queda con un jugador
    result = compute_percentiles(frame)
    assert sorted(result["player_id"].unique()) == [3, 4, 5, 6] and result["pool"].eq(4).all()
    assert compute_percentiles(pool(goals=[1, 2, 3])).empty  # menos de cuatro jugadores en el grupo


def test_pools_are_per_season() -> None:
    frame = pd.concat([pool(goals=[1, 2, 3, 4]), pool(goals=[10, 20, 30, 40]).assign(season=2025)], ignore_index=True)
    result = compute_percentiles(frame)
    assert result.groupby("season")["pool"].first().to_dict() == {2025: 4, 2026: 4}


def test_goalkeepers_use_the_goalkeeper_profile() -> None:
    frame = pool(saves=[10, 20, 30, 40], goals=[0, 0, 0, 0]).assign(role="G")
    assert set(compute_percentiles(frame)["metric"]) == {"saves_p90"}  # los goles no están en el perfil de arquero


def test_similarity_ranks_the_closest_profile_first() -> None:
    frame = pool(goals=[10, 10, 30, 2, 50, 2], assists=[5, 5, 20, 1, 30, 1], key_passes=[8, 8, 25, 2, 40, 2], dispossessed=[20, 20, 30, 10, 40, 10])
    result = compute_similarity(frame)
    first = result[(result["player_id"] == 1) & (result["rank"] == 1)].iloc[0]
    assert first["neighbor_id"] == 2 and first["similarity"] == 100  # perfil idéntico
    assert not (result["player_id"] == result["neighbor_id"]).any()
    assert result.groupby("player_id")["rank"].max().max() == 5  # cinco vecinos como máximo
    mirrored = result[(result["player_id"] == 4) & (result["rank"] == 1)].iloc[0]
    assert mirrored["neighbor_id"] == 6


def test_similarity_needs_enough_metrics() -> None:
    assert compute_similarity(pool(goals=[1, 2, 3, 4], assists=[1, 2, 3, 4])).empty  # dos métricas


def test_profiles_only_name_known_metrics() -> None:
    from gronestats.analysis.player_metrics import METRICS, SHOT_COLUMNS, SOURCE, TIMED_COLUMNS

    for role, keys in PROFILES.items():
        assert all(key in METRICS for key in keys), role
    known = {*SOURCE, *SHOT_COLUMNS, *TIMED_COLUMNS}
    assert all(set(metric.columns) <= known for metric in METRICS.values())
    assert all(key == metric.key for key, metric in METRICS.items())


def test_each_percentile_row_carries_the_rank_of_the_player_and_the_mean_of_his_group() -> None:
    percentiles = compute_percentiles(pool(goals=[0, 2, 4, 6, 8], dispossessed=[10, 20, 30, 40, 50]))
    goals = percentiles[percentiles["metric"] == "goals_p90"].set_index("player_id")
    assert goals.loc[5, "rank"] == 1 and goals.loc[1, "rank"] == 5  # 1 = el mejor
    lost = percentiles[percentiles["metric"] == "dispossessed_p90"].set_index("player_id")
    assert lost.loc[1, "rank"] == 1 and lost.loc[5, "rank"] == 5  # perder menos balones es mejor: el rango también se invierte
    assert goals["mean"].nunique() == 1 and goals["mean"].iloc[0] == pytest.approx(goals["value"].mean())  # la media del grupo, igual para todos


def test_tied_players_share_the_best_rank() -> None:
    percentiles = compute_percentiles(pool(goals=[0, 0, 0, 0, 5])).set_index("player_id")
    assert percentiles.loc[5, "rank"] == 1 and percentiles.loc[[1, 2, 3, 4], "rank"].eq(2).all()  # empatan en el 2.º puesto
