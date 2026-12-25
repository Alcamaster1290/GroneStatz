"""Pruebas de ``gronestats.analysis.line_score``: variables por combinación (porterías imbatidas, asistencias, tiros y xG on/off, proporciones del equipo),
estandarización relativa, ridge con datos sintéticos de peso conocido, validación dejando una temporada fuera, encogimiento empírico y ``p_improves``.

Los partidos sintéticos reutilizan el armado de ``tests/test_line_minutes.py`` (equipo 10 contra el 20, centrales 1 y 2, medios 5-6-7, delanteros 8 y 9)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from gronestats.analysis import line_score, lines
from tests.test_line_minutes import RIVAL, TEAM, _frames, _match


def _goal(match, minute, team, scorer, assist=None, kind="regular"):
    """Añade un gol con autor y asistente al partido armado con ``_match`` (``_frames`` no los trae)."""
    match.setdefault("goal_rows", []).append((minute, team, scorer, assist, kind))
    return match


def _frames_full(matches):
    """``_frames`` con goles que llevan autor (``player_id``), asistente (``assist_id``) y clase, y tiros con autor."""
    frames = _frames(matches)
    rows = []
    for m in matches:
        for minute, team, scorer, assist, kind in m.get("goal_rows", []):
            rows.append({"season": m["season"], "match_id": m["match_id"], "seq": 100 + len(rows), "type": "goal", "class": kind, "minute": minute, "added_time": None,
                         "effective_minute": minute, "is_home": team == TEAM, "team_id": team, "player_id": scorer, "player_in_id": None, "player_out_id": None,
                         "assist_id": assist, "is_staff": False})
    if rows:
        extra = pd.DataFrame(rows)
        for column in ("minute", "added_time", "effective_minute", "team_id", "player_id", "player_in_id", "player_out_id", "assist_id"):
            extra[column] = extra[column].astype("Int64")
        frames["incidents"] = pd.concat([frames["incidents"], extra], ignore_index=True)
    shots = []
    for m in matches:
        for i, (minute, team, xg, player) in enumerate(m.get("shot_rows", [])):
            shots.append({"season": m["season"], "match_id": m["match_id"], "shot_id": m["match_id"] * 1000 + i, "player_id": player, "team_id": team,
                          "is_home": team == TEAM, "situation": "regular", "minute": minute, "xg": xg, "is_goal": False})
    if shots:
        frames["shots"] = pd.concat([frames["shots"], pd.DataFrame(shots)], ignore_index=True)
    return frames


def _bench(match, player, replacement=None):
    """El mismo partido con ``player`` fuera de los titulares (lo reemplaza ``replacement``, por omisión ``player + 10``): cuenta como partido «sin»."""
    replacement = player + 10 if replacement is None else replacement
    match["rows"] = [(replacement if pid == player else pid, pos, y) for pid, pos, y in match["rows"]]
    return match


def _row(frames, line="centrales", ids="1,2", season=2024, **kwargs):
    kwargs.setdefault("min_matches", 1)
    kwargs.setdefault("n_boot", 200)
    table = lines.rank_lines(**frames, line=line, season=season, **kwargs)
    return table.set_index("player_ids").loc[ids]


# --- variables por combinación ---------------------------------------------------------------------


def test_porterias_imbatidas_juntos_y_sin_ellos():
    with_them = [_match(i, gf=1, ga=ga) for i, ga in enumerate([0, 0, 1, 0], start=1)]  # 3 imbatidas de 4
    without = [_bench(_match(10 + i, gf=1, ga=ga), 1) for i, ga in enumerate([0, 2, 1, 1])]  # el central 1 no es titular: 1 imbatida de 4
    row = _row(_frames_full(with_them + without))
    assert row["clean_sheets"] == 3 and row["clean_sheet_share"] == pytest.approx(0.75)
    assert row["without_clean_sheet_share"] == pytest.approx(0.25)
    assert row["diff_clean_sheet_share"] == pytest.approx(0.50)


def test_asistencias_y_goles_de_los_integrantes_mientras_estan_juntos():
    matches = []
    for i in range(1, 4):
        m = _match(i, gf=2, ga=0, out={6: 60})  # el medio 6 sale a los 60: la dupla 5,6 está junta de 0 a 60
        _goal(m, 20, TEAM, scorer=8, assist=5)   # asiste 5 con la dupla junta
        _goal(m, 70, TEAM, scorer=9, assist=6)   # 6 ya no está: no cuenta (fuera del intervalo)
        matches.append(m)
    row = _row(_frames_full(matches), line="medios", ids="5,6")
    assert row["member_assists"] == 3  # una por partido, la del minuto 20
    assert row["member_assists90"] == pytest.approx(3 / 180 * 90)
    assert row["member_assist_share"] == pytest.approx(1.0)  # los 3 goles del equipo con ellos juntos los asistieron ellos
    assert row["member_goals"] == 0


def test_autogol_suma_al_equipo_pero_no_a_los_integrantes():
    matches = []
    for i in range(1, 4):
        m = _match(i, gf=2, ga=0)
        _goal(m, 10, TEAM, scorer=8, assist=9)
        _goal(m, 50, TEAM, scorer=555, kind="ownGoal")  # autogol del rival: el ``player_id`` es del rival
        matches.append(m)
    row = _row(_frames_full(matches), line="delanteros", ids="8,9")
    assert row["member_goals"] == 3 and row["on_gf"] == 6
    assert row["member_goal_share"] == pytest.approx(0.5)
    assert row["member_assists"] == 3


def test_tiros_y_xg_on_off_y_proporcion_de_los_integrantes():
    matches = []
    for i in range(1, 4):
        m = _match(i, gf=0, ga=0, out={9: 45})  # dupla 8,9 junta de 0 a 45
        m["shot_rows"] = [(10, TEAM, 0.30, 8), (20, TEAM, 0.10, 3), (30, RIVAL, 0.20, 700), (60, TEAM, 0.40, 8), (80, RIVAL, 0.50, 701)]
        matches.append(m)
    row = _row(_frames_full(matches), line="delanteros", ids="8,9")
    # on (0-45): 2 tiros a favor (xG 0,40), 1 en contra (0,20); off (45-91): 1 a favor (0,40), 1 en contra (0,50)
    assert row["on_sf"] == 6 and row["on_sa"] == 3 and row["off_sf"] == 3 and row["off_sa"] == 3
    assert row["on_sf90"] == pytest.approx(6 / 135 * 90) and row["off_sf90"] == pytest.approx(3 / 138 * 90)
    assert row["diff_sf90"] == pytest.approx(6 / 135 * 90 - 3 / 138 * 90)
    assert row["member_shots"] == 3 and row["member_xg"] == pytest.approx(0.90)
    assert row["member_shot_share"] == pytest.approx(0.5) and row["member_xg_share"] == pytest.approx(0.90 / 1.20)
    assert row["fair_share"] == pytest.approx(0.2)  # 2 de 10 jugadores de campo


def test_partido_con_minutos_inexactos_no_entra_en_las_tasas_pero_si_en_las_imbatidas():
    matches = [_match(1, gf=1, ga=0, goals=((20, None, TEAM),)), _match(2, gf=1, ga=0, review=(1,), goals=((20, None, TEAM),)), _match(3, gf=0, ga=1, goals=((50, None, RIVAL),))]
    row = _row(_frames_full(matches))
    assert row["matches"] == 3 and row["clean_sheets"] == 2  # por partido: entran los 3
    assert row["minutes_together"] == pytest.approx(2 * 91)  # por minutos: el 2 se descarta
    assert row["on_ga90"] == pytest.approx(1 / 182 * 90)


# --- estandarización relativa ----------------------------------------------------------------------


def test_estandarizacion_relativa_ponderada_y_orientada():
    values = pd.DataFrame({"ga_pg": [0.5, 1.0, 1.5], "gf_pg": [2.0, 1.0, np.nan]})
    n = np.array([10, 10, 10])
    stats_ = line_score.scope_stats(values, n)
    z = line_score.oriented_z(values, stats_)
    assert z["ga_pg"].tolist() == pytest.approx([np.sqrt(1.5), 0.0, -np.sqrt(1.5)])  # menos goles recibidos es mejor: z positivo
    assert z["gf_pg"].iloc[2] == 0.0  # sin dato: se queda en la media
    pct = line_score.oriented_pct(values)
    assert pct["ga_pg"].tolist() == pytest.approx([100.0, 200 / 3, 100 / 3])
    assert np.isnan(pct["gf_pg"].iloc[2])


def test_estandarizacion_pesa_por_partidos():
    values = pd.DataFrame({"points_pg": [3.0, 0.0]})
    stats_ = line_score.scope_stats(values, np.array([30, 3]))
    mean, _ = stats_["points_pg"]
    assert mean == pytest.approx(90 / 33)  # la de 30 partidos pesa diez veces más


# --- ridge -----------------------------------------------------------------------------------------


def test_ridge_recupera_pesos_conocidos_con_lambda_pequena():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(2000, 3))
    y = 0.5 + X @ np.array([0.3, -0.2, 0.0]) + rng.normal(scale=0.1, size=2000)
    coef, intercept = line_score.ridge(X, y, np.ones(2000), 1e-6, np.zeros(3))
    assert coef == pytest.approx([0.3, -0.2, 0.0], abs=0.01) and intercept == pytest.approx(0.5, abs=0.01)


def test_ridge_con_lambda_infinita_devuelve_el_prior():
    rng = np.random.default_rng(1)
    X = rng.normal(size=(50, 2))
    coef, _ = line_score.ridge(X, X[:, 1], np.ones(50), np.inf, np.array([0.7, 0.0]))
    assert coef.tolist() == [0.7, 0.0]


def test_ridge_con_lambda_grande_se_acerca_al_prior():
    rng = np.random.default_rng(2)
    X = rng.normal(size=(100, 2))
    y = X @ np.array([0.0, 1.0])
    small, _ = line_score.ridge(X, y, np.ones(100), 1e-6, np.array([1.0, 0.0]))
    big, _ = line_score.ridge(X, y, np.ones(100), 1e6, np.array([1.0, 0.0]))
    assert small == pytest.approx([0.0, 1.0], abs=1e-3) and big == pytest.approx([1.0, 0.0], abs=1e-3)


def test_ridge_no_negativo_no_invierte_variables_orientadas():
    rng = np.random.default_rng(6)
    X = rng.normal(size=(500, 2))
    y = X @ np.array([0.5, -0.3]) + rng.normal(scale=0.1, size=500)
    coef, _ = line_score.ridge(X, y, np.ones(500), 1e-6, np.zeros(2), nonneg=True)
    assert coef[0] == pytest.approx(0.5, abs=0.05) and coef[1] == 0.0  # al anular la segunda, la primera absorbe su pequeña correlación muestral


def test_prior_con_pesos_no_negativos_tiene_piso_positivo():
    rng = np.random.default_rng(7)
    X = rng.normal(size=(200, 2))
    obs = line_score.Observations(np.repeat([2022, 2023], 100), X, -0.4 * X[:, 0] + rng.normal(scale=0.1, size=200), np.ones(200), X[:, 0], X[:, 1], 0, None, True)
    assert line_score._prior(obs)[0] == line_score.PRIOR_FLOOR  # la métrica actual «predice al revés»: no se invierte su dirección
    obs.nonneg = False
    assert line_score._prior(obs)[0] == pytest.approx(-0.4, abs=0.05)


def test_la_prior_elige_la_linea_base_que_mejor_predice_dentro_del_entrenamiento():
    obs = _synthetic_obs(true=(0.0, 0.0, 0.5))
    obs.prior_indices = (1, 2)
    index, _ = line_score.choose(obs)
    assert index == 2


def _synthetic_obs(seed=3, n_per=200, seasons=(2022, 2023, 2024, 2025, 2026), true=(0.4, 0.0, 0.2)):
    rng = np.random.default_rng(seed)
    m = n_per * len(seasons)
    X = rng.normal(size=(m, 3))
    y = X @ np.array(true) + rng.normal(scale=0.5, size=m)
    return line_score.Observations(season=np.repeat(seasons, n_per), X=X, y=y, w=np.ones(m), base=X[:, 1].copy(), xgd=X[:, 2].copy(), base_index=1)


def test_validacion_supera_a_la_linea_base_si_hay_senal_en_otras_variables():
    report = line_score.validate(_synthetic_obs())
    assert report["cv_spearman_model"] > report["cv_spearman_baseline"] + 0.2
    assert report["cv_rmse_model"] < report["cv_rmse_baseline"]
    assert report["beats_current_metric"] is True and report["beats_null"] is True


def test_validacion_no_supera_si_la_unica_senal_es_la_linea_base():
    obs = _synthetic_obs(true=(0.0, 0.5, 0.0))
    report = line_score.validate(obs)
    assert report["cv_spearman_model"] == pytest.approx(report["cv_spearman_baseline"], abs=0.03)  # el ridge se queda cerca de la línea base


def test_la_validacion_nunca_entrena_con_la_temporada_de_prueba():
    seen: list[tuple[int, set[int]]] = []
    obs = _synthetic_obs(n_per=30)

    def spy(train: line_score.Observations, test_season: int):
        seen.append((test_season, set(int(s) for s in train.season)))
        return line_score.fit_fold(train, test_season)

    line_score.validate(obs, fitter=spy)
    outer = [item for item in seen if len(item[1]) == 4]
    assert {season for season, _ in outer} == {2022, 2023, 2024, 2025, 2026}
    assert all(season not in trained for season, trained in seen)  # ni el pliegue externo ni los internos ven su temporada de prueba


def test_validacion_reproducible():
    first, again = line_score.validate(_synthetic_obs()), line_score.validate(_synthetic_obs())
    coefs, coefs_again = first.pop("fold_coefs"), again.pop("fold_coefs")
    assert first == again and coefs.keys() == coefs_again.keys() and all(np.array_equal(coefs[s], coefs_again[s]) for s in coefs)


# --- encogimiento ----------------------------------------------------------------------------------


def test_k_empirico_recupera_la_razon_ruido_senal():
    rng = np.random.default_rng(4)
    m, tau, sigma = 4000, 0.3, 1.2
    true = rng.normal(scale=tau, size=m)
    nA = rng.integers(2, 15, size=m).astype(float)
    nB = nA.copy()
    sA = true + rng.normal(size=m) * sigma / np.sqrt(nA)
    sB = true + rng.normal(size=m) * sigma / np.sqrt(nB)
    assert line_score.empirical_k(sA, sB, nA, nB) == pytest.approx(sigma**2 / tau**2, rel=0.15)


def test_k_sin_senal_es_el_maximo():
    rng = np.random.default_rng(5)
    sA, sB = rng.normal(size=500), rng.normal(size=500)
    assert line_score.empirical_k(sA, -sA, np.full(500, 5.0), np.full(500, 5.0)) == line_score.K_MAX


def test_encogimiento_con_pocos_partidos_se_acerca_a_la_media():
    assert line_score.shrink(1.0, 3, 20.0) == pytest.approx(3 / 23)
    assert line_score.shrink(1.0, 60, 20.0) == pytest.approx(60 / 80)
    assert abs(line_score.shrink(1.0, 3, 20.0)) < abs(line_score.shrink(1.0, 60, 20.0))


# --- p_improves ------------------------------------------------------------------------------------


def test_p_improves_bayes_empirico():
    assert line_score.posterior_p(0.0, 0.3, 0.04) == pytest.approx(0.5)
    assert line_score.posterior_p(1.0, 0.1, 0.04) > 0.99
    assert line_score.posterior_p(-1.0, 0.1, 0.04) < 0.01
    noisy, precise = line_score.posterior_p(0.4, 2.0, 0.04), line_score.posterior_p(0.4, 0.2, 0.04)
    assert 0.5 < noisy < precise  # la misma diferencia con mucho ruido (pocos partidos) queda cerca de 0,5
    assert np.isnan(line_score.posterior_p(0.4, np.nan, 0.04))  # sin error: nula, no un 0,5 fingido
    assert np.isnan(line_score.posterior_p(0.4, 0.3, 0.0))  # sin dispersión real: nula


def test_posterior_p_valor_cerrado_encogido():
    d, se, tau2 = 0.4, 0.5, 0.09
    shrink_ = tau2 / (tau2 + se**2)
    expected = float(__import__("scipy").stats.norm.cdf(d * shrink_ / np.sqrt(tau2 * se**2 / (tau2 + se**2))))
    assert line_score.posterior_p(d, se, tau2) == pytest.approx(expected, abs=1e-12)
    raw = float(__import__("scipy").stats.norm.cdf(d / se))
    assert abs(line_score.posterior_p(d, se, tau2) - raw) > 0.01  # el encogido no es el z crudo d / se


# --- escala del «% de mejora» y calibración ---------------------------------------------------------


def _halves_sim(seed=11, m=3000, tau=0.15, sigma=1.0):
    rng = np.random.default_rng(seed)
    true = rng.normal(scale=tau, size=m)
    varA = 1 / rng.integers(2, 8, size=m) + 1 / rng.integers(2, 20, size=m)
    varB = 1 / rng.integers(2, 8, size=m) + 1 / rng.integers(2, 20, size=m)
    dA = true + rng.normal(size=m) * sigma * np.sqrt(varA)
    dB = true + rng.normal(size=m) * sigma * np.sqrt(varB)
    return dA, dB, varA, varB


def test_escala_del_contraste_recupera_ruido_y_dispersion():
    dA, dB, varA, varB = _halves_sim()
    sigma2, tau2, z = line_score.improvement_scale(dA, dB, varA, varB)
    assert sigma2 == pytest.approx(1.0, rel=0.08) and tau2 == pytest.approx(0.0225, rel=0.5) and z > line_score.Z_SIGNAL


def test_sin_dispersion_real_no_hay_senal():
    dA, dB, varA, varB = _halves_sim(tau=0.0)
    _, tau2, z = line_score.improvement_scale(dA, dB, varA, varB)
    assert not (tau2 > 0 and z >= line_score.Z_SIGNAL)


def test_calibracion_con_mitades_sinteticas():
    """Con σ² y τd² estimados de las mitades, la probabilidad de la mitad A anticipa la mitad B: en el tramo p > 0,8, la tasa observada de mitades B positivas no queda
    por debajo de lo que el modelo predice para ellas por más de 0,05."""
    dA, dB, varA, varB = _halves_sim(m=6000, tau=0.3)
    sigma2, tau2, _ = line_score.improvement_scale(dA, dB, varA, varB)
    from scipy import stats as st

    se2 = sigma2 * varA
    p_half = np.array([line_score.posterior_p(a, np.sqrt(s), tau2) for a, s in zip(dA, se2)])
    mean, var = dA * tau2 / (tau2 + se2), tau2 * se2 / (tau2 + se2)
    p_next = st.norm.cdf(mean / np.sqrt(var + sigma2 * varB))
    high = p_half > 0.8
    assert high.sum() > 100
    assert (dB[high] > 0).mean() >= p_next[high].mean() - 0.05
    assert (dB[high] > 0).mean() < p_half[high].mean() + 0.05  # y la probabilidad de la mitad no se queda corta por mucho: no es sobreconfiada al revés


def test_tres_de_tres_no_da_certeza():
    """Una combinación constante (3 de 3, sin variación) ya no tiene error cero: el error sale del ruido por partido de la línea."""
    se = np.sqrt(1.0 * (1 / 3 + 1 / 20))
    assert line_score.posterior_p(0.6, se, 0.02) < 0.9


# --- integración en ``lines`` ----------------------------------------------------------------------


def test_minimo_tres_partidos_en_todas_las_lineas():
    assert lines.MIN_MATCHES == {"centrales": 3, "medios": 3, "trios": 3, "delanteros": 3}


def _league(seed=7, seasons=(2022, 2023), teams=6, matches=12):
    """Una liga sintética: cada equipo con una dupla de centrales fija por temporada y partidos sin ella (otro central titular)."""
    rng = np.random.default_rng(seed)
    all_matches = []
    match_id = 1
    for season in seasons:
        for t in range(teams):
            base = 100 * (t + 1)
            for k in range(matches):
                ga = int(rng.poisson(0.8 + 0.2 * t))
                gf = int(rng.poisson(1.2))
                c1 = base + 11 if k % 4 == 3 else base + 1  # uno de cada cuatro partidos sin el central titular: partidos «sin» la dupla
                all_matches.append({"season": season, "match_id": match_id, "team_id": base, "formation": "4-3-3", "gf": gf, "ga": ga,
                                    "starters": [(900 + t, "G", 50.0, 90), (base + 3, "D", 8.0, 90), (base + 4, "D", 92.0, 90), (c1, "D", 38.0, 90),
                                                 (base + 2, "D", 62.0, 90), (base + 5, "M", 50.0, 90), (base + 6, "M", 50.0, 90), (base + 7, "M", 50.0, 90),
                                                 (base + 8, "F", 50.0, 90), (base + 9, "F", 50.0, 90)]})
                match_id += 1
    return all_matches


def test_build_lines_publica_puntaje_encogido_p_improves_y_pesos():
    from tests.test_lines import _frames as frames_basic

    frames = frames_basic(_league())
    table, coverage, weights = lines.build_lines(**frames, n_boot=100, lines=("centrales",), with_weights=True)
    assert {"score", "score_shrunk", "p_improves", "rank", "rank_metric", "z_ga_pg", "pct_ga_pg"} <= set(table.columns)
    scope = table[table["season"] == 2022]
    assert scope["rank"].tolist() == scope["score_shrunk"].rank(method="min", ascending=False).tolist()
    assert scope["order"].tolist() == list(range(1, len(scope) + 1))
    assert (scope["p_improves"].between(0, 1) | scope["p_improves"].isna()).all()
    k = float(scope["shrink_k"].iloc[0])
    ratio = (scope["score_shrunk"] / scope["score"])[scope["score"].abs() > 1e-12]
    expected = (scope["n_effective"] / (scope["n_effective"] + k))[scope["score"].abs() > 1e-12]
    assert len(ratio) and np.allclose(ratio, expected) and (ratio < 1).all()  # encogido con n efectivo: siempre más cerca de la media que el puntaje
    assert list(weights.columns) == line_score.WEIGHT_COLUMNS
    assert set(weights["variable"]) == set(line_score.LINE_FEATURES["centrales"]) and (weights["line"] == "centrales").all()
    assert (weights["weight"] >= 0).all() and int(weights["is_baseline"].sum()) == 1 and int(weights["is_current_metric"].sum()) == 1


def test_build_lines_reproducible():
    from tests.test_lines import _frames as frames_basic

    frames = frames_basic(_league())
    a = lines.build_lines(**frames, n_boot=100, lines=("centrales",), with_weights=True)
    b = lines.build_lines(**frames, n_boot=100, lines=("centrales",), with_weights=True)
    pd.testing.assert_frame_equal(a[0], b[0])
    pd.testing.assert_frame_equal(a[2], b[2])


def test_rank_lines_con_tres_partidos_ya_publica():
    matches = [_match(i, gf=1, ga=0) for i in range(1, 4)]
    table = lines.rank_lines(**_frames_full(matches), line="centrales", season=2024, n_boot=50)
    assert table["player_ids"].tolist() == ["1,2"] and int(table["matches"].iloc[0]) == 3


# --- garantías centrales (cada una mata una mutación concreta) ----------------------------------------


def _scopes_for(frames, line, seasons, minimum=3):
    context = lines._context(frames["stints"], frames["player_match"], frames["average_positions"], frames["lineups"], frames["team_match"],
                             frames.get("incidents"), frames.get("shots"))
    units, _ = lines._units(context, line)
    return {season: lines._rank_scope(context, units, line, season, minimum, 50, 1) for season in seasons}


def test_variables_y_objetivo_salen_de_partidos_disjuntos():
    """Mitad A (partidos 1.º, 3.º...) sin goles en contra y 3 puntos; mitad B con 3 goles en contra y 0 puntos. La observación con las variables de A (mejor z de goles
    recibidos) debe llevar el objetivo de B (0 puntos), no el de A: si variables y objetivo salieran de la misma mitad, el puntaje sería una tautología."""
    from tests.test_lines import _frames as frames_basic, _series

    matches = _series(10, 2024, 1, [0, 3] * 4) + _series(20, 2024, 100, [1] * 8, centrals=(31, 32), offset=1)
    for m in matches[:8]:
        m["gf"] = 1
    frames = frames_basic(matches)
    obs, pairs = line_score.training_observations("centrales", _scopes_for(frames, "centrales", [2024]))
    column = line_score.LINE_FEATURES["centrales"].index("ga_pg")
    p = next(i for i, pair in enumerate(pairs) if int(pair[2].with_ids[0]) == 1)  # la dupla 1,2 (partidos 1 a 8); sus observaciones son las filas 2p y 2p+1
    better, worse = sorted((2 * p, 2 * p + 1), key=lambda i: -obs.X[i, column])
    assert obs.X[better, column] > obs.X[worse, column]
    assert obs.y[better] < obs.y[worse]  # las variables de la mitad buena predicen los puntos de la mitad mala


def test_la_seleccion_interna_nunca_ve_la_temporada_de_prueba(monkeypatch):
    """Espía sobre ``ridge``: durante cada pliegue externo, ninguna llamada (tampoco las de ``choose``) recibe observaciones de la temporada de prueba."""
    obs = _synthetic_obs(n_per=25)
    obs.y = obs.y + np.arange(len(obs.y)) * 1e-9  # y únicos para identificar de qué temporada viene cada fila
    season_of = {float(v): int(s) for v, s in zip(obs.y, obs.season)}
    calls, current = [], {"season": None}
    real = line_score.ridge

    def spy(X, y, w, lam, prior, nonneg=False):
        calls.append((current["season"], {season_of[float(v)] for v in y}))
        return real(X, y, w, lam, prior, nonneg)

    monkeypatch.setattr(line_score, "ridge", spy)

    def fitter(train, test_season):
        current["season"] = test_season
        return line_score.fit_fold(train, test_season)

    line_score.validate(obs, fitter=fitter)
    inner = [item for item in calls if item[0] is not None]
    assert len(inner) > 5 * len(line_score.ALPHAS)  # la selección interna sí llama a ridge muchas veces
    assert all(test not in seen for test, seen in inner)


def test_fit_fold_usa_la_seleccion_interna():
    """Con señal solo en la línea base, la selección interna se queda cerca de ella; un α fijo y pequeño daría otros pesos."""
    obs = _synthetic_obs(true=(0.0, 0.3, 0.0), n_per=60, seed=21)
    obs.X[:, 0] = obs.X[:, 1] + np.random.default_rng(3).normal(scale=0.3, size=len(obs.y))  # una variable casi colineal con la base
    index, alpha = line_score.choose(obs)
    coef, intercept = line_score.ridge(obs.X, obs.y, obs.w, alpha * obs.w.sum(), line_score._prior(obs, index), obs.nonneg)
    predict = line_score.fit_fold(obs)
    assert predict(obs.X) == pytest.approx(intercept + obs.X @ coef)
    loose, _ = line_score.ridge(obs.X, obs.y, obs.w, 0.001 * obs.w.sum(), line_score._prior(obs, obs.base_index), obs.nonneg)
    assert not np.allclose(coef, loose, atol=1e-3)


def test_el_ajuste_usa_pesos_no_negativos():
    from tests.test_lines import _frames as frames_basic

    obs, _ = line_score.training_observations("centrales", _scopes_for(frames_basic(_league()), "centrales", [2022, 2023]))
    assert obs.nonneg is True


def test_tasas_off_incluyen_los_partidos_sin():
    with_them = []
    for i in range(1, 4):
        m = _match(i, out={9: 45})
        m["shot_rows"] = [(10, TEAM, 0.1, 8), (60, TEAM, 0.1, 3)]
        with_them.append(m)
    without = []
    for i in range(10, 13):
        m = _bench(_match(i), 9)
        m["shot_rows"] = [(30, TEAM, 0.1, 3), (70, TEAM, 0.1, 3)]
        without.append(m)
    row = _row(_frames_full(with_them + without), line="delanteros", ids="8,9")
    # off = resto de los partidos juntos (3 tiros en 3 × 46 min) + partidos sin (6 tiros en 3 × 91 min)
    assert row["off_sf"] == 9 and row["off_sf90"] == pytest.approx(9 / (3 * 46 + 3 * 91) * 90)


def test_sin_minutos_exactos_el_puntaje_es_nulo():
    from tests.test_lines import _frames as frames_basic, _series

    frames = frames_basic(_series(10, 2024, 1, [0, 1, 0, 1]) + _series(20, 2024, 100, [1, 2, 1, 2], centrals=(31, 32), offset=1))
    table, arrays = _scopes_for(frames, "centrales", [2024])[2024]
    names = line_score.LINE_FEATURES["centrales"]
    weights = np.array([1.0 if name == "xga90" else 0.0 for name in names])  # puntaje medido por minutos y sin minutos exactos (no hay incidentes)
    model = line_score.LineModel("centrales", names, weights, weights, weights, np.inf, 10.0, {}, 0, 0, (2024,), True)
    done = line_score.finish(table, arrays, model, 2024)
    assert done["score"].isna().all() and done["score_shrunk"].isna().all()


def test_empates_de_puesto_con_orden_unico_desempatado():
    from tests.test_lines import _frames as frames_basic, _series

    frames = frames_basic(
        _series(10, 2024, 1, [2, 1] * 5)
        + _series(20, 2024, 100, [0, 1] * 5, centrals=(31, 32), offset=1)
        + _series(30, 2024, 200, [1, 0] * 5, centrals=(41, 42), offset=2)
    )
    table = lines.rank_lines(**frames, line="centrales", season=2024, n_boot=50)
    assert table["order"].tolist() == list(range(1, len(table) + 1))
    tied = table[table["rank"] == table["rank"].min()]
    assert len(tied) == 2  # empate exacto de puntaje: mismo puesto
    assert tied["tie_break_z"].is_monotonic_decreasing  # el orden lo decide el promedio de las demás variables


REAL = __import__("pathlib").Path(__file__).resolve().parents[1] / "gronestats" / "data" / "Liga 1 Peru" / "web" / "current"


def test_calibracion_con_datos_reales_si_hay_release():
    """Con el release real (si existe): en centrales, entre las combinaciones con p > 0,8 en la mitad A, la tasa de mitades B positivas no queda por debajo de lo que
    el modelo predice por más de 0,15 (pocas filas: margen amplio). Si la línea no tiene señal, ``p_improves`` debe ser nula en todas sus filas."""
    needed = ["player_stints", "player_match", "average_positions", "lineups", "team_match", "match_incidents", "shot_events"]
    if not all((REAL / f"{name}.parquet").exists() for name in needed):
        pytest.skip("no hay release real en gronestats/data/Liga 1 Peru/web/current")
    t = {name: pd.read_parquet(REAL / f"{name}.parquet") for name in needed}
    frames = {"stints": t["player_stints"], "player_match": t["player_match"], "average_positions": t["average_positions"], "lineups": t["lineups"],
              "team_match": t["team_match"], "incidents": t["match_incidents"], "shots": t["shot_events"]}
    seasons = sorted(int(s) for s in t["team_match"]["season"].unique())
    scopes = _scopes_for(frames, "centrales", seasons)
    model = line_score.fit_line("centrales", scopes)
    if not model.signal_improves:
        table, arrays = scopes[seasons[-1]]
        assert line_score.finish(table, arrays, model, seasons[-1])["p_improves"].isna().all()
        return
    calib = line_score.improvement_calibration("centrales", scopes, model)
    high = calib[calib["p_half"] > 0.8]
    if len(high) >= 5:
        assert high["next_positive"].mean() >= high["p_next"].mean() - 0.15


def _contrast_case(n=3):
    """``n`` partidos con la dupla de centrales 1,2 entera (sin goles: n de n imbatidas) y 3 sin el central 1 (2 goles del rival en cada uno)."""
    with_them = [_match(i) for i in range(1, n + 1)]
    without = [_bench(_match(100 + i, ga=2, goals=((20, None, RIVAL), (70, None, RIVAL))), 1) for i in range(3)]
    frames = _frames_full(with_them + without)
    table, arrays = _scopes_for(frames, "centrales", [2024], minimum=3)[2024]
    item = arrays[(TEAM, "1,2")]
    names = line_score.LINE_FEATURES["centrales"]
    weights = np.array([0.5 if name == "ga90" else 0.0 for name in names])
    return table, arrays, item, names, weights


def test_contraste_usa_los_partidos_sin():
    _, _, item, _, weights = _contrast_case()
    d, e_on, e_off = line_score.contrast(item, "centrales", weights, {"ga90": (0.0, 1.0)})
    # on: 0 goles en 273 minutos; off: 0 minutos del resto de los partidos juntos (91 de 91 juntos) + 6 goles en 3 × 91 minutos «sin»
    assert d == pytest.approx(0.5 * (6 / 273 * 90))  # menos goles recibidos con ellos: contraste positivo
    assert e_on == pytest.approx(3.0) and e_off == pytest.approx(3.0)


def test_p_improves_nula_si_la_linea_no_tiene_senal():
    table, arrays, _, names, weights = _contrast_case()
    model = line_score.LineModel("centrales", names, weights, weights, weights, np.inf, 10.0, {}, 0, 0, (2024,), True, sigma2=1.0, tau2=0.05, tau2_z=0.5, improve_pairs=40)
    assert not model.signal_improves  # τd² no supera 1,645 errores estándar
    assert line_score.finish(table, arrays, model, 2024)["p_improves"].isna().all()
    model.tau2_z = 3.0
    assert model.signal_improves
    assert line_score.finish(table, arrays, model, 2024)["p_improves"].notna().all()


def _signal_model(names, weights):
    return line_score.LineModel("centrales", names, weights, weights, weights, np.inf, 10.0, {}, 0, 0, (2024,), True, sigma2=1.0, tau2=0.05, tau2_z=3.0, improve_pairs=40)


def test_p_improves_de_finish_usa_el_ruido_de_la_linea_y_no_da_certeza_con_3_de_3():
    table, arrays, item, names, weights = _contrast_case(3)
    model = _signal_model(names, weights)
    done = line_score.finish(table, arrays, model, 2024).set_index("player_ids")
    _, scope = line_score._scope_of(table, arrays)
    d, e_on, e_off = line_score.contrast(item, "centrales", weights, scope)
    expected = line_score.posterior_p(d, np.sqrt(model.sigma2 * (1 / e_on + 1 / e_off)), model.tau2)
    assert done.loc["1,2", "p_improves"] == pytest.approx(expected, abs=1e-12)
    assert 0.5 < done.loc["1,2", "p_improves"] < 0.9  # 3 imbatidas de 3 contra 2 goles por partido sin ellos: mejor, pero lejos de la certeza


def test_p_improves_de_finish_sube_con_mas_partidos():
    probs = []
    for n in (3, 8):
        table, arrays, _, names, weights = _contrast_case(n)
        probs.append(line_score.finish(table, arrays, _signal_model(names, weights), 2024).set_index("player_ids").loc["1,2", "p_improves"])
    assert probs[0] < probs[1]


def test_mitades_equilibradas_por_localia():
    home = np.array([True, False] * 5)
    a, b = line_score.balanced_halves(home, 10)
    assert sorted(np.concatenate([a, b]).tolist()) == list(range(10)) and not set(a) & set(b)
    assert abs(home[a].sum() - home[b].sum()) <= 1 and abs(len(a) - len(b)) <= 1
    a0, b0 = line_score._halves(10)
    assert home[a0].all() and not home[b0].any()  # la partición por fecha mete todos los de local en una mitad


def test_estimador_no_sale_negativo_por_la_ventaja_de_local():
    """El «con» empieza de local y el «sin» de visita (alternando): por fecha, la mitad A cruza «con» de local contra «sin» de visita y la B al revés, y la ventaja de
    local entra con signo opuesto en dA y dB. Con mitades equilibradas por localía el estimador de τd² recupera la dispersión real (positiva)."""
    rng = np.random.default_rng(5)
    m, n, k, edge, tau = 1500, 8, 8, 0.8, 0.3
    true = rng.normal(scale=tau, size=m)
    home_with, home_without = np.array([True, False] * 4), np.array([False, True] * 4)
    results = {}
    for name, split in (("fecha", lambda h: line_score._halves(len(h))), ("equilibrada", lambda h: line_score.balanced_halves(h, len(h)))):
        (ia, ib), (ja, jb) = split(home_with), split(home_without)
        dA, dB = [], []
        for c in range(m):
            y_with = true[c] + edge * home_with + rng.normal(scale=1.0, size=n)
            y_without = edge * home_without + rng.normal(scale=1.0, size=k)
            dA.append(y_with[ia].mean() - y_without[ja].mean())
            dB.append(y_with[ib].mean() - y_without[jb].mean())
        var = np.full(m, 1 / 4 + 1 / 4)
        results[name] = line_score.improvement_scale(np.array(dA), np.array(dB), var, var)[1]
    assert results["fecha"] < 0  # el defecto: la localía hunde el producto aunque haya señal
    assert results["equilibrada"] == pytest.approx(tau**2, abs=0.03) and results["equilibrada"] > 0


def test_error_de_tau_por_conglomerados_es_mas_ancho_si_las_combinaciones_comparten_partidos():
    rng = np.random.default_rng(8)
    clusters = np.repeat(np.arange(60), 10)  # 10 combinaciones por equipo-temporada con el mismo ruido de equipo
    shared_a, shared_b = rng.normal(size=60)[clusters], rng.normal(size=60)[clusters]
    dA, dB = 0.2 + shared_a + 0.3 * rng.normal(size=600), 0.2 + shared_b + 0.3 * rng.normal(size=600)
    var = np.full(600, 0.5)
    _, tau_iid, z_iid = line_score.improvement_scale(dA, dB, var, var)
    _, tau_cl, z_cl = line_score.improvement_scale(dA, dB, var, var, clusters)
    assert tau_iid == pytest.approx(tau_cl) and abs(z_cl) < abs(z_iid)  # mismo τd², error más honesto


# --- tercera revisión: k y τd² fuera de muestra, umbral, tope, equivalencia, variables por línea, poda ---------------


def test_variables_candidatas_describen_cada_linea():
    assert set(line_score.LINE_FEATURES["centrales"]) == {"ga_pg", "xga90", "sa90", "ga90", "clean_sheet_share"}  # solo defensa: sin goles a favor
    assert not {"gf90", "xgf90", "gf_pg"} & set(line_score.LINE_FEATURES["centrales"])
    assert set(line_score.LINE_FEATURES["medios"]) == set(line_score.LINE_FEATURES["trios"]) == {"points_pg", "sf90", "xgf90", "member_assists90", "xgd90"}
    assert {"member_goals90", "member_shots90", "member_xg90", "gf90", "xgf90", "xgd90"} <= set(line_score.LINE_FEATURES["delanteros"])
    for line, names in line_score.LINE_FEATURES.items():
        assert line_score.BASELINE[line] in names and line_score.PRIOR_ALTERNATIVE[line] in names


def test_regla_del_error_estandar_marca_equivalencia():
    same = line_score.validate(_synthetic_obs(true=(0.0, 0.5, 0.0)))  # la única señal es la métrica actual: el modelo rinde igual
    assert same["equivalent_to_current_metric"] is True and same["beats_current_metric"] is False
    better = line_score.validate(_synthetic_obs())  # señal fuerte en otras variables
    assert better["beats_current_metric"] is True and better["equivalent_to_current_metric"] is False
    assert better["cv_spearman_diff_mean"] > better["cv_spearman_diff_se"] > 0


def test_validate_expone_los_pesos_de_cada_pliegue():
    report = line_score.validate(_synthetic_obs(n_per=40))
    assert set(report["fold_coefs"]) == {2022, 2023, 2024, 2025, 2026} and all(len(c) == 3 for c in report["fold_coefs"].values())


def test_k_y_tau_usan_los_pesos_del_pliegue():
    fold = {2022: np.array([1.0, 0.0]), 2023: np.array([0.0, 1.0])}
    final = np.array([0.5, 0.5])
    assert line_score._fold_weights(fold, 2022, final).tolist() == [1.0, 0.0]
    assert line_score._fold_weights(fold, 2024, final).tolist() == [0.5, 0.5]  # sin pliegue: los finales


def _league_signal(seed=13, seasons=(2022, 2023, 2024), teams=12, matches=16):
    """Liga sintética con nivel defensivo persistente por equipo (señal entre mitades) y un partido de cada tres sin el central titular (5 partidos «sin»)."""
    rng = np.random.default_rng(seed)
    out, match_id = [], 1
    for season in seasons:
        for t in range(teams):
            base, level = 100 * (t + 1), 0.3 + 0.15 * t
            for k in range(matches):
                c1 = base + 11 if k % 3 == 2 else base + 1
                ga = int(rng.poisson(level + (0.6 if c1 != base + 1 else 0.0)))
                out.append({"season": season, "match_id": match_id, "team_id": base, "formation": "4-3-3", "gf": int(rng.poisson(1.2)), "ga": ga,
                            "starters": [(900 + t, "G", 50.0, 90), (base + 3, "D", 8.0, 90), (base + 4, "D", 92.0, 90), (c1, "D", 38.0, 90), (base + 2, "D", 62.0, 90),
                                         (base + 5, "M", 50.0, 90), (base + 6, "M", 50.0, 90), (base + 7, "M", 50.0, 90), (base + 8, "F", 50.0, 90), (base + 9, "F", 50.0, 90)]})
                match_id += 1
    return out


def test_k_y_tau_fuera_de_muestra_en_fit_line(monkeypatch):
    """``fit_line`` calcula el puntaje y el contraste de las mitades con los pesos del pliegue de su temporada: con pesos de pliegue nulos k = K_MAX y no hay contraste;
    con los de verdad, k < K_MAX y sí hay pares (la prueba distingue las dos cosas)."""
    from tests.test_lines import _frames as frames_basic

    scopes = _scopes_for(frames_basic(_league_signal()), "centrales", [2022, 2023, 2024])
    honest = line_score.fit_line("centrales", scopes)
    assert honest.k < line_score.K_MAX and honest.improve_pairs > 0
    real_validate = line_score.validate

    def zero_folds(obs, fitter=line_score.fit_fold):
        report = real_validate(obs, fitter)
        report["fold_coefs"] = {season: np.zeros(obs.X.shape[1]) for season in report["fold_coefs"]}
        return report

    monkeypatch.setattr(line_score, "validate", zero_folds)
    model = line_score.fit_line("centrales", scopes)
    assert model.k == line_score.K_MAX
    assert model.improve_pairs == 0


def test_fit_line_poda_los_pesos(monkeypatch):
    from tests.test_lines import _frames as frames_basic

    scopes = _scopes_for(frames_basic(_league_signal()), "centrales", [2022, 2023, 2024])
    p = len(line_score.LINE_FEATURES["centrales"])
    monkeypatch.setattr(line_score, "ridge", lambda X, y, w, lam, prior, nonneg=False: (np.array([0.5, 0.001] + [0.0] * (p - 2)), 0.0))
    assert line_score.fit_line("centrales", scopes).weights[1] == 0.0


def test_regla_del_error_estandar_en_el_limite():
    small = np.array([0.02, -0.01, 0.03, 0.0, 0.01])  # media 0,01, error estándar ≈ 0,007: supera 0 y también el error estándar
    mean, se, beats, equivalent = line_score.compare_to_current(small, 0.69, 0.70)
    assert mean > se and beats and not equivalent
    noisy = np.array([0.20, -0.15, 0.10, -0.20, 0.10])  # media positiva pero dentro del ruido
    mean, se, beats, equivalent = line_score.compare_to_current(noisy, 0.69, 0.70)
    assert 0 < mean < se and not beats and equivalent  # «gap > 0» la daría por mejor; la regla del error estándar, no
    worse = np.array([-0.30, -0.25, -0.35, -0.28, -0.32])
    assert line_score.compare_to_current(worse, 0.75, 0.70)[2:] == (False, False)


def test_umbral_de_senal_con_correccion_por_cuatro_lineas():
    assert line_score.Z_SIGNAL == pytest.approx(2.24)
    names = line_score.LINE_FEATURES["centrales"]
    w = np.ones(len(names))
    weak = line_score.LineModel("centrales", names, w, w, w, np.inf, 10.0, {}, 0, 0, (2024,), True, sigma2=1.0, tau2=0.05, tau2_z=2.0, improve_pairs=40)
    assert not weak.signal_improves  # pasaba con 1,645, ya no
    weak.tau2_z = 2.3
    assert weak.signal_improves


def test_p_improves_se_topea_en_90_y_lo_marca():
    table, arrays, _, names, weights = _contrast_case(20)  # 20 imbatidas: la probabilidad cruda supera 0,9
    model = line_score.LineModel("centrales", names, weights, weights, weights, np.inf, 10.0, {}, 0, 0, (2024,), True, sigma2=1.0, tau2=2.0, tau2_z=5.0, improve_pairs=40)
    done = line_score.finish(table, arrays, model, 2024).set_index("player_ids")
    assert done.loc["1,2", "p_improves"] == pytest.approx(0.90) and done.loc["1,2", "p_improves_capped"] == 1
    assert done["p_improves"].between(0.10, 0.90).all()


def test_poda_de_pesos_diminutos():
    assert line_score.prune(np.array([0.22, 0.0004, 0.003, 0.05])).tolist() == [0.22, 0.0, 0.0, 0.05]
    names = line_score.LINE_FEATURES["medios"]
    model = line_score.LineModel("medios", names, line_score.prune(np.array([0.0015, 0.0004, 0.0, 0.0, 0.22])), np.zeros(5), np.zeros(5), np.inf, 5.0, {}, 0, 0, (2024,), True)
    assert model.single_variable


REAL_LINES = ("centrales", "medios", "trios", "delanteros")


def test_top5_de_la_carrera_no_lo_dominan_combinaciones_cortas_si_hay_release():
    """Con el release real: en el top 5 de la carrera de cada línea, a lo sumo una combinación tiene menos de 5 partidos efectivos."""
    needed = ["player_stints", "player_match", "average_positions", "lineups", "team_match", "match_incidents", "shot_events"]
    if not all((REAL / f"{name}.parquet").exists() for name in needed):
        pytest.skip("no hay release real en gronestats/data/Liga 1 Peru/web/current")
    t = {name: pd.read_parquet(REAL / f"{name}.parquet") for name in needed}
    for line in REAL_LINES:
        table = lines.rank_lines(t["player_stints"], t["player_match"], t["average_positions"], t["lineups"], t["team_match"], line=line, season=None, n_boot=50,
                                 incidents=t["match_incidents"], shots=t["shot_events"])
        top = table.sort_values("order").head(5)
        assert int((top["n_effective"] < 5).sum()) <= 1, (line, top[["player_ids", "matches", "n_effective"]].to_dict("records"))
