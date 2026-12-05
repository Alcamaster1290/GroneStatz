"""El ``team_id`` de las formaciones sale del partido (local o visitante), no del endpoint de alineaciones.

El endpoint de alineaciones de la fuente numera los clubes distinto que los partidos (Universitario figura como 3227 en 2022-2025 y como 2305 en ``matches``):
con ese id la consulta por equipo no encontraba la formación de la mayoría de los partidos de esas temporadas.
"""

from __future__ import annotations

import pandas as pd

from gronestats.web_bundle.build import align_lineup_teams


def _matches() -> pd.DataFrame:
    return pd.DataFrame({"season": [2025, 2025], "match_id": [1, 2], "home_id": [2305, 2312], "away_id": [213609, 2305]})


def test_each_side_takes_the_team_of_its_match() -> None:
    lineups = pd.DataFrame({"season": [2025] * 4, "match_id": [1, 1, 2, 2], "side": ["home", "away", "home", "away"], "team_id": [3227, 241802, 2307, 3227], "formation": ["3-5-2", "4-2-3-1", "4-2-3-1", "3-4-3"]})
    fixed = align_lineup_teams(lineups, _matches()).set_index(["match_id", "side"])
    assert fixed.loc[(1, "home"), "team_id"] == 2305 and fixed.loc[(1, "away"), "team_id"] == 213609
    assert fixed.loc[(2, "home"), "team_id"] == 2312 and fixed.loc[(2, "away"), "team_id"] == 2305
    assert fixed.loc[(2, "away"), "formation"] == "3-4-3"


def test_a_match_without_a_known_home_and_away_keeps_its_original_id_and_nothing_is_dropped() -> None:
    lineups = pd.DataFrame({"season": [2025, 2025], "match_id": [1, 99], "side": ["home", "home"], "team_id": [3227, 777], "formation": ["3-5-2", "4-4-2"]})
    fixed = align_lineup_teams(lineups, _matches())
    assert len(fixed) == 2 and fixed.set_index("match_id").loc[99, "team_id"] == 777 and fixed.set_index("match_id").loc[1, "team_id"] == 2305


def test_the_same_match_id_in_two_seasons_is_not_mixed() -> None:
    matches = pd.DataFrame({"season": [2024, 2025], "match_id": [1, 1], "home_id": [10, 20], "away_id": [11, 21]})
    lineups = pd.DataFrame({"season": [2024, 2025], "match_id": [1, 1], "side": ["home", "home"], "team_id": [0, 0], "formation": ["a", "b"]})
    fixed = align_lineup_teams(lineups, matches).set_index("season")
    assert fixed.loc[2024, "team_id"] == 10 and fixed.loc[2025, "team_id"] == 20


def test_the_built_release_gives_every_formation_the_team_of_its_match(tmp_path) -> None:
    from gronestats.web_bundle.build import build_web_bundle
    from tests.fixtures.web_inputs import LINEUP_ID_OFFSET, SEASONS, make_web_inputs

    inputs = make_web_inputs(tmp_path / "inputs")
    release = build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, tmp_path / "out", seasons=SEASONS, images_dir=inputs.images_dir, release_id="r")
    lineups, matches = pd.read_parquet(release / "lineups.parquet"), pd.read_parquet(release / "matches.parquet")
    joined = lineups.merge(matches[["season", "match_id", "home_id", "away_id"]], on=["season", "match_id"])
    expected = joined["home_id"].where(joined["side"] == "home", joined["away_id"])
    assert len(joined) > 0 and (joined["team_id"] == expected).all() and (joined["team_id"] < LINEUP_ID_OFFSET).all()


def test_a_formation_of_a_match_the_release_does_not_publish_is_dropped_so_it_cannot_show_a_wrong_club() -> None:
    from gronestats.web_bundle.build import without_orphan_lineups

    lineups = pd.DataFrame({"season": [2025, 2025, 2025], "match_id": [1, 1, 99], "side": ["home", "away", "home"], "team_id": [2305, 213609, 306660], "formation": ["3-5-2", "4-4-2", "3-5-1-1"]})
    kept = without_orphan_lineups(lineups, _matches())  # el partido 99 (play-off de descenso) no está entre los partidos del release
    assert kept["match_id"].tolist() == [1, 1] and 306660 not in kept["team_id"].tolist()
    assert without_orphan_lineups(lineups.iloc[0:0], _matches()).empty


def test_the_built_release_has_no_formation_without_a_published_match(tmp_path) -> None:
    from gronestats.web_bundle.build import build_web_bundle
    from tests.fixtures.web_inputs import SEASONS, make_web_inputs

    inputs = make_web_inputs(tmp_path / "inputs")
    release = build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, tmp_path / "out", seasons=SEASONS, images_dir=inputs.images_dir, release_id="r")
    lineups, matches, finals = (pd.read_parquet(release / f"{name}.parquet") for name in ("lineups", "matches", "final_matches"))
    published = set(zip(matches["season"], matches["match_id"])) | set(zip(finals["season"], finals["match_id"]))
    assert all((season, match) in published for season, match in zip(lineups["season"], lineups["match_id"]))
