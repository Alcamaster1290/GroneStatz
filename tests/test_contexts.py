from __future__ import annotations

from gronestats.analysis.contexts import BANDS, LEVELS, played_games, record, split


def _game(result: str | None, gf: int | None = 1, ga: int | None = 0, status: str | None = None, level: str | None = None, band: str | None = None) -> dict:
    return {"result": result, "goals_for": gf, "goals_against": ga, "status": status, "rival": {"level": level} if level else None, "importance": {"band_name": band} if band else None}


def test_record_counts_wins_draws_losses_points_and_goals() -> None:
    games = [_game("G", 2, 0), _game("G", 1, 0), _game("E", 1, 1), _game("P", 0, 3)]

    assert record(games) == {"played": 4, "wins": 2, "draws": 1, "losses": 1, "points": 7, "pct": 7 / 12, "goals_for": 4, "goals_against": 4}


def test_record_of_no_games_has_no_percentage() -> None:
    assert record([]) == {"played": 0, "wins": 0, "draws": 0, "losses": 0, "points": 0, "pct": None, "goals_for": 0, "goals_against": 0}


def test_played_games_skip_unplayed_and_annulled() -> None:
    games = [_game("G"), _game(None, None, None), _game("E", 0, 0, status="annulled")]

    assert len(played_games(games)) == 1


def test_split_keeps_the_given_order_and_includes_empty_groups() -> None:
    games = [_game("G", level="Descenso"), _game("P", 0, 2, level="Candidato"), _game("E", 1, 1, level="Candidato"), _game("G", level=None)]
    rows = split(games, lambda game: (game["rival"] or {}).get("level"), LEVELS)

    assert [row["key"] for row in rows] == list(LEVELS)
    by_key = {row["key"]: row for row in rows}
    assert (by_key["Candidato"]["played"], by_key["Candidato"]["points"]) == (2, 1)
    assert by_key["Competitivo"]["played"] == 0 and by_key["Competitivo"]["pct"] is None
    assert by_key["Descenso"]["wins"] == 1  # el partido sin nivel de rival no entra en ningún grupo


def test_bands_are_the_importance_bands_in_order_of_urgency() -> None:
    assert BANDS == ("Asegurado", "Baja", "Media", "Alta", "Crítica", "Fuera de alcance")
    assert LEVELS == ("Candidato", "Competitivo", "Promedio", "Descenso")
