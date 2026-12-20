"""Predicción previa por partido (``analysis.match_forecast``): lo que decía el modelo justo antes de cada partido, sin ver ese partido ni nada posterior.

El torneo de la prueba es un Apertura 2026 de cuatro equipos y seis fechas (ida y vuelta), más un Clausura 2025 que solo calienta los ratings. Cada fecha se juega en un día
distinto; los dos partidos de una fecha, a la misma hora salvo que la prueba diga otra cosa.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from gronestats.analysis.match_forecast import COLUMNS, build_match_forecasts, with_match
from gronestats.analysis.scenario import simulate_scenario, state_as_of, tournament_state
from gronestats.analysis.title_race import Elo, EloParams

PARAMS = EloParams(k=20, home=70, altitude=60, regression=0.25, draw_max=0.32, initial=1450)
ROUNDS = [[(1, 2), (3, 4)], [(1, 3), (2, 4)], [(1, 4), (2, 3)], [(2, 1), (4, 3)], [(3, 1), (4, 2)], [(4, 1), (3, 2)]]
SCORES = [(2, 0), (1, 1), (0, 1), (3, 1), (1, 0), (2, 2), (0, 0), (1, 2), (2, 1), (0, 3), (1, 1), (2, 0)]
START = datetime(2026, 2, 1, 15, 0)


def frame(scores=None, *, dates=None, status=None, awarded=()) -> pd.DataFrame:
    """``scores``: match_id -> (goles local, goles visita) o ``None`` (sin jugar); ``dates``: match_id -> fecha; ``status``: match_id -> estado."""
    scores, dates, status = scores or {}, dates or {}, status or {}
    rows = []
    for index, (home, away, hg, ag) in enumerate([(1, 2, 0, 1), (3, 4, 2, 2), (1, 3, 1, 1), (2, 4, 3, 0)]):
        rows.append({"season": 2025, "tour": "Clausura", "round_number": index // 2 + 1, "date": datetime(2025, 9, 1, 15) + timedelta(days=index), "match_id": 100 + index,
                     "home_id": home, "away_id": away, "home_score": float(hg), "away_score": float(ag), "status": None, "awarded": False, "altitude_edge": 0.0})
    number = 0
    for round_index, pairs in enumerate(ROUNDS):
        for home, away in pairs:
            match_id = 200 + number
            hg, ag = scores.get(match_id, SCORES[number]) or (None, None)
            rows.append({"season": 2026, "tour": "Apertura", "round_number": round_index + 1, "date": dates.get(match_id, START + timedelta(days=7 * round_index)), "match_id": match_id,
                         "home_id": home, "away_id": away, "home_score": float("nan") if hg is None else float(hg), "away_score": float("nan") if ag is None else float(ag),
                         "status": status.get(match_id), "awarded": match_id in awarded, "altitude_edge": 500.0 if home == 4 else 0.0})
            number += 1
    return pd.DataFrame(rows)


def forecast(data: pd.DataFrame, **options) -> pd.DataFrame:
    return build_match_forecasts(data, PARAMS, 2026, sigma=options.pop("sigma", 80.0), n_sim=options.pop("n_sim", 2000), **options)


BEFORE = ["as_of", "home_id", "away_id", "rating_home", "rating_away", "p_home", "p_draw", "p_away", "p_title_home_before", "p_title_away_before"]


def row(table: pd.DataFrame, match_id: int) -> pd.Series:
    return table.set_index("match_id").loc[match_id]


def test_one_row_per_match_with_the_agreed_columns_and_a_1x2_that_adds_up_to_one() -> None:
    table = forecast(frame())

    assert list(table.columns) == COLUMNS and sorted(table["match_id"]) == list(range(200, 212))
    assert (table["season"] == 2026).all() and (table["tournament"] == "Apertura").all() and table["model_version"].nunique() == 1
    assert np.allclose(table["p_home"] + table["p_draw"] + table["p_away"], 1.0)
    assert row(table, 200)["p_home"] > row(table, 200)["p_away"]  # local con ratings parejos: favorito por la ventaja de local


def test_the_title_chances_of_all_teams_before_a_round_played_at_the_same_time_add_up_to_one() -> None:
    table = forecast(frame())

    for first in range(200, 212, 2):  # los dos partidos de cada fecha se juegan a la misma hora: entre ambos están los cuatro equipos
        pair = table[table["match_id"].isin([first, first + 1])]
        assert pair["as_of"].nunique() == 1
        assert pair[["p_title_home_before", "p_title_away_before"]].to_numpy().sum() == pytest.approx(1.0)


def test_changing_a_match_and_everything_after_it_does_not_change_its_prediction() -> None:
    real = forecast(frame())
    for pivot in (202, 205, 208):
        changed = forecast(frame({match_id: (5, 0) if match_id % 2 else (0, 4) for match_id in range(pivot, 212)}))
        earlier = real[real["match_id"] <= pivot].set_index("match_id")[BEFORE]
        assert changed[changed["match_id"] <= pivot].set_index("match_id")[BEFORE].equals(earlier), pivot


def test_a_postponed_match_played_after_round_five_does_not_count_before_the_matches_of_rounds_three_to_five() -> None:
    late = START + timedelta(days=7 * 4, hours=72)  # el partido 203 es de la fecha 2 y se juega entre la fecha 5 y la 6
    real, changed = forecast(frame(dates={203: late})), forecast(frame({203: (0, 6)}, dates={203: late}))

    for match_id in range(204, 210):  # fechas 3, 4 y 5: el aplazado todavía no se jugó
        assert row(changed, match_id)[BEFORE].equals(row(real, match_id)[BEFORE]), match_id
    assert row(changed, 211)["rating_away"] != row(real, 211)["rating_away"]  # en la fecha 6 ya se jugó: cuenta (2 perdió 0-6 y bajó su rating)
    assert row(real, 203)["as_of"] == pd.Timestamp(late)


def test_two_matches_at_the_same_time_do_not_see_each_other() -> None:
    real, changed = forecast(frame()), forecast(frame({204: (0, 5)}))

    assert row(changed, 205)[BEFORE].equals(row(real, 205)[BEFORE])


def test_two_matches_on_the_same_day_without_a_time_do_not_see_each_other_but_with_times_the_later_one_sees_the_earlier() -> None:
    day = datetime(2026, 2, 15)
    untimed = {204: day, 205: day}
    real, changed = forecast(frame(dates=untimed)), forecast(frame({204: (0, 5)}, dates=untimed))
    assert row(changed, 205)[BEFORE].equals(row(real, 205)[BEFORE])

    timed = {204: day.replace(hour=13), 205: day.replace(hour=20)}
    real, changed = forecast(frame(dates=timed)), forecast(frame({204: (0, 5)}, dates=timed))
    assert row(changed, 205)["p_title_home_before"] != row(real, 205)["p_title_home_before"]  # con hora: a las 20:00 ya se sabía lo de las 13:00


def test_an_annulled_match_has_no_prediction_and_does_not_move_anything() -> None:
    base = frame()
    annulled = forecast(base.assign(status=np.where(base["match_id"] == 202, "annulled", None)))
    without = forecast(base[base["match_id"] != 202])

    assert 202 not in set(annulled["match_id"])
    pd.testing.assert_frame_equal(annulled.reset_index(drop=True), without.reset_index(drop=True))


def test_an_awarded_match_has_its_row_but_does_not_move_the_ratings() -> None:
    awarded = forecast(frame(awarded={202}))
    awarded_other = forecast(frame({202: (0, 3)}, awarded={202}))

    assert 202 in set(awarded["match_id"]) and not np.isnan(row(awarded, 202)["p_home"])
    for match_id in range(204, 212):
        assert row(awarded, match_id)[["rating_home", "rating_away"]].tolist() == row(awarded_other, match_id)[["rating_home", "rating_away"]].tolist()
    assert row(awarded, 204)["p_title_home_before"] != row(awarded_other, 204)["p_title_home_before"]  # pero sí suma puntos


def test_the_after_is_the_before_plus_that_match_and_an_unplayed_match_has_no_after() -> None:
    table = forecast(frame({210: None, 211: None}, dates={210: START + timedelta(days=60), 211: START + timedelta(days=60)}))

    assert row(table, 210)[["p_title_home_after", "p_title_away_after"]].isna().all()
    assert not np.isnan(row(table, 210)["p_home"])  # programado: tiene 1X2 y probabilidad antes
    assert (table.dropna(subset=["p_title_home_after"])[["p_title_home_after", "p_title_away_after"]].to_numpy() <= 1).all()
    finished = forecast(frame())
    last = row(finished, 211)
    assert {last["p_title_home_after"], last["p_title_away_after"]} <= {0.0, 1.0}  # sin nada por jugar, la tabla está decidida


def test_a_win_raises_the_chances_of_the_winner_and_lowers_those_of_the_loser() -> None:
    table = forecast(frame(), n_sim=4000)
    first = row(table, 200)
    # 1 le ganó 2-0 a 2: la probabilidad de 1 sube y la de 2 baja
    assert first["p_title_home_after"] > first["p_title_home_before"] and first["p_title_away_after"] < first["p_title_away_before"]


def test_the_same_inputs_and_seed_give_the_same_table_and_another_seed_moves_only_the_title_chances() -> None:
    one, two, other = forecast(frame()), forecast(frame()), forecast(frame(), seed=11)

    pd.testing.assert_frame_equal(one, two)
    assert np.allclose(one["p_home"], other["p_home"]) and not np.allclose(one["p_title_home_before"], other["p_title_home_before"])


def test_before_the_first_match_the_title_chances_match_the_tournament_simulator() -> None:
    table = forecast(frame(), n_sim=20000)
    reference = simulate_scenario(tournament_state(frame(), PARAMS, 2026, "Apertura", 0), PARAMS, None, n_sim=20000, sigma=80.0)
    chances = dict(zip(reference.teams, reference.p_title))

    first = row(table, 200)
    assert first["p_title_home_before"] == pytest.approx(chances[1], abs=0.02) and first["p_title_away_before"] == pytest.approx(chances[2], abs=0.02)
    assert first["rating_home"] == pytest.approx(tournament_state(frame(), PARAMS, 2026, "Apertura", 0).ratings[0])


def test_a_played_match_without_a_date_takes_its_round_day_and_is_marked() -> None:
    table = forecast(frame(dates={203: pd.NaT}))

    assert row(table, 203)["as_of"] == pd.Timestamp(START.date() + timedelta(days=7))  # el día de su fecha, sin hora: conservador
    assert bool(row(table, 203)["as_of_estimated"]) and not row(table, 202)["as_of_estimated"]


def test_the_after_state_moves_the_elo_like_the_walk_unless_the_match_was_awarded() -> None:
    state = state_as_of(frame(), PARAMS, 2026, "Apertura", START)
    played, awarded = with_match(state, PARAMS, 200, 2, 0, False), with_match(state, PARAMS, 200, 2, 0, True)
    elo = Elo(PARAMS)
    elo.ratings, elo.season = {team: float(rating) for team, rating in zip(state.teams, state.ratings)}, 2026
    elo.update(1, 2, 2, 0, 0.0)

    assert played.ratings.tolist() == pytest.approx([elo.rating(team) for team in state.teams])
    assert awarded.ratings.tolist() == state.ratings.tolist() and awarded.points.tolist() == played.points.tolist() == [3, 0, 0, 0]
    assert 200 not in [fixture.match_id for fixture in played.fixtures] and len(played.fixtures) == len(state.fixtures) - 1


# --- probabilidad de título tras cada partido e importancia, con el mismo estado estricto (2026-12-19) --------------------------

from gronestats.analysis.match_forecast import IMPORTANCE_COLUMNS, PROBABILITY_COLUMNS, build_title_tables  # noqa: E402
from gronestats.analysis.title_race import BAND_NAMES, importance_band  # noqa: E402


def tables(data: pd.DataFrame, **options):
    return build_title_tables(data, PARAMS, 2026, sigma=options.pop("sigma", 80.0), n_sim=options.pop("n_sim", 2000), **options)


def importance_of(result, match_id: int) -> pd.DataFrame:
    return result.importance[result.importance["match_id"] == match_id].set_index("team_id").sort_index()


def probability_of(result, match_id: int) -> pd.DataFrame:
    return result.probability[result.probability["match_id"] == match_id].set_index("team_id").sort_index()


def test_the_title_tables_have_the_agreed_columns_and_the_forecast_is_the_same_as_alone() -> None:
    result = tables(frame())

    assert list(result.probability.columns) == PROBABILITY_COLUMNS and list(result.importance.columns) == IMPORTANCE_COLUMNS
    pd.testing.assert_frame_equal(result.forecast, forecast(frame()))
    assert not result.probability.duplicated(["season", "tournament", "team_id", "k"]).any() and not result.importance.duplicated(["season", "match_id", "team_id"]).any()


def test_the_probability_after_a_match_is_the_forecast_after_it_and_k_zero_is_the_start() -> None:
    result = tables(frame())
    by_match = result.forecast.set_index("match_id")

    for match_id in range(200, 212):
        rows, item = probability_of(result, match_id), by_match.loc[match_id]
        assert rows.loc[item["home_id"], "p_title"] == item["p_title_home_after"] and rows.loc[item["away_id"], "p_title"] == item["p_title_away_after"]
    start = result.probability[result.probability["k"] == 0].set_index("team_id").sort_index()
    first = by_match.loc[200]
    assert start["match_id"].isna().all() and start["points"].tolist() == [0, 0, 0, 0]
    assert start.loc[1, "p_title"] == first["p_title_home_before"] and start.loc[2, "p_title"] == first["p_title_away_before"] and start["p_title"].sum() == pytest.approx(1.0)
    for team, group in result.probability.groupby("team_id"):
        assert group.sort_values("k")["k"].tolist() == list(range(7)), team  # seis partidos por equipo
    last, before = probability_of(result, 211), importance_of(result, 211)  # 211: 3 contra 2, 2-0
    assert last["points"].to_dict() == {2: before.loc[2, "points_before"], 3: before.loc[3, "points_before"] + 3} and set(last["k"]) == {6}


def test_the_importance_is_the_team_state_just_before_the_match() -> None:
    result = tables(frame())
    for match_id in (200, 206, 211):
        rows = importance_of(result, match_id)
        for team, item in rows.iterrows():
            band, lives, used = importance_band(item["points_before"], int(item["matches_remaining"]))
            assert (item["band"], item["lives"], item["threshold_used"]) == (band, lives, used) and item["band_name"] == BAND_NAMES[band]
            assert item["points_needed"] == used - item["points_before"] and item["matches_before"] + item["matches_remaining"] == 6
    first = importance_of(result, 200)
    assert first["points_before"].tolist() == [0, 0] and first["matches_remaining"].tolist() == [6, 6]


def test_changing_a_match_and_everything_played_after_its_hour_does_not_change_its_importance_or_what_came_before() -> None:
    real = tables(frame())
    for pivot in (202, 206, 208):
        changed = tables(frame({match_id: (5, 0) if match_id % 2 else (0, 4) for match_id in range(pivot, 212)}))
        for match_id in range(200, pivot + 1):
            pd.testing.assert_frame_equal(importance_of(changed, match_id), importance_of(real, match_id))
        for match_id in range(200, pivot):
            pd.testing.assert_frame_equal(probability_of(changed, match_id), probability_of(real, match_id))


def test_two_matches_at_the_same_hour_do_not_see_each_other_before_but_both_afters_include_both() -> None:
    # Corrección del 2026-12-19: el «después» es el estado al terminar el partido (todo lo que empezó a su hora o antes); el «antes» y la importancia siguen estrictos.
    real, changed = tables(frame()), tables(frame({204: (0, 5)}))

    pd.testing.assert_frame_equal(importance_of(changed, 205), importance_of(real, 205))  # el 205 se juega a la misma hora que el 204
    assert row(changed.forecast, 205)[BEFORE].equals(row(real.forecast, 205)[BEFORE])
    assert not probability_of(changed, 205).equals(probability_of(real, 205))  # al terminar el 205 también terminó el 204
    assert not probability_of(changed, 204).equals(probability_of(real, 204))


def test_after_the_last_simultaneous_round_both_afters_are_the_final_table_and_the_champion_has_one() -> None:
    # con 208 = 1-2 llegan a la fecha 6: 1 con 10 puntos, 2 y 3 con 8. 210 (4-1) 1-1 y 211 (3-2) 2-0 dejan a 1 y 3 con 11: el título depende de LOS DOS partidos simultáneos
    result = tables(frame({208: (1, 2)}))
    last, other = probability_of(result, 211), probability_of(result, 210)  # la fecha 6: los dos partidos a la misma hora

    together = pd.concat([last, other])["p_title"]
    assert set(together) <= {0.0, 1.0} and (together == 1.0).sum() == 1  # el campeón, con certeza, en la fila de su último partido
    forecast_after = result.forecast.set_index("match_id").loc[[210, 211], ["p_title_home_after", "p_title_away_after"]].to_numpy().ravel()
    assert sorted(forecast_after) == sorted(together)  # match_forecast usa la misma definición


def test_a_match_that_starts_later_is_not_in_the_after_of_an_earlier_one() -> None:
    day = datetime(2026, 2, 15)
    timed = {204: day.replace(hour=13), 205: day.replace(hour=20)}
    real, changed = tables(frame(dates=timed)), tables(frame({205: (0, 5)}, dates=timed))

    pd.testing.assert_frame_equal(probability_of(changed, 204), probability_of(real, 204))
    assert row(changed.forecast, 204)[["p_title_home_after", "p_title_away_after"]].equals(row(real.forecast, 204)[["p_title_home_after", "p_title_away_after"]])
    later = tables(frame({204: (0, 5)}, dates=timed))
    assert not probability_of(later, 205).equals(probability_of(real, 205))  # el de las 20:00 sí ve al de las 13:00


def test_without_times_the_matches_of_the_same_day_end_together() -> None:
    day = datetime(2026, 2, 15)
    untimed = {204: day, 205: day}
    real, changed = tables(frame(dates=untimed)), tables(frame({205: (0, 5)}, dates=untimed))

    assert not probability_of(changed, 204).equals(probability_of(real, 204))  # sin hora: los dos terminan con el día
    pd.testing.assert_frame_equal(importance_of(changed, 204), importance_of(real, 204))


def test_a_postponed_match_still_counts_as_left_to_play_until_it_is_played() -> None:
    later = START + timedelta(days=7 * 5 + 3)  # el 203 (2 contra 4, fecha 2) se juega entre la fecha 6 y después
    result = tables(frame(dates={203: later}))

    at_205 = importance_of(result, 205).loc[2]  # el 205 (2 contra 3) es de la fecha 3: el 203 todavía no se jugó
    assert (at_205["matches_before"], at_205["matches_remaining"], at_205["points_before"]) == (1, 5, 0)
    assert importance_of(result, 203).loc[2, "matches_before"] == 5  # cuando se juega, ya jugó los otros cinco
    assert probability_of(result, 203).loc[2, "k"] == 6 and probability_of(result, 205).loc[2, "k"] == 2


def test_an_awarded_match_has_its_rows_and_counts_its_points() -> None:
    result = tables(frame(awarded={202}))

    assert set(importance_of(result, 202).index) == {1, 3} and set(probability_of(result, 202).index) == {1, 3}
    assert importance_of(result, 204).loc[1, "points_before"] == 3 and importance_of(result, 205).loc[3, "points_before"] == 1 + 3  # el 202 adjudicado (0-1) suma


def test_the_points_before_are_whole_numbers_like_the_published_column() -> None:
    importance = tables(frame()).importance

    assert pd.api.types.is_integer_dtype(importance["points_before"]) and pd.api.types.is_integer_dtype(importance["matches_before"])
    assert all(type(value) is int for value in importance["points_before"].tolist())  # la API lo devuelve como 32, no 32.0
