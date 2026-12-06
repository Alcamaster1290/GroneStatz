"""Pruebas de ``gronestats.analysis.lines``: mejores duplas de centrales, tríos de medios y duplas de delanteros, con partidos sintéticos de resultado conocido."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from gronestats.analysis import lines
from gronestats.analysis.teammates import SHRINK

KEEPER = 900


def _lineup(centrals=(1, 2), laterals=(3, 4), mids=(5, 6, 7), fwds=(8, 9), minutes=None, ys=None, offset=0):
    """Titulares como ``(player_id, posición, average_y, minutos)``: laterales pegados a la banda (y 8 y 92), centrales cerca del centro (y 38 y 62)."""
    minutes = minutes or {}
    ys = ys or {}
    rows = [(KEEPER + offset, "G", 50.0, 90)]
    for pid, y in zip(laterals, (8.0, 92.0)):
        rows.append((pid, "D", ys.get(pid, y), minutes.get(pid, 90)))
    for pid, y in zip(centrals, (38.0, 62.0)):
        rows.append((pid, "D", ys.get(pid, y), minutes.get(pid, 90)))
    for pid in mids:
        rows.append((pid, "M", ys.get(pid, 50.0), minutes.get(pid, 90)))
    for pid in fwds:
        rows.append((pid, "F", ys.get(pid, 50.0), minutes.get(pid, 90)))
    return rows


def _frames(matches):
    """``matches``: dicts con season, match_id, team_id, formation, gf, ga, starters (de ``_lineup``) y opcionales xg, xga, administrative."""
    stints, pm, ap, lu, tm = [], [], [], [], []
    for m in matches:
        season, match_id, team_id = m["season"], m["match_id"], m["team_id"]
        for pid, pos, y, mins in m.get("starters", []):
            stints.append({"season": season, "match_id": match_id, "player_id": pid, "team_id": team_id, "is_starter": True, "minute_in": 0, "minutes": mins})
            pm.append({"season": season, "match_id": match_id, "player_id": pid, "team_id": team_id, "position": pos})
            ap.append({"season": season, "match_id": match_id, "player_id": pid, "team_id": team_id, "average_x": 40.0, "average_y": y, "is_starter": True})
        if m.get("starters"):
            lu.append({"season": season, "match_id": match_id, "side": "home", "team_id": team_id, "formation": m.get("formation", "4-3-3")})
        gf, ga = m["gf"], m["ga"]
        tm.append({
            "season": season, "match_id": match_id, "team_id": team_id, "date": pd.Timestamp(season, 1, 1) + pd.Timedelta(days=match_id % 300),
            "administrative": m.get("administrative", False), "gf": gf, "ga": ga, "points": 3 if gf > ga else 1 if gf == ga else 0,
            "win": gf > ga, "clean_sheet": ga == 0, "xg": m.get("xg", np.nan), "xga": m.get("xga", np.nan),
        })
    return {
        "stints": pd.DataFrame(stints), "player_match": pd.DataFrame(pm), "average_positions": pd.DataFrame(ap),
        "lineups": pd.DataFrame(lu), "team_match": pd.DataFrame(tm),
    }


def _series(team_id, season, first_id, goals_against, **lineup):
    """Un partido por cada valor de ``goals_against`` con la misma alineación (4-3-3, gana 2-x)."""
    return [
        {"season": season, "match_id": first_id + i, "team_id": team_id, "formation": "4-3-3", "gf": 2, "ga": ga, "starters": _lineup(**lineup)}
        for i, ga in enumerate(goals_against)
    ]


def _coverage(coverage, line, reason, season=lines.CAREER):
    rows = coverage[(coverage["line"] == line) & (coverage["season"] == season) & (coverage["reason"] == reason)]
    return int(rows["team_matches"].sum())


# --- reconocimiento de cada línea -----------------------------------------------------------------


def test_centrales_son_los_dos_defensas_mas_cercanos_al_centro_y_no_los_laterales():
    frames = _frames([{"season": 2024, "match_id": 1, "team_id": 10, "formation": "4-4-2", "gf": 1, "ga": 0, "starters": _lineup(centrals=(21, 22), laterals=(23, 24))}])
    units, _ = lines.line_units(**frames, line="centrales")
    assert units["player_ids"].tolist() == ["21,22"]


def test_centrales_con_lateral_cerrado_elige_por_average_y():
    # el que la prueba llama «lateral» 23 juega por dentro (y 45) y el «central» 22 se va a la banda (y 8): manda la posición media
    frames = _frames([{"season": 2024, "match_id": 1, "team_id": 10, "formation": "4-2-3-1", "gf": 1, "ga": 0,
                       "starters": _lineup(centrals=(21, 22), laterals=(23, 24), ys={23: 45.0, 22: 8.0})}])
    units, _ = lines.line_units(**frames, line="centrales")
    assert units["player_ids"].tolist() == ["21,23"]


def test_centrales_con_la_linea_corrida_a_una_banda_son_los_dos_del_medio():
    # toda la línea de 4 corrida a la derecha: el lateral 3 (y 20) queda más cerca de 50 que el central 2 (y 81), pero los centrales son los dos del medio
    frames = _frames([{"season": 2024, "match_id": 1, "team_id": 10, "formation": "4-2-3-1", "gf": 1, "ga": 0,
                       "starters": _lineup(centrals=(1, 2), laterals=(3, 4), ys={3: 20.0, 1: 41.0, 2: 81.0, 4: 95.0})}])
    units, _ = lines.line_units(**frames, line="centrales")
    assert units["player_ids"].tolist() == ["1,2"]


def test_centrales_con_tres_defensas_son_los_dos_mas_cercanos_al_centro():
    frames = _frames([{"season": 2024, "match_id": 1, "team_id": 10, "formation": "4-3-3", "gf": 1, "ga": 0,
                       "starters": _lineup(centrals=(1, 2), laterals=(3,), ys={3: 15.0, 1: 45.0, 2: 70.0})}])
    units, _ = lines.line_units(**frames, line="centrales")
    assert units["player_ids"].tolist() == ["1,2"]


def test_defensa_de_3_y_de_5_quedan_fuera_y_se_cuentan():
    frames = _frames([
        {"season": 2024, "match_id": 1, "team_id": 10, "formation": "3-5-2", "gf": 1, "ga": 0, "starters": _lineup()},
        {"season": 2024, "match_id": 2, "team_id": 10, "formation": "5-3-2", "gf": 1, "ga": 0, "starters": _lineup()},
        {"season": 2024, "match_id": 3, "team_id": 10, "formation": "4-3-3", "gf": 1, "ga": 0, "starters": _lineup()},
    ])
    units, coverage = lines.line_units(**frames, line="centrales")
    assert units["match_id"].tolist() == [3]
    assert _coverage(coverage, "centrales", "defensa de 3", season=2024) == 1
    assert _coverage(coverage, "centrales", "defensa de 5", season=2024) == 1
    assert _coverage(coverage, "centrales", "entra", season=2024) == 1
    assert _coverage(coverage, "centrales", "defensa de 3") == 1  # la carrera suma las temporadas


def test_centrales_sin_average_y_quedan_fuera_y_se_cuentan():
    frames = _frames([{"season": 2024, "match_id": 1, "team_id": 10, "formation": "4-3-3", "gf": 1, "ga": 0, "starters": _lineup()}])
    frames["average_positions"].loc[frames["average_positions"]["player_id"] == 3, "average_y"] = np.nan
    units, coverage = lines.line_units(**frames, line="centrales")
    assert units.empty
    assert _coverage(coverage, "centrales", "sin average_y", season=2024) == 1


def test_bloque_de_3_medios_da_tres_duplas_y_un_trio():
    frames = _frames([{"season": 2024, "match_id": 1, "team_id": 10, "gf": 1, "ga": 0, "starters": _lineup(mids=(7, 5, 6))}])
    pairs, coverage = lines.line_units(**frames, line="medios")
    assert sorted(pairs["player_ids"]) == ["5,6", "5,7", "6,7"]
    assert (pairs["match_id"] == 1).all()
    assert _coverage(coverage, "medios", "entra", season=2024) == 1  # la cobertura cuenta equipos-partido, no unidades
    trios, coverage = lines.line_units(**frames, line="trios")
    assert trios["player_ids"].tolist() == ["5,6,7"]
    assert _coverage(coverage, "trios", "entra", season=2024) == 1


def test_bloque_de_4_medios_da_seis_duplas_y_cuatro_trios():
    frames = _frames([{"season": 2024, "match_id": 1, "team_id": 10, "gf": 1, "ga": 0, "starters": _lineup(mids=(11, 5, 6, 7))}])
    pairs, _ = lines.line_units(**frames, line="medios")
    assert len(pairs) == 6
    assert set(pairs["player_ids"]) == {"5,6", "5,7", "5,11", "6,7", "6,11", "7,11"}  # ids ordenados de menor a mayor como números
    trios, _ = lines.line_units(**frames, line="trios")
    assert set(trios["player_ids"]) == {"5,6,7", "5,6,11", "5,7,11", "6,7,11"}


def test_medios_fuera_con_menos_de_3_o_con_5_o_mas():
    frames = _frames([
        {"season": 2024, "match_id": 1, "team_id": 10, "gf": 1, "ga": 0, "starters": _lineup(mids=(5, 6))},
        {"season": 2024, "match_id": 2, "team_id": 10, "gf": 1, "ga": 0, "starters": _lineup(mids=(5, 6, 7, 11, 12))},
        {"season": 2024, "match_id": 3, "team_id": 10, "gf": 1, "ga": 0, "starters": _lineup(mids=(5, 6, 7))},
    ])
    for line in ("medios", "trios"):
        units, coverage = lines.line_units(**frames, line=line)
        assert set(units["match_id"]) == {3}
        assert _coverage(coverage, line, "menos de 3 mediocampistas titulares", season=2024) == 1
        assert _coverage(coverage, line, "5 o más mediocampistas titulares", season=2024) == 1
        assert _coverage(coverage, line, "entra", season=2024) == 1


def test_medio_con_menos_de_45_minutos_solo_saca_sus_unidades():
    frames = _frames([{"season": 2024, "match_id": 1, "team_id": 10, "gf": 1, "ga": 0, "starters": _lineup(mids=(5, 6, 7), minutes={6: 30})}])
    pairs, coverage = lines.line_units(**frames, line="medios")
    assert pairs["player_ids"].tolist() == ["5,7"]  # la dupla de los que siguieron cuenta; las del que salió antes no
    assert _coverage(coverage, "medios", "entra", season=2024) == 1
    trios, coverage = lines.line_units(**frames, line="trios")
    assert trios.empty
    assert _coverage(coverage, "trios", "integrante con menos de 45 min", season=2024) == 1


def test_cuarteto_solo_con_exactamente_cuatro_medios():
    frames = _frames([
        {"season": 2024, "match_id": 1, "team_id": 10, "gf": 1, "ga": 0, "starters": _lineup(mids=(11, 5, 6, 7))},
        {"season": 2024, "match_id": 2, "team_id": 10, "gf": 1, "ga": 0, "starters": _lineup(mids=(5, 6, 7))},
        {"season": 2024, "match_id": 3, "team_id": 10, "gf": 1, "ga": 0, "starters": _lineup(mids=(5, 6, 7, 11, 12))},
        {"season": 2024, "match_id": 4, "team_id": 10, "gf": 1, "ga": 0, "starters": _lineup(mids=(5, 6, 7, 11), minutes={11: 40})},
    ])
    units, coverage = lines.line_units(**frames, line="cuartetos")
    assert units["player_ids"].tolist() == ["5,6,7,11"]
    assert units["match_id"].tolist() == [1]
    assert _coverage(coverage, "cuartetos", "menos de 4 mediocampistas titulares", season=2024) == 1
    assert _coverage(coverage, "cuartetos", "5 o más mediocampistas titulares", season=2024) == 1
    assert _coverage(coverage, "cuartetos", "integrante con menos de 45 min", season=2024) == 1


def test_contraste_de_una_dupla_de_medios():
    # 5 y 6 juntos en un bloque de 3 diez veces (ganan); sin el 6 seis veces (pierden); juntos pero con 5 medios una vez (ni con ni sin)
    together = [{"season": 2024, "match_id": i, "team_id": 10, "gf": 2, "ga": 0, "starters": _lineup(mids=(5, 6, 7))} for i in range(1, 11)]
    without = [{"season": 2024, "match_id": 50 + i, "team_id": 10, "gf": 0, "ga": 1, "starters": _lineup(mids=(5, 7, 12))} for i in range(6)]
    excluded = [{"season": 2024, "match_id": 90, "team_id": 10, "gf": 0, "ga": 5, "starters": _lineup(mids=(5, 6, 7, 11, 12))}]
    table = lines.rank_lines(**_frames(together + without + excluded), line="medios", season=2024, n_boot=300)
    row = table.set_index("player_ids").loc["5,6"]
    assert row["matches"] == 10 and row["n_without"] == 6
    assert row["points_pg"] == pytest.approx(3.0) and row["without_value"] == pytest.approx(0.0)
    assert row["diff"] == pytest.approx(3.0)
    assert row["p_better"] == pytest.approx(1.0)


def test_dupla_de_delanteros_solo_con_exactamente_dos_delanteros():
    frames = _frames([
        {"season": 2024, "match_id": 1, "team_id": 10, "gf": 1, "ga": 0, "starters": _lineup(fwds=(9, 8))},
        {"season": 2024, "match_id": 2, "team_id": 10, "gf": 1, "ga": 0, "starters": _lineup(fwds=(8, 9, 12))},
    ])
    units, coverage = lines.line_units(**frames, line="delanteros")
    assert units["player_ids"].tolist() == ["8,9"]
    assert _coverage(coverage, "delanteros", "no exactamente 2 delanteros", season=2024) == 1


def test_integrante_con_menos_de_45_minutos_no_cuenta_el_partido():
    frames = _frames([
        {"season": 2024, "match_id": 1, "team_id": 10, "gf": 1, "ga": 0, "starters": _lineup(minutes={1: 44})},
        {"season": 2024, "match_id": 2, "team_id": 10, "gf": 1, "ga": 0, "starters": _lineup(minutes={1: 45})},
    ])
    units, coverage = lines.line_units(**frames, line="centrales")
    assert units["match_id"].tolist() == [2]
    assert _coverage(coverage, "centrales", "integrante con menos de 45 min", season=2024) == 1
    assert lines.MIN_MINUTES == 45


def test_partido_administrativo_no_entra():
    frames = _frames([{"season": 2024, "match_id": 1, "team_id": 10, "gf": 3, "ga": 0, "administrative": True, "starters": _lineup()}])
    units, coverage = lines.line_units(**frames, line="centrales")
    assert units.empty
    assert _coverage(coverage, "centrales", "administrativo", season=2024) == 1


# --- ranking ---------------------------------------------------------------------------------------


def test_minimos_por_linea():
    assert lines.MIN_MATCHES == {"centrales": 8, "medios": 8, "trios": 8, "cuartetos": 5, "delanteros": 8}  # Alvaro (2026-12-05): desde 8 partidos ya se nota una tendencia; la fiabilidad la dicen el IC y la etiqueta «corta», no el mínimo
    frames = _frames(_series(10, 2024, 1, [1] * 7) + _series(20, 2024, 100, [1] * 8, centrals=(31, 32), offset=1))
    table = lines.rank_lines(**frames, line="centrales", season=None, n_boot=50)
    assert table["player_ids"].tolist() == ["31,32"]
    assert table["matches"].tolist() == [8]
    assert lines.rank_lines(**frames, line="centrales", season=None, min_matches=7, n_boot=50)["matches"].sort_values().tolist() == [7, 8]


def test_centrales_ordenan_por_menos_goles_recibidos_y_empates_comparten_puesto():
    frames = _frames(
        _series(10, 2024, 1, [2, 1] * 5)  # 1,5 por partido
        + _series(20, 2024, 100, [0, 1] * 5, centrals=(31, 32), offset=1)  # 0,5
        + _series(30, 2024, 200, [1, 0] * 5, centrals=(41, 42), offset=2)  # 0,5 (empate exacto)
    )
    table = lines.rank_lines(**frames, line="centrales", season=2024, min_matches=10, n_boot=50)
    assert table["metric"].unique().tolist() == ["ga_pg"]
    by = table.set_index("player_ids")
    assert by.loc["31,32", "ga_pg"] == pytest.approx(0.5)
    assert by.loc["31,32", "rank"] == 1 and by.loc["41,42", "rank"] == 1
    assert by.loc["1,2", "rank"] == 3
    assert table["rank"].tolist() == sorted(table["rank"].tolist())


def test_medios_y_delanteros_ordenan_de_mayor_a_menor():
    good = [{"season": 2024, "match_id": i, "team_id": 10, "gf": 3, "ga": 0, "starters": _lineup()} for i in range(1, 21)]
    bad = [{"season": 2024, "match_id": 100 + i, "team_id": 20, "gf": 0, "ga": 1, "starters": _lineup(mids=(51, 52, 53), fwds=(61, 62), centrals=(31, 32), offset=1)} for i in range(20)]
    frames = _frames(good + bad)
    mids = lines.rank_lines(**frames, line="medios", season=2024, n_boot=50)
    assert mids["metric"].unique().tolist() == ["points_pg"]
    assert mids["player_ids"].tolist()[:3] == ["5,6", "5,7", "6,7"] and mids["player_ids"].tolist()[3:] == ["51,52", "51,53", "52,53"]
    trios = lines.rank_lines(**frames, line="trios", season=2024, n_boot=50)
    assert trios["metric"].unique().tolist() == ["points_pg"]
    assert trios["player_ids"].tolist() == ["5,6,7", "51,52,53"]
    fwds = lines.rank_lines(**frames, line="delanteros", season=2024, n_boot=50)
    assert fwds["metric"].unique().tolist() == ["gf_pg"]
    assert fwds["player_ids"].tolist() == ["8,9", "61,62"]
    assert fwds.iloc[0]["gf_pg"] == pytest.approx(3.0)


def test_metricas_de_contexto():
    matches = [
        {"season": 2024, "match_id": 1, "team_id": 10, "gf": 2, "ga": 0, "xg": 1.0, "xga": 0.5, "starters": _lineup()},
        {"season": 2024, "match_id": 2, "team_id": 10, "gf": 1, "ga": 1, "xg": 3.0, "xga": 1.5, "starters": _lineup()},
        {"season": 2024, "match_id": 3, "team_id": 10, "gf": 0, "ga": 2, "starters": _lineup()},  # sin xG: no se inventa un cero
    ]
    row = lines.rank_lines(**_frames(matches), line="centrales", season=2024, min_matches=1, n_boot=50).iloc[0]
    assert row["matches"] == 3
    assert row["ga_pg"] == pytest.approx(1.0) and row["gf_pg"] == pytest.approx(1.0) and row["gd_pg"] == pytest.approx(0.0)
    assert row["points_pg"] == pytest.approx(4 / 3)
    assert row["win_share"] == pytest.approx(1 / 3) and row["clean_sheet_share"] == pytest.approx(1 / 3)
    assert row["xg_pg"] == pytest.approx(2.0) and row["xga_pg"] == pytest.approx(1.0) and row["xg_matches"] == 2


def test_contraste_con_y_sin_la_combinacion():
    together = _series(10, 2024, 1, [0, 1] * 5)  # 0,5 con la dupla 1-2
    without = _series(10, 2024, 50, [2, 3] * 3, centrals=(1, 5))  # 2,5 sin ella (falta el 2)
    excluded = [{"season": 2024, "match_id": 90, "team_id": 10, "formation": "3-5-2", "gf": 0, "ga": 9, "starters": _lineup()}]  # empezaron juntos con 3 atrás: ni con ni sin
    row = lines.rank_lines(**_frames(together + without + excluded), line="centrales", season=2024, min_matches=10, n_boot=500).set_index("player_ids").loc["1,2"]
    assert row["n_without"] == 6
    assert row["without_value"] == pytest.approx(2.5) and row["without_ga_pg"] == pytest.approx(2.5)
    assert row["diff"] == pytest.approx(-2.0)
    assert row["diff_high"] < 0 and bool(row["distinguishable"]) is True


def test_sin_diferencia_con_el_equipo_no_es_distinguible():
    together = _series(10, 2024, 1, [0, 2] * 5)
    without = _series(10, 2024, 50, [2, 0] * 5, centrals=(1, 5))
    row = lines.rank_lines(**_frames(together + without), line="centrales", season=2024, min_matches=10, n_boot=500).set_index("player_ids").loc["1,2"]
    assert row["diff"] == pytest.approx(0.0)
    assert row["diff_low"] < 0 < row["diff_high"]
    assert bool(row["distinguishable"]) is False


def test_encogimiento_favorece_la_muestra_grande():
    small = _series(10, 2024, 1, [0, 1] * 15)  # 30 partidos, 0,50
    big = _series(20, 2024, 1000, [0] * 45 + [1] * 55, centrals=(31, 32), offset=1)  # 100 partidos, 0,55
    filler = [{"season": 2024, "match_id": 5000 + i, "team_id": 30, "gf": 0, "ga": 3} for i in range(200)]  # resto de la liga, sin alineación
    frames = _frames(small + big + filler)
    table = lines.rank_lines(**frames, line="centrales", season=2024, n_boot=50).set_index("player_ids")
    league = frames["team_match"]["ga"].mean()
    for ids, n, value in (("1,2", 30, 0.5), ("31,32", 100, 0.55)):
        assert table.loc[ids, "league_mean"] == pytest.approx(league)
        assert table.loc[ids, "shrunk"] == pytest.approx(league + n / (n + SHRINK) * (value - league))
    assert table.loc["31,32", "rank"] == 1 and table.loc["1,2", "rank"] == 2


def test_intervalo_reproducible_por_semilla():
    frames = _frames(_series(10, 2024, 1, [0, 1, 3, 2, 0, 1, 4, 0, 1, 2]))
    first = lines.rank_lines(**frames, line="centrales", season=2024, min_matches=5, n_boot=300, seed=7)
    again = lines.rank_lines(**frames, line="centrales", season=2024, min_matches=5, n_boot=300, seed=7)
    other = lines.rank_lines(**frames, line="centrales", season=2024, min_matches=5, n_boot=300, seed=8)
    assert first[["ci_low", "ci_high"]].equals(again[["ci_low", "ci_high"]])
    assert not first[["ci_low", "ci_high"]].equals(other[["ci_low", "ci_high"]])
    assert first.iloc[0]["ci_low"] <= first.iloc[0]["ga_pg"] <= first.iloc[0]["ci_high"]


def test_muestra_corta_o_suficiente():
    assert lines.SHORT_SAMPLE == 15
    frames = _frames(_series(10, 2024, 1, [1] * 14) + _series(20, 2024, 100, [1] * 15, centrals=(31, 32), offset=1))
    by = lines.rank_lines(**frames, line="centrales", season=2024, n_boot=50).set_index("player_ids")
    assert by.loc["1,2", "sample"] == "corta"  # menos de 15 partidos
    assert by.loc["31,32", "sample"] == "suficiente"


def test_la_etiqueta_de_muestra_no_depende_del_minimo():
    """Con un mínimo de 8, una dupla de 20 partidos NO es «corta» (antes lo era por ser menos de 1,5 veces un mínimo de 20)."""
    frames = _frames(_series(10, 2024, 1, [1] * 20))
    assert lines.rank_lines(**frames, line="centrales", season=2024, min_matches=8, n_boot=50)["sample"].tolist() == ["suficiente"]
    assert lines.rank_lines(**frames, line="centrales", season=2024, min_matches=30, n_boot=50).empty


def test_carrera_suma_temporadas_del_mismo_equipo():
    frames = _frames(_series(10, 2023, 1, [1] * 12) + _series(10, 2024, 100, [0] * 8))
    career = lines.rank_lines(**frames, line="centrales", season=0, min_matches=10, n_boot=50)
    assert career["season"].tolist() == [lines.CAREER]
    assert career.iloc[0]["matches"] == 20 and career.iloc[0]["ga_pg"] == pytest.approx(0.6)
    assert lines.rank_lines(**frames, line="centrales", season=None, min_matches=10, n_boot=50)["matches"].tolist() == [20]
    assert lines.rank_lines(**frames, line="centrales", season=2023, min_matches=10, n_boot=50)["matches"].tolist() == [12]
    assert lines.rank_lines(**frames, line="centrales", season=2024, min_matches=10, n_boot=50).empty


def test_jugadores_que_cambian_de_club_no_unen_sus_partidos():
    # 1 y 2 juegan juntos en el 10 en 2023 y juntos en el 20 en 2024: dos filas de carrera, una por club
    frames = _frames(_series(10, 2023, 1, [1] * 6) + _series(20, 2024, 100, [0] * 7, offset=1))
    career = lines.rank_lines(**frames, line="centrales", season=0, min_matches=1, n_boot=50)
    assert sorted(zip(career["team_id"], career["matches"])) == [(10, 6), (20, 7)]
    assert (career["player_ids"] == "1,2").all()


def test_build_lines_columnas_estables_y_cobertura():
    frames = _frames(_series(10, 2023, 1, [1] * 20) + _series(10, 2024, 100, [0, 1] * 8))
    table, coverage = lines.build_lines(**frames, min_matches={line: 10 for line in lines.LINES}, n_boot=50, lines=lines.LINES)
    assert list(table.columns) == lines.COLUMNS
    assert set(table["line"]) == {"centrales", "medios", "trios", "delanteros"}  # sin cuartetos: la alineación tiene 3 medios
    assert set(table["season"]) == {2023, 2024, lines.CAREER}
    career = table[(table["season"] == lines.CAREER) & (table["line"] == "centrales")]
    assert career["matches"].tolist() == [36]
    assert list(coverage.columns) == ["season", "line", "reason", "team_matches"]
    assert _coverage(coverage, "medios", "entra") == 36
    # ninguna fila por debajo del mínimo y la suma de PJ no supera los partidos del equipo
    assert (table["matches"] >= 10).all()
    assert table.groupby(["season", "line", "team_id"])["matches"].max().max() <= 36


def test_lineas_publicadas_incluyen_el_mediocampo():
    assert lines.LINES == ("centrales", "medios", "trios", "cuartetos", "delanteros")
    assert lines.PUBLISHED_LINES == lines.LINES
    assert {line: lines.METRIC[line][0] for line in lines.LINES} == {
        "centrales": "ga_pg", "medios": "points_pg", "trios": "points_pg", "cuartetos": "points_pg", "delanteros": "gf_pg"}
    frames = _frames(_series(10, 2024, 1, [1] * 20, centrals=(1, 2)))
    table, coverage = lines.build_lines(**frames, n_boot=50)
    assert set(coverage["line"]) == set(lines.LINES)
    assert {"medios", "trios"} <= set(table["line"])


def test_el_intervalo_de_centrales_y_delanteros_no_cambia_al_agregar_lineas():
    # la semilla de cada combinación usa un índice fijo por línea, no la posición en ``LINES``: agregar medios, tríos y cuartetos no mueve los IC publicados
    assert lines.LINE_SEED["centrales"] == 0 and lines.LINE_SEED["delanteros"] == 2


# --- evidencia graduada: p_better y z -------------------------------------------------------------


def _contrast(with_ga, without_ga, n_boot=500, seed=1):
    together = _series(10, 2024, 1, with_ga)
    without = _series(10, 2024, 500, without_ga, centrals=(1, 5))
    return lines.rank_lines(**_frames(together + without), line="centrales", season=2024, min_matches=1, n_boot=n_boot, seed=seed).set_index("player_ids").loc["1,2"]


def test_p_better_cerca_de_1_si_es_claramente_mejor_y_de_0_si_es_claramente_peor():
    better = _contrast([0, 1] * 5, [2, 3] * 3)  # centrales: recibir menos es mejor
    worse = _contrast([2, 3] * 5, [0, 1] * 3)
    assert better["p_better"] > 0.99
    assert worse["p_better"] < 0.01


def test_p_better_para_medios_y_delanteros_es_diff_positiva():
    good = [{"season": 2024, "match_id": i, "team_id": 10, "gf": 3, "ga": 0, "starters": _lineup()} for i in range(1, 11)]
    bad = [{"season": 2024, "match_id": 100 + i, "team_id": 10, "gf": 0, "ga": 0, "starters": _lineup(mids=(5, 6, 13), fwds=(8, 14))} for i in range(6)]
    frames = _frames(good + bad)
    fwd = lines.rank_lines(**frames, line="delanteros", season=2024, n_boot=300).set_index("player_ids").loc["8,9"]
    assert fwd["diff"] == pytest.approx(3.0) and fwd["p_better"] > 0.99
    trio = lines.rank_lines(**frames, line="trios", season=2024, n_boot=300).set_index("player_ids").loc["5,6,7"]
    assert trio["diff"] == pytest.approx(2.0) and trio["p_better"] > 0.99


def test_p_better_sin_diferencia_queda_en_el_medio_y_en_rango():
    row = _contrast([0, 2] * 5, [2, 0] * 5, n_boot=2000)
    assert 0.0 <= row["p_better"] <= 1.0
    assert 0.3 < row["p_better"] < 0.7


def test_p_better_reproducible():
    first = _contrast([0, 1, 3, 2, 0], [1, 2, 0, 3], seed=7)
    again = _contrast([0, 1, 3, 2, 0], [1, 2, 0, 3], seed=7)
    assert first["p_better"] == again["p_better"]


def test_p_better_y_z_nulos_sin_partidos_sin_la_combinacion():
    row = lines.rank_lines(**_frames(_series(10, 2024, 1, [0, 1] * 5)), line="centrales", season=2024, min_matches=1, n_boot=50).iloc[0]
    assert row["n_without"] == 0
    assert np.isnan(row["p_better"]) and np.isnan(row["z"])


def test_z_de_welch_con_menos_sin():
    with_ga, without_ga = [0, 1] * 5, [2, 3] * 3
    row = _contrast(with_ga, without_ga)
    a, b = np.array(with_ga, float), np.array(without_ga, float)
    expected = (a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    assert row["z"] == pytest.approx(expected)
    assert row["z"] < 0  # con el signo crudo de ``diff`` (con − sin): en centrales, negativo es bueno


def test_distinguishable_sigue_igual():
    assert bool(_contrast([0, 1] * 5, [2, 3] * 3)["distinguishable"]) is True
    assert bool(_contrast([0, 2] * 5, [2, 0] * 5)["distinguishable"]) is False


# --- resumen agregado por línea ---------------------------------------------------------------------


def _fake_table():
    base = {"season": 0, "team_id": 1, "matches": 10}
    rows = [
        # centrales: favorable es diff < 0
        {**base, "line": "centrales", "player_ids": "1,2", "diff": -1.0, "z": -2.0, "p_better": 0.95},
        {**base, "line": "centrales", "player_ids": "1,3", "diff": -0.5, "z": -1.0, "p_better": 0.85},
        {**base, "line": "centrales", "player_ids": "1,4", "diff": 0.2, "z": 0.5, "p_better": 0.10},
        {**base, "line": "centrales", "player_ids": "1,5", "diff": -0.1, "z": -0.3, "p_better": 0.60, "matches": 20},
        {**base, "line": "centrales", "player_ids": "1,6", "diff": np.nan, "z": np.nan, "p_better": np.nan},
        # delanteros: favorable es diff > 0
        {**base, "line": "delanteros", "player_ids": "8,9", "diff": 0.4, "z": 1.0, "p_better": 0.9},
        {**base, "line": "delanteros", "player_ids": "8,10", "diff": -0.4, "z": -1.0, "p_better": 0.1},
    ]
    return pd.DataFrame(rows)


def test_line_summary_cuenta_en_el_sentido_bueno_de_cada_linea():
    summary = lines.line_summary(_fake_table())
    assert list(summary.columns) == lines.SUMMARY_COLUMNS
    c = summary.set_index("line").loc["centrales"]
    assert c["n_combos"] == 5 and c["n_compared"] == 4
    assert c["n_favorable"] == 3 and c["share_favorable"] == pytest.approx(0.75)
    assert c["mean_diff"] == pytest.approx(np.mean([-1.0, -0.5, 0.2, -0.1]))
    assert c["mean_z"] == pytest.approx(np.mean([-2.0, -1.0, 0.5, -0.3]))
    assert c["n_trend_favorable"] == 2 and c["n_trend_unfavorable"] == 1
    assert c["share_trend_favorable"] == pytest.approx(0.5)
    assert c["expected_trend_by_chance"] == pytest.approx(0.20)
    assert c["p_value_favorable"] == pytest.approx(5 / 16)  # P(X >= 3) con X ~ Binomial(4, 0,5)
    assert bool(c["lower_is_better"]) is True
    d = summary.set_index("line").loc["delanteros"]
    assert d["n_favorable"] == 1 and d["n_trend_favorable"] == 1 and d["n_trend_unfavorable"] == 1
    assert bool(d["lower_is_better"]) is False


def test_line_summary_con_minimo_de_partidos_y_tabla_vacia():
    summary = lines.line_summary(_fake_table(), min_matches=15)
    c = summary.set_index("line").loc["centrales"]
    assert c["n_combos"] == 1 and c["n_favorable"] == 1
    assert "delanteros" not in set(summary["line"])
    empty = lines.line_summary(pd.DataFrame(columns=lines.COLUMNS))
    assert empty.empty and list(empty.columns) == lines.SUMMARY_COLUMNS


# --- p-valor por permutación ---------------------------------------------------------------------------


def _perm(frames, line="centrales", season=2024, n_perm=500, seed=1, min_matches=1):
    """``p_value_perm`` de (``season``, ``line``) con la tabla de ``build_lines`` de esos mismos datos."""
    table, _ = lines.build_lines(**frames, min_matches={name: min_matches for name in lines.LINES}, n_boot=20, lines=(line,))
    perm = lines.permutation_pvalues(**frames, table=table, n_perm=n_perm, seed=seed)
    assert list(perm.columns) == ["season", "line", "n_compared", "p_value_perm"]
    rows = perm[(perm["season"] == season) & (perm["line"] == line)]
    return float(rows["p_value_perm"].iloc[0]) if len(rows) else np.nan


def _two_and_two(con, sin, **extra):
    """Equipo 10 en 2024: la dupla 1-2 (y la de delanteros 8-9) juntos en 2 partidos (``con``) y sin el 2 (y sin el 9) en otros 2 (``sin``); ``con``/``sin`` son (gf, ga).
    En los «sin» la otra dupla de centrales (1-5) no tiene contraste (el 5 es medio titular en los «con») y hay 3 delanteros: una sola combinación comparada."""
    together = [{"season": 2024, "match_id": 1 + i, "team_id": 10, "formation": "4-3-3", "gf": gf, "ga": ga, "starters": _lineup()} for i, (gf, ga) in enumerate(con)]
    without = [{"season": 2024, "match_id": 3 + i, "team_id": 10, "formation": "4-3-3", "gf": gf, "ga": ga, "starters": _lineup(centrals=(1, 5), fwds=(8, 15, 16))}
               for i, (gf, ga) in enumerate(sin)]
    return together + without


def test_p_value_perm_exacto_en_un_caso_pequeno():
    # 4 partidos del equipo: los «con» reciben 0 y 0, los «sin» 1 y 1. Bajo el nulo los 2 «con» son 2 de los 4 resultados al azar: solo {0, 0} es favorable, 1 de 6
    p = _perm(_frames(_two_and_two([(2, 0)] * 2, [(2, 1)] * 2)), n_perm=4000)
    assert p == pytest.approx(1 / 6, abs=0.025)


def test_p_value_perm_no_mezcla_equipos_ni_temporadas():
    # mismo caso de 1/6 más partidos con 9 goles recibidos de OTRO equipo en 2024 y del MISMO equipo en 2023 (con 3 atrás: no aportan duplas)
    base = _two_and_two([(2, 0)] * 2, [(2, 1)] * 2)
    other_team = [{"season": 2024, "match_id": 100 + i, "team_id": 20, "formation": "3-5-2", "gf": 0, "ga": 9, "starters": _lineup(offset=1)} for i in range(10)]
    other_season = [{"season": 2023, "match_id": 200 + i, "team_id": 10, "formation": "3-5-2", "gf": 0, "ga": 9, "starters": _lineup()} for i in range(10)]
    frames = _frames(base + other_team + other_season)
    assert _perm(frames, n_perm=4000) == pytest.approx(1 / 6, abs=0.025)
    assert _perm(frames, season=lines.CAREER, n_perm=4000) == pytest.approx(1 / 6, abs=0.025)  # la carrera también baraja dentro de equipo y temporada


def test_p_value_perm_respeta_el_sentido_de_cada_linea():
    # centrales: recibir menos es favorable; al revés, la proporción observada es 0 y p = 1
    assert _perm(_frames(_two_and_two([(2, 0)] * 2, [(2, 1)] * 2)), n_perm=4000) == pytest.approx(1 / 6, abs=0.025)
    assert _perm(_frames(_two_and_two([(2, 1)] * 2, [(2, 0)] * 2)), n_perm=200) == pytest.approx(1.0)
    # delanteros: marcar más es favorable (en los «sin» el 9 no es titular: la dupla 8-15)
    assert _perm(_frames(_two_and_two([(3, 0)] * 2, [(1, 0)] * 2)), line="delanteros", n_perm=4000) == pytest.approx(1 / 6, abs=0.025)
    assert _perm(_frames(_two_and_two([(1, 0)] * 2, [(3, 0)] * 2)), line="delanteros", n_perm=200) == pytest.approx(1.0)


def test_p_value_perm_pequeno_con_efecto_fuerte():
    # 8 equipos en que la dupla 1-2 recibe 0 y sin ella 2: las 8 son favorables. Al azar cada una lo es con prob ≈ 0,43 y las 8 a la vez ≈ 0,001
    matches = []
    for team in range(10, 90, 10):
        offset = team // 10
        together = [{"season": 2024, "match_id": team * 100 + i, "team_id": team, "gf": 3, "ga": 0, "starters": _lineup(offset=offset)} for i in range(15)]
        without = [{"season": 2024, "match_id": team * 100 + 50 + i, "team_id": team, "gf": 0, "ga": 2, "starters": _lineup(centrals=(1, 5), offset=offset)} for i in range(15)]
        matches += together + without
    assert _perm(_frames(matches), n_perm=199) <= 0.02


def test_p_value_perm_reproducible_por_semilla():
    frames = _frames(_two_and_two([(2, 0), (2, 1)], [(2, 1), (2, 2)]))  # p exacto 1/3: con 300 permutaciones dos semillas casi nunca coinciden
    first = _perm(frames, n_perm=300, seed=7)
    assert _perm(frames, n_perm=300, seed=7) == first
    assert _perm(frames, n_perm=300, seed=8) != first


def test_p_value_perm_nulo_sin_partidos_sin_la_combinacion():
    frames = _frames(_series(10, 2024, 1, [0, 1] * 5))  # la dupla 1-2 jugó todos: no hay «sin», no hay contraste
    assert np.isnan(_perm(frames, n_perm=50))


def _null_design(rng, teams=4, matches=40, pool=6, reserve=0):
    """Índices «con»/«sin» como los de la tabla: en cada equipo (un bloque) una dupla de ``pool`` jugadores al azar por partido, y todas las duplas con «con» y
    «sin» comparadas; comparten jugadores y partidos, como las reales. En los primeros ``reserve`` partidos de cada equipo juega una dupla de suplentes que no se
    compara (solo es «sin»). Resultados al azar (0, 1 o 3 puntos): ninguna dupla cambia nada."""
    block = np.repeat(np.arange(teams), matches)
    y = rng.choice([0.0, 1.0, 3.0], size=teams * matches, p=[0.4, 0.25, 0.35])
    together, apart = [], []
    for team in range(teams):
        rows = np.flatnonzero(block == team)
        pairs = [("suplentes",) if k < reserve else tuple(sorted(rng.choice(pool, size=2, replace=False))) for k in range(len(rows))]
        for pair in set(pairs) - {("suplentes",)}:
            used = np.array([p == pair for p in pairs])
            if used.any() and (~used).any():
                together.append(rows[used])
                apart.append(rows[~used])
    return y, block, together, apart


def test_p_value_perm_calibrado_sin_efecto():
    # el motor de ``permutation_pvalues`` con 200 diseños nulos (la ruta completa la cubren los casos exactos de arriba; de punta a punta tardaría ~3 min)
    rng = np.random.default_rng(2026)
    pvalues = np.array([lines._perm_pvalue(*_null_design(rng), lower_better=False, n_perm=99, rng=np.random.default_rng(k)) for k in range(200)])
    assert 0.01 <= (pvalues <= 0.05).mean() <= 0.09  # nominal 0,05 (error de Monte Carlo con 200 simulaciones: ±0,015)
    assert 0.35 <= (pvalues <= 0.5).mean() <= 0.65
    assert 0.4 <= pvalues.mean() <= 0.65  # algo por encima de 0,5: contar «≥» con una proporción discreta hace la prueba un poco conservadora


def test_p_value_perm_ve_un_efecto_fuerte_en_el_motor():
    rng = np.random.default_rng(3)
    y, block, together, apart = _null_design(rng, matches=60, reserve=20)
    y[np.isin(np.arange(len(y)) % 60, np.arange(20))] -= 1.2  # con suplentes el equipo suma 1,2 puntos menos por partido: las titulares mejoran a su equipo
    assert lines._perm_pvalue(y, block, together, apart, lower_better=False, n_perm=199, rng=np.random.default_rng(1)) < 0.05
    # el mismo efecto leído con el sentido de centrales (menos es mejor) es desfavorable
    assert lines._perm_pvalue(y, block, together, apart, lower_better=True, n_perm=199, rng=np.random.default_rng(1)) > 0.5


def test_line_summary_incluye_p_value_perm():
    frames = _frames(_two_and_two([(2, 0)] * 2, [(2, 1)] * 2))
    table, _ = lines.build_lines(**frames, min_matches={name: 1 for name in lines.LINES}, n_boot=20, lines=("centrales",))
    perm = lines.permutation_pvalues(**frames, table=table, n_perm=200)
    summary = lines.line_summary(table, p_perm=perm).set_index("season")
    assert list(lines.line_summary(table, p_perm=perm).columns) == lines.SUMMARY_COLUMNS
    assert lines.SUMMARY_COLUMNS.index("p_value_perm") == lines.SUMMARY_COLUMNS.index("p_value_favorable") + 1
    assert summary.loc[2024, "p_value_perm"] == pytest.approx(perm.set_index("season").loc[2024, "p_value_perm"])
    assert np.isnan(lines.line_summary(table).iloc[0]["p_value_perm"])  # sin permutaciones la columna queda nula
    with pytest.raises(ValueError):  # combinaciones distintas (p. ej. otro mínimo de partidos): no se mezclan
        lines.line_summary(table, p_perm=perm.assign(n_compared=perm["n_compared"] + 1))
    assert lines.N_PERM == 500
