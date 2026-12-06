"""El release publica ``team_match`` y ``team_season`` y sus totales cuadran con los partidos y con la tabla de posiciones."""

from __future__ import annotations

import pandas as pd

from gronestats.analysis.standings import tournament_table
from gronestats.web_bundle.build import build_web_bundle
from gronestats.web_bundle.schema import TABLES
from tests.fixtures.web_inputs import SEASONS, make_web_inputs


def _release(tmp_path):
    inputs = make_web_inputs(tmp_path / "inputs")
    return build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, tmp_path / "out", seasons=SEASONS, images_dir=inputs.images_dir, release_id="r")


def test_the_release_has_both_tables_with_the_contract_columns(tmp_path) -> None:
    release = _release(tmp_path)
    for name in ("team_match", "team_season"):
        frame = pd.read_parquet(release / f"{name}.parquet")
        assert list(frame.columns) == list(TABLES[name].columns) and len(frame) > 0


def test_team_match_totals_agree_with_the_standings_without_sanctions(tmp_path) -> None:
    release = _release(tmp_path)
    team_match, matches = pd.read_parquet(release / "team_match.parquet"), pd.read_parquet(release / "matches.parquet")
    for season, group in matches.groupby("season"):  # la tabla sin ajustes oficiales: los puntos de los partidos, sin la sanción
        table = tournament_table(group).set_index("team_id")[["pj", "gf", "gc", "pts"]].sort_index()
        mine = team_match[team_match["season"] == season].groupby("team_id").agg(pj=("match_id", "size"), gf=("gf", "sum"), gc=("ga", "sum"), pts=("points", "sum")).sort_index()
        assert list(mine.index) == list(table.index) and (mine.to_numpy().astype(int) == table.to_numpy().astype(int)).all()
    assert not team_match.duplicated(["season", "match_id", "team_id"]).any()


def test_the_annulled_and_the_unplayed_matches_have_no_row(tmp_path) -> None:
    release = _release(tmp_path)
    team_match, matches = pd.read_parquet(release / "team_match.parquet"), pd.read_parquet(release / "matches.parquet")
    out = matches[(matches["status"].isin(["annulled"])) | matches["home_score"].isna()]["match_id"]
    assert len(out) > 0 and not team_match["match_id"].isin(out).any()


def test_team_season_has_one_pool_per_season_and_tournament(tmp_path) -> None:
    release = _release(tmp_path)
    season = pd.read_parquet(release / "team_season.parquet")
    pool = season[season["metric"] == "points_per_match"].groupby(["season", "tournament"])["pool"].first()
    assert (pool == 4).all() and set(season["tournament"]) == {"Apertura", "Clausura", "Acumulada"}


def test_the_release_has_coaches_and_goalkeepers_with_the_contract_columns(tmp_path) -> None:
    release = _release(tmp_path)
    for name in ("coach_matches", "coaches", "goalkeeper_season", "team_level"):
        frame = pd.read_parquet(release / f"{name}.parquet")
        assert list(frame.columns) == list(TABLES[name].columns)
    coach_matches, coaches = pd.read_parquet(release / "coach_matches.parquet"), pd.read_parquet(release / "coaches.parquet")
    assert not coach_matches.duplicated(["match_id", "team_id"]).any() and set(coach_matches["coach_key"]) <= set(coaches["coach_key"])
    known = pd.read_parquet(release / "known_gaps.parquet")
    assert list(known.columns) == list(TABLES["known_gaps"].columns)


def test_season_minutes_of_a_player_equal_his_stint_minutes_in_the_regular_phase(tmp_path) -> None:
    """``player_season`` suma solo la fase regular; ``player_stints`` también la fase final: la diferencia entre ambos son los minutos de las llaves, no un error."""
    release = _release(tmp_path)
    stints, season, matches = (pd.read_parquet(release / f"{name}.parquet") for name in ("player_stints", "player_season", "matches"))
    regular = set(zip(matches["season"], matches["match_id"]))
    stints = stints[[(s, m) in regular for s, m in zip(stints["season"], stints["match_id"])]]
    mine = stints.groupby(["season", "player_id"])["minutes"].sum()
    theirs = season.groupby(["season", "player_id"])["minutes"].sum()
    joined = pd.concat([mine.rename("stints"), theirs.rename("season")], axis=1).fillna(0)
    assert len(joined) > 0 and (joined["stints"] == joined["season"]).all()


def test_match_stretches_cover_each_team_of_a_match_from_start_to_end_without_gaps(tmp_path) -> None:
    release = _release(tmp_path)
    stretches = pd.read_parquet(release / "match_stretches.parquet")
    assert list(stretches.columns) == list(TABLES["match_stretches"].columns)
    assert not stretches.duplicated(["season", "match_id", "team_id", "stretch"]).any()
    for _, group in stretches.groupby(["season", "match_id", "team_id"]):
        group = group.sort_values("stretch")
        assert group["start"].iloc[0] == 0 and (group["start"].iloc[1:].to_numpy() == group["end"].iloc[:-1].to_numpy()).all()  # contiguos, sin huecos ni solapes
        assert (group["duration"] > 0).all() and group["lineup"].str.split(",").map(len).eq(group["xi_size"]).all()


def test_the_release_has_the_line_tables_with_the_contract_columns_and_only_published_lines(tmp_path) -> None:
    release = _release(tmp_path)
    combos, coverage = pd.read_parquet(release / "line_combos.parquet"), pd.read_parquet(release / "line_coverage.parquet")
    assert list(combos.columns) == list(TABLES["line_combos"].columns) and list(coverage.columns) == list(TABLES["line_coverage"].columns)
    assert not combos.duplicated(["season", "line", "team_id", "player_ids"]).any()
    published = {"centrales", "medios", "trios", "cuartetos", "delanteros"}
    assert set(combos["line"]) <= published and set(coverage["line"]) <= published
    summary = pd.read_parquet(release / "line_summary.parquet")
    assert list(summary.columns) == list(TABLES["line_summary"].columns) and not summary.duplicated(["season", "line"]).any()
    ids = combos["player_ids"].map(lambda value: [int(item) for item in str(value).split(",")])
    assert all(members == sorted(members) for members in ids)  # los ids van ordenados: la misma combinación no aparece dos veces
