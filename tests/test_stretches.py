"""Pruebas del módulo de tramos (``gronestats/analysis/stretches.py``): una por regla, con partidos sintéticos de resultado conocido."""

from __future__ import annotations

import math

import pandas as pd
import pytest

from gronestats.analysis.stretches import (
    MATCH_END,
    StretchRules,
    assess,
    clock_key,
    league_stretches,
    match_stretches,
    on_off,
    on_off_table,
    stretch_momentum,
    team_stretches,
    validity_report,
)

HOME, AWAY = 100, 200
MATCH = {"season": 2025, "match_id": 1, "home_id": HOME, "away_id": AWAY}
MINUTES = [float(m) for m in range(1, 46)] + [45.5] + [float(m) for m in range(46, 91)] + [90.5]


def side(team: int, subs=(), reds=(), source="sofascore", review=False, match_id=1, base=0) -> list[dict]:
    """Once titulares (ids ``base+1..base+11``) y los cambios ``(sale, entra, minuto)`` y rojas ``(jugador, minuto)``."""
    out = {player: (minute, "cambio") for player, _, minute in subs}
    out.update({player: (minute, "expulsion") for player, minute in reds})
    rows = []
    for player in range(base + 1, base + 12):
        minute_out, reason = out.get(player, (None, None))
        rows.append({"season": 2025, "match_id": match_id, "team_id": team, "player_id": player, "is_starter": True, "minute_in": 0, "minute_out": minute_out,
                     "minutes": minute_out or 90, "exit_reason": reason, "source": source, "review": review})
    for _, player, minute in subs:
        minute_out, reason = out.get(player, (None, None))
        rows.append({"season": 2025, "match_id": match_id, "team_id": team, "player_id": player, "is_starter": False, "minute_in": minute, "minute_out": minute_out,
                     "minutes": (minute_out or 90) - minute, "exit_reason": reason, "source": source, "review": review})
    return rows


def stints(*sides: list[dict]) -> pd.DataFrame:
    frame = pd.DataFrame([row for rows in sides for row in rows])
    return frame.astype({"minute_in": "Int64", "minute_out": "Int64", "minutes": "Int64", "is_starter": "boolean", "exit_reason": "string", "source": "string"})


def momentum(value=lambda m: 0.0, match_id=1) -> pd.DataFrame:
    return pd.DataFrame({"season": 2025, "match_id": match_id, "minute": MINUTES, "value": [float(value(m)) for m in MINUTES]})


def incidents(rows=(), match_id=1) -> pd.DataFrame:
    columns = ["season", "match_id", "type", "class", "minute", "added_time", "effective_minute", "is_home", "team_id", "player_id", "player_in_id", "player_out_id"]
    frame = pd.DataFrame([{**{c: None for c in columns}, "season": 2025, "match_id": match_id, **row} for row in rows], columns=columns)
    return frame.astype({"minute": "Int64", "added_time": "Int64", "effective_minute": "Int64", "player_id": "Int64", "player_in_id": "Int64", "player_out_id": "Int64"})


def goal(minute: int, team: int = HOME, added=None) -> dict:
    return {"type": "goal", "class": "regular", "minute": minute, "added_time": added, "effective_minute": minute + (added or 0), "team_id": team, "is_home": team == HOME}


def build(home=(), away=(), mom=None, inc=None, rules=StretchRules()) -> pd.DataFrame:
    frame = stints(side(HOME, **dict(home)), side(AWAY, base=100, **dict(away)))
    return match_stretches(MATCH, frame, momentum() if mom is None else mom, incidents() if inc is None else inc, rules)


# --- construcción de tramos ---------------------------------------------------------------------------------------------------------------------------

def test_los_tramos_cubren_el_partido_sin_huecos_ni_solapes():
    frame = stints(side(HOME, subs=[(9, 12, 60), (10, 13, 75)]))
    out = team_stretches(frame, HOME)
    assert list(zip(out["start"], out["end"])) == [(0.0, 60.0), (60.0, 75.0), (75.0, MATCH_END)]
    assert out["duration"].sum() == pytest.approx(MATCH_END)
    assert all(a == b for a, b in zip(out["end"].iloc[:-1], out["start"].iloc[1:]))
    assert list(out["xi_size"]) == [11, 11, 11]
    assert 9 in out["lineup"].iloc[0] and 9 not in out["lineup"].iloc[1] and 12 in out["lineup"].iloc[1]


