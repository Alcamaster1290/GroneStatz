"""Contraste por minutos en cancha de una combinación de ``lines.py``: los sucesos del intervalo en que todos sus integrantes estuvieron juntos frente al resto.

Módulo puro. Quién forma la combinación lo deciden los titulares (``lines.py``); aquí solo se mide la **exposición**:

- **Reloj.** El de ``stretches.py`` (``stint_clock`` y ``clock_key``), de 0 a ``MATCH_END`` = 91: los 90 minutos reglamentarios y medio minuto por cada descuento. Un suceso o
  un cambio del minuto ``k`` cae en ``k``; uno del descuento cae en 45,5 o 90,5 (``added_time`` de ``match_incidents`` lo dice; un cambio del stint se aclara con el incidente
  del cambio o de la roja). Así el descuento del primer tiempo queda antes de los cambios del entretiempo (con el minuto efectivo, un 45'+2 sería el 47 y quedaría después del
  cambio del 46). Lo que se pierde: dentro de un mismo descuento no se sabe el orden; todo lo que pasa en él cuenta **después** de un corte en ese descuento (como en
  ``stretches``: el punto ``k`` ya es del tramo nuevo). Los tiros de ``shot_events`` no traen descuento: su minuto 45 o 90 es el reglamentario y cae en 45 o 90 (antes del corte
  del descuento); más de 90 cae en 90,5.
- **Intervalo juntos.** La intersección de ``[in_key, out_key)`` de todos los integrantes: como son titulares empieza en 0 y termina con la primera salida (cambio o roja). Solo
  con minutos exactos: ``source`` en ``EXACT_SOURCES`` y ``review`` falso para **todos** los integrantes; si a alguno le falta, el partido de esa combinación se descarta (no entra
  ni «con» ni «sin») y se cuenta en ``matches_inexact``. En el release 2022-2026 hay 486 stints con ``review`` y 38 ``estimado`` de 48 452.
- **Sucesos.** Un suceso del minuto ``m`` cuenta en ``[a, b)`` si ``a <= m < b``. Goles: ``match_incidents`` tipo ``goal`` (``team_id`` es el equipo que anota, también en
  autogoles). Tarjetas: tipo ``card`` sin las del cuerpo técnico (``is_staff``), ``team_id`` es el equipo del amonestado; ``yellow`` es amarilla y ``red`` o ``yellowRed`` roja.
  Tiros: ``shot_events`` sin ``situation == 'shootout'``; el xG de un partido solo cuenta si el partido tiene tiros (si no, sus minutos tampoco entran en las tasas de xG).
- **On y off.** «On» = el intervalo juntos en los partidos en que la combinación empezó junta (los de ``lines.py``). «Off» = el resto de esos partidos más los partidos **sin** la
  combinación (los mismos «sin» del contraste por partido), enteros. Así ``minutes_together + off_minutes = 91 × (partidos con minutos exactos + partidos sin)``.
- **Tasas e intervalo.** Por 90 minutos de reloj. La diferencia on − off se remuestrea por **partido** (bootstrap estratificado: los partidos con y los partidos sin por separado;
  en cada réplica se suman sucesos y minutos y luego se divide). La métrica principal es la **xGD por 90** (xG a favor − en contra): en todas las líneas más es mejor y tiene menos
  varianza que los goles; también se informa la GD por 90. ``p_better_min`` = P(diferencia de xGD/90 > 0) en el bootstrap (los empates cuentan medio); ``z_min`` = diferencia /
  desviación del bootstrap; ``distinguishable_min`` si el IC95 de la xGD/90 no cruza el cero.
- **Mínimo.** ``minutes_ok`` exige ``MIN_MINUTES_TOGETHER`` = 400 minutos juntos (unos 4,5 partidos completos). El criterio de publicación es el de ``lines.py`` (3 partidos
  juntos de titulares desde el 2026-12-19, antes 8; al menos 45 minutos cada uno): los 400 solo sacan del resumen agregado a las que casi no compartieron cancha. Las
  variables de las Estadísticas de Torneo (tiros, asistencias, goles de los integrantes) están en ``line_score.py``, con este mismo reloj y estos mismos minutos exactos.

Lo que no corrige: el estado del marcador y las expulsiones del rival cambian el partido y no se descuentan; los partidos en que la combinación coincidió sin empezar junta cuentan
enteros como «off». Asociación, no causa.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from gronestats.analysis.stretches import MATCH_END, StretchRules, clock_key, stint_clock

EXACT_SOURCES = StretchRules().exact_sources
MIN_MINUTES_TOGETHER = 400
CI_LEVEL = 0.95
RED_CLASSES = ("red", "yellowRed")
EVENTS = ("gf", "ga", "xgf", "xga", "yellows_own", "reds_own", "yellows_rival", "reds_rival")
_COUNTS = [f"{side}_{event}" for side in ("on", "off") for event in EVENTS]
COLUMNS = [
    "matches_minutes", "matches_inexact", "minutes_together", "off_minutes", *_COUNTS, "on_xg_minutes", "off_xg_minutes",
    "on_gf90", "on_ga90", "on_gd90", "off_gf90", "off_ga90", "off_gd90",
    "on_xgf90", "on_xga90", "on_xgd90", "off_xgf90", "off_xga90", "off_xgd90",
    "diff_gd90", "diff_gd90_low", "diff_gd90_high", "diff_xgd90", "diff_xgd90_low", "diff_xgd90_high",
    "z_min", "p_better_min", "p_better_min_gd", "distinguishable_min", "minutes_ok",
]


@dataclass
class MinuteContext:
    spans: dict[tuple[int, int, int], tuple[float, float] | None]  # (match, equipo, jugador) -> [entra, sale) en el reloj; None si el minuto no es exacto
    events: dict[int, tuple[np.ndarray, np.ndarray, np.ndarray]]  # partido -> (reloj, equipo, matriz [gol, xg, amarilla, roja]) de cada suceso
    xg_matches: set[int] = field(default_factory=set)  # partidos con tiros


def _int(value) -> int | None:
    return None if value is None or pd.isna(value) else int(value)


def minute_context(stints: pd.DataFrame, incidents: pd.DataFrame, shots: pd.DataFrame | None) -> MinuteContext:
    """Los intervalos en el reloj de cada stint y los sucesos de cada partido (ver el docstring del módulo)."""
    incidents = incidents if incidents is not None else pd.DataFrame(columns=["match_id", "type"])
    spans: dict[tuple[int, int, int], tuple[float, float] | None] = {}
    by_match = {int(key): group for key, group in incidents.groupby("match_id")} if len(incidents) else {}
    for match_id, group in stints.groupby("match_id"):
        clocked = stint_clock(group, by_match.get(int(match_id)))
        sources = clocked["source"] if "source" in clocked else pd.Series(pd.NA, index=clocked.index)
        review = clocked["review"] if "review" in clocked else pd.Series(True, index=clocked.index)
        exact = sources.isin(EXACT_SOURCES).fillna(False).astype(bool) & ~review.fillna(True).astype(bool)
        for row, ok in zip(clocked.itertuples(index=False), exact):
            player = _int(row.player_id)
            if player is None:
                continue
            good = bool(ok) and not pd.isna(row.in_key) and not pd.isna(row.out_key)
            spans[(int(row.match_id), int(row.team_id), player)] = (float(row.in_key), float(row.out_key)) if good else None
    rows: list[tuple[int, float, int, float, float, float, float]] = []
    for row in incidents.itertuples(index=False):
        kind = getattr(row, "type", None)
        if kind not in ("goal", "card") or _int(row.team_id) is None:
            continue
        key = clock_key(row.minute, row.added_time)
        if key is None:
            continue
        if kind == "goal":
            rows.append((int(row.match_id), key, int(row.team_id), 1.0, 0.0, 0.0, 0.0))
        elif not bool(getattr(row, "is_staff", False)):
            label = row[incidents.columns.get_loc("class")]
            rows.append((int(row.match_id), key, int(row.team_id), 0.0, 0.0, float(label == "yellow"), float(label in RED_CLASSES)))
    xg_matches: set[int] = set()
    if shots is not None and len(shots):
        valid = shots[shots["situation"].fillna("") != "shootout"]
        xg_matches = {int(value) for value in valid["match_id"].dropna()}
        for row in valid.itertuples(index=False):
            key = clock_key(row.minute)
            if key is None or _int(row.team_id) is None or pd.isna(row.xg):
                continue
            rows.append((int(row.match_id), key, int(row.team_id), 0.0, float(row.xg), 0.0, 0.0))
    events: dict[int, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
    if rows:
        frame = pd.DataFrame(rows, columns=["match_id", "key", "team_id", "goal", "xg", "yellow", "red"])
        for match_id, group in frame.groupby("match_id"):
            events[int(match_id)] = (group["key"].to_numpy(float), group["team_id"].to_numpy(np.int64), group[["goal", "xg", "yellow", "red"]].to_numpy(float))
    return MinuteContext(spans, events, xg_matches)


def together_interval(context: MinuteContext, match_id: int, team_id: int, members: list[int]) -> tuple[float, float] | None:
    """``[inicio, fin)`` en que todos los integrantes estuvieron juntos; None si a alguno le falta el minuto exacto."""
    start, end = 0.0, MATCH_END
    for player in members:
        span = context.spans.get((int(match_id), int(team_id), int(player)))
        if span is None:
            return None
        start, end = max(start, span[0]), min(end, span[1])
    return start, max(start, end)


def _vector(context: MinuteContext, match_id: int, team_id: int, mask_fn) -> np.ndarray:
    """Los 8 conteos de ``EVENTS`` desde el equipo, con los sucesos que cumplen ``mask_fn(reloj)``."""
    item = context.events.get(int(match_id))
    if item is None:
        return np.zeros(len(EVENTS))
    keys, teams, values = item
    picked = mask_fn(keys)
    own = picked & (teams == team_id)
    rival = picked & (teams != team_id)
    g, x, y, r = (values[own].sum(axis=0) if own.any() else np.zeros(4))
    gr, xr, yr, rr = (values[rival].sum(axis=0) if rival.any() else np.zeros(4))
    return np.array([g, gr, x, xr, y, r, yr, rr])


def _rate(events: np.ndarray, minutes: np.ndarray) -> np.ndarray:
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(minutes > 0, events / np.where(minutes > 0, minutes, 1) * 90.0, np.nan)


def _p_better(boot: np.ndarray) -> float:
    boot = boot[~np.isnan(boot)]
    if not boot.size:
        return np.nan
    return float((boot > 0).mean() + 0.5 * (boot == 0).mean())


def contrast(context: MinuteContext, team_id: int, members: list[int], with_matches: list[int], without_matches: list[int],
             rng: np.random.Generator, n_boot: int, min_minutes: float = MIN_MINUTES_TOGETHER) -> dict:
    """Las columnas ``COLUMNS`` de una combinación: ``with_matches`` son los partidos en que empezó junta y ``without_matches`` los partidos sin ella del alcance."""
    on_rows, off_rows, on_min, off_min, xg_flag = [], [], [], [], []
    inexact = 0
    for match_id in with_matches:
        span = together_interval(context, match_id, team_id, members)
        if span is None:
            inexact += 1
            continue
        a, b = span
        on_rows.append(_vector(context, match_id, team_id, lambda k: (k >= a) & (k < b)))
        off_rows.append(_vector(context, match_id, team_id, lambda k: (k < a) | (k >= b)))
        on_min.append(b - a)
        off_min.append(MATCH_END - (b - a))
        xg_flag.append(int(match_id) in context.xg_matches)
    n = len(on_rows)
    for match_id in without_matches:
        off_rows.append(_vector(context, match_id, team_id, lambda k: np.ones(len(k), dtype=bool)))
        off_min.append(MATCH_END)
        xg_flag.append(int(match_id) in context.xg_matches)
    out: dict = {column: np.nan for column in COLUMNS}
    out.update({"matches_minutes": n, "matches_inexact": inexact, "distinguishable_min": False, "minutes_ok": False})
    if not n:
        return out
    on_ev, off_ev = np.array(on_rows), np.array(off_rows)
    on_m, off_m = np.array(on_min), np.array(off_min)
    flag = np.array(xg_flag, dtype=bool)
    on_xm, off_xm = on_m * flag[:n], off_m * flag
    on_sum, off_sum = on_ev.sum(axis=0), off_ev.sum(axis=0)
    out.update({"minutes_together": float(on_m.sum()), "off_minutes": float(off_m.sum()),
                "on_xg_minutes": float(on_xm.sum()), "off_xg_minutes": float(off_xm.sum())})
    for i, event in enumerate(EVENTS):
        out[f"on_{event}"] = float(on_sum[i])
        out[f"off_{event}"] = float(off_sum[i])
    for side, total, minutes, xminutes in (("on", on_sum, on_m.sum(), on_xm.sum()), ("off", off_sum, off_m.sum(), off_xm.sum())):
        gf, ga, xgf, xga = (float(_rate(np.array(v), np.array(m))) for v, m in ((total[0], minutes), (total[1], minutes), (total[2], xminutes), (total[3], xminutes)))
        out.update({f"{side}_gf90": gf, f"{side}_ga90": ga, f"{side}_gd90": gf - ga, f"{side}_xgf90": xgf, f"{side}_xga90": xga, f"{side}_xgd90": xgf - xga})
    out["diff_gd90"] = out["on_gd90"] - out["off_gd90"]
    out["diff_xgd90"] = out["on_xgd90"] - out["off_xgd90"]
    out["minutes_ok"] = bool(out["minutes_together"] >= min_minutes)
    # bootstrap estratificado por partido: los con (que aportan on y off) y los sin (solo off)
    on_gd, on_xgd = on_ev[:, 0] - on_ev[:, 1], on_ev[:, 2] - on_ev[:, 3]
    off_gd, off_xgd = off_ev[:, 0] - off_ev[:, 1], off_ev[:, 2] - off_ev[:, 3]
    k = len(off_rows) - n
    w = rng.integers(0, n, size=(n_boot, n))
    o = rng.integers(n, n + k, size=(n_boot, k)) if k else np.zeros((n_boot, 0), dtype=np.int64)
    off_idx = np.concatenate([w, o], axis=1)
    boot = {}
    for name, on_v, off_v, on_mm, off_mm in (("gd", on_gd, off_gd, on_m, off_m), ("xgd", on_xgd, off_xgd, on_xm, off_xm)):
        boot[name] = _rate(on_v[w].sum(axis=1), on_mm[w].sum(axis=1)) - _rate(off_v[off_idx].sum(axis=1), off_mm[off_idx].sum(axis=1))
    alpha = (1 - CI_LEVEL) / 2 * 100
    if n >= 2:
        for name in ("gd", "xgd"):
            values = boot[name][~np.isnan(boot[name])]
            if values.size:
                low, high = np.percentile(values, [alpha, 100 - alpha])
                out[f"diff_{name}90_low"], out[f"diff_{name}90_high"] = float(low), float(high)
        out["p_better_min"] = _p_better(boot["xgd"])
        out["p_better_min_gd"] = _p_better(boot["gd"])
        spread = np.nanstd(boot["xgd"]) if np.isfinite(boot["xgd"]).any() else np.nan
        out["z_min"] = float(out["diff_xgd90"] / spread) if spread and np.isfinite(spread) and spread > 0 and not np.isnan(out["diff_xgd90"]) else np.nan
        low, high = out["diff_xgd90_low"], out["diff_xgd90_high"]
        out["distinguishable_min"] = bool(not np.isnan(low) and (low > 0 or high < 0))
    return out
