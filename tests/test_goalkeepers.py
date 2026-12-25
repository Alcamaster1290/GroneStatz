"""Arqueros: tiros al arco recibidos, goles recibidos y % de paradas con y sin penales, atribuidos solo donde el release lo permite con certeza."""

from __future__ import annotations

import math

import pandas as pd

from gronestats.analysis.goalkeepers import GOALKEEPER_MATCH_COLUMNS, GOALKEEPER_SEASON_COLUMNS, goalkeeper_match_table, goalkeeper_season_table


def _matches() -> pd.DataFrame:
    rows = [
        # (season, tournament, id, status, home, away, hs, as, date)
        (2026, "Apertura", 1, None, 1, 2, 1, 2, "2026-02-01"),
        (2026, "Apertura", 2, None, 1, 3, 0, 0, "2026-02-08"),   # el equipo 1 usa dos arqueros: no se atribuye
        (2026, "Apertura", 3, "annulled", 1, 2, 3, 0, "2026-02-15"),   # anulado: fuera
        (2026, "Apertura", 4, None, 2, 1, 0, 0, "2026-02-22"),   # sin tiros en el release: no se atribuye (nulo, no cero)
        (2026, "Apertura", 5, None, 3, 1, 1, 1, "2026-03-01"),   # el arquero se va a los 70 y un jugador de campo termina en el arco
    ]
    frame = pd.DataFrame(rows, columns=["season", "tournament", "match_id", "status", "home_id", "away_id", "home_score", "away_score", "date"])
    return frame.assign(date=pd.to_datetime(frame["date"]))


def _player_match() -> pd.DataFrame:
    rows = [
        # (season, match, player, team, position, minutes, saves)
        (2026, 1, 10, 1, "G", 90, 2), (2026, 1, 11, 1, "D", 90, 0), (2026, 1, 20, 2, "G", 90, 1),
        (2026, 2, 10, 1, "G", 60, 1), (2026, 2, 12, 1, "G", 30, 0), (2026, 2, 30, 3, "G", 90, 2),
        (2026, 3, 10, 1, "G", 90, 5), (2026, 3, 20, 2, "G", 90, 0),
        (2026, 4, 10, 1, "G", 90, 0), (2026, 4, 20, 2, "G", 90, 0),
        (2026, 5, 10, 1, "G", 70, 1), (2026, 5, 30, 3, "G", 90, 0),
        (2026, 1, 13, 1, "G", 0, 0),   # suplente que no jugó
    ]
    return pd.DataFrame(rows, columns=["season", "match_id", "player_id", "team_id", "position", "minutesplayed", "saves"])


def _shots() -> pd.DataFrame:
    rows = [
        # (season, match, shooter team, shot_type, situation)
        (2026, 1, 2, "save", "assisted"), (2026, 1, 2, "goal", "penalty"), (2026, 1, 2, "miss", "regular"), (2026, 1, 2, "save", "penalty"),
        (2026, 1, 2, "block", "regular"), (2026, 1, 2, "goal", "corner"), (2026, 1, 2, "blocked-off-line", "regular"),
        (2026, 1, 1, "goal", "regular"), (2026, 1, 1, "save", "regular"), (2026, 1, 2, "save", "shootout"),
        (2026, 2, 3, "save", "regular"), (2026, 2, 1, "save", "regular"),
        (2026, 3, 2, "save", "regular"),
        (2026, 5, 3, "goal", "regular"), (2026, 5, 3, "save", "regular"),
    ]
    frame = pd.DataFrame(rows, columns=["season", "match_id", "team_id", "shot_type", "situation"])
    return frame.assign(is_goal=frame["shot_type"] == "goal")


def _season() -> pd.DataFrame:
    return goalkeeper_season_table(_player_match(), _shots(), _matches()).set_index(["season", "player_id", "team_id"])


def test_columnas_y_una_fila_por_arquero_que_jugo() -> None:
    table = goalkeeper_season_table(_player_match(), _shots(), _matches())
    assert list(table.columns) == list(GOALKEEPER_SEASON_COLUMNS)
    assert sorted(table["player_id"]) == [10, 12, 20, 30]   # el suplente sin minutos no aparece
    assert not table.duplicated(["season", "player_id", "team_id"]).any()


def test_atribuye_solo_los_partidos_completos_con_un_unico_arquero_y_con_tiros() -> None:
    row = _season().loc[(2026, 10, 1)]
    assert row["matches"] == 4 and row["minutes"] == 90 + 60 + 90 + 70   # el anulado no cuenta
    assert row["full_matches"] == 1   # solo el partido 1: en el 2 hubo dos arqueros, el 4 no tiene tiros y en el 5 salió a los 70
    assert row["excluded_matches"] == 3


def test_tiros_al_arco_paradas_y_goles_con_y_sin_penales() -> None:
    row = _season().loc[(2026, 10, 1)]
    # recibidos en el partido 1: parada, penal gol, penal parado, gol de córner (el desviado, el bloqueado, el sacado en la línea y la tanda no son tiros al arco)
    assert (row["shots_on_target_against"], row["saves"], row["goals_against"]) == (4, 2, 2)
    assert math.isclose(row["save_pct"], 0.5)
    assert (row["np_shots_on_target_against"], row["np_saves"], row["np_goals_against"]) == (2, 1, 1)
    assert math.isclose(row["np_save_pct"], 0.5)
    assert (row["pens_faced"], row["pens_saved"], row["pens_scored"]) == (2, 1, 1)
    assert row["saves_provider"] == 2   # paradas del proveedor en los mismos partidos completos, para contrastar


def test_sin_partidos_atribuibles_las_cifras_son_nulas_no_cero() -> None:
    row = _season().loc[(2026, 12, 1)]
    assert row["full_matches"] == 0 and row["excluded_matches"] == 1
    assert pd.isna(row["shots_on_target_against"]) and pd.isna(row["save_pct"]) and pd.isna(row["np_save_pct"])


def test_el_rival_tambien_se_atribuye() -> None:
    row = _season().loc[(2026, 20, 2)]
    assert row["full_matches"] == 1 and row["shots_on_target_against"] == 2 and row["saves"] == 1 and row["goals_against"] == 1


def test_tabla_por_partido_explica_por_que_no_se_atribuye() -> None:
    table = goalkeeper_match_table(_player_match(), _shots(), _matches())
    assert list(table.columns) == list(GOALKEEPER_MATCH_COLUMNS)
    reasons = table.set_index(["match_id", "player_id"])["exclusion"]
    assert pd.isna(reasons[(1, 10)])
    assert reasons[(2, 10)] == "dos o más arqueros" and reasons[(2, 12)] == "dos o más arqueros"
    assert reasons[(4, 10)] == "partido sin tiros en el release"
    assert reasons[(5, 10)] == "menos de 90 minutos"
    assert 3 not in set(table["match_id"])
