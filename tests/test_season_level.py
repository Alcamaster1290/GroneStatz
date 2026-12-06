"""Nivel de cada equipo en cada temporada, por su puesto en la tabla acumulada de esa temporada (E6 de ``docs/plan-respuesta-rapida-comparar-temporadas.md``)."""

from pathlib import Path

import pandas as pd
import pytest

from gronestats.analysis.contexts import LEVELS
from gronestats.analysis.season_level import COLUMNS, level_cuts, season_levels

RELEASE = Path(__file__).resolve().parents[1] / "gronestats" / "data" / "Liga 1 Peru" / "web" / "current"
UNIVERSITARIO = 2305


def _table(season: int, n: int, tournament: str = "Acumulada", round_number: int = 0, first_id: int = 100, pts: list[int] | None = None) -> pd.DataFrame:
    """Una tabla de ``n`` equipos (ids ``first_id`` + puesto) ordenada por puesto, con puntos decrecientes salvo que se den."""
    points = pts if pts is not None else [100 - pos for pos in range(1, n + 1)]
    return pd.DataFrame(
        {"season": season, "tournament": tournament, "round_number": round_number, "team_id": [first_id + pos for pos in range(1, n + 1)], "pos": list(range(1, n + 1)), "pts": points}
    )


def _levels_by_pos(result: pd.DataFrame, season: int) -> list[str]:
    return result[result["season"] == season].sort_values("final_pos")["level"].tolist()


def test_columns_and_labels_are_the_ones_the_rest_of_the_code_knows() -> None:
    result = season_levels(_table(2024, 18))
    assert list(result.columns) == list(COLUMNS) == ["season", "team_id", "level", "final_pos", "basis"]
    assert set(result["level"]) == set(LEVELS)  # los mismos strings que ``contexts.LEVELS`` (y ``LEVEL_ORDER`` de la web)


def test_eighteen_teams_split_four_four_six_four_like_the_fixed_label() -> None:
    result = season_levels(_table(2024, 18))
    assert _levels_by_pos(result, 2024) == ["Candidato"] * 4 + ["Competitivo"] * 4 + ["Promedio"] * 6 + ["Descenso"] * 4
    assert set(result["basis"]) == {"final"}


def test_nineteen_teams_keep_the_proportion_and_the_extra_team_goes_to_the_middle() -> None:
    result = season_levels(_table(2022, 19))
    assert level_cuts(19) == (4, 8, 15)
    assert _levels_by_pos(result, 2022) == ["Candidato"] * 4 + ["Competitivo"] * 4 + ["Promedio"] * 7 + ["Descenso"] * 4


def test_cuts_are_proportional_to_the_size_of_the_league() -> None:
    assert level_cuts(18) == (4, 8, 14)
    assert level_cuts(9) == (2, 4, 7)
    assert level_cuts(4) == (1, 2, 3)  # la liga de cuatro de la fixture: uno por nivel


def test_points_ties_follow_the_order_of_pos_not_the_order_of_the_rows() -> None:
    table = _table(2024, 18, pts=[60, 58, 55, 50, 50, 49, 48, 47, 46, 45, 44, 43, 42, 41, 41, 30, 20, 10])  # 4.º y 5.º, 14.º y 15.º empatan en puntos
    shuffled = table.sample(frac=1, random_state=7)
    result = season_levels(shuffled).set_index("team_id")
    assert result.loc[104, "level"] == "Candidato" and result.loc[105, "level"] == "Competitivo"
    assert result.loc[114, "level"] == "Promedio" and result.loc[115, "level"] == "Descenso"
    assert result.loc[104, "final_pos"] == 4 and result.loc[105, "final_pos"] == 5


def test_only_the_final_cumulative_table_counts_when_it_exists() -> None:
    final = _table(2024, 18)
    apertura = _table(2024, 18, tournament="Apertura", round_number=17).assign(pos=lambda f: f["pos"].iloc[::-1].to_numpy())  # el Apertura al revés: no debe influir
    result = season_levels(pd.concat([apertura, final], ignore_index=True))
    assert len(result) == 18
    assert result.set_index("team_id").loc[101, "level"] == "Candidato"


def test_a_team_that_did_not_play_the_season_has_no_row() -> None:
    standings = pd.concat([_table(2022, 19, first_id=100), _table(2023, 18, first_id=200)], ignore_index=True)
    result = season_levels(standings)
    assert len(result) == 37
    assert result[result["team_id"] == 101]["season"].tolist() == [2022]
    assert result.duplicated(["season", "team_id"]).sum() == 0  # clave única (season, team_id)


