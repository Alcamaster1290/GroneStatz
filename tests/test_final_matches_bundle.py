"""``final_matches`` del bundle: los partidos «Grand Final» con el marcador reglamentario y los penales aparte."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from gronestats.web_bundle.build import build_final_matches
from gronestats.web_bundle.schema import TABLES


def _write(root: Path, rows: list[dict]) -> Path:
    folder = root / "2025" / "dashboard" / "current"
    folder.mkdir(parents=True)
    pd.DataFrame(rows).to_parquet(folder / "matches.parquet", index=False)
    return root


def _row(match_id: int, tournament: str, home_score, away_score, result=None, when="02/12/2025 20:00", home=1, away=2) -> dict:
    return {
        "match_id": match_id, "round_number": 28, "tournament": tournament, "season": 2025, "status": None, "home_id": home, "away_id": away, "home": "A", "away": "B",
        "home_score": home_score, "away_score": away_score, "resultado_final": result, "fecha": when, "estadio": "Estadio", "ciudad": "Lima", "arbitro": "X",
    }


def test_only_the_grand_final_matches_come_in_with_the_columns_of_the_schema(tmp_path: Path) -> None:
    root = _write(tmp_path, [_row(1, "Liga 1, Apertura", 1, 0), _row(2, "Primera Division, Grand Final", 1, 0), _row(3, "Liga 1, Relegation/Promotion Playoffs", 2, 1)])

    frame = build_final_matches(root, [2025])

    assert frame["match_id"].tolist() == [2] and list(frame.columns) == list(TABLES["final_matches"].columns)
    assert frame.loc[0, "home_score"] == 1 and pd.isna(frame.loc[0, "pens_home"])


def test_the_source_may_call_the_year_end_knockouts_playoffs_and_the_relegation_playoffs_stay_out(tmp_path: Path) -> None:
    root = _write(tmp_path, [_row(1, "Liga 1, Clausura", 1, 0), _row(2, "Liga 1, Playoffs", 0, 0), _row(3, "Liga 1, Relegation/Promotion Playoffs", 2, 1)])

    frame = build_final_matches(root, [2025])

    assert frame["match_id"].tolist() == [2] and (frame.loc[0, "home_score"], frame.loc[0, "away_score"]) == (0, 0)


def test_the_filter_survives_other_spellings_of_the_source_and_keeps_every_promotion_or_relegation_tie_out(tmp_path: Path) -> None:
    names = {1: "Liga 1, Play-offs", 2: "Liga 1, Playoff", 3: "Liga 1, Promotion Playoffs", 4: "Liga 1, Relegation Playoffs", 5: "Liga 1, Relegation/Promotion Playoffs", 6: "Liga 1, Clausura", 7: "Liga 1, Play Offs", 8: "Primera Division, grand final", 9: "Liga 1, Relegation Grand Final", 10: "Liga 1, Promotion Grand Final"}
    root = _write(tmp_path, [_row(match_id, name, 0, 0) for match_id, name in names.items()])

    assert sorted(build_final_matches(root, [2025])["match_id"].tolist()) == [1, 2, 7, 8]


def test_a_shootout_is_split_from_the_regular_score(tmp_path: Path) -> None:
    root = _write(tmp_path, [_row(1, "Primera Division, Grand Final", 7, 8, "3 - 3")])

    row = build_final_matches(root, [2025]).iloc[0]

    assert (row["home_score"], row["away_score"], row["pens_home"], row["pens_away"]) == (3, 3, 4, 5)


def test_a_regular_result_equal_to_the_score_has_no_penalties(tmp_path: Path) -> None:
    root = _write(tmp_path, [_row(1, "Primera Division, Grand Final", 2, 0, "2 - 0")])

    row = build_final_matches(root, [2025]).iloc[0]

    assert (row["home_score"], row["away_score"]) == (2, 0) and pd.isna(row["pens_home"]) and pd.isna(row["pens_away"])


def test_a_match_not_played_yet_has_no_score_and_a_season_without_finals_is_an_empty_table(tmp_path: Path) -> None:
    root = _write(tmp_path, [_row(1, "Primera Division, Grand Final", None, None, when="08/12/2026 20:00")])

    frame = build_final_matches(root, [2025])
    empty = build_final_matches(root, [2024])

    assert pd.isna(frame.loc[0, "home_score"]) and pd.isna(frame.loc[0, "away_score"]) and frame.loc[0, "date"] == pd.Timestamp("2026-12-08 20:00")
    assert empty.empty and list(empty.columns) == list(TABLES["final_matches"].columns)
