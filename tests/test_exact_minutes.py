"""Pruebas de los minutos juntos exactos (``gronestats/analysis/exact_minutes.py``) y de su comparación con la estimación de ``player_pairs``."""

from __future__ import annotations

import pandas as pd
import pytest

from gronestats.analysis.exact_minutes import compare_with_pairs, match_overlaps, season_pair_minutes


def row(player, starter, minute_in, minute_out, minutes, source="sofascore", review=False, match_id=1, team=10, season=2025):
    return {"season": season, "match_id": match_id, "team_id": team, "player_id": player, "is_starter": starter, "minute_in": minute_in, "minute_out": minute_out,
            "minutes": minutes, "source": source, "review": review}


def frame(rows):
    return pd.DataFrame(rows).astype({"minute_in": "Int64", "minute_out": "Int64", "minutes": "Int64", "is_starter": "boolean", "source": "string"})


def pair(out, a, b):
    key = (min(a, b), max(a, b))
    hit = out[(out["player_id"] == key[0]) & (out["mate_id"] == key[1])]
    return hit.iloc[0]


def test_titular_que_sale_y_titular_completo():
    out = match_overlaps(frame([row(1, True, 0, 60, 60), row(2, True, 0, None, 94), row(3, False, 60, None, 34)]))
    assert pair(out, 1, 2)["exact_minutes"] == pytest.approx(60)
    assert pair(out, 1, 3)["exact_minutes"] == pytest.approx(0)
    assert pair(out, 2, 3)["exact_minutes"] == pytest.approx(34)  # el partido termina en 94 (lo que más jugó alguien)
    assert pair(out, 1, 2)["exact"]


def test_suplente_que_entra_y_sale():
    # SofaScore no lo sabe: la estimación pone al suplente de (94 − 20) al final; el minuto exacto dice que jugó de 30 a 50
    out = match_overlaps(frame([row(1, True, 0, None, 94), row(2, False, 30, 50, 20), row(3, True, 0, 30, 30)]))
    hit = pair(out, 1, 2)
    assert hit["exact_minutes"] == pytest.approx(20) and hit["estimated_minutes"] == pytest.approx(20)
    other = pair(out, 2, 3)
    assert other["exact_minutes"] == pytest.approx(0)
    assert other["estimated_minutes"] == pytest.approx(0)
    late = pair(out, 1, 3)
    assert late["exact_minutes"] == pytest.approx(30)


def test_la_estimacion_falla_con_el_suplente_que_sale():
    out = match_overlaps(frame([row(1, True, 0, 60, 60), row(2, False, 30, 50, 20), row(3, True, 0, None, 94)]))
    hit = pair(out, 1, 2)
    assert hit["exact_minutes"] == pytest.approx(20)  # 30-50 dentro de 0-60
    assert hit["estimated_minutes"] == pytest.approx(0)  # la estimación lo pone de 74 a 94, cuando 1 ya no estaba


def test_fila_no_exacta_usa_la_estimacion():
    out = match_overlaps(frame([row(1, True, 0, 60, 60), row(2, False, 30, 50, 20, source="estimado")]))
    hit = pair(out, 1, 2)
    assert not hit["exact"]
    assert hit["minutes"] == pytest.approx(hit["estimated_minutes"])
    reviewed = match_overlaps(frame([row(1, True, 0, 60, 60), row(2, False, 30, 50, 20, review=True)]))
    assert not pair(reviewed, 1, 2)["exact"]


def test_suma_por_temporada_y_comparacion():
    rows = [row(1, True, 0, 60, 60, match_id=1), row(2, False, 30, 50, 20, match_id=1), row(3, True, 0, None, 94, match_id=1),
            row(1, True, 0, None, 90, match_id=2), row(2, True, 0, None, 90, match_id=2)]
    season = season_pair_minutes(frame(rows))
    hit = pair(season, 1, 2)
    assert hit["minutes"] == pytest.approx(20 + 90) and hit["estimated_minutes"] == pytest.approx(0 + 90)
    assert hit["matches"] == 2 and hit["exact_matches"] == 2
    pairs = pd.DataFrame([
        {"season": 2025, "player_id": 1, "mate_id": 2, "team_id": 10, "minutes_together": 90.0},
        {"season": 2025, "player_id": 2, "mate_id": 1, "team_id": 10, "minutes_together": 90.0},  # la otra dirección no cuenta dos veces
        {"season": 2025, "player_id": 1, "mate_id": 3, "team_id": 10, "minutes_together": 55.0},
        {"season": 0, "player_id": 1, "mate_id": 2, "team_id": 10, "minutes_together": 999.0},  # carrera: fuera
    ])
    result = compare_with_pairs(pairs, season)
    assert result["parejas"] == 2
    assert result["media_diferencia_abs"] == pytest.approx((20 + 5) / 2)  # 1-2: 110 vs 90; 1-3: 60 vs 55
    assert result["pct_mas_de_10"] == pytest.approx(50.0)
