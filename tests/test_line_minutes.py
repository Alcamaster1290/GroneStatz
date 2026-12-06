"""Pruebas del contraste por minutos en cancha de ``gronestats.analysis.lines`` (``analysis.line_minutes``): partidos sintéticos con minutos, goles, tarjetas y tiros conocidos.

El reloj es el de ``stretches.py``: de 0 a 91 (90 reglamentarios y medio minuto por cada descuento); un suceso del minuto m cuenta en [a, b) si a ≤ m < b.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from gronestats.analysis import line_minutes, lines

TEAM, RIVAL = 10, 20


def _match(match_id, *, season=2024, gf=0, ga=0, out=None, review=(), mids=(5, 6, 7), goals=(), cards=(), shots=(), subs=()):
    """Un partido del equipo 10 con sus titulares (centrales 1 y 2, laterales 3 y 4, medios ``mids``, delanteros 8 y 9).

    ``out``: {jugador: minuto efectivo de salida}; ``review``: jugadores sin minuto exacto; ``goals``: (minuto, descuento, equipo);
    ``cards``: (minuto, descuento, equipo, clase); ``shots``: (minuto, equipo, xg, situación); ``subs``: (minuto, descuento, sale) para aclarar descuentos."""
    out = out or {}
    rows = [(900, "G", 50.0)] + [(3, "D", 8.0), (4, "D", 92.0), (1, "D", 38.0), (2, "D", 62.0)] + [(p, "M", 50.0) for p in mids] + [(8, "F", 50.0), (9, "F", 50.0)]
    return {"season": season, "match_id": match_id, "gf": gf, "ga": ga, "rows": rows, "out": out, "review": set(review),
            "goals": goals, "cards": cards, "shots": shots, "subs": subs}


def _frames(matches):
    stints, pm, ap, lu, tm, inc, sh = [], [], [], [], [], [], []
    for m in matches:
        season, match_id = m["season"], m["match_id"]
        for pid, pos, y in m["rows"]:
            minute_out = m["out"].get(pid)
            minutes = 90 if minute_out is None else min(minute_out, 90)
            stints.append({"season": season, "match_id": match_id, "player_id": pid, "team_id": TEAM, "is_starter": True, "minute_in": 0,
                           "minute_out": minute_out, "minutes": minutes, "exit_reason": None if minute_out is None else "cambio",
                           "source": "sofascore", "review": pid in m["review"]})
            pm.append({"season": season, "match_id": match_id, "player_id": pid, "team_id": TEAM, "position": pos})
            ap.append({"season": season, "match_id": match_id, "player_id": pid, "team_id": TEAM, "average_x": 40.0, "average_y": y, "is_starter": True})
        lu.append({"season": season, "match_id": match_id, "side": "home", "team_id": TEAM, "formation": "4-3-3"})
        gf, ga = m["gf"], m["ga"]
        for team, a, b in ((TEAM, gf, ga), (RIVAL, ga, gf)):
            tm.append({"season": season, "match_id": match_id, "team_id": team, "opp_id": RIVAL if team == TEAM else TEAM, "administrative": False,
                       "gf": a, "ga": b, "points": 3 if a > b else 1 if a == b else 0, "win": a > b, "clean_sheet": b == 0, "xg": np.nan, "xga": np.nan})
        seq = 0
        for minute, added, team in m["goals"]:
            inc.append({"season": season, "match_id": match_id, "seq": seq, "type": "goal", "class": "regular", "minute": minute, "added_time": added,
                        "effective_minute": minute + (added or 0), "is_home": team == TEAM, "team_id": team, "player_id": 77, "player_in_id": None,
                        "player_out_id": None, "assist_id": None, "is_staff": False})
            seq += 1
        for minute, added, team, kind in m["cards"]:
            inc.append({"season": season, "match_id": match_id, "seq": seq, "type": "card", "class": kind, "minute": minute, "added_time": added,
                        "effective_minute": minute + (added or 0), "is_home": team == TEAM, "team_id": team, "player_id": 70 + seq, "player_in_id": None,
                        "player_out_id": None, "assist_id": None, "is_staff": False})
            seq += 1
        for minute, added, leaving in m["subs"]:
            inc.append({"season": season, "match_id": match_id, "seq": seq, "type": "substitution", "class": "regular", "minute": minute, "added_time": added,
                        "effective_minute": minute + (added or 0), "is_home": True, "team_id": TEAM, "player_id": None, "player_in_id": 600 + seq,
                        "player_out_id": leaving, "assist_id": None, "is_staff": False})
            seq += 1
        for i, (minute, team, xg, situation) in enumerate(m["shots"]):
            sh.append({"season": season, "match_id": match_id, "shot_id": match_id * 100 + i, "player_id": 77, "team_id": team, "is_home": team == TEAM,
                       "situation": situation, "minute": minute, "xg": xg, "is_goal": False})
    incidents = pd.DataFrame(inc, columns=["season", "match_id", "seq", "type", "class", "minute", "added_time", "effective_minute", "is_home", "team_id",
                                           "player_id", "player_in_id", "player_out_id", "assist_id", "is_staff"])
    for column in ("minute", "added_time", "effective_minute", "team_id", "player_id", "player_in_id", "player_out_id", "assist_id"):
        incidents[column] = incidents[column].astype("Int64")
    stints = pd.DataFrame(stints)
    stints["minute_out"] = stints["minute_out"].astype("Int64")
    return {
        "stints": stints, "player_match": pd.DataFrame(pm), "average_positions": pd.DataFrame(ap), "lineups": pd.DataFrame(lu), "team_match": pd.DataFrame(tm),
        "incidents": incidents,
        "shots": pd.DataFrame(sh, columns=["season", "match_id", "shot_id", "player_id", "team_id", "is_home", "situation", "minute", "xg", "is_goal"]),
    }


def _row(frames, line="centrales", ids="1,2", **kwargs):
    kwargs.setdefault("min_matches", 1)
    kwargs.setdefault("n_boot", 200)
    table = lines.rank_lines(**frames, line=line, season=2024, **kwargs)
    return table.set_index("player_ids").loc[ids]


def test_el_reloj_es_el_de_stretches():
    assert line_minutes.MATCH_END == 91.0
    assert line_minutes.EXACT_SOURCES == ("dechalaca", "sofascore")


def test_intervalo_juntos_con_un_cambio_a_los_60():
    # 1 y 2 juntos del 0 al 60 (sale el 2): el gol del rival a los 30 cuenta «con», el de los 70 «sin»
    frames = _frames([_match(1, gf=1, ga=2, out={2: 60}, goals=[(30, None, RIVAL), (70, None, RIVAL), (80, None, TEAM)])])
    row = _row(frames)
    assert row["minutes_together"] == pytest.approx(60.0)
    assert row["off_minutes"] == pytest.approx(31.0)  # 91 − 60
    assert row["on_ga"] == 1 and row["off_ga"] == 1
    assert row["on_gf"] == 0 and row["off_gf"] == 1
    assert row["on_ga90"] == pytest.approx(90 / 60)
    assert row["on_gd90"] == pytest.approx(-90 / 60) and row["off_gd90"] == pytest.approx(0.0)
    assert row["diff_gd90"] == pytest.approx(-1.5)


def test_un_suceso_justo_en_el_corte_es_del_tramo_siguiente():
    frames = _frames([_match(1, ga=1, out={2: 60}, goals=[(60, None, RIVAL)])])
    row = _row(frames)
    assert row["on_ga"] == 0 and row["off_ga"] == 1


def test_tarjetas_dentro_y_fuera_del_intervalo():
    frames = _frames([_match(1, out={2: 60}, cards=[(20, None, TEAM, "yellow"), (50, None, RIVAL, "red"), (65, None, TEAM, "yellowRed"), (75, None, RIVAL, "yellow")])])
    row = _row(frames)
    assert row["on_yellows_own"] == 1 and row["on_reds_own"] == 0
    assert row["on_yellows_rival"] == 0 and row["on_reds_rival"] == 1
    assert row["off_yellows_own"] == 0 and row["off_reds_own"] == 1  # la doble amarilla es roja
    assert row["off_yellows_rival"] == 1 and row["off_reds_rival"] == 0


def test_tiros_y_xg_por_intervalo_sin_tanda_de_penales():
    shots = [(10, TEAM, 0.5, "assisted"), (20, RIVAL, 0.2, "regular"), (75, RIVAL, 0.3, "corner"), (95, TEAM, 0.9, "shootout")]
    row = _row(_frames([_match(1, out={2: 60}, shots=shots)]))
    assert row["on_xgf"] == pytest.approx(0.5) and row["on_xga"] == pytest.approx(0.2)
    assert row["off_xgf"] == pytest.approx(0.0) and row["off_xga"] == pytest.approx(0.3)
    assert row["on_xgd90"] == pytest.approx(0.3 / 60 * 90)
    assert row["on_xg_minutes"] == pytest.approx(60.0)


def test_partido_sin_tiros_no_entra_en_el_xg():
    frames = _frames([_match(1, out={2: 60}, shots=[(10, TEAM, 0.5, "assisted")]), _match(2)])
    row = _row(frames)
    assert row["minutes_together"] == pytest.approx(60.0 + 91.0)
    assert row["on_xg_minutes"] == pytest.approx(60.0)  # el partido 2 no tiene tiros: no se inventa un xG de cero


def test_descuento_del_primer_tiempo_va_antes_del_cambio_del_entretiempo():
    # el 2 sale en el entretiempo (minuto efectivo 46); un gol a los 45'+2 (efectivo 47) fue ANTES del cambio: cuenta «con»
    frames = _frames([_match(1, ga=1, out={2: 46}, goals=[(45, 2, RIVAL)], subs=[(46, None, 2)])])
    row = _row(frames)
    assert row["minutes_together"] == pytest.approx(46.0)
    assert row["on_ga"] == 1


def test_cambio_en_el_descuento_corta_en_90_y_medio():
    # el 2 sale a los 90'+3 (efectivo 93): el reloj lo pone en 90,5; todo lo del descuento final queda después del corte
    frames = _frames([_match(1, ga=1, out={2: 93}, goals=[(90, 1, RIVAL)], subs=[(90, 3, 2)])])
    row = _row(frames)
    assert row["minutes_together"] == pytest.approx(90.5)
    assert row["on_ga"] == 0 and row["off_ga"] == 1


def test_jugador_sin_minuto_exacto_descarta_el_partido_de_la_unidad():
    frames = _frames([_match(1, ga=1, out={2: 60}, review=[2], goals=[(30, None, RIVAL)]), _match(2, ga=0)])
    row = _row(frames)
    assert row["matches"] == 2  # por partido completo sigue contando
    assert row["matches_minutes"] == 1 and row["matches_inexact"] == 1
    assert row["minutes_together"] == pytest.approx(91.0)
    assert row["on_ga"] == 0 and row["off_ga"] == 0  # el partido descartado no entra ni con ni sin


def test_el_off_es_el_complemento_exacto_y_los_partidos_sin_entran_enteros():
    together = [_match(i, out={2: 60}, goals=[(10, None, RIVAL), (70, None, TEAM)]) for i in (1, 2, 3)]
    without = [_match(10 + i, goals=[(5, None, TEAM), (88, None, RIVAL)]) for i in range(2)]
    for m in without:  # sin el 2: entra el 12 de central
        m["rows"] = [(12 if pid == 2 else pid, pos, y) for pid, pos, y in m["rows"]]
    row = _row(_frames(together + without))
    assert row["n_without"] == 2
    assert row["minutes_together"] + row["off_minutes"] == pytest.approx(91.0 * 5)
    assert row["on_ga"] == 3 and row["on_gf"] == 0
    assert row["off_gf"] == 3 + 2 and row["off_ga"] == 2


def test_cuarteto_por_minutos():
    mids = (5, 6, 7, 11)
    frames = _frames([_match(i, mids=mids, out={11: 70}, goals=[(75, None, RIVAL)]) for i in range(1, 4)])
    row = _row(frames, line="cuartetos", ids="5,6,7,11")
    assert row["matches"] == 3 and row["minutes_together"] == pytest.approx(210.0)
    assert row["on_ga"] == 0 and row["off_ga"] == 3


def test_contraste_por_minutos_reproducible_y_en_rango():
    matches = [_match(i, out={2: 50 + 5 * (i % 4)}, goals=[(20 + 7 * i % 60, None, RIVAL if i % 3 else TEAM)],
                      shots=[(15 + i, TEAM, 0.1 * (i % 5), "regular"), (60 + i, RIVAL, 0.15, "regular")]) for i in range(1, 13)]
    frames = _frames(matches)
    first = _row(frames, seed=3)
    again = _row(frames, seed=3)
    columns = ["diff_xgd90_low", "diff_xgd90_high", "diff_gd90_low", "diff_gd90_high", "p_better_min", "p_better_min_gd", "z_min"]
    assert first[columns].tolist() == again[columns].tolist()
    assert 0.0 <= first["p_better_min"] <= 1.0
    assert first["diff_xgd90_low"] <= first["diff_xgd90"] <= first["diff_xgd90_high"]


def test_p_better_min_cerca_de_1_si_con_la_dupla_el_xg_es_claramente_mejor():
    matches = [_match(i, out={2: 60}, shots=[(10, TEAM, 0.4 + 0.05 * (i % 3), "regular"), (70, RIVAL, 0.5 + 0.05 * (i % 2), "regular")]) for i in range(1, 11)]
    row = _row(_frames(matches))
    assert row["diff_xgd90"] > 0 and row["p_better_min"] > 0.99 and bool(row["distinguishable_min"]) is True


def test_minimo_de_minutos_juntos():
    assert line_minutes.MIN_MINUTES_TOGETHER == 400
    frames = _frames([_match(i, out={2: 60}) for i in range(1, 7)])  # 360 minutos juntos
    assert bool(_row(frames)["minutes_ok"]) is False
    assert bool(_row(frames, min_minutes=300)["minutes_ok"]) is True


def test_sin_incidentes_las_columnas_por_minutos_quedan_vacias():
    frames = _frames([_match(1, out={2: 60})])
    frames.pop("incidents")
    frames.pop("shots")
    row = _row(frames)
    assert np.isnan(row["minutes_together"]) and np.isnan(row["p_better_min"])
    for column in line_minutes.COLUMNS:
        assert column in row.index


def test_resumen_incluye_la_version_por_minutos():
    matches = [_match(i, out={2: 60}, shots=[(10, TEAM, 0.5, "regular"), (70, RIVAL, 0.5, "regular")]) for i in range(1, 11)]
    table, _ = lines.build_lines(**_frames(matches), n_boot=100, lines=("centrales",))
    summary = lines.line_summary(table)
    row = summary[(summary["season"] == 2024) & (summary["line"] == "centrales")].iloc[0]
    assert row["n_combos_min"] == 1 and row["n_favorable_min"] == 1
    assert row["mean_diff_xgd90"] == pytest.approx(table[table["season"] == 2024]["diff_xgd90"].iloc[0])
    for column in ("mean_diff_gd90", "share_favorable_min", "mean_z_min", "n_trend_favorable_min", "n_trend_unfavorable_min", "p_value_favorable_min"):
        assert column in summary.columns
