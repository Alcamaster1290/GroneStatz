"""Estadísticas de Torneo de las líneas: variables por combinación, puntaje compuesto con pesos ajustados por ridge, encogimiento empírico y «% de mejora».

Extiende ``lines.py`` (quién forma la combinación) y ``line_minutes.py`` (el reloj y los minutos exactos) de forma aditiva. Decisiones de Alvaro (2026-12-19):
una sola pestaña «Estadísticas de Torneo»; el puntaje combina goles y xG a favor y en contra, porterías a cero, oportunidades creadas, tiros y asistencias con
pesos de un ridge que predice los puntos del equipo y se valida dejando una temporada fuera; sin etiquetas de «muestra corta»: cada combinación se ordena por
su puntaje encogido hacia la media; mínimo 3 partidos juntos como titulares.

VARIABLES (por combinación y alcance; «juntos» = los partidos en que todos los integrantes fueron titulares y jugaron al menos 45 minutos, como en ``lines.py``)

Por partido (todos los partidos juntos, también los de minutos inexactos):
- ``clean_sheets``: partidos juntos en que el equipo no recibió gol (``team_match.clean_sheet``); ``clean_sheet_share`` = ``clean_sheets`` / ``matches``.
  ``without_clean_sheet_share``: la misma proporción en los partidos «sin» (los de ``lines._without``); ``diff_clean_sheet_share`` = con − sin.
- ``points_pg``, ``ga_pg``, ``gf_pg``: puntos y goles por partido del equipo con la combinación (ya existían); ``diff_points_pg`` = con − sin.

Por minutos en cancha (solo partidos con minutos exactos de todos los integrantes, como ``line_minutes``; el reloj va de 0 a 91):
- «On» = el intervalo en que estuvieron juntos; «off» = el resto de esos partidos más los partidos «sin», enteros.
- Goles (``match_incidents`` tipo ``goal``; ``team_id`` es el equipo que suma, también en autogoles) por 90 minutos de reloj: ``on_gf90``/``on_ga90`` (ya existían).
- Tiros (``shot_events`` sin la tanda de penales; cuentan aunque falte su xG) y xG por 90 minutos **con tiros registrados** (un partido sin tiros no aporta minutos
  a estas tasas): ``on_sf``/``on_sa``/``off_sf``/``off_sa`` (conteos), ``on_sf90``, ``on_sa90``, ``off_sf90``, ``off_sa90``; el xG ya existía (``on_xgf90``...).
- ``diff_*90`` = on − off con el signo crudo (en goles, xG y tiros en contra, negativo es bueno).
- De los integrantes, solo mientras están juntos: ``member_goals`` (goles cuyo autor es un integrante; los autogoles no cuentan para nadie del equipo),
  ``member_assists`` (goles del equipo cuyo ``assist_id`` es un integrante), ``member_shots`` y ``member_xg`` (tiros y xG cuyo autor es un integrante).
  Por 90: ``member_goals90`` y ``member_assists90`` por minutos juntos; ``member_shots90`` y ``member_xg90`` por minutos juntos con tiros registrados.
- Frente al resto del equipo: ``member_goal_share`` = ``member_goals`` / goles del equipo mientras están juntos (``on_gf``), ``member_assist_share`` = asistencias / ``on_gf``,
  ``member_shot_share`` = ``member_shots`` / ``on_sf``, ``member_xg_share`` = ``member_xg`` / ``on_xgf``. ``fair_share`` = integrantes / 10 jugadores de campo: la parte que
  les tocaría si todos los titulares de campo aportaran igual. Nulas si el equipo no produjo nada mientras estaban juntos.
- **Pases clave**: no existen por jugador en el paquete (``team_stat_values.bigChanceCreated`` es del equipo por partido, y los tiros no traen pasador). No se
  inventan: las **oportunidades creadas** son los tiros y el xG del equipo mientras la combinación está junta, y las **asistencias** son el aporte individual medible.

Frente a las demás agrupaciones de la misma línea y alcance (temporada o carrera), con la población publicada (``matches`` >= mínimo):
- ``z_<v>`` = signo × (v − media) / desviación, con media y desviación **ponderadas por partidos juntos** (una combinación de 3 partidos con tasas extremas no
  agranda la escala de todas); el signo hace que **más sea mejor** en todas (en goles, xG y tiros en contra se invierte). Sin dato (p. ej. sin minutos exactos): 0, la media.
- ``pct_<v>``: percentil (0-100, más es mejor) entre las combinaciones con dato del alcance. Variables: ``FEATURES``.

PUNTAJE
- ``score`` = Σ peso_v × ``z_<v>`` sobre las variables de la línea (``LINE_FEATURES``). Sus unidades son **puntos por partido del equipo por encima del promedio de
  las combinaciones del alcance**: el modelo predice puntos.
- Los pesos salen de un ridge con «prior» en una línea base: minimiza Σ ω (y − b − z·w)² + λ ‖w − w₀‖² con **w >= 0** (las variables vienen orientadas: un peso
  negativo diría que «más goles a favor resta», un artefacto de la colinealidad). w₀ pone en una sola variable la pendiente de la regresión simple de y sobre ella
  (con piso ``PRIOR_FLOOR``: una línea base sin señal conserva su dirección, no la invierte) y cero en las demás; las candidatas son la métrica actual de la línea
  (``BASELINE``) y ``PRIOR_ALTERNATIVE`` (la xGD por 90; en centrales, que solo usan cifras defensivas, el xG en contra por 90). Pesos por debajo del 2 % del principal
  pasan a 0 (``prune``). λ = α Σω; con α → ∞ el puntaje **es** esa línea base. La línea base y α
  (``ALPHAS``) se eligen juntas por validación; empates: la métrica actual y el α más grande. Así el modelo solo se aleja de una línea base si predice mejor fuera de muestra.
  «Mejor que la métrica actual» (``compare_to_current``): el Spearman medio por temporada la supera en más de 1 error estándar de las diferencias entre temporadas y el RMSE
  es menor; si no, y no queda claramente por debajo, es «equivalente» (``equivalent_to_current_metric``) y se publica igual, dicho como equivalencia.
  Medido en 2022-2026 (2026-12-20, ``docs/plan-mejores-lineas.md``): centrales equivalente (xG en contra por 90, imbatidas, goles recibidos); medios y delanteros mejores
  (xGD por 90, con puntos por partido en medios y tiros de los dos en delanteros); tríos equivalente pero sin superar al promedio.
- **Sin tautología.** Ajustar contra el resultado de los mismos partidos daría «goles a favor menos en contra». Cada combinación de una temporada con al menos
  ``MIN_TRAIN`` partidos juntos se parte en dos mitades **equilibradas por localía** (``balanced_halves``: por fecha, alternando dentro de los de local y dentro de los
  de visita; partir en 1.º, 3.º... contra 2.º, 4.º... dejaría casi todos los de local en una mitad): las variables de una mitad predicen los puntos por
  partido del equipo en la **otra** mitad (y viceversa: dos observaciones por combinación). y se centra con la media de puntos del alcance; ω = nA·nB/(nA+nB).
- **Validación.** Dejar una temporada fuera, rotando las cinco: los pesos (y α, elegido con otra validación dejando una temporada fuera **dentro** de las cuatro de
  entrenamiento) nunca ven la temporada de prueba. Como los partidos no se comparten entre temporadas, no hay fuga por partidos compartidos entre pliegues.
  Se informa la correlación de rangos (Spearman) y la raíz del error cuadrático ponderado en la temporada de prueba, frente a dos líneas base ajustadas igual
  (pendiente en las cuatro temporadas): la métrica actual de la línea y la xGD por 90 juntos. Los pesos publicados se ajustan con las cinco temporadas y el α que
  elige la validación con las cinco. ``line_weights`` publica pesos, α, k y métricas.
- **Encogimiento.** ``score_shrunk`` = ``score`` × n_ef / (n_ef + k). n_ef (``n_effective``, ``effective_n``) son partidos **efectivos**: la exposición de cada variable con
  peso (partidos si se mide por partido; minutos exactos juntos / 91 si se mide por minutos, con tiros registrados si es de tiros o xG), promediada con |peso|. k = σ²/τ²
  por línea, empírico y en las mismas unidades: con las mitades, τ² (varianza verdadera del puntaje) es la covarianza entre el puntaje de una mitad y el de la otra
  **calculados con los pesos del pliegue que dejó fuera esa temporada** (los finales se ajustaron con esas mismas mitades e inflarían τ²), y
  σ² = Σ(sA − sB)² / Σ(1/nA + 1/nB) con n efectivos. Entre ``K_MIN`` y ``K_MAX``. Sin dato en ninguna variable con peso, ``score`` y ``score_shrunk`` son nulos.
- **Orden.** ``rank``: puesto por ``score_shrunk`` (empates comparten puesto; nulo sin puntaje). ``order``: posición única, desempatada por ``TIE_BREAK`` (promedio de los z
  de las variables de la línea con peso 0, luego más partidos, equipo e ids); la API ordena por ``order``.
- **«% de mejora».** ``improve_diff`` (``contrast``) = Σ peso_v × signo × (v_on − v_off) / desviación_v sobre las variables de equipo de la línea con peso (las de los
  integrantes no tienen «off»), en puntos por partido. Su error **no** sale de la varianza de la propia combinación (con 3 victorias de 3 sería cero y la probabilidad casi 1),
  sino del ruido por partido de la línea: se = σ·√(1/e_on + 1/e_off), con e_on/e_off las exposiciones efectivas con y sin. σ² y τd² se estiman con mitades disjuntas
  (``improvement_halves``: los partidos juntos y los «sin» de cada combinación de temporada con al menos ``MIN_TRAIN`` de cada uno, cada grupo partido con ``balanced_halves``): σ² =
  Σ(dA − dB)² / Σ(varA + varB) y τd² = media(dA·dB), con los pesos de cada pliegue (fuera de muestra) (prior centrada en 0; el producto de dos mitades con ruido independiente estima E[d²] verdadero). ``p_improves`` =
  Φ(m/s) con prior N(0, τd²) (``posterior_p``) y ``improve_diff_shrunk`` = m. **Solo se publica si la línea tiene señal** (``signal_improves``: al menos
  ``MIN_IMPROVE_PAIRS`` combinaciones con mitades y τd² mayor que ``Z_SIGNAL`` errores estándar, con el error de un bootstrap que remuestrea equipos-temporada enteros:
  las combinaciones de un equipo comparten partidos; ``Z_SIGNAL`` = 2,24 corrige por las 4 líneas); si no, ``p_improves`` es nula (no un 0,5 fingido). Lo publicado se topea
  en ``P_CAP`` = [0,10; 0,90] (90 % es alta probabilidad, no certeza) y ``p_improves_capped`` marca las filas topeadas. Medido en 2022-2026 (2026-12-20), z fuera de
  muestra: centrales 1,31, medios 2,09, tríos −0,40, delanteros 0,43: hoy no se publica en ninguna línea. ``improvement_calibration`` compara, con mitades, la probabilidad de la mitad A con la tasa de mitades B positivas.

LO QUE NO CORRIGE. Asociación, no causa: el puntaje mide al equipo con esa combinación. Las mitades de una misma temporada comparten técnico, rivales y estado
de forma, así que la validación es algo optimista para la estabilidad; la carrera mezcla temporadas (sus variables se estandarizan contra las demás
combinaciones de la carrera y usan los mismos pesos). Las variables están muy correlacionadas (goles por partido, imbatidas y goles por 90): el ridge reparte
el peso entre ellas, así que un peso pequeño no significa que la variable no importe.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import pandas as pd
from scipy import optimize, stats

from gronestats.analysis.line_minutes import MinuteContext, together_interval
from gronestats.analysis.stretches import MATCH_END, clock_key
from gronestats.analysis.teammates import CAREER, SHRINK

OUTFIELD = 10  # jugadores de campo titulares: ``fair_share`` = integrantes / 10
MIN_TRAIN = 4  # partidos juntos en una temporada para entrar al ajuste (2 por mitad)
MIN_OBS = 20  # observaciones mínimas para ajustar; con menos, el puntaje es la línea base
K_MIN, K_MAX = 1.0, 200.0
ALPHAS = (0.001, 0.003, 0.01, 0.03, 0.1, 0.3, 1.0, 3.0, 10.0, 30.0, 100.0, 300.0, 1000.0, np.inf)
PRIOR_FLOOR = 0.01  # pendiente mínima de la prior (puntos por desviación): una línea base sin señal fuera de muestra conserva su dirección, no la invierte

# conteos por partido de una combinación; los 6 primeros son del equipo (tienen «off»), los 4 últimos de los integrantes
COUNTS = ("gf", "ga", "xgf", "xga", "sf", "sa", "member_goals", "member_assists", "member_shots", "member_xg")
TEAM_COUNTS = 6
_XG_MINUTES = {"xgf", "xga", "sf", "sa", "member_shots", "member_xg"}  # tasas por minutos con tiros registrados
_CI = {name: i for i, name in enumerate(COUNTS)}

# variable -> más es mejor
FEATURES = {
    "ga_pg": False, "gf_pg": True, "points_pg": True, "clean_sheet_share": True,
    "ga90": False, "xga90": False, "sa90": False, "gf90": True, "xgf90": True, "sf90": True, "xgd90": True,
    "member_goals90": True, "member_assists90": True, "member_shots90": True, "member_xg90": True,
}
MEMBER_FEATURES = ("member_goals90", "member_assists90", "member_shots90", "member_xg90")
LINE_FEATURES = {  # solo las cifras que describen cada línea (2026-12-20): centrales = defensa; medios y tríos = creación y resultado; delanteros = ataque de los dos
    "centrales": ("ga_pg", "xga90", "sa90", "ga90", "clean_sheet_share"),
    "medios": ("points_pg", "sf90", "xgf90", "member_assists90", "xgd90"),
    "trios": ("points_pg", "sf90", "xgf90", "member_assists90", "xgd90"),
    "delanteros": ("gf_pg", "member_goals90", "member_shots90", "member_xg90", "gf90", "xgf90", "xgd90"),
}
BASELINE = {"centrales": "ga_pg", "medios": "points_pg", "trios": "points_pg", "delanteros": "gf_pg"}  # la métrica única actual de cada línea
SECOND_BASELINE = "xgd90"  # la segunda línea base de la validación (comparador en todas las líneas)
# variable candidata a llevar la prior además de la métrica actual: la xGD por 90, salvo en centrales (solo defensa), donde es el xG en contra por 90
PRIOR_ALTERNATIVE = {"centrales": "xga90", "medios": "xgd90", "trios": "xgd90", "delanteros": "xgd90"}

RAW_COLUMNS = [
    "on_sf", "on_sa", "off_sf", "off_sa", "on_sf90", "on_sa90", "off_sf90", "off_sa90",
    "diff_ga90", "diff_xga90", "diff_sa90", "diff_gf90", "diff_xgf90", "diff_sf90",
    "clean_sheets", "without_clean_sheet_share", "diff_clean_sheet_share", "diff_points_pg",
    "member_goals", "member_assists", "member_shots", "member_xg", "member_goals90", "member_assists90", "member_shots90", "member_xg90",
    "member_goal_share", "member_assist_share", "member_shot_share", "member_xg_share", "fair_share",
]
Z_COLUMNS = [f"z_{name}" for name in FEATURES]
PCT_COLUMNS = [f"pct_{name}" for name in FEATURES]
SCORE_COLUMNS = ["score", "score_shrunk", "shrink_k", "improve_diff", "improve_diff_shrunk", "p_improves", "rank_metric", "n_effective", "tie_break_z", "order",
                 "p_improves_capped"]
COLUMNS = [*RAW_COLUMNS, *Z_COLUMNS, *PCT_COLUMNS, *SCORE_COLUMNS]
WEIGHT_COLUMNS = [
    "line", "variable", "higher_is_better", "weight", "prior_weight", "baseline_weight", "is_baseline", "is_current_metric", "alpha", "alpha_infinite", "shrink_k",
    "prior_sd_improve", "improve_sigma", "improve_pairs", "improve_tau2_z",
    "n_obs", "n_combos", "train_seasons", "baseline_variable", "prior_variable",
    "cv_spearman_model", "cv_spearman_baseline", "cv_spearman_xgd", "cv_rmse_model", "cv_rmse_baseline", "cv_rmse_xgd", "cv_rmse_null",
    "cv_spearman_diff_mean", "cv_spearman_diff_se", "beats_current_metric", "equivalent_to_current_metric", "beats_null", "single_variable", "signal_score", "signal_improves", "signal", "tie_break", "cv_detail", "fallback",
]
# exposición de cada variable: partidos (por partido), minutos juntos (goles) o minutos juntos con tiros registrados (tiros y xG); en «partidos efectivos» = minutos / 91
EXPOSURE = {name: "match" for name in ("ga_pg", "gf_pg", "points_pg", "clean_sheet_share")} | {name: "min" for name in ("ga90", "gf90", "member_goals90", "member_assists90")} | {
    name: "xmin" for name in ("xga90", "sa90", "xgf90", "sf90", "xgd90", "member_shots90", "member_xg90")}
MIN_IMPROVE_PAIRS = 10  # combinaciones con mitades (>= MIN_TRAIN partidos juntos y >= MIN_TRAIN «sin») para estimar la dispersión del contraste
Z_SIGNAL = 2.24  # τd² debe superar 2,24 errores estándar (una cola, 5 % con corrección de Bonferroni por las 4 líneas) para publicar ``p_improves``
P_CAP = (0.10, 0.90)  # ``p_improves`` publicado se topea aquí: 90 % es «alta probabilidad», no certeza (``p_improves_capped`` marca las filas topeadas)
WEIGHT_PRUNE = 0.02  # los pesos por debajo del 2 % del principal se redondean a 0
TIE_BREAK = ("promedio de los z de las demás variables de la línea (las de peso 0), luego más partidos, luego equipo e ids; las combinaciones sin datos para su puntaje "
             "(rank nulo) van al final")


# --- sucesos y arreglos por partido ----------------------------------------------------------------


@dataclass
class ScoreContext:
    minutes: MinuteContext | None
    events: dict[int, tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]]  # partido -> (reloj, equipo, autor, asistente, [gol, autogol, tiro, xg])
    results: dict[tuple[int, int], tuple[float, float, float, float]]  # (partido, equipo) -> (puntos, imbatida, gf, ga)
    order: dict[tuple[int, int], tuple]  # (partido, equipo) -> clave de orden por fecha
    home: dict[tuple[int, int], bool] = field(default_factory=dict)  # (partido, equipo) -> jugó de local (para mitades equilibradas por localía)


def _int(value) -> int:
    return -1 if value is None or pd.isna(value) else int(value)


def score_context(minutes: MinuteContext | None, incidents: pd.DataFrame | None, shots: pd.DataFrame | None, results: pd.DataFrame) -> ScoreContext:
    """Los sucesos con autor y asistente de cada partido (goles de ``match_incidents`` y tiros de ``shot_events``) y el resultado de cada equipo-partido."""
    rows: list[tuple] = []
    if incidents is not None and len(incidents):
        goals = incidents[incidents["type"] == "goal"]
        classes = goals["class"] if "class" in goals else pd.Series("regular", index=goals.index)
        assists = goals["assist_id"] if "assist_id" in goals else pd.Series(pd.NA, index=goals.index)
        for row, label, assist in zip(goals.itertuples(index=False), classes, assists):
            key = clock_key(row.minute, row.added_time)
            if key is None or _int(row.team_id) < 0:
                continue
            own = float(label == "ownGoal")
            rows.append((int(row.match_id), key, int(row.team_id), -1 if own else _int(row.player_id), -1 if own else _int(assist), 1.0, own, 0.0, 0.0))
    if shots is not None and len(shots):
        valid = shots[shots["situation"].fillna("") != "shootout"]
        for row in valid.itertuples(index=False):
            key = clock_key(row.minute)
            if key is None or _int(row.team_id) < 0:
                continue
            rows.append((int(row.match_id), key, int(row.team_id), _int(row.player_id), -1, 0.0, 0.0, 1.0, 0.0 if pd.isna(row.xg) else float(row.xg)))
    events = {}
    if rows:
        frame = pd.DataFrame(rows, columns=["match_id", "key", "team", "player", "assist", "goal", "own", "shot", "xg"])
        for match_id, group in frame.groupby("match_id"):
            events[int(match_id)] = (group["key"].to_numpy(float), group["team"].to_numpy(np.int64), group["player"].to_numpy(np.int64),
                                     group["assist"].to_numpy(np.int64), group[["goal", "own", "shot", "xg"]].to_numpy(float))
    dates = results["date"] if "date" in results else pd.Series(pd.NaT, index=results.index)
    homes = results["is_home"] if "is_home" in results else pd.Series(False, index=results.index)
    outcome, order, home = {}, {}, {}
    for row, day, at_home in zip(results.itertuples(index=False), dates, homes):
        key = (int(row.match_id), int(row.team_id))
        outcome[key] = (float(row.points), float(row.clean_sheet), float(row.gf), float(row.ga))
        order[key] = (pd.Timestamp(day).value if not pd.isna(day) else 0, int(row.match_id))
        home[key] = bool(at_home) if not pd.isna(at_home) else False
    return ScoreContext(minutes, events, outcome, order, home)


def _counts(context: ScoreContext, match_id: int, team: int, members: np.ndarray, start: float, end: float, inside: bool) -> np.ndarray:
    """Los 10 conteos de ``COUNTS`` desde el equipo con los sucesos dentro (``inside``) o fuera de ``[start, end)``."""
    item = context.events.get(int(match_id))
    if item is None:
        return np.zeros(len(COUNTS))
    keys, teams, players, assists, values = item
    picked = (keys >= start) & (keys < end)
    if not inside:
        picked = ~picked
    own, rival = picked & (teams == team), picked & (teams != team)
    goal, own_goal, shot, xg = values[:, 0], values[:, 1], values[:, 2], values[:, 3]
    by_member = np.isin(players, members)
    assisted = np.isin(assists, members)
    return np.array([
        goal[own].sum(), goal[rival].sum(), xg[own].sum(), xg[rival].sum(), shot[own].sum(), shot[rival].sum(),
        (goal * (1 - own_goal))[own & by_member].sum(), goal[own & assisted].sum(), shot[own & by_member].sum(), xg[own & by_member].sum(),
    ])


@dataclass
class ComboArrays:
    """Los arreglos por partido de una combinación: los partidos juntos (ordenados por fecha) y los partidos «sin»."""
    size: int
    with_ids: np.ndarray
    on: np.ndarray  # (n, 10) conteos con la combinación junta (ceros si el partido no tiene minutos exactos)
    on_min: np.ndarray
    on_xmin: np.ndarray
    off_with: np.ndarray  # (n, 6) conteos del equipo en el resto de los partidos juntos
    off_with_min: np.ndarray
    off_with_xmin: np.ndarray
    match_with: np.ndarray  # (n, 4) puntos, imbatida, gf, ga
    exact: np.ndarray
    off_without: np.ndarray  # (k, 6)
    without_min: np.ndarray
    without_xmin: np.ndarray
    match_without: np.ndarray  # (k, 4)
    cache: dict = field(default_factory=dict)
    with_home: np.ndarray | None = None  # jugó de local en cada partido junto (mismo orden que ``with_ids``)
    without_home: np.ndarray | None = None  # ídem en los partidos «sin»


def combo_arrays(context: ScoreContext, team: int, members: list[int], with_matches: list[int], without_matches: list[int]) -> ComboArrays:
    team = int(team)
    ids = sorted((int(m) for m in with_matches), key=lambda m: context.order.get((m, team), (0, m)))
    member_array = np.array(members, dtype=np.int64)
    xg_matches = context.minutes.xg_matches if context.minutes is not None else set()
    n = len(ids)
    on, off = np.zeros((n, len(COUNTS))), np.zeros((n, TEAM_COUNTS))
    on_min, on_xmin, off_min, off_xmin = np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n)
    exact = np.zeros(n, dtype=bool)
    match_with = np.array([context.results[(m, team)] for m in ids], dtype=float).reshape(n, 4)
    for i, match_id in enumerate(ids):
        span = together_interval(context.minutes, match_id, team, members) if context.minutes is not None else None
        if span is None:
            continue
        a, b = span
        flag = float(match_id in xg_matches)
        exact[i] = True
        on[i] = _counts(context, match_id, team, member_array, a, b, True)
        off[i] = _counts(context, match_id, team, member_array, a, b, False)[:TEAM_COUNTS]
        on_min[i], on_xmin[i] = b - a, (b - a) * flag
        off_min[i], off_xmin[i] = MATCH_END - (b - a), (MATCH_END - (b - a)) * flag
    without_matches = sorted((int(m) for m in without_matches), key=lambda m: context.order.get((m, team), (0, m)))  # por fecha: las mitades del «% de mejora»
    k = len(without_matches)
    off_without, without_min, without_xmin = np.zeros((k, TEAM_COUNTS)), np.zeros(k), np.zeros(k)
    if context.minutes is not None:
        for j, match_id in enumerate(without_matches):
            off_without[j] = _counts(context, int(match_id), team, member_array, 0.0, MATCH_END + 1, True)[:TEAM_COUNTS]
            without_min[j] = MATCH_END
            without_xmin[j] = MATCH_END * float(int(match_id) in xg_matches)
    match_without = np.array([context.results[(int(m), team)] for m in without_matches], dtype=float).reshape(k, 4)
    with_home = np.array([context.home.get((m, team), False) for m in ids], dtype=bool)
    without_home = np.array([context.home.get((int(m), team), False) for m in without_matches], dtype=bool)
    return ComboArrays(len(members), np.array(ids, dtype=np.int64), on, on_min, on_xmin, off, off_min, off_xmin, match_with, exact,
                       off_without, without_min, without_xmin, match_without, with_home=with_home, without_home=without_home)


def _div(num, den, scale: float = 1.0):
    num, den = np.asarray(num, dtype=float), np.asarray(den, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(den > 0, num / np.where(den > 0, den, 1.0) * scale, np.nan)


def _on_features(on_sum: np.ndarray, on_min, on_xmin, match_sum: np.ndarray, n) -> dict[str, np.ndarray]:
    """Las variables «on» (``FEATURES``) desde sumas; admite una dimensión de réplicas delante (``on_sum`` (..., 10), ``match_sum`` (..., 4))."""
    c = lambda name: on_sum[..., _CI[name]]
    rate = lambda name: _div(c(name), on_xmin if name in _XG_MINUTES else on_min, 90.0)
    out = {
        "ga_pg": _div(match_sum[..., 3], n), "gf_pg": _div(match_sum[..., 2], n), "points_pg": _div(match_sum[..., 0], n),
        "clean_sheet_share": _div(match_sum[..., 1], n),
        "ga90": rate("ga"), "xga90": rate("xga"), "sa90": rate("sa"), "gf90": rate("gf"), "xgf90": rate("xgf"), "sf90": rate("sf"),
        "member_goals90": rate("member_goals"), "member_assists90": rate("member_assists"), "member_shots90": rate("member_shots"), "member_xg90": rate("member_xg"),
    }
    out["xgd90"] = out["xgf90"] - out["xga90"]
    return out


def _off_features(off_sum: np.ndarray, off_min, off_xmin, match_sum: np.ndarray, k) -> dict[str, np.ndarray]:
    """Las variables de equipo «off»: por minutos, el resto de los partidos juntos y los partidos «sin»; por partido, solo los partidos «sin»."""
    c = lambda name: off_sum[..., _CI[name]]
    rate = lambda name: _div(c(name), off_xmin if name in _XG_MINUTES else off_min, 90.0)
    out = {
        "ga_pg": _div(match_sum[..., 3], k), "gf_pg": _div(match_sum[..., 2], k), "points_pg": _div(match_sum[..., 0], k),
        "clean_sheet_share": _div(match_sum[..., 1], k),
        "ga90": rate("ga"), "xga90": rate("xga"), "sa90": rate("sa"), "gf90": rate("gf"), "xgf90": rate("xgf"), "sf90": rate("sf"),
    }
    out["xgd90"] = out["xgf90"] - out["xga90"]
    return out


def features(arrays: ComboArrays, index: np.ndarray | None = None) -> dict[str, float]:
    """Las variables «on» de la combinación con todos sus partidos juntos o solo con los de ``index`` (posiciones en ``with_ids``)."""
    index = np.arange(len(arrays.with_ids)) if index is None else np.asarray(index)
    values = _on_features(arrays.on[index].sum(axis=0), arrays.on_min[index].sum(), arrays.on_xmin[index].sum(), arrays.match_with[index].sum(axis=0), len(index))
    return {name: float(value) for name, value in values.items()}


def off_features(arrays: ComboArrays) -> dict[str, float]:
    off_sum = arrays.off_with.sum(axis=0) + arrays.off_without.sum(axis=0)
    values = _off_features(off_sum, arrays.off_with_min.sum() + arrays.without_min.sum(), arrays.off_with_xmin.sum() + arrays.without_xmin.sum(),
                           arrays.match_without.sum(axis=0), len(arrays.match_without))
    return {name: float(value) for name, value in values.items()}


def raw_columns(arrays: ComboArrays) -> dict[str, float]:
    """Las columnas ``RAW_COLUMNS`` de una combinación (ver el docstring del módulo)."""
    on, off = features(arrays), off_features(arrays)
    total = arrays.on.sum(axis=0)
    off_total = arrays.off_with.sum(axis=0) + arrays.off_without.sum(axis=0)
    exact = bool(arrays.exact.any())
    nan = np.nan
    cs_with = float(arrays.match_with[:, 1].sum())
    out = {
        "on_sf": float(total[_CI["sf"]]) if exact else nan, "on_sa": float(total[_CI["sa"]]) if exact else nan,
        "off_sf": float(off_total[_CI["sf"]]) if exact else nan, "off_sa": float(off_total[_CI["sa"]]) if exact else nan,
        "on_sf90": on["sf90"], "on_sa90": on["sa90"], "off_sf90": off["sf90"], "off_sa90": off["sa90"],
        "clean_sheets": cs_with, "without_clean_sheet_share": off["clean_sheet_share"],
        "diff_clean_sheet_share": on["clean_sheet_share"] - off["clean_sheet_share"], "diff_points_pg": on["points_pg"] - off["points_pg"],
        "fair_share": arrays.size / OUTFIELD,
    }
    for name in ("ga90", "xga90", "sa90", "gf90", "xgf90", "sf90"):
        out[f"diff_{name}"] = on[name] - off[name]
    for name in ("member_goals", "member_assists", "member_shots", "member_xg"):
        out[name] = float(total[_CI[name]]) if exact else nan
        out[f"{name}90"] = on[f"{name}90"]
    out["member_goal_share"] = float(_div(total[_CI["member_goals"]], total[_CI["gf"]])) if exact else nan
    out["member_assist_share"] = float(_div(total[_CI["member_assists"]], total[_CI["gf"]])) if exact else nan
    out["member_shot_share"] = float(_div(total[_CI["member_shots"]], total[_CI["sf"]])) if exact else nan
    out["member_xg_share"] = float(_div(total[_CI["member_xg"]], total[_CI["xgf"]])) if exact else nan
    return {column: out[column] for column in RAW_COLUMNS}


# --- estandarización relativa ----------------------------------------------------------------------


def scope_stats(values: pd.DataFrame, n: np.ndarray) -> dict[str, tuple[float, float]]:
    """Media y desviación de cada variable entre las combinaciones del alcance, ponderadas por partidos juntos (sin las que no tienen dato)."""
    out = {}
    weights = np.asarray(n, dtype=float)
    for name in values.columns:
        x = values[name].to_numpy(dtype=float)
        ok = np.isfinite(x) & (weights > 0)
        if not ok.any():
            out[name] = (np.nan, np.nan)
            continue
        w = weights[ok]
        mean = float((w * x[ok]).sum() / w.sum())
        sd = float(np.sqrt((w * (x[ok] - mean) ** 2).sum() / w.sum()))
        out[name] = (mean, sd)
    return out


def _orient(name: str) -> float:
    return 1.0 if FEATURES.get(name, True) else -1.0


def oriented_z(values: pd.DataFrame, scope: dict[str, tuple[float, float]]) -> pd.DataFrame:
    """z con el signo de «más es mejor»; sin dato o sin dispersión, 0 (la media)."""
    out = {}
    for name in values.columns:
        mean, sd = scope.get(name, (np.nan, np.nan))
        x = values[name].to_numpy(dtype=float)
        z = (x - mean) / sd * _orient(name) if np.isfinite(sd) and sd > 0 else np.zeros(len(x))
        out[name] = np.where(np.isfinite(z), z, 0.0)
    return pd.DataFrame(out, index=values.index)


def oriented_pct(values: pd.DataFrame) -> pd.DataFrame:
    """Percentil 0-100 (más es mejor) entre las combinaciones con dato."""
    return pd.DataFrame({name: (values[name] * _orient(name)).rank(pct=True, method="average") * 100 for name in values.columns}, index=values.index)


def _z_array(values: dict[str, np.ndarray], scope: dict[str, tuple[float, float]], names: tuple[str, ...]) -> np.ndarray:
    columns = []
    for name in names:
        mean, sd = scope.get(name, (np.nan, np.nan))
        x = np.asarray(values[name], dtype=float)
        z = (x - mean) / sd * _orient(name) if np.isfinite(sd) and sd > 0 else np.zeros_like(x)
        columns.append(np.where(np.isfinite(z), z, 0.0))
    return np.stack(columns, axis=-1)


# --- ridge y validación ----------------------------------------------------------------------------


def ridge(X: np.ndarray, y: np.ndarray, w: np.ndarray, lam: float, prior: np.ndarray, nonneg: bool = False) -> tuple[np.ndarray, float]:
    """Ridge ponderado con intercepto libre y penalización hacia ``prior``: min Σ w (y − b − Xβ)² + lam ‖β − prior‖². Con ``lam`` infinita, β = ``prior``.
    Con ``nonneg``, β >= 0 (mínimos cuadrados acotados sobre el sistema aumentado): las variables vienen orientadas, así que un peso negativo diría que «más
    goles a favor resta», un artefacto de la colinealidad."""
    w = np.asarray(w, dtype=float)
    total = w.sum()
    x_mean = (w[:, None] * X).sum(axis=0) / total
    y_mean = float((w * y).sum() / total)
    prior = np.asarray(prior, dtype=float)
    if np.isinf(lam):
        return prior.copy(), y_mean - float(x_mean @ prior)
    Xc, yc = X - x_mean, y - y_mean
    if nonneg:
        root = np.sqrt(w)
        A = np.vstack([root[:, None] * Xc, np.sqrt(lam) * np.eye(X.shape[1])])
        b = np.concatenate([root * yc, np.sqrt(lam) * prior])
        coef = optimize.lsq_linear(A, b, bounds=(0.0, np.inf), method="bvls").x
    else:
        A = Xc.T @ (w[:, None] * Xc) + lam * np.eye(X.shape[1])
        coef = np.linalg.solve(A, Xc.T @ (w * yc) + lam * prior)
    return coef, y_mean - float(x_mean @ coef)


def _slope(x: np.ndarray, y: np.ndarray, w: np.ndarray) -> tuple[float, float]:
    """Pendiente e intercepto de la regresión ponderada de ``y`` sobre una sola variable."""
    total = w.sum()
    xm, ym = (w * x).sum() / total, (w * y).sum() / total
    var = (w * (x - xm) ** 2).sum()
    slope = float((w * (x - xm) * (y - ym)).sum() / var) if var > 0 else 0.0
    return slope, float(ym - slope * xm)


@dataclass
class Observations:
    season: np.ndarray
    X: np.ndarray
    y: np.ndarray
    w: np.ndarray
    base: np.ndarray  # z de la métrica actual de la línea
    xgd: np.ndarray  # z de la xGD por 90
    base_index: int  # columna de ``X`` que es la línea base
    prior_indices: tuple[int, ...] | None = None  # columnas candidatas a llevar la prior (por omisión, solo la línea base)
    nonneg: bool = False  # pesos no negativos en el ajuste

    def subset(self, mask: np.ndarray) -> "Observations":
        return Observations(self.season[mask], self.X[mask], self.y[mask], self.w[mask], self.base[mask], self.xgd[mask], self.base_index,
                            self.prior_indices, self.nonneg)

    @property
    def candidates(self) -> tuple[int, ...]:
        return self.prior_indices or (self.base_index,)


def _prior(obs: Observations, index: int | None = None) -> np.ndarray:
    """w₀: la pendiente de la regresión simple de y sobre la columna ``index`` (por omisión la línea base); con pesos no negativos, con piso ``PRIOR_FLOOR``."""
    index = obs.base_index if index is None else index
    prior = np.zeros(obs.X.shape[1])
    slope = _slope(obs.X[:, index], obs.y, obs.w)[0]
    prior[index] = max(slope, PRIOR_FLOOR) if obs.nonneg else slope
    return prior


def choose(train: Observations) -> tuple[int, float]:
    """Columna de la prior (entre ``candidates``) y α por validación dejando una temporada fuera dentro de ``train``. Empates: la primera candidata (la métrica
    actual) y el α más grande (más cerca de la línea base). Con menos de 2 temporadas: la línea base y α infinito."""
    seasons = np.unique(train.season)
    if len(seasons) < 2:
        return train.base_index, np.inf
    best_sse, best = np.inf, (train.candidates[0], len(ALPHAS) - 1)
    usable = [index for index in train.candidates if np.std(train.X[:, index]) > 0] or [train.base_index]  # una candidata sin variación (p. ej. xGD sin tiros) no puede llevar la prior
    for index in usable:
        for a, alpha in enumerate(ALPHAS):
            sse = 0.0
            for season in seasons:
                inner, held = train.subset(train.season != season), train.subset(train.season == season)
                coef, intercept = ridge(inner.X, inner.y, inner.w, alpha * inner.w.sum(), _prior(inner, index), inner.nonneg)
                sse += float((held.w * (held.y - intercept - held.X @ coef) ** 2).sum())
            tie = np.isfinite(best_sse) and abs(sse - best_sse) <= 1e-9 * max(best_sse, 1e-12)
            if (sse < best_sse and not tie) or (tie and index == best[0] and a > best[1]):
                best_sse, best = sse, (index, a)
    return best[0], float(ALPHAS[best[1]])


def choose_alpha(train: Observations) -> float:
    return choose(train)[1]


def fit_fold(train: Observations, test_season: int | None = None) -> Callable[[np.ndarray], np.ndarray]:
    """Ajusta con ``train`` (prior y α por validación interna) y devuelve el predictor. ``test_season`` solo identifica el pliegue (no se usa para ajustar)."""
    index, alpha = choose(train)
    coef, intercept = ridge(train.X, train.y, train.w, alpha * train.w.sum(), _prior(train, index), train.nonneg)

    def predict(X: np.ndarray) -> np.ndarray:
        return intercept + X @ coef

    predict.coef = coef  # los pesos del pliegue: el k y la τd² se estiman con ellos, fuera de muestra
    return predict


def _spearman(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) < 3 or np.std(a) == 0 or np.std(b) == 0:
        return np.nan
    return float(stats.spearmanr(a, b).statistic)


def compare_to_current(gaps: np.ndarray, rmse_model: float, rmse_current: float) -> tuple[float, float, bool, bool]:
    """Regla del error estándar con las diferencias de Spearman por temporada (modelo − métrica actual): media, error estándar (desviación / √temporadas),
    «mejor» (la media supera 1 error estándar y el RMSE del modelo es menor) y «equivalente» (no es mejor y la media no queda más de 1 error estándar por debajo)."""
    gaps = np.asarray(gaps, dtype=float)
    gaps = gaps[np.isfinite(gaps)]
    mean = float(gaps.mean()) if gaps.size else np.nan
    se = float(gaps.std(ddof=1) / np.sqrt(gaps.size)) if gaps.size >= 2 else np.nan
    beats = bool(np.isfinite(se) and mean > se and rmse_model < rmse_current)
    return mean, se, beats, bool(np.isfinite(se) and not beats and mean >= -se)


def validate(obs: Observations, fitter: Callable[[Observations, int], Callable] = fit_fold) -> dict:
    """Validación dejando una temporada fuera: para cada temporada, ``fitter`` ajusta con las demás y se evalúa en ella, frente a la línea base y la xGD/90
    (pendiente ajustada en las mismas temporadas de entrenamiento). Spearman: media de los pliegues; RMSE: ponderado sobre todas las observaciones de prueba."""
    seasons = np.unique(obs.season)
    detail, preds, coefs = [], {"model": [], "baseline": [], "xgd": [], "null": []}, {}
    truth, weight = [], []
    for season in seasons:
        train, test = obs.subset(obs.season != season), obs.subset(obs.season == season)
        if not len(train.y) or not len(test.y):
            continue
        predict = fitter(train, int(season))
        coefs[int(season)] = getattr(predict, "coef", None)
        p_model = predict(test.X)
        sb, ib = _slope(train.base, train.y, train.w)
        sx, ix = _slope(train.xgd, train.y, train.w)
        p_base, p_xgd = ib + sb * test.base, ix + sx * test.xgd
        p_null = np.full(len(test.y), float((train.w * train.y).sum() / train.w.sum()))
        for name, values in (("model", p_model), ("baseline", p_base), ("xgd", p_xgd), ("null", p_null)):
            preds[name].append(values)
        truth.append(test.y)
        weight.append(test.w)
        detail.append({"season": int(season), "model": _spearman(p_model, test.y), "baseline": _spearman(p_base, test.y), "xgd": _spearman(p_xgd, test.y)})
    if not truth:
        return {"cv_spearman_model": np.nan, "cv_spearman_baseline": np.nan, "cv_spearman_xgd": np.nan, "cv_rmse_model": np.nan, "cv_rmse_baseline": np.nan,
                "cv_rmse_xgd": np.nan, "cv_rmse_null": np.nan, "cv_spearman_diff_mean": np.nan, "cv_spearman_diff_se": np.nan, "beats_current_metric": False,
                "equivalent_to_current_metric": False, "beats_null": False, "cv_detail": "", "fold_coefs": coefs}
    y, w = np.concatenate(truth), np.concatenate(weight)
    rmse = {name: float(np.sqrt((w * (y - np.concatenate(values)) ** 2).sum() / w.sum())) for name, values in preds.items()}
    mean = lambda key: float(np.nanmean([item[key] for item in detail])) if any(np.isfinite(item[key]) for item in detail) else np.nan
    report = {
        "cv_spearman_model": mean("model"), "cv_spearman_baseline": mean("baseline"), "cv_spearman_xgd": mean("xgd"),
        "cv_rmse_model": rmse["model"], "cv_rmse_baseline": rmse["baseline"], "cv_rmse_xgd": rmse["xgd"], "cv_rmse_null": rmse["null"],
    }
    # frente a la métrica actual (la línea base de la línea) y frente a predecir el promedio; ninguna de las dos dice si el modelo usa varias variables (``single_variable``)
    # regla del error estándar: el modelo es «mejor que la métrica actual» solo si su Spearman por temporada la supera en más de 1 error estándar de las diferencias entre
    # temporadas (y con menor RMSE); dentro de ese margen es «equivalente»
    gaps = np.array([item["model"] - item["baseline"] for item in detail], dtype=float)
    (report["cv_spearman_diff_mean"], report["cv_spearman_diff_se"], report["beats_current_metric"],
     report["equivalent_to_current_metric"]) = compare_to_current(gaps, report["cv_rmse_model"], report["cv_rmse_baseline"])
    report["fold_coefs"] = coefs
    report["beats_null"] = bool(report["cv_rmse_model"] < report["cv_rmse_null"])
    report["cv_detail"] = "; ".join(f"{item['season']}: modelo {item['model']:.3f}, base {item['baseline']:.3f}, xGD {item['xgd']:.3f}" for item in detail)
    return report


# --- encogimiento y «% de mejora» ------------------------------------------------------------------


def empirical_k(sA: np.ndarray, sB: np.ndarray, nA: np.ndarray, nB: np.ndarray) -> float:
    """k = σ²/τ² con las dos mitades: τ² = cov(sA, sB) y σ² = Σ(sA − sB)² / Σ(1/nA + 1/nB). Sin señal (τ² <= 0), ``K_MAX``."""
    sA, sB, nA, nB = (np.asarray(v, dtype=float) for v in (sA, sB, nA, nB))
    ok = np.isfinite(sA) & np.isfinite(sB) & (nA > 0) & (nB > 0)
    if ok.sum() < 3:
        return float(SHRINK)
    sA, sB, nA, nB = sA[ok], sB[ok], nA[ok], nB[ok]
    tau2 = float(np.cov(sA, sB, ddof=1)[0, 1])
    sigma2 = float(((sA - sB) ** 2).sum() / (1 / nA + 1 / nB).sum())
    if tau2 <= 0 or sigma2 <= 0:
        return K_MAX if tau2 <= 0 else K_MIN
    return float(np.clip(sigma2 / tau2, K_MIN, K_MAX))


def shrink(score: float, n: float, k: float) -> float:
    return float(score) * float(n) / (float(n) + float(k))


def posterior_p(diff: float, se: float, tau2: float) -> float:
    """P(diferencia verdadera > 0) con prior N(0, ``tau2``) y observación N(``diff``, ``se``²): Φ(m / s) con m = diff·τ²/(τ²+se²) y s² = τ²·se²/(τ²+se²).
    Nula si falta algún dato (sin contraste, sin error o sin dispersión real: no se finge un 0,5)."""
    if not (np.isfinite(diff) and np.isfinite(se) and se > 0 and np.isfinite(tau2) and tau2 > 0):
        return np.nan
    factor = tau2 / (tau2 + se**2)
    mean, sd = diff * factor, np.sqrt(tau2 * se**2 / (tau2 + se**2))
    return float(stats.norm.cdf(mean / sd))


def _posterior_mean(diff: float, se: float, tau2: float) -> float:
    if not (np.isfinite(diff) and np.isfinite(se) and se > 0 and np.isfinite(tau2) and tau2 > 0):
        return np.nan
    return float(diff * tau2 / (tau2 + se**2))


def _exposures(arrays: ComboArrays, name: str, idx: np.ndarray, jdx: np.ndarray) -> tuple[float, float]:
    """Exposición «on» y «off» de una variable en partidos efectivos: partidos (por partido; el «off» son los partidos «sin») o minutos / 91."""
    kind = EXPOSURE[name]
    if kind == "match":
        return float(len(idx)), float(len(jdx))
    if kind == "min":
        return float(arrays.on_min[idx].sum() / MATCH_END), float((arrays.off_with_min[idx].sum() + arrays.without_min[jdx].sum()) / MATCH_END)
    return float(arrays.on_xmin[idx].sum() / MATCH_END), float((arrays.off_with_xmin[idx].sum() + arrays.without_xmin[jdx].sum()) / MATCH_END)


def effective_n(arrays: ComboArrays, names: tuple[str, ...], weights: np.ndarray, idx: np.ndarray | None = None) -> float:
    """Partidos efectivos del puntaje: la exposición «on» de cada variable (partidos, o minutos juntos / 91 si se mide por minutos) promediada con |peso|.
    Así una combinación de 4 partidos con 257 minutos exactos juntos cuenta como 2,8 partidos en una línea cuyo puntaje es la xGD por 90."""
    idx = np.arange(len(arrays.with_ids)) if idx is None else np.asarray(idx)
    jdx = np.arange(0)
    w = np.abs(np.asarray(weights, dtype=float))
    if w.sum() <= 0:
        return float(len(idx))
    return float(sum(w[i] * _exposures(arrays, name, idx, jdx)[0] for i, name in enumerate(names)) / w.sum())


def contrast(arrays: ComboArrays, line: str, weights: np.ndarray, scope: dict[str, tuple[float, float]],
             idx: np.ndarray | None = None, jdx: np.ndarray | None = None) -> tuple[float, float, float]:
    """``improve_diff`` (puntos por partido) con los partidos juntos ``idx`` y los «sin» ``jdx``: Σ peso × signo × (on − off) / desviación sobre las variables de equipo
    de la línea con peso, y sus exposiciones efectivas «on» y «off» (promedio con |peso| de las variables que tienen dato). Nulo si ninguna variable con peso tiene dato."""
    idx = np.arange(len(arrays.with_ids)) if idx is None else np.asarray(idx)
    jdx = np.arange(len(arrays.match_without)) if jdx is None else np.asarray(jdx)
    a = arrays
    on = _on_features(a.on[idx].sum(0), a.on_min[idx].sum(), a.on_xmin[idx].sum(), a.match_with[idx].sum(0), len(idx))
    off = _off_features(a.off_with[idx].sum(0) + a.off_without[jdx].sum(0), a.off_with_min[idx].sum() + a.without_min[jdx].sum(),
                        a.off_with_xmin[idx].sum() + a.without_xmin[jdx].sum(), a.match_without[jdx].sum(0), len(jdx))
    total, e_on, e_off, mass = 0.0, 0.0, 0.0, 0.0
    for i, name in enumerate(LINE_FEATURES[line]):
        mean, sd = scope.get(name, (np.nan, np.nan))
        if name in MEMBER_FEATURES or weights[i] == 0 or not (np.isfinite(sd) and sd > 0):
            continue
        gap = float(on[name]) - float(off[name])
        x_on, x_off = _exposures(a, name, idx, jdx)
        if not np.isfinite(gap) or x_on <= 0 or x_off <= 0:
            continue
        total += weights[i] * _orient(name) * gap / sd
        e_on += abs(weights[i]) * x_on
        e_off += abs(weights[i]) * x_off
        mass += abs(weights[i])
    if mass == 0:
        return np.nan, np.nan, np.nan
    return float(total), e_on / mass, e_off / mass


def improvement_scale(dA: np.ndarray, dB: np.ndarray, varA: np.ndarray, varB: np.ndarray, clusters: np.ndarray | None = None, *,
                      n_boot: int = 2000, seed: int = 0) -> tuple[float, float, float]:
    """Ruido por partido σ² y dispersión real τd² del contraste con dos mitades disjuntas (con y «sin» partidos con ``balanced_halves``). ``varA``/``varB`` = 1/e_on + 1/e_off de cada mitad.
    σ² = Σ(dA − dB)² / Σ(varA + varB): la diferencia entre mitades solo tiene ruido. τd² = media(dA·dB): con prior centrada en 0, el producto de dos mitades con ruido
    independiente estima E[d²] verdadero. Devuelve (σ², τd², z de τd²). Con ``clusters`` (equipo-temporada: las combinaciones de un equipo comparten partidos), el error de
    τd² sale de un bootstrap que remuestrea conglomerados enteros (``n_boot`` réplicas, semilla fija); sin ellos, desviación de dA·dB / √m (pares independientes)."""
    dA, dB, varA, varB = (np.asarray(v, dtype=float) for v in (dA, dB, varA, varB))
    ok = np.isfinite(dA) & np.isfinite(dB) & np.isfinite(varA) & np.isfinite(varB)
    if ok.sum() < 3:
        return np.nan, np.nan, np.nan
    dA, dB, varA, varB = dA[ok], dB[ok], varA[ok], varB[ok]
    sigma2 = float(((dA - dB) ** 2).sum() / (varA + varB).sum())
    product = dA * dB
    tau2 = float(product.mean())
    if clusters is None:
        spread = float(product.std(ddof=1)) / np.sqrt(len(product))
    else:
        labels = np.asarray(clusters)[ok]
        codes, index = np.unique(labels, return_inverse=True)
        sums, counts = np.bincount(index, weights=product), np.bincount(index).astype(float)
        if len(codes) < 2:
            return sigma2, tau2, np.nan
        draws = np.random.default_rng(seed).integers(0, len(codes), size=(n_boot, len(codes)))
        spread = float((sums[draws].sum(axis=1) / counts[draws].sum(axis=1)).std(ddof=1))
    return sigma2, tau2, float(tau2 / spread) if spread > 0 else np.nan


# --- ajuste por línea ------------------------------------------------------------------------------


@dataclass
class LineModel:
    line: str
    features: tuple[str, ...]
    weights: np.ndarray
    prior_weights: np.ndarray
    baseline_weights: np.ndarray  # el peso de la métrica actual sola (pendiente de la regresión simple), cero en las demás
    alpha: float
    k: float
    report: dict
    n_obs: int
    n_combos: int
    seasons: tuple[int, ...]
    fallback: bool
    prior_variable: str = ""
    sigma2: float = np.nan  # ruido por partido del contraste on − off
    tau2: float = np.nan  # dispersión real del contraste entre combinaciones
    tau2_z: float = np.nan
    improve_pairs: int = 0

    @property
    def single_variable(self) -> bool:
        return int((np.abs(self.weights) > 0).sum()) <= 1

    @property
    def signal_score(self) -> bool:
        return bool(self.report.get("beats_null")) and bool(np.nan_to_num(self.report.get("cv_spearman_model", np.nan)) > 0)

    @property
    def signal_improves(self) -> bool:
        return bool(self.improve_pairs >= MIN_IMPROVE_PAIRS and np.isfinite(self.tau2) and self.tau2 > 0 and np.isfinite(self.tau2_z) and self.tau2_z >= Z_SIGNAL)

    def frame(self) -> pd.DataFrame:
        base = BASELINE[self.line]
        main = int(np.argmax(self.weights)) if np.any(self.weights > 0) else self.features.index(base)
        rows = []
        for i, name in enumerate(self.features):
            rows.append({
                "line": self.line, "variable": name, "higher_is_better": FEATURES[name], "weight": float(self.weights[i]), "prior_weight": float(self.prior_weights[i]),
                "baseline_weight": float(self.baseline_weights[i]), "is_baseline": i == main, "is_current_metric": name == base,
                "alpha": float(self.alpha) if np.isfinite(self.alpha) else np.nan, "alpha_infinite": bool(np.isinf(self.alpha)), "shrink_k": float(self.k),
                "prior_sd_improve": float(np.sqrt(self.tau2)) if self.signal_improves else np.nan, "improve_sigma": float(np.sqrt(self.sigma2)) if np.isfinite(self.sigma2) else np.nan,
                "improve_pairs": int(self.improve_pairs), "improve_tau2_z": float(self.tau2_z),
                "n_obs": self.n_obs, "n_combos": self.n_combos, "train_seasons": ",".join(str(s) for s in self.seasons), "baseline_variable": base,
                "prior_variable": self.prior_variable or base,
                **{key: self.report.get(key) for key in WEIGHT_COLUMNS if key.startswith("cv_")},
                "beats_current_metric": bool(self.report.get("beats_current_metric")),
                "equivalent_to_current_metric": bool(self.report.get("equivalent_to_current_metric")), "beats_null": bool(self.report.get("beats_null")),
                "single_variable": self.single_variable, "signal_score": self.signal_score, "signal_improves": self.signal_improves,
                "signal": self.signal_score and self.signal_improves, "tie_break": TIE_BREAK, "fallback": self.fallback,
            })
        return pd.DataFrame(rows, columns=WEIGHT_COLUMNS)


def _feature_frame(arrays: list[ComboArrays]) -> pd.DataFrame:
    return pd.DataFrame([features(item) for item in arrays], columns=list(FEATURES))


def _scope_of(table: pd.DataFrame, arrays: dict) -> tuple[list[ComboArrays], dict[str, tuple[float, float]]]:
    items = [arrays[(int(team), str(ids))] for team, ids in zip(table["team_id"], table["player_ids"])]
    scope = scope_stats(_feature_frame(items), table["matches"].to_numpy(dtype=float)) if items else {}
    return items, scope


def _halves(n: int) -> tuple[np.ndarray, np.ndarray]:
    return np.arange(0, n, 2), np.arange(1, n, 2)


def balanced_halves(home: np.ndarray | None, n: int) -> tuple[np.ndarray, np.ndarray]:
    """Dos mitades disjuntas de ``n`` partidos ordenados por fecha, **equilibradas por localía**: dentro de los de local se alterna A, B, A...; dentro de los de visita se
    alterna empezando por la mitad que quedó más corta (A si empatan). Partir en 1.º, 3.º... contra 2.º, 4.º... mete casi todos los de local en una mitad (la liga alterna
    local y visita fecha a fecha), y si el «con» y el «sin» se parten por separado, dA y dB llevan la ventaja de local con signo opuesto. Sin localía, ``_halves``."""
    if home is None or len(home) != n:
        return _halves(n)
    first, second = [], []
    for flag in (True, False):
        positions = np.flatnonzero(np.asarray(home, dtype=bool) == flag)
        start_first = len(first) <= len(second)
        for j, position in enumerate(positions):
            (first if (j % 2 == 0) == start_first else second).append(int(position))
    return np.array(sorted(first), dtype=int), np.array(sorted(second), dtype=int)


def training_observations(line: str, scopes: dict[int, tuple[pd.DataFrame, dict]]) -> tuple[Observations, list[tuple]]:
    """Las observaciones del ajuste (dos por combinación de temporada con ``MIN_TRAIN`` partidos o más: las variables de una mitad de sus partidos juntos y los
    puntos por partido de la **otra** mitad) y las mitades de cada combinación (z de cada mitad, la combinación y los índices) para el k."""
    names = LINE_FEATURES[line]
    base_index = names.index(BASELINE[line])
    seasons, X, y, w, xgd, pairs = [], [], [], [], [], []
    for season, (table, arrays) in sorted(scopes.items()):
        if table.empty:
            continue
        items, scope = _scope_of(table, arrays)
        mean_points = scope.get("points_pg", (np.nan, np.nan))[0]
        for item in items:
            n = len(item.with_ids)
            if n < MIN_TRAIN:
                continue
            ia, ib = balanced_halves(item.with_home, n)
            fa, fb = features(item, ia), features(item, ib)
            za, zb = _z_array(fa, scope, names), _z_array(fb, scope, names)
            xa, xb = _z_array(fa, scope, (SECOND_BASELINE,))[0], _z_array(fb, scope, (SECOND_BASELINE,))[0]
            weight = len(ia) * len(ib) / n
            for z_feat, x_feat, target in ((za, xa, fb["points_pg"]), (zb, xb, fa["points_pg"])):
                seasons.append(season)
                X.append(z_feat)
                y.append(target - mean_points)
                w.append(weight)
                xgd.append(x_feat)
            pairs.append((za, zb, item, ia, ib, season))
    p = len(names)
    X_arr = np.array(X, dtype=float).reshape(-1, p)
    obs = Observations(np.array(seasons, dtype=int), X_arr, np.array(y, dtype=float), np.array(w, dtype=float), X_arr[:, base_index].copy() if len(X) else np.zeros(0),
                       np.array(xgd, dtype=float), base_index, (base_index, names.index(PRIOR_ALTERNATIVE[line])), True)
    return obs, pairs


def improvement_halves(line: str, scopes: dict[int, tuple[pd.DataFrame, dict]], weights: np.ndarray, fold_weights: dict | None = None) -> pd.DataFrame:
    """El contraste de cada combinación de temporada con al menos ``MIN_TRAIN`` partidos juntos y ``MIN_TRAIN`` «sin», partidos los dos grupos por fecha en mitades
    disjuntas (A = 1.º, 3.º...; B = 2.º, 4.º...): ``dA``, ``dB`` y ``varA``/``varB`` = 1/e_on + 1/e_off. Sirve para estimar σ² y τd² y para la calibración."""
    rows = []
    for season, (table, arrays) in sorted(scopes.items()):
        if table.empty:
            continue
        items, scope = _scope_of(table, arrays)
        season_weights = _fold_weights(fold_weights, season, weights)  # con ``fold_weights``: los del pliegue que dejó fuera esta temporada
        for (team, ids), item in zip(zip(table["team_id"], table["player_ids"]), items):
            n, k = len(item.with_ids), len(item.match_without)
            if n < MIN_TRAIN or k < MIN_TRAIN:
                continue
            (ia, ib), (ja, jb) = balanced_halves(item.with_home, n), balanced_halves(item.without_home, k)
            dA, onA, offA = contrast(item, line, season_weights, scope, ia, ja)
            dB, onB, offB = contrast(item, line, season_weights, scope, ib, jb)
            rows.append({"season": season, "team_id": int(team), "player_ids": str(ids), "cluster": f"{int(season)}-{int(team)}", "dA": dA, "dB": dB,
                         "varA": 1 / onA + 1 / offA if onA and offA else np.nan, "varB": 1 / onB + 1 / offB if onB and offB else np.nan})
    return pd.DataFrame(rows, columns=["season", "team_id", "player_ids", "cluster", "dA", "dB", "varA", "varB"])


def prune(weights: np.ndarray, share: float = WEIGHT_PRUNE) -> np.ndarray:
    """Pesos por debajo de ``share`` del principal a 0: un peso de 0,0004 junto a uno de 0,22 no cambia el puntaje y haría creer que la variable cuenta."""
    weights = np.asarray(weights, dtype=float).copy()
    top = np.abs(weights).max() if weights.size else 0.0
    if top > 0:
        weights[np.abs(weights) < share * top] = 0.0
    return weights


def _fold_weights(fold: dict | None, season: int, weights: np.ndarray) -> np.ndarray:
    coef = (fold or {}).get(int(season))
    return np.asarray(coef, dtype=float) if coef is not None else weights


def fit_line(line: str, scopes: dict[int, tuple[pd.DataFrame, dict]], *, n_boot: int = 2000, seed: int = 1, line_seed: int = 0) -> LineModel:
    """Pesos (ridge con validación), k del encogimiento y σ²/τd² del «% de mejora» de ``line`` con los alcances de temporada (``season`` → (tabla, arreglos)).
    ``n_boot``, ``seed`` y ``line_seed`` se conservan por compatibilidad de firma: el «% de mejora» ya no usa bootstrap."""
    names = LINE_FEATURES[line]
    obs, pairs = training_observations(line, scopes)
    seasons = tuple(int(s) for s in np.unique(obs.season))
    fallback = len(obs.y) < MIN_OBS or len(seasons) < 2
    base_index = names.index(BASELINE[line])
    baseline = np.zeros(len(names))
    if len(obs.y) >= 3:
        prior = _prior(obs)
        baseline[base_index] = _slope(obs.X[:, base_index], obs.y, obs.w)[0]
    else:
        prior = np.zeros(len(names))
        prior[base_index] = 1.0
        baseline[base_index] = 1.0
    if fallback:
        weights, alpha, report = prior.copy(), np.inf, validate(obs) if len(seasons) >= 2 else validate(obs.subset(np.zeros(len(obs.y), dtype=bool)))
    else:
        report = validate(obs)
        index, alpha = choose(obs)
        prior = _prior(obs, index)
        weights, _ = ridge(obs.X, obs.y, obs.w, alpha * obs.w.sum(), prior, obs.nonneg)
        weights = prune(weights)
    fold = report.get("fold_coefs") or {}
    if pairs:
        # k fuera de muestra: el puntaje de las mitades de cada temporada con los pesos del pliegue que la dejó fuera (los finales se ajustaron con esas mismas mitades
        # y harían parecer más estable el puntaje: τ² inflada, k bajo)
        sA = np.array([za @ _fold_weights(fold, season, weights) for za, _, _, _, _, season in pairs])
        sB = np.array([zb @ _fold_weights(fold, season, weights) for _, zb, _, _, _, season in pairs])
        nA = np.array([effective_n(item, names, weights, ia) for _, _, item, ia, _, _ in pairs])
        nB = np.array([effective_n(item, names, weights, ib) for _, _, item, _, ib, _ in pairs])
        k = empirical_k(sA, sB, nA, nB)
    else:
        k = float(SHRINK)
    prior_variable = names[int(np.flatnonzero(prior)[0])] if np.any(prior) else BASELINE[line]
    model = LineModel(line, names, weights, prior, baseline, alpha, k, report, int(len(obs.y)), len(pairs), seasons, bool(fallback), prior_variable)
    halves = improvement_halves(line, scopes, weights, fold)  # τd² y su z fuera de muestra, con los pesos de cada pliegue
    model.sigma2, model.tau2, model.tau2_z = improvement_scale(halves["dA"], halves["dB"], halves["varA"], halves["varB"], halves["cluster"].to_numpy(),
                                                               seed=int(line_seed) * 7919 + int(seed))
    model.improve_pairs = int((halves[["dA", "dB", "varA", "varB"]].notna().all(axis=1)).sum()) if len(halves) else 0
    return model


def improvement_calibration(line: str, scopes: dict[int, tuple[pd.DataFrame, dict]], model: LineModel) -> pd.DataFrame:
    """Calibración del «% de mejora» con mitades por fecha: ``p_half`` es la probabilidad calculada con la mitad A (con σ² y τd² del modelo), ``p_next`` la probabilidad
    que el mismo modelo da a que la mitad B salga positiva (P(dB > 0 | dA) = Φ(m / √(s² + σ²·varB))) y ``next_positive`` si salió positiva. Con un modelo calibrado,
    en cada tramo de ``p_half`` la media de ``next_positive`` se parece a la de ``p_next``."""
    halves = improvement_halves(line, scopes, model.weights)
    rows = []
    for item in halves.itertuples(index=False):
        se2 = model.sigma2 * item.varA if np.isfinite(item.varA) else np.nan
        p_half = posterior_p(item.dA, np.sqrt(se2) if np.isfinite(se2) else np.nan, model.tau2)
        if not np.isfinite(p_half) or not np.isfinite(item.dB):
            continue
        factor = model.tau2 / (model.tau2 + se2)
        mean, var = item.dA * factor, model.tau2 * se2 / (model.tau2 + se2)
        p_next = float(stats.norm.cdf(mean / np.sqrt(var + model.sigma2 * item.varB)))
        rows.append({"season": item.season, "team_id": item.team_id, "player_ids": item.player_ids, "p_half": p_half, "p_next": p_next, "next_positive": float(item.dB > 0)})
    return pd.DataFrame(rows, columns=["season", "team_id", "player_ids", "p_half", "p_next", "next_positive"])


def finish(table: pd.DataFrame, arrays: dict, model: LineModel, season: int, *, n_boot: int = 2000, seed: int = 1, line_seed: int = 0) -> pd.DataFrame:
    """Añade a la tabla de un alcance las columnas ``Z_COLUMNS``, ``PCT_COLUMNS`` y el puntaje (``score``, ``score_shrunk``, ``p_improves``...). ``order`` lo pone ``lines``.

    - ``score`` es nulo si ninguna variable con peso tiene dato (p. ej. una línea medida por minutos sin minutos exactos): no se le da el promedio sin datos.
    - ``score_shrunk`` = ``score`` × n_ef / (n_ef + k), con n_ef = ``effective_n`` (``n_effective``).
    - ``p_improves`` = ``posterior_p(improve_diff, σ·√(1/e_on + 1/e_off), τd²)``: el error sale del ruido por partido de la línea, no de la varianza de la propia combinación
      (con 3 victorias de 3 esa varianza es cero y la probabilidad salía casi 1). Nula si la línea no tiene señal (``signal_improves`` falso) o no hay partidos «sin»."""
    table = table.copy()
    if table.empty:
        for column in Z_COLUMNS + PCT_COLUMNS + ["score", "score_shrunk", "shrink_k", "improve_diff", "improve_diff_shrunk", "p_improves", "n_effective", "tie_break_z",
                                                 "p_improves_capped"]:
            table[column] = pd.Series(dtype=float)
        return table
    items, scope = _scope_of(table, arrays)
    values = _feature_frame(items).set_index(table.index)
    z = oriented_z(values, scope)
    pct = oriented_pct(values)
    for name in FEATURES:
        table[f"z_{name}"] = z[name].to_numpy()
        table[f"pct_{name}"] = pct[name].to_numpy()
    names = list(model.features)
    weighted = [name for name, weight in zip(names, model.weights) if weight != 0]
    has_data = values[weighted].notna().any(axis=1).to_numpy() if weighted else np.ones(len(table), dtype=bool)
    score = np.where(has_data, z[names].to_numpy() @ model.weights, np.nan)
    n_eff = np.array([effective_n(item, model.features, model.weights) for item in items])
    table["score"] = score
    table["n_effective"] = n_eff
    with np.errstate(invalid="ignore", divide="ignore"):
        table["score_shrunk"] = np.where(n_eff > 0, score * n_eff / (n_eff + model.k), np.nan)
    table["shrink_k"] = model.k
    others = [name for name, weight in zip(names, model.weights) if weight == 0] or names
    table["tie_break_z"] = z[others].mean(axis=1).to_numpy()
    tau2 = model.tau2 if model.signal_improves else np.nan
    diffs, shrunk, probs = [], [], []
    for item in items:
        d, e_on, e_off = contrast(item, model.line, model.weights, scope)
        se = np.sqrt(model.sigma2 * (1 / e_on + 1 / e_off)) if np.isfinite(d) and e_on > 0 and e_off > 0 and np.isfinite(model.sigma2) else np.nan
        diffs.append(d)
        shrunk.append(_posterior_mean(d, se, tau2))
        probs.append(posterior_p(d, se, tau2))
    raw = np.array(probs, dtype=float)
    table["improve_diff"], table["improve_diff_shrunk"] = diffs, shrunk
    table["p_improves"] = np.clip(raw, *P_CAP)  # los nulos siguen nulos
    table["p_improves_capped"] = np.where(np.isfinite(raw), (raw < P_CAP[0]) | (raw > P_CAP[1]), np.nan)
    return table
