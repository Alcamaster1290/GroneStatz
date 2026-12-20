"""La curva de probabilidad de campeonar con los datos reales de la Liga 1 (2022-2026): su último punto es la tabla oficial (puntos, con sanciones, y campeón).

Lee el release publicado (``gronestats/data/Liga 1 Peru/web/current``) sin escribir nada; si no está, la prueba se salta. Pocas simulaciones: el último punto de un torneo
terminado no simula nada (la tabla es una sola).
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from gronestats.analysis.scenario import effective_rounds, elo_settings, kickoffs, postponed_matches, sanctions_from_table, scenario_frame, title_odds, title_pending, tournament_state

CURRENT = Path(__file__).resolve().parents[1] / "gronestats" / "data" / "Liga 1 Peru" / "web" / "current"
NAMES = ("matches", "venues", "standings", "model_runs")
pytestmark = pytest.mark.skipif(not all((CURRENT / f"{name}.parquet").exists() for name in NAMES), reason="sin el release publicado de la Liga 1")


@pytest.fixture(scope="module")
def release() -> dict[str, pd.DataFrame]:
    tables = {name: pd.read_parquet(CURRENT / f"{name}.parquet") for name in NAMES}
    tables["frame"] = scenario_frame(tables["matches"], tables["venues"])
    return tables


def official_sanctions(frame: pd.DataFrame, standings: pd.DataFrame, season: int) -> dict[str, dict[int, int]]:
    mine, sanctions = frame[frame["season"] == season], {}
    for tournament in ("Apertura", "Clausura", "Acumulada"):
        table = standings[(standings["season"] == season) & (standings["tournament"] == tournament)]
        group = mine if tournament == "Acumulada" else mine[mine["tour"] == tournament]
        if table.empty or group.empty or not (group["home_score"].notna() & group["away_score"].notna()).all():
            continue
        final = table[table["round_number"] == table["round_number"].max()]
        sanctions[tournament] = sanctions_from_table(group, {int(row.team_id): int(row.pts) for row in final.itertuples()})
    return sanctions


@pytest.mark.parametrize("season", [2022, 2023, 2024, 2025, 2026])
def test_the_last_point_of_each_finished_tournament_is_the_official_table(release, season: int) -> None:
    runs = release["model_runs"]
    params, sigma = elo_settings(json.loads(runs.loc[runs["model"] == "elo", "params"].iloc[0]))
    frame, standings = release["frame"], release["standings"]
    curve = title_odds(frame, params, season, sigma=sigma, n_sim=30, sanctions=official_sanctions(frame, standings, season))

    for tournament, group in curve.groupby("tournament"):
        table = standings[(standings["season"] == season) & (standings["tournament"] == tournament)]
        final = table[table["round_number"] == table["round_number"].max()]
        last = group[group["round"] == group["round"].max()].set_index("team_id")
        assert last["points"].astype(int).to_dict() == dict(zip(final["team_id"].astype(int), final["pts"].astype(int))), tournament
        champion = int(final.loc[final["pos"] == 1, "team_id"].iloc[0])
        assert last.loc[champion, "p_title"] == 1.0, tournament


def counted_by_round(release, season: int, tour: str) -> list[int]:
    runs = release["model_runs"]
    params, _ = elo_settings(json.loads(runs.loc[runs["model"] == "elo", "params"].iloc[0]))
    timed = kickoffs(release["frame"])
    last = int(timed[(timed["season"] == season) & (timed["tour"] == tour)]["round_number"].max())
    return [int(tournament_state(timed, params, season, tour, cut).played.sum() // 2) for cut in range(last + 1)]


def test_the_counted_matches_never_go_back_in_any_tournament(release) -> None:
    for (season, tour), _ in release["frame"].groupby(["season", "tour"]):
        counted = counted_by_round(release, int(season), tour)
        assert all(later >= earlier for earlier, later in zip(counted, counted[1:])), (season, tour)


def test_every_match_played_after_any_later_round_started_is_postponed(release) -> None:
    timed = kickoffs(release["frame"])
    flags = postponed_matches(timed).set_index("match_id")["postponed"]
    for (season, tour), group in timed.groupby(["season", "tour"]):
        group = group[group["kickoff"].notna()]
        starts = {int(number): rows["kickoff"].sort_values().iloc[len(rows) // 3] for number, rows in group.groupby("round_number")}
        for row in group.itertuples():
            later = [start for number, start in starts.items() if number > int(row.round_number)]
            assert bool(flags[int(row.match_id)]) == bool(later and row.kickoff > min(later)), (season, tour, int(row.match_id))


def test_the_2023_apertura_rounds_one_and_two_played_late_count_in_the_nearest_rounds(release) -> None:
    effective = effective_rounds(release["frame"], 2023, "Apertura")
    mine = release["frame"][(release["frame"]["season"] == 2023) & (release["frame"]["tour"] == "Apertura")]

    # la 1 (24-27 de marzo) se jugó después de empezar la 3 (febrero): va a la 9 (17-20 de marzo) y a la 10 (31 de marzo en adelante), según el día
    assert sorted(effective[int(value)] for value in mine.loc[mine["round_number"] == 1, "match_id"]) == [9, 9, 9, 10, 10, 10, 10, 10, 10]
    assert sorted(effective[int(value)] for value in mine.loc[mine["round_number"] == 2, "match_id"]) == [15, 15, 15, 15, 16, 16, 16, 16, 16]
    # las fechas 1 y 2 no suman nada (sus partidos cuentan después): la curva empieza a moverse en la 3
    assert counted_by_round(release, 2023, "Apertura") == [0, 0, 0, 9, 18, 27, 33, 41, 48, 60, 75, 84, 93, 102, 111, 127, 143, 152, 162, 171]
    pending = title_pending(release["frame"], 2023)["Apertura"]
    assert [sum(1 for value in point.values() if value) for point in pending] == [0, 18, 19, 19, 19, 19, 19, 19, 19, 19, 18, 18, 18, 18, 18, 14, 2, 2, 0, 0]


def test_the_2026_apertura_round_ten_postponed_matches_go_to_the_nearest_round_by_calendar_day(release) -> None:
    effective = effective_rounds(release["frame"], 2026, "Apertura")
    # 22 de abril: a 3 días del final de la 11 (19) y a 3 del comienzo de la 12 (25): empate, la anterior. 23 de abril: más cerca de la 12.
    late = {15881789: 11, 15881788: 11, 15881787: 11, 15881794: 11, 15881793: 12}

    assert {match_id: effective[match_id] for match_id in late} == late
    assert counted_by_round(release, 2026, "Apertura")[9:13] == [81, 85, 98, 108]
    pending = title_pending(release["frame"], 2026)["Apertura"]
    assert [sum(1 for value in point.values() if value) for point in pending[9:13]] == [0, 10, 2, 0]  # equipos con «*»


def test_the_2023_administrative_awards_count_by_their_date(release) -> None:
    flags = postponed_matches(kickoffs(release["frame"])).set_index("match_id")
    awards = [11018862, 11018863, 11018866, 11018869, 11018870, 11034403]  # fecha 3 del Apertura 2023, 3-0 administrativos del 3 al 7 de febrero

    assert flags.loc[awards, "awarded"].all() and not flags.loc[awards, "postponed"].any()
