"""Receta fija para «¿el equipo X jugó peor en la temporada A que en B?» (E8 del plan de respuesta rápida).

Los datos son sintéticos y de resultado conocido: el equipo 1 juega contra rivales 2..7 y cada rival recibe la fila espejo, así ``team_season`` tiene liga.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from gronestats.analysis.season_compare import (
    NO_DIFFERENCE,
    PARTLY,
    VERDICT_BETTER,
    VERDICT_WORSE,
    MetricDiff,
    SeasonComparison,
    compare_seasons,
    is_borderline,
    render_markdown,
)

REFERENCE = [2023, 2024, 2025]
TARGET = [2026]


def _season_rows(season: int, gf: list[int], ga: list[int], *, xg=None, xga=None, npxga=None, pen_goals_against=None, first_id: int = 0) -> list[dict]:
    rows = []
    for index, (scored, conceded) in enumerate(zip(gf, ga)):
        match_id = season * 1000 + first_id + index
        opp = 2 + index % 6
        own_xg = float(scored) if xg is None else xg[index]
        own_xga = float(conceded) if xga is None else xga[index]
        own_npxga = own_xga if npxga is None else npxga[index]
        own_pga = 0 if pen_goals_against is None else pen_goals_against[index]
        tournament = "Apertura" if index < len(gf) // 2 else "Clausura"
        for team, opp_id, f, a, x, xa, npa, pga, home in (
            (1, opp, scored, conceded, own_xg, own_xga, own_npxga, own_pga, index % 2 == 0),
            (opp, 1, conceded, scored, own_xga, own_xg, own_xg, 0, index % 2 == 1),
        ):
            rows.append({
                "season": season, "tournament": tournament, "match_id": match_id, "team_id": team, "opp_id": opp_id, "is_home": home,
                "gf": f, "ga": a, "points": 3 if f > a else (1 if f == a else 0), "clean_sheet": a == 0,
                "xg": x, "xga": xa, "npxg": x, "npxga": npa, "xpts": np.nan if (pd.isna(x) or pd.isna(xa)) else 1.5 + 0.5 * (x - xa),
                "pens_for": 0, "pens_against": pga, "pen_goals_for": 0, "pen_goals_against": pga,
            })
    return rows


def _frame(per_season: dict[int, dict]) -> pd.DataFrame:
    rows = []
    for season, spec in per_season.items():
        rows += _season_rows(season, **spec)
    frame = pd.DataFrame(rows)
    for column in ("pens_for", "pens_against", "pen_goals_for", "pen_goals_against"):
        frame[column] = frame[column].astype("Int64")
    return frame


def _repeat(pattern: list[int], n: int = 30) -> list[int]:
    return (pattern * n)[:n]


def _defense_worse() -> pd.DataFrame:
    spec = {season: {"gf": _repeat([1, 2]), "ga": _repeat([0, 1])} for season in REFERENCE}
    spec[2026] = {"gf": _repeat([1, 2]), "ga": _repeat([2, 1])}
    return _frame(spec)


def _same() -> pd.DataFrame:
    return _frame({season: {"gf": _repeat([1, 2, 0]), "ga": _repeat([0, 1, 1])} for season in [*REFERENCE, 2026]})


def test_defensa_peor_por_construccion_da_si_por_la_defensa():
    result = compare_seasons(_defense_worse(), 1, TARGET, REFERENCE, n_boot=2000, seed=1)
    assert isinstance(result, SeasonComparison)
    assert result.verdict == VERDICT_WORSE == "SÍ, peor"
    gd = result.metrics["gd"]
    assert gd.diff == pytest.approx(-1.0)
    assert gd.ci_high < 0
    assert result.metrics["ga"].diff == pytest.approx(1.0)
    assert result.components["defensa"] == "peor"
    assert result.components["ataque"] == "sin diferencia"
    assert "diferencia de gol" in result.verdict_reason.lower()
    assert "defensa" in result.verdict_reason.lower()


def test_p_de_permutacion_bilateral_y_unilateral_hacia_peor():
    result = compare_seasons(_defense_worse(), 1, TARGET, REFERENCE, n_boot=2000)
    ga, gf = result.metrics["ga"], result.metrics["gf"]
    assert ga.p_perm < 0.01 and ga.p_perm_worse < 0.01
    assert gf.p_perm > 0.5  # misma distribución: bilateral grande
    assert 0.2 < gf.p_perm_worse < 0.8  # unilateral «peor» ≈ 0,5 si no hay diferencia
    better = compare_seasons(_defense_worse(), 1, [2023], [2026], n_boot=2000).metrics["ga"]
    assert better.p_perm_worse > 0.99  # la referencia concede más: nada indica que el objetivo sea peor
    assert math.isnan(result.metrics["points_minus_xpts"].p_perm_worse)  # descriptiva: sin dirección


def _metric(ci_low: float, ci_high: float, boot_sd: float) -> MetricDiff:
    return MetricDiff("gd", "Diferencia de gol", 0.5, 1.0, (ci_low + ci_high) / 2, ci_low, ci_high, 0.05, 0.05, 34, 105, True, 0.03, boot_sd)


def test_extremo_del_ic_pegado_al_cero_es_frontera():
    # error Monte Carlo del percentil 97,5 con 10.000 remuestreos y sd 0,33: ≈0,009; frontera = 2 errores
    assert is_borderline(_metric(-1.0, -0.001, 0.33), 10000)
    assert is_borderline(_metric(-0.9, 0.004, 0.33), 10000)
    assert not is_borderline(_metric(-1.3, -0.04, 0.33), 10000)
    assert not is_borderline(_metric(-1.3, 0.5, 0.33), 10000)
    assert is_borderline(_metric(-1.3, -0.04, 0.33), 200)  # con pocos remuestreos el mismo extremo ya no es fiable


def test_veredicto_claro_no_es_frontera():
    result = compare_seasons(_defense_worse(), 1, TARGET, REFERENCE, n_boot=2000)
    assert result.borderline is False
    assert not any("borde" in warning for warning in result.warnings)


def test_espejo_mejor_da_no():
    spec = {season: {"gf": _repeat([1, 2]), "ga": _repeat([2, 1])} for season in REFERENCE}
    spec[2026] = {"gf": _repeat([1, 2]), "ga": _repeat([0, 1])}
    result = compare_seasons(_frame(spec), 1, TARGET, REFERENCE, n_boot=2000)
    assert result.verdict == VERDICT_BETTER == "NO, mejor"
    assert result.components["defensa"] == "mejor"


def test_sin_diferencia():
    result = compare_seasons(_same(), 1, TARGET, REFERENCE, n_boot=2000)
    assert result.verdict == NO_DIFFERENCE == "sin diferencia distinguible"
    assert result.metrics["gd"].diff == pytest.approx(0.0)
    assert result.components == {"ataque": "sin diferencia", "defensa": "sin diferencia"}


def test_si_la_dg_no_decide_decide_la_xgd():
    # mismos goles, pero el xG propio cae 0,8 por partido con poca varianza: peor por rendimiento subyacente
    spec = {season: {"gf": _repeat([1, 2, 0]), "ga": _repeat([0, 1, 1]), "xg": _repeat_f([1.4, 1.6]), "xga": _repeat_f([0.6, 0.8])} for season in REFERENCE}
    spec[2026] = {"gf": _repeat([1, 2, 0]), "ga": _repeat([0, 1, 1]), "xg": _repeat_f([0.6, 0.8]), "xga": _repeat_f([0.6, 0.8])}
    result = compare_seasons(_frame(spec), 1, TARGET, REFERENCE, n_boot=2000)
    assert result.metrics["gd"].ci_low < 0 < result.metrics["gd"].ci_high
    assert result.metrics["xgd"].ci_high < 0
    assert result.verdict == VERDICT_WORSE
    assert "xg" in result.verdict_reason.lower()
    assert result.components["ataque"] == "peor"


def _repeat_f(pattern: list[float], n: int = 30) -> list[float]:
    return (pattern * n)[:n]


def test_ataque_mejor_y_defensa_peor_se_compensan_en_parte():
    spec = {season: {"gf": _repeat([1, 2]), "ga": _repeat([0, 1])} for season in REFERENCE}
    spec[2026] = {"gf": _repeat([2, 3]), "ga": _repeat([1, 2])}
    result = compare_seasons(_frame(spec), 1, TARGET, REFERENCE, n_boot=2000)
    assert result.verdict == PARTLY == "EN PARTE"
    assert result.components == {"ataque": "mejor", "defensa": "peor"}
    assert "ataque" in result.verdict_reason and "defensa" in result.verdict_reason


def test_los_puntos_nunca_deciden():
    # referencia: siempre 1-0 (3 pts). Objetivo: mitad 0-1 y mitad 3-0 (1,5 pts): misma DG media, puntos claramente peores
    spec = {season: {"gf": _repeat([1]), "ga": _repeat([0])} for season in REFERENCE}
    spec[2026] = {"gf": _repeat([0, 3]), "ga": _repeat([1, 0])}
    result = compare_seasons(_frame(spec), 1, TARGET, REFERENCE, n_boot=2000)
    points = result.metrics["points"]
    assert points.ci_high < 0  # los puntos sí bajan de forma significativa
    assert result.verdict != VERDICT_WORSE
    assert "puntos" in result.verdict_reason.lower()


def test_descomposicion_de_goles_en_contra_suma_la_brecha():
    pen = _repeat([1, 0, 0])  # 1 de cada 3 partidos con gol de penal en contra
    spec = {season: {"gf": _repeat([1, 2]), "ga": _repeat([0, 1]), "xga": _repeat_f([0.4, 0.7])} for season in REFERENCE}
    spec[2026] = {"gf": _repeat([1, 2]), "ga": _repeat([2, 1, 1]), "xga": _repeat_f([1.3, 0.9, 0.5]), "npxga": _repeat_f([0.5, 0.9, 0.5]), "pen_goals_against": pen}
    result = compare_seasons(_frame(spec), 1, TARGET, REFERENCE, n_boot=500)
    parts = result.ga_decomposition
    assert parts.gap == pytest.approx(result.metrics["ga"].diff)
    assert parts.penalties + parts.npxga + parts.finishing == pytest.approx(parts.gap)
    assert parts.penalties == pytest.approx(1 / 3)
    assert parts.npxga == pytest.approx((0.5 + 0.9 + 0.5) / 3 - 0.55)
    assert sum(parts.shares.values()) == pytest.approx(1.0)


def test_reproducible_con_la_misma_semilla():
    frame = _defense_worse()
    a = compare_seasons(frame, 1, TARGET, REFERENCE, n_boot=1000, seed=7)
    b = compare_seasons(frame, 1, TARGET, REFERENCE, n_boot=1000, seed=7)
    c = compare_seasons(frame, 1, TARGET, REFERENCE, n_boot=1000, seed=8)
    for name in a.metrics:
        assert (a.metrics[name].ci_low, a.metrics[name].ci_high, a.metrics[name].p_perm) == (b.metrics[name].ci_low, b.metrics[name].ci_high, b.metrics[name].p_perm)
    assert any(a.metrics[name].ci_low != c.metrics[name].ci_low for name in a.metrics)


def test_tolera_xg_nulo_y_reporta_n():
    frame = _defense_worse()
    target_rows = frame.index[(frame["season"] == 2026) & (frame["team_id"] == 1)][:5]
    frame.loc[target_rows, ["xg", "xga", "npxga", "xpts"]] = np.nan
    frame.loc[target_rows, ["pens_against", "pen_goals_against"]] = pd.NA
    result = compare_seasons(frame, 1, TARGET, REFERENCE, n_boot=500)
    assert result.metrics["xg"].n_target == 25
    assert result.metrics["gf"].n_target == 30
    assert not math.isnan(result.metrics["xg"].diff)
    assert result.ga_decomposition.n_target == 25
    assert any("xG" in warning for warning in result.warnings)


def test_temporadas_con_puesto_z_y_azar():
    result = compare_seasons(_defense_worse(), 1, TARGET, REFERENCE, n_boot=200)
    seasons = result.seasons.set_index("season")
    assert list(seasons.index) == [2023, 2024, 2025, 2026]
    assert seasons.loc[2026, "group"] == "objetivo"
    assert seasons.loc[2026, "ga"] == pytest.approx(1.5)
    assert {"z_gd", "rank_gd", "pool", "xpts", "points_minus_xpts"} <= set(seasons.columns)
    assert seasons.loc[2026, "points_minus_xpts"] == pytest.approx(seasons.loc[2026, "points"] - seasons.loc[2026, "xpts"])
    assert seasons.loc[2026, "pool"] == 7


def test_temporada_parcial_y_pocos_partidos_avisan():
    spec = {season: {"gf": _repeat([1, 2]), "ga": _repeat([0, 1])} for season in REFERENCE}
    spec[2026] = {"gf": _repeat([1, 2], 8), "ga": _repeat([2, 1], 8)}
    frame = _frame(spec)
    # el rival 2 juega 30 partidos en 2026: el equipo 1, con 8, tiene la temporada a medias
    extra = _season_rows(2026, _repeat([1], 30), _repeat([1], 30), first_id=500)
    extra = pd.DataFrame(extra).assign(team_id=lambda f: f["team_id"].replace({1: 99}), opp_id=lambda f: f["opp_id"].replace({1: 99}))
    frame = pd.concat([frame, extra], ignore_index=True)
    result = compare_seasons(frame, 1, TARGET, REFERENCE, n_boot=200)
    assert result.seasons.set_index("season").loc[2026, "partial"]
    assert any("parcial" in warning for warning in result.warnings)
    assert any("pocos partidos" in warning for warning in result.warnings)


def test_validaciones():
    frame = _defense_worse()
    with pytest.raises(ValueError):
        compare_seasons(frame, 1, [2025], [2024, 2025])
    with pytest.raises(ValueError):
        compare_seasons(frame, 1, [2030], REFERENCE)
    with pytest.raises(ValueError):
        compare_seasons(frame, 424242, TARGET, REFERENCE)


def test_acepta_un_entero_como_temporada():
    result = compare_seasons(_defense_worse(), 1, 2026, 2025, n_boot=200)
    assert result.target == (2026,) and result.reference == (2025,)


def test_render_markdown():
    text = render_markdown(compare_seasons(_defense_worse(), 1, TARGET, REFERENCE, n_boot=200))
    assert "SÍ, peor" in text
    assert "Penales concedidos" in text and "xGA sin penales" in text and "Finalización y portería" in text
    assert "IC95" in text
    assert "1,50" in text  # decimales con coma


def _spec(gf, ga):
    return {"gf": gf, "ga": ga}


def test_administrative_results_do_not_count_as_played_matches() -> None:
    frame = _frame({2025: _spec([1, 2] * 10, [1, 1] * 10), 2026: _spec([1, 2] * 10, [1, 1] * 10)})
    frame["administrative"] = False
    desk = frame[(frame["season"] == 2026) & (frame["team_id"] == 1)].index[:3]  # tres 3-0 de escritorio del equipo 1: sin juego, solo marcador
    frame.loc[desk, ["gf", "ga", "points", "administrative"]] = [3, 0, 3, True]
    result = compare_seasons(frame, 1, [2026], [2025], n_boot=500)
    assert result.metrics["gd"].n_target == 17 and any("administrativ" in warning for warning in result.warnings)
    assert result.seasons.set_index("season").loc[2026, "matches"] == 17


def test_the_gap_shares_are_not_published_when_the_gap_is_almost_zero() -> None:
    frame = _frame({2025: _spec([1, 2] * 10, [1, 1] * 10), 2026: _spec([1, 2] * 10, [1, 1] * 9 + [1, 2])})  # brecha de 0,05 goles por partido
    decomposition = compare_seasons(frame, 1, [2026], [2025], n_boot=500).ga_decomposition
    assert 0 < abs(decomposition.gap) < 0.1 and decomposition.shares == {}  # un porcentaje de casi nada se dispara
    wide = _frame({2025: _spec([1, 2] * 10, [1, 1] * 10), 2026: _spec([1, 2] * 10, [2, 2] * 10)})
    assert set(compare_seasons(wide, 1, [2026], [2025], n_boot=500).ga_decomposition.shares) == {"penales", "xga_sin_penales", "finalizacion"}


def test_a_borderline_verdict_is_labelled_as_a_frontier_in_the_report_and_a_firm_one_is_not() -> None:
    firm = compare_seasons(_frame({2025: _spec([1, 2] * 10, [1, 1] * 10), 2026: _spec([1, 2] * 10, [4, 4] * 10)}), 1, [2026], [2025], n_boot=500)
    assert not firm.borderline and "frontera" not in render_markdown(firm).lower().split("veredicto")[1].splitlines()[0]
    frontier = compare_seasons(_frame({2025: _spec([1, 2] * 10, [1, 1] * 10), 2026: _spec([1, 2] * 10, [1, 1] * 10)}), 1, [2026], [2025], n_boot=500)
    object.__setattr__(frontier, "borderline", True)  # el estado lo fija ``compare_seasons``; aquí se prueba solo cómo se rotula
    line = render_markdown(frontier).split("**Veredicto:")[1].splitlines()[0]
    assert "en la frontera" in line


def test_a_value_that_rounds_to_zero_is_written_without_a_sign() -> None:
    from gronestats.analysis.season_compare import _fmt

    assert _fmt(-0.0004, signed=True) == "0,00" and _fmt(0.0004, signed=True) == "0,00"
    assert _fmt(-0.67, signed=True) == "−0,67" and _fmt(0.66, signed=True) == "+0,66"