def test_same_club_changes_level_between_seasons() -> None:
    first = _table(2022, 18)  # el 101 termina 1.º
    second = _table(2023, 18).assign(pos=lambda f: f["pos"].iloc[::-1].to_numpy())  # y al año siguiente, último
    result = season_levels(pd.concat([first, second], ignore_index=True)).set_index(["season", "team_id"])
    assert result.loc[(2022, 101), "level"] == "Candidato" and result.loc[(2023, 101), "level"] == "Descenso"


def test_a_season_without_final_cumulative_table_uses_the_current_table_and_says_partial() -> None:
    """Temporada en curso sin acumulada: se usa la última fecha del torneo más avanzado (Clausura antes que Apertura) y ``basis`` = «parcial»."""
    done = _table(2025, 18)
    apertura_r3 = _table(2026, 18, tournament="Apertura", round_number=3).assign(pos=lambda f: f["pos"].iloc[::-1].to_numpy())
    apertura_r5 = _table(2026, 18, tournament="Apertura", round_number=5)  # la más reciente: manda esta
    result = season_levels(pd.concat([done, apertura_r3, apertura_r5], ignore_index=True))
    current = result[result["season"] == 2026].set_index("team_id")
    assert set(current["basis"]) == {"parcial"} and current.loc[101, "level"] == "Candidato" and current.loc[118, "level"] == "Descenso"
    assert set(result.loc[result["season"] == 2025, "basis"]) == {"final"}
    clausura = _table(2026, 18, tournament="Clausura", round_number=1).assign(pos=lambda f: f["pos"].iloc[::-1].to_numpy())
    later = season_levels(pd.concat([apertura_r5, clausura], ignore_index=True)).set_index("team_id")
    assert later.loc[118, "level"] == "Candidato"  # con el Clausura empezado, manda su última fecha


def test_pending_matches_turn_a_cumulative_table_into_partial() -> None:
    """Con ``matches``: la acumulada de una temporada con partidos por jugar (sin marcador y no anulados ni cancelados) es «parcial»."""
    standings = pd.concat([_table(2025, 18), _table(2026, 18)], ignore_index=True)
    matches = pd.DataFrame(
        [
            {"season": 2025, "match_id": 1, "status": "annulled", "home_score": None, "away_score": None},  # anulado sin marcador: no deja nada pendiente
            {"season": 2025, "match_id": 2, "status": "canceled", "home_score": None, "away_score": None},
            {"season": 2025, "match_id": 3, "status": None, "home_score": 1, "away_score": 0},
            {"season": 2026, "match_id": 4, "status": "postponed", "home_score": None, "away_score": None},  # aplazado: aún se juega
        ]
    )
    result = season_levels(standings, matches)
    assert set(result.loc[result["season"] == 2025, "basis"]) == {"final"}
    assert set(result.loc[result["season"] == 2026, "basis"]) == {"parcial"}
    assert set(season_levels(standings)["basis"]) == {"final"}  # sin ``matches`` no se sabe: la acumulada cuenta como final


def test_empty_standings_give_an_empty_frame_with_the_columns() -> None:
    result = season_levels(pd.DataFrame(columns=["season", "tournament", "round_number", "team_id", "pos"]))
    assert result.empty and list(result.columns) == list(COLUMNS)


@pytest.mark.skipif(not (RELEASE / "standings.parquet").exists(), reason="sin el release real")
def test_real_data_universitario_changes_level_and_2024_reproduces_the_fixed_label() -> None:
    standings = pd.read_parquet(RELEASE / "standings.parquet")
    matches = pd.read_parquet(RELEASE / "matches.parquet")
    result = season_levels(standings, matches).set_index(["season", "team_id"])
    assert result.loc[(2022, UNIVERSITARIO), "final_pos"] == 5 and result.loc[(2022, UNIVERSITARIO), "level"] == "Competitivo"
    assert result.loc[(2023, UNIVERSITARIO), "final_pos"] == 2 and result.loc[(2023, UNIVERSITARIO), "level"] == "Candidato"
    teams = pd.read_parquet(RELEASE / "teams.parquet").set_index("team_id")["level"]
    in_2024 = result.loc[2024]
    assert (in_2024["level"] == in_2024.index.map(teams)).all()  # la etiqueta fija salió de la acumulada 2024: la regla la reproduce
