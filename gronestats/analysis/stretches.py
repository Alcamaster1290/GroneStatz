"""Impulso por tramo y «con y sin un jugador»: un tramo es el intervalo entre dos eventos que cambian el XI de un equipo (un cambio o una roja).

Módulo puro (salvo ``load_inputs``, que solo lee los parquets): recibe ``player_stints``, ``match_momentum``, ``match_incidents`` y ``matches`` y devuelve una fila por tramo.
Reglas del plan (Parte B); los umbrales son hipótesis y viven en ``StretchRules`` para calibrarlos con ``validity_report``:

* **Reloj.** El impulso de SofaScore tiene un punto por minuto reglamentario (1..45, 90) más un punto ``45.5`` y otro ``90.5`` para cada descuento; los stints traen el minuto
  efectivo (45'+2 es el 47). Todo se lleva al reloj del impulso con ``clock_key``: un evento del minuto ``k`` corta en ``k`` (el punto ``k`` y los siguientes ya son del tramo nuevo)
  y uno del descuento corta en ``45.5`` o ``90.5``. El partido va de 0 a ``MATCH_END`` (91: los 90 reglamentarios y dos medios minutos de descuento).
* **Impulso del tramo** desde el equipo: el valor con su signo si es local y cambiado de signo si es visita, promediado sobre los puntos del tramo.
* **Regla 1, relativo.** Impulso del tramo menos el impulso medio del equipo en el partido entero (sin Elo todavía). Dentro de un mismo partido esa resta es una constante:
  no cambia una comparación con/sin, solo hace legible cada tramo suelto.
* **Regla 2, validez.** Se descarta (no se corrige) el tramo sin impulso, con el XI incompleto, con algún minuto no exacto que lo toque (``source`` fuera de ``exact_sources``
  o ``review``), con una roja antes de que termine (propia o del rival), que empieza a ``goal_window`` minutos o menos de un gol o que dura menos de ``min_duration``.
* **Con y sin (reglas 3-5).** Solo entre tramos válidos del mismo partido, ponderados por duración; el cambio del jugador cuenta solo si con él salen (o entran) como mucho
  ``max_companions`` compañeros en el mismo corte; si no, el partido es del bloque. Encogimiento ``n / (n + shrink)`` como en ``teammates.py`` e intervalo t pareado por partido.
  Es una asociación («cuando juega, el equipo promedia +x»), no un aporte individual ni un ranking.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from gronestats.analysis.teammates import SHRINK

MATCH_END = 91.0  # fin del reloj del impulso: 90 minutos y los dos descuentos (45.5 y 90.5) de medio minuto cada uno
XI = 11
RULE_ORDER = ("sin_impulso", "xi_incompleto", "minutos_no_exactos", "expulsion", "gol_reciente", "duracion")
DEFAULT_DIR = Path(__file__).resolve().parents[1] / "data" / "Liga 1 Peru" / "web" / "current"
RED_CLASSES = ("red", "yellowRed")


@dataclass(frozen=True)
class StretchRules:
    """Umbrales de las reglas del plan (hipótesis por calibrar)."""

    min_duration: float = 10.0  # minutos de reloj para que un tramo cuente
    goal_window: float = 3.0  # un tramo que empieza a esta distancia o menos de un gol se descarta (el cambio pudo ser por el gol)
    exact_sources: tuple[str, ...] = ("dechalaca", "sofascore")
    rival_red_invalidates: bool = True  # la roja del rival también descarta (alternativa abierta: conservar el tramo marcado)
    min_side_minutes: float = 30.0  # minutos válidos con y sin el jugador, sumando partidos
    min_matches: int = 5  # partidos con tramos válidos a los dos lados
    max_companions: int = 1  # compañeros que pueden salir (o entrar) con el jugador en el mismo corte («sin más de un compañero a la vez»); más es un bloque
    level: float = 0.95
    shrink: float = SHRINK


# --- reloj ---------------------------------------------------------------------------------------------------------------------------------------------

def _int(value: Any) -> int | None:
    return None if value is None or pd.isna(value) else int(value)


def clock_key(minute: Any, added_time: Any = None) -> float | None:
    """Minuto de un evento en el reloj del impulso: el reglamentario, o ``45.5``/``90.5`` si fue en un descuento. Nulo si no hay minuto (−5 es el centinela de «desconocido»)."""
    minute = _int(minute)
    if minute is None or minute < 0:
        return None
    added = _int(added_time) or 0
    if added > 0:
        return 45.5 if minute <= 45 else 90.5
    return 90.5 if minute > 90 else float(minute)


def _effective_key(minute: Any) -> float | None:
    """Reloj de un minuto efectivo sin incidente que lo aclare: hasta 90 es él mismo; más allá, el descuento final."""
    minute = _int(minute)
    if minute is None or minute < 0:
        return None
    return 90.5 if minute > 90 else float(minute)


def _incident_keys(incidents: pd.DataFrame | None) -> tuple[dict[tuple[int, int], float], dict[tuple[int, int], float]]:
    """``(entradas, salidas)``: reloj de cada ``(jugador, minuto efectivo)`` según los cambios y rojas de los incidentes (aclaran si un 47 fue el 45'+2)."""
    entries: dict[tuple[int, int], float] = {}
    exits: dict[tuple[int, int], float] = {}
    if incidents is None or incidents.empty:
        return entries, exits
    for row in incidents.itertuples(index=False):
        key, effective = clock_key(row.minute, row.added_time), _int(row.effective_minute)
        if key is None or effective is None:
            continue
        if row.type == "substitution":
            if _int(row.player_in_id) is not None:
                entries[(int(row.player_in_id), effective)] = key
            if _int(row.player_out_id) is not None:
                exits[(int(row.player_out_id), effective)] = key
        elif row.type == "card" and row.kind in RED_CLASSES and _int(row.player_id) is not None:
            exits[(int(row.player_id), effective)] = key
    return entries, exits


def stint_clock(stints: pd.DataFrame, incidents: pd.DataFrame | None = None) -> pd.DataFrame:
    """Los stints con ``in_key`` y ``out_key`` en el reloj del impulso (``out_key = MATCH_END`` si llegó al final; ``in_key`` nulo si no se sabe cuándo entró)."""
    entries, exits = _incident_keys(_with_class(incidents))
    frame = stints.copy()
    in_keys, out_keys = [], []
    for row in frame.itertuples(index=False):
        player = _int(row.player_id)
        if row.is_starter is True or (not pd.isna(row.is_starter) and bool(row.is_starter)):
            in_keys.append(0.0)
        else:
            minute = _int(row.minute_in)
            in_keys.append(np.nan if minute is None else entries.get((player, minute), _effective_key(minute)))
        minute = _int(row.minute_out)
        out_keys.append(MATCH_END if minute is None else exits.get((player, minute), _effective_key(minute)))
    frame["in_key"] = pd.array(in_keys, dtype="float64")
    frame["out_key"] = pd.array([np.nan if value is None else value for value in out_keys], dtype="float64")
    return frame


def _with_class(incidents: pd.DataFrame | None) -> pd.DataFrame | None:
    """Los incidentes con ``class`` renombrada a ``kind`` (``class`` es palabra reservada y ``itertuples`` no la deja como atributo)."""
    if incidents is None or incidents.empty:
        return None
    return incidents[["type", "minute", "class", "added_time", "effective_minute", "player_id", "player_in_id", "player_out_id"]].rename(columns={"class": "kind"})


# --- tramos --------------------------------------------------------------------------------------------------------------------------------------------

def team_stretches(stints: pd.DataFrame, team_id: int, incidents: pd.DataFrame | None = None) -> pd.DataFrame:
    """Los tramos de un equipo en un partido: cortes en cada entrada y salida, de 0 a ``MATCH_END`` sin huecos ni solapes. Columnas ``stretch, start, end, duration, lineup, xi_size``."""
    team = stint_clock(stints[stints["team_id"] == team_id], incidents)
    placed = team[team["in_key"].notna()]
    cuts = sorted({0.0, MATCH_END} | {value for value in placed["in_key"] if 0 < value < MATCH_END} | {value for value in placed["out_key"].dropna() if 0 < value < MATCH_END})
    rows = []
    for index, (start, end) in enumerate(zip(cuts[:-1], cuts[1:])):
        on = placed[(placed["in_key"] <= start) & (placed["out_key"].fillna(MATCH_END) > start)]
        lineup = tuple(sorted(int(value) for value in on["player_id"]))
        rows.append({"stretch": index, "start": start, "end": end, "duration": end - start, "lineup": lineup, "xi_size": len(lineup)})
    return pd.DataFrame(rows, columns=["stretch", "start", "end", "duration", "lineup", "xi_size"])


def _signed(momentum: pd.DataFrame, is_home: bool) -> pd.DataFrame:
    frame = momentum.dropna(subset=["minute", "value"])
    return frame.assign(value=frame["value"].astype(float) * (1.0 if is_home else -1.0))


def stretch_momentum(momentum: pd.DataFrame, start: float, end: float, is_home: bool) -> float:
    """Impulso medio de los puntos ``start <= minuto < end`` desde el equipo (positivo = domina el equipo). ``nan`` si el tramo no tiene puntos."""
    frame = _signed(momentum, is_home)
    values = frame.loc[(frame["minute"] >= start) & (frame["minute"] < end), "value"]
    return float(values.mean()) if len(values) else math.nan


def match_stretches(match: Any, stints: pd.DataFrame, momentum: pd.DataFrame, incidents: pd.DataFrame | None, rules: StretchRules = StretchRules()) -> pd.DataFrame:
    """Los tramos de los dos equipos de un partido con su impulso, su relativo y los datos de las reglas, ya evaluados con ``rules`` (ver ``assess``).

    ``match`` trae ``season, match_id, home_id, away_id``; ``stints``, ``momentum`` e ``incidents`` son los de ese partido (de más no molesta: se filtra por ``match_id``)."""
    get = match.get if isinstance(match, dict) else lambda key: getattr(match, key)
    match_id = int(get("match_id"))
    stints = stints[stints["match_id"] == match_id]
    momentum = momentum[momentum["match_id"] == match_id]
    incidents = None if incidents is None else incidents[incidents["match_id"] == match_id]
    clocked = stint_clock(stints, incidents)
    goals = [] if incidents is None else [key for key in (clock_key(r.minute, r.added_time) for r in incidents[incidents["type"] == "goal"].itertuples(index=False)) if key is not None]
    red_rows = clocked[clocked["exit_reason"].fillna("") == "expulsion"]
    frames = []
    for team_id, rival_id, is_home in ((int(get("home_id")), int(get("away_id")), True), (int(get("away_id")), int(get("home_id")), False)):
        stretches = team_stretches(stints, team_id, incidents)
        if stretches.empty:
            continue
        mine = clocked[clocked["team_id"] == team_id]
        exact = mine["source"].isin(rules.exact_sources).fillna(False).astype(bool) & ~mine["review"].fillna(True).astype(bool)
        loose = mine[~exact.to_numpy()]
        own_reds = sorted(red_rows.loc[red_rows["team_id"] == team_id, "out_key"].dropna())
        rival_reds = sorted(red_rows.loc[red_rows["team_id"] == rival_id, "out_key"].dropna())
        signed = _signed(momentum, is_home)
        team_mean = float(signed["value"].mean()) if len(signed) else math.nan
        rows = []
        for item in stretches.itertuples(index=False):
            touched = loose["in_key"].isna() | ((loose["in_key"] <= item.end) & (loose["out_key"].fillna(MATCH_END) >= item.start))  # el intervalo cerrado toca el tramo
            before = [item.start - g for g in goals if g <= item.start]
            value = stretch_momentum(momentum, item.start, item.end, is_home)
            rows.append({
                "season": _int(get("season")), "match_id": match_id, "team_id": team_id, "is_home": is_home, **item._asdict(),
                "expected_xi": XI - sum(1 for key in own_reds if key <= item.start),
                "exact": not bool(touched.any()),
                "own_red_key": own_reds[0] if own_reds else math.nan,
                "rival_red_key": rival_reds[0] if rival_reds else math.nan,
                "goal_gap": min(before) if before and item.start > 0 else math.nan,
                "momentum": value, "team_momentum": team_mean, "relative": value - team_mean,
            })
        frames.append(pd.DataFrame(rows))
    if not frames:
        return pd.DataFrame()
    return assess(pd.concat(frames, ignore_index=True), rules)


def _reasons(row: Any, rules: StretchRules) -> list[str]:
    failed = []
    if pd.isna(row.momentum):
        failed.append("sin_impulso")
    if row.xi_size != row.expected_xi:
        failed.append("xi_incompleto")
    if not row.exact:
        failed.append("minutos_no_exactos")
    if (not pd.isna(row.own_red_key) and row.own_red_key < row.end) or (rules.rival_red_invalidates and not pd.isna(row.rival_red_key) and row.rival_red_key < row.end):
        failed.append("expulsion")
    if not pd.isna(row.goal_gap) and row.goal_gap <= rules.goal_window:
        failed.append("gol_reciente")
    if row.duration < rules.min_duration:
        failed.append("duracion")
    return failed


def assess(frame: pd.DataFrame, rules: StretchRules = StretchRules()) -> pd.DataFrame:
    """Vuelve a evaluar la regla 2 con otros umbrales sin reconstruir los tramos: ``valid``, ``reason`` (la primera que falla, en ``RULE_ORDER``) y ``reasons`` (todas)."""
    out = frame.copy()
    reasons = [tuple(_reasons(row, rules)) for row in out.itertuples(index=False)]
    out["reasons"] = reasons
    out["reason"] = [items[0] if items else None for items in reasons]
    out["valid"] = [not items for items in reasons]
    return out


def league_stretches(matches: pd.DataFrame, stints: pd.DataFrame, momentum: pd.DataFrame, incidents: pd.DataFrame | None, rules: StretchRules = StretchRules()) -> pd.DataFrame:
    """Los tramos de todos los partidos de ``matches`` que tienen stints."""
    by_stints = dict(tuple(stints.groupby("match_id")))
    by_momentum = dict(tuple(momentum.groupby("match_id")))
    by_incidents = {} if incidents is None else dict(tuple(incidents.groupby("match_id")))
    empty_momentum = momentum.iloc[0:0]
    frames = []
    for match in matches.itertuples(index=False):
        match_id = int(match.match_id)
        if match_id not in by_stints:
            continue
        frames.append(match_stretches(match, by_stints[match_id], by_momentum.get(match_id, empty_momentum), by_incidents.get(match_id), rules))
    frames = [frame for frame in frames if not frame.empty]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def validity_report(frame: pd.DataFrame, rules: StretchRules = StretchRules()) -> pd.DataFrame:
    """Cuántos tramos sobreviven a cada regla. Una fila ``total``, una por regla (en ``RULE_ORDER``, acumulando) y ``final``.

    ``descartados_por_regla``: tramos que fallan esa regla, fallen o no otras. ``tramos``/``minutos``: los que siguen tras aplicar esa regla y las anteriores. ``partidos``: partidos con algún
    tramo vivo; ``equipo_partido_con_dos``: equipo-partido con dos o más tramos vivos (lo mínimo para un con/sin)."""
    assessed = assess(frame, rules)
    alive = pd.Series(True, index=assessed.index)

    def row(name: str, dropped: int | None) -> dict[str, Any]:
        live = assessed[alive]
        pairs = live.groupby(["match_id", "team_id"]).size()
        return {"regla": name, "descartados_por_regla": dropped, "tramos": int(alive.sum()), "minutos": float(live["duration"].sum()),
                "partidos": int(live["match_id"].nunique()), "equipo_partido_con_dos": int((pairs >= 2).sum())}

    rows = [row("total", None)]
    for rule in RULE_ORDER:
        failing = assessed["reasons"].apply(lambda items, rule=rule: rule in items)
        alive &= ~failing
        rows.append(row(rule, int(failing.sum())))
    rows.append({**rows[-1], "regla": "final", "descartados_por_regla": int((~assessed["valid"]).sum())})
    return pd.DataFrame(rows)


# --- con y sin un jugador --------------------------------------------------------------------------------------------------------------------------------

@dataclass
class OnOff:
    """Con y sin un jugador. ``effect`` es el impulso relativo medio con él menos sin él (encogido); ``direction`` es ``mayor``/``menor`` o ``None`` si el intervalo cruza el cero."""

    player_id: int
    status: str  # "ok" o "sin_datos_suficientes"
    reasons: tuple[str, ...] = ()
    n_matches: int = 0
    block_matches: int = 0
    minutes_with: float = 0.0
    minutes_without: float = 0.0
    effect: float | None = None
    low: float | None = None
    high: float | None = None
    direction: str | None = None
    differences: list[float] = field(default_factory=list, repr=False)


def _contributions(group: pd.DataFrame, rules: StretchRules, players: set[int] | None = None) -> dict[int, tuple[str, float, float, float]]:
    """De un equipo en un partido, para cada jugador que entra o sale: ``("bloque", …)`` o ``("ok", diferencia, minutos con, minutos sin)``. Quien juega todo o nada no aparece."""
    group = group.sort_values("stretch")
    lineups = [set(value) for value in group["lineup"]]
    valid = group["valid"].to_numpy(dtype=bool)
    duration = group["duration"].to_numpy(dtype=float)
    relative = group["relative"].to_numpy(dtype=float)
    everyone = set().union(*lineups) if lineups else set()
    out: dict[int, tuple[str, float, float, float]] = {}
    for player in everyone if players is None else everyone & players:
        inside = np.array([player in lineup for lineup in lineups])
        if inside.all() or not inside.any():
            continue
        # compañeros que cruzan la línea en el mismo sentido que él (salen con él o entran con él); su reemplazo no cuenta
        block = any(len(((lineups[i - 1] - lineups[i]) if inside[i - 1] else (lineups[i] - lineups[i - 1])) - {player}) > rules.max_companions
                    for i in range(1, len(lineups)) if inside[i] != inside[i - 1])
        if block:
            out[player] = ("bloque", math.nan, 0.0, 0.0)
            continue
        on, off = valid & inside, valid & ~inside
        if not on.any() or not off.any():
            continue
        with_mean = float(np.average(relative[on], weights=duration[on]))
        without_mean = float(np.average(relative[off], weights=duration[off]))
        out[player] = ("ok", with_mean - without_mean, float(duration[on].sum()), float(duration[off].sum()))
    return out


def _summarize(player_id: int, items: list[tuple[str, float, float, float]], rules: StretchRules) -> OnOff:
    usable = [item for item in items if item[0] == "ok"]
    result = OnOff(player_id, "sin_datos_suficientes", n_matches=len(usable), block_matches=sum(1 for item in items if item[0] == "bloque"),
                   minutes_with=sum(item[2] for item in usable), minutes_without=sum(item[3] for item in usable), differences=[item[1] for item in usable])
    reasons = []
    if result.n_matches < rules.min_matches:
        reasons.append("partidos")
    if result.minutes_with < rules.min_side_minutes:
        reasons.append("minutos_con")
    if result.minutes_without < rules.min_side_minutes:
        reasons.append("minutos_sin")
    result.reasons = tuple(reasons)
    if reasons:
        return result
    diffs = np.array(result.differences)
    n = len(diffs)
    mean = float(diffs.mean())
    error = float(diffs.std(ddof=1)) / math.sqrt(n) if n > 1 else math.inf
    half = float(stats.t.ppf(0.5 + rules.level / 2, n - 1)) * error if error > 0 else 0.0
    factor = n / (n + rules.shrink)
    result.status = "ok"
    result.effect, result.low, result.high = mean * factor, (mean - half) * factor, (mean + half) * factor
    result.direction = None if result.low <= 0 <= result.high else ("mayor" if result.effect > 0 else "menor")
    return result


def on_off(frame: pd.DataFrame, player_id: int, rules: StretchRules = StretchRules()) -> OnOff:
    """Con y sin ``player_id`` sobre los tramos de ``frame`` (de ``league_stretches``/``match_stretches``), con las reglas 3-5. Nunca se comparan partidos distintos:
    cada partido aporta su propia diferencia (con − sin, ponderada por duración) y se promedian esas diferencias."""
    frame = assess(frame, rules)
    items = []
    for _, group in frame.groupby(["match_id", "team_id"]):
        found = _contributions(group, rules, {int(player_id)})
        if int(player_id) in found:
            items.append(found[int(player_id)])
    return _summarize(int(player_id), items, rules)


def on_off_table(frame: pd.DataFrame, rules: StretchRules = StretchRules(), by: tuple[str, ...] = ()) -> pd.DataFrame:
    """``on_off`` de todos los jugadores de una pasada; ``by`` agrupa además por columnas del tramo (``("season",)`` o ``("season", "team_id")``)."""
    frame = assess(frame, rules)
    pooled: dict[tuple, list] = {}
    players: set[tuple] = set()
    for keys, group in frame.groupby(["match_id", "team_id"]):
        extra = tuple(group[column].iloc[0] for column in by)
        for lineup in group["lineup"]:
            players.update((*extra, int(player)) for player in lineup)
        for player, item in _contributions(group, rules).items():
            pooled.setdefault((*extra, player), []).append(item)
    rows = []
    for key in sorted(players):
        result = _summarize(key[-1], pooled.get(key, []), rules)
        rows.append({**dict(zip(by, key[:-1])), "player_id": key[-1], "status": result.status, "reasons": result.reasons, "n_matches": result.n_matches,
                     "block_matches": result.block_matches, "minutes_with": result.minutes_with, "minutes_without": result.minutes_without,
                     "effect": result.effect, "low": result.low, "high": result.high, "direction": result.direction})
    return pd.DataFrame(rows)


def load_inputs(directory: Path | str = DEFAULT_DIR) -> dict[str, pd.DataFrame]:
    """Los cuatro parquets que usa el módulo (solo lectura)."""
    directory = Path(directory)
    return {name: pd.read_parquet(directory / f"{name}.parquet") for name in ("player_stints", "match_momentum", "match_incidents", "matches")}