def test_cambio_doble_en_el_mismo_minuto_es_un_solo_corte():
    out = team_stretches(stints(side(HOME, subs=[(9, 12, 60), (10, 13, 60)])), HOME)
    assert list(zip(out["start"], out["end"])) == [(0.0, 60.0), (60.0, MATCH_END)]
    assert set(out["lineup"].iloc[0]) ^ set(out["lineup"].iloc[1]) == {9, 10, 12, 13}


def test_partido_sin_cambios_es_un_solo_tramo():
    out = team_stretches(stints(side(HOME)), HOME)
    assert len(out) == 1 and out["start"].iloc[0] == 0 and out["end"].iloc[0] == MATCH_END


def test_cambio_en_el_descuento_del_primer_tiempo_va_antes_del_segundo_tiempo():
    # 45+2: minuto efectivo 47 en los stints, pero en el reloj del impulso es el descuento (45.5), no el 47 del segundo tiempo
    frame = stints(side(HOME, subs=[(9, 12, 47)]))
    inc = incidents([{"type": "substitution", "class": "regular", "minute": 45, "added_time": 2, "effective_minute": 47, "team_id": HOME, "is_home": True,
                      "player_in_id": 12, "player_out_id": 9}])
    out = team_stretches(frame, HOME, inc)
    assert list(out["start"]) == [0.0, 45.5]
    assert clock_key(45, 2) == 45.5 and clock_key(90, 4) == 90.5 and clock_key(60, None) == 60.0 and clock_key(-5, None) is None


def test_cambio_en_el_descuento_final_sin_incidentes_va_al_descuento():
    out = team_stretches(stints(side(HOME, subs=[(9, 12, 93)])), HOME)
    assert list(out["start"]) == [0.0, 90.5]


# --- impulso ------------------------------------------------------------------------------------------------------------------------------------------

def test_signo_local_y_visita():
    mom = momentum(lambda m: 10.0)
    assert stretch_momentum(mom, 0, MATCH_END, is_home=True) == pytest.approx(10.0)
    assert stretch_momentum(mom, 0, MATCH_END, is_home=False) == pytest.approx(-10.0)
    out = build(mom=mom)
    assert out.loc[out["team_id"] == HOME, "momentum"].iloc[0] == pytest.approx(10.0)
    assert out.loc[out["team_id"] == AWAY, "momentum"].iloc[0] == pytest.approx(-10.0)


def test_impulso_relativo_resta_la_media_del_equipo_en_el_partido():
    mom = momentum(lambda m: 20.0 if m < 60 else -10.0)  # 60 puntos con 20 (1..45, 45.5, 46..59) y 32 con −10 (60..90, 90.5)
    out = build(home={"subs": [(9, 12, 60)]}, mom=mom)
    home = out[out["team_id"] == HOME].reset_index(drop=True)
    mean = (60 * 20.0 + 32 * -10.0) / 92
    assert home["team_momentum"].iloc[0] == pytest.approx(mean)
    assert home["momentum"].tolist() == pytest.approx([20.0, -10.0])
    assert home["relative"].tolist() == pytest.approx([20.0 - mean, -10.0 - mean])
    away = out[out["team_id"] == AWAY]
    assert away["relative"].iloc[0] == pytest.approx(0.0)  # la visita no cambió a nadie: su único tramo es su media


def test_sin_impulso_se_descarta():
    out = build(mom=momentum().iloc[0:0])
    assert not out["valid"].any() and set(out["reason"]) == {"sin_impulso"}


# --- validez ------------------------------------------------------------------------------------------------------------------------------------------

def test_tramo_corto_se_descarta_y_el_umbral_es_parametro():
    out = build(home={"subs": [(9, 12, 84)]})
    home = out[out["team_id"] == HOME].reset_index(drop=True)
    assert home["valid"].tolist() == [True, False] and home["reason"].iloc[1] == "duracion"
    relaxed = assess(out, StretchRules(min_duration=5))
    assert relaxed.loc[relaxed["team_id"] == HOME, "valid"].tolist() == [True, True]


def test_roja_propia_descarta_lo_que_sigue_y_el_xi_queda_con_diez():
    out = build(home={"reds": [(5, 50)]})
    home = out[out["team_id"] == HOME].reset_index(drop=True)
    assert list(home["start"]) == [0.0, 50.0]
    assert home["xi_size"].tolist() == [11, 10]
    assert home["valid"].tolist() == [True, False] and home["reason"].iloc[1] == "expulsion"


