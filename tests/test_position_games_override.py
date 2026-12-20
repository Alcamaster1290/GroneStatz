"""Los partidos de cada posición de un jugador (`_position_games`) muestran lo JUGADO cuando una resolución cambió el resultado en mesa, con su `result_override`; sin cambio, lo guardado.

Se prueba con un release de mentira (solo `q` y `team`): lo que importa es qué marcador y qué `result_override` sale de la fila de `matches`.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest

from gronestats.api import queries

OVERRIDE_COLUMNS = ("field_home_score", "field_away_score", "official_home_score", "official_away_score")


class FakeRelease:
    """Responde la consulta de `matches` con las filas dadas y el nombre del rival."""

    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows = rows

    def q(self, sql: str, params: list[int] | None = None) -> pd.DataFrame:
        assert "field_home_score" in sql and "official_away_score" in sql, "la consulta debe traer las cuatro columnas del resultado oficial"
        return pd.DataFrame(self.rows)

    def team(self, team_id: int) -> dict[str, str]:
        return {"name": f"Club {team_id}"}


def _match(**extra: Any) -> dict[str, Any]:
    base = {"match_id": 1, "season": 2025, "tournament": "Clausura", "round_number": 18, "date": "2025-11-08", "status": "awarded", "home_id": 10, "away_id": 20, "home_score": 0.0, "away_score": 3.0}
    base.update(dict.fromkeys(OVERRIDE_COLUMNS, pd.NA))
    base.update(extra)
    return base


CHANGED = {"field_home_score": 1, "field_away_score": 0, "official_home_score": 0, "official_away_score": 3}


def _games(rows: list[dict[str, Any]], team_id: int) -> dict[str, Any]:
    games = queries._position_games(FakeRelease(rows), {"DC": [(1, team_id, 90.0, True)]})["DC"]
    assert len(games) == 1
    return games[0]


def test_el_local_de_un_partido_cambiado_en_mesa_muestra_lo_jugado_y_lleva_el_resultado_oficial() -> None:
    game = _games([_match(**CHANGED)], team_id=10)
    assert (game["goals_for"], game["goals_against"], game["home"]) == (1, 0, True)   # jugó y ganó 1-0 en cancha; la tabla cuenta el 0-3
    assert game["result_override"] == {"field": {"home": 1, "away": 0}, "official": {"home": 0, "away": 3}}


def test_el_visitante_ve_el_mismo_partido_desde_su_lado() -> None:
    game = _games([_match(**CHANGED)], team_id=20)
    assert (game["goals_for"], game["goals_against"], game["home"]) == (0, 1, False)   # perdió 0-1 en cancha
    assert game["result_override"] == {"field": {"home": 1, "away": 0}, "official": {"home": 0, "away": 3}}   # el partido, local primero: no se invierte


def test_sin_cambio_el_marcador_es_el_guardado_y_el_resultado_oficial_es_nulo() -> None:
    game = _games([_match(status="finished", home_score=2.0, away_score=1.0)], team_id=10)
    assert (game["goals_for"], game["goals_against"]) == (2, 1)
    assert game["result_override"] is None


def test_un_cambio_a_medias_no_se_muestra() -> None:
    game = _games([_match(field_home_score=1, field_away_score=0)], team_id=10)   # las otras dos nulas: no es un cambio válido
    assert (game["goals_for"], game["goals_against"]) == (0, 3) and game["result_override"] is None


@pytest.mark.parametrize("status", ["annulled"])
def test_un_partido_anulado_sigue_sin_marcador(status: str) -> None:
    game = _games([_match(status=status, home_score=1.0, away_score=0.0)], team_id=10)
    assert game["goals_for"] is None and game["goals_against"] is None