def test_roja_del_rival_tambien_descarta_y_se_puede_conservar():
    out = build(home={"subs": [(9, 12, 60)]}, away={"reds": [(105, 40)]})
    home = out[out["team_id"] == HOME].reset_index(drop=True)
    assert home["valid"].tolist() == [False, False]  # el primer tramo (0-60) incluye la roja del 40: ya no es 11 contra 11
    assert home["reason"].tolist() == ["expulsion", "expulsion"]
    kept = assess(out, StretchRules(rival_red_invalidates=False))
    assert kept.loc[kept["team_id"] == HOME, "valid"].tolist() == [True, True]


def test_tramo_que_termina_en_la_roja_es_valido():
    out = build(home={"subs": [(9, 12, 30)], "reds": [(5, 70)]})
    home = out[out["team_id"] == HOME].reset_index(drop=True)
    assert list(zip(home["start"], home["end"])) == [(0.0, 30.0), (30.0, 70.0), (70.0, MATCH_END)]
    assert home["valid"].tolist() == [True, True, False]


def test_gol_en_los_minutos_anteriores_al_cambio_descarta_el_tramo():
    out = build(home={"subs": [(9, 12, 60)]}, inc=incidents([goal(58, AWAY)]))
    home = out[out["team_id"] == HOME].reset_index(drop=True)
    assert home["valid"].tolist() == [True, False] and home["reason"].iloc[1] == "gol_reciente"
    lejos = build(home={"subs": [(9, 12, 60)]}, inc=incidents([goal(55, AWAY)]))
    assert lejos.loc[lejos["team_id"] == HOME, "valid"].tolist() == [True, True]
    ancho = assess(lejos, StretchRules(goal_window=5))
    assert ancho.loc[ancho["team_id"] == HOME, "valid"].tolist() == [True, False]


def test_gol_en_el_mismo_minuto_del_cambio_descarta():
    out = build(home={"subs": [(9, 12, 60)]}, inc=incidents([goal(60, HOME)]))
    assert out.loc[out["team_id"] == HOME, "reason"].tolist() == [None, "gol_reciente"]


def test_minutos_estimados_se_descartan():
    frame = stints(side(HOME, subs=[(9, 12, 60)], source="estimado"), side(AWAY, base=100))
    out = match_stretches(MATCH, frame, momentum(), incidents(), StretchRules())
    assert set(out.loc[out["team_id"] == HOME, "reason"]) == {"minutos_no_exactos"}
    assert out.loc[out["team_id"] == AWAY, "valid"].all()


def test_fila_en_revision_descarta_solo_los_tramos_que_toca():
    rows = side(HOME, subs=[(9, 12, 30), (10, 13, 70)])
    for row in rows:
        if row["player_id"] == 13:
            row["review"] = True  # entró al 70 con un minuto dudoso: el tramo que termina en el 70 y el que empieza ahí
    out = match_stretches(MATCH, stints(rows, side(AWAY, base=100)), momentum(), incidents(), StretchRules())
    home = out[out["team_id"] == HOME].reset_index(drop=True)
    assert home["valid"].tolist() == [True, False, False]
    assert home["reason"].tolist() == [None, "minutos_no_exactos", "minutos_no_exactos"]


def test_xi_incompleto_se_descarta():
    rows = [row for row in side(HOME) if row["player_id"] != 11]  # falta un titular en los datos
    out = match_stretches(MATCH, stints(rows, side(AWAY, base=100)), momentum(), incidents(), StretchRules())
    assert out.loc[out["team_id"] == HOME, "reason"].tolist() == ["xi_incompleto"]


def test_informe_de_validez_cuenta_por_regla():
    frame = pd.concat([
        build(home={"subs": [(9, 12, 84)]}),  # local: 0-84 válido, 84-91 corto; visita: válido
        match_stretches({**MATCH, "match_id": 2}, stints(side(HOME, match_id=2, source="estimado"), side(AWAY, base=100, match_id=2)), momentum(match_id=2), incidents(match_id=2), StretchRules()),
    ], ignore_index=True)
    report = validity_report(frame, StretchRules()).set_index("regla")
    assert report.loc["total", "tramos"] == 5
    assert report.loc["duracion", "descartados_por_regla"] == 1
    assert report.loc["minutos_no_exactos", "descartados_por_regla"] == 1
    assert report.loc["final", "tramos"] == 3
    assert report.loc["final", "partidos"] == 2  # los dos partidos conservan algún tramo válido
    assert report.loc["final", "equipo_partido_con_dos"] == 0  # nadie tiene dos tramos válidos en el mismo partido


# --- con y sin un jugador --------------------------------------------------------------------------------------------------------------------------------

def _season(n_matches: int, minute: int = 60, companions: int = 0, up: float = 10.0) -> pd.DataFrame:
    """``n_matches`` partidos en que el jugador 9 del local sale al ``minute`` (con ``companions`` compañeros más a la vez); el impulso del local es ``up`` con él y ``−up`` sin él."""
    frames = []
    for match_id in range(1, n_matches + 1):
        subs = [(9, 12, minute)] + [(9 + k, 12 + k, minute) for k in range(1, companions + 1)]
        frame = stints(side(HOME, subs=subs, match_id=match_id), side(AWAY, base=100, match_id=match_id))
        mom = momentum(lambda m: up if m < minute else -up, match_id=match_id)
        frames.append(match_stretches({**MATCH, "match_id": match_id}, frame, mom, incidents(match_id=match_id), StretchRules()))
    return pd.concat(frames, ignore_index=True)


def test_con_y_sin_con_datos_suficientes():
    result = on_off(_season(6), 9, StretchRules())
    assert result.status == "ok"
    assert result.n_matches == 6
    assert result.minutes_with == pytest.approx(6 * 60) and result.minutes_without == pytest.approx(6 * 31)
    shrink = 6 / (6 + StretchRules().shrink)
    assert result.effect == pytest.approx(20.0 * shrink)  # +10 con él, −10 sin él, todos los partidos iguales: intervalo de ancho cero
    assert result.low == pytest.approx(result.effect) and result.direction == "mayor"


def test_con_y_sin_pocos_partidos_no_informa():
    result = on_off(_season(4), 9, StretchRules())
    assert result.status == "sin_datos_suficientes" and "partidos" in result.reasons
    assert result.effect is None and result.direction is None


def test_con_y_sin_pocos_minutos_sin_el_no_informa():
    result = on_off(_season(6, minute=85), 9, StretchRules(min_duration=5))  # 6 minutos sin él por partido (85 a 91): 6 × 6 = 36 ≥ 30
    assert result.status == "ok"
    short = on_off(_season(6, minute=87), 9, StretchRules(min_duration=4))  # 4 minutos sin él por partido: 24 < 30
    assert short.status == "sin_datos_suficientes" and "minutos_sin" in short.reasons


def test_con_y_sin_cambio_triple_se_atribuye_al_bloque():
    result = on_off(_season(6, companions=2), 9, StretchRules())  # sale con dos compañeros a la vez: es el bloque
    assert result.status == "sin_datos_suficientes"
    assert result.block_matches == 6 and result.n_matches == 0


def test_con_y_sin_cambio_doble_cuenta_salvo_que_se_pida_cambio_solo():
    assert on_off(_season(6, companions=1), 9, StretchRules()).status == "ok"  # «sin más de un compañero a la vez»: uno sí
    strict = on_off(_season(6, companions=1), 9, StretchRules(max_companions=0))
    assert strict.status == "sin_datos_suficientes" and strict.block_matches == 6


def test_con_y_sin_jugador_que_no_cambia_no_tiene_comparacion():
    result = on_off(_season(6), 1, StretchRules())  # titular los 90 en todos
    assert result.status == "sin_datos_suficientes" and result.n_matches == 0


def test_con_y_sin_intervalo_que_cruza_cero_no_dice_direccion():
    frames = []
    for match_id, up in enumerate([10, -10, 10, -10, 10, -10], start=1):
        frame = stints(side(HOME, subs=[(9, 12, 60)], match_id=match_id), side(AWAY, base=100, match_id=match_id))
        frames.append(match_stretches({**MATCH, "match_id": match_id}, frame, momentum(lambda m, up=up: up if m < 60 else -up, match_id=match_id), incidents(match_id=match_id), StretchRules()))
    result = on_off(pd.concat(frames, ignore_index=True), 9, StretchRules())
    assert result.status == "ok" and result.low < 0 < result.high and result.direction is None


def test_tabla_de_con_y_sin_cuenta_a_todos():
    table = on_off_table(_season(6), StretchRules())
    row = table.set_index("player_id").loc[9]
    assert row["status"] == "ok" and row["n_matches"] == 6
    assert table.set_index("player_id").loc[12, "status"] == "ok"  # el que entra es el espejo: sin él +10, con él −10
    assert table.set_index("player_id").loc[12, "effect"] < 0


def test_league_stretches_recorre_todos_los_partidos():
    frame = stints(side(HOME, subs=[(9, 12, 60)]), side(AWAY, base=100))
    matches = pd.DataFrame([MATCH])
    out = league_stretches(matches, frame, momentum(lambda m: 5.0), incidents(), StretchRules())
    assert len(out) == 3 and set(out["match_id"]) == {1}
    assert not math.isnan(out["relative"].iloc[0])
