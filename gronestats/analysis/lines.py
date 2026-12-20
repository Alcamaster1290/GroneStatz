"""Mejores líneas: duplas de centrales, conexiones del mediocampo (duplas y tríos) y duplas de delanteros de un mismo equipo (``docs/plan-mejores-lineas.md``).

Reglas (decisiones confirmadas el 2026-12-05; el mediocampo se reabrió el mismo día con la definición de bloque de 3 o 4):

- **Partidos.** Solo los de ``team_match`` (fase regular), sin los administrativos. Una combinación cuenta un partido cuando **todos** sus integrantes
  fueron titulares y jugaron al menos ``MIN_MINUTES`` (la primera parte). El partido cuenta una vez por combinación y siempre dentro de un mismo equipo:
  un jugador que cambia de club no une sus partidos.
- **Centrales.** Solo equipos-partido con formación de 4 atrás (``lineups.formation`` empieza por «4»); los de 3 o 5 atrás quedan fuera y se cuentan.
  De los defensas titulares (``player_match.position == 'D'``) se toman los 2 centrales por ``average_y`` (el eje va de 0 a 100 de banda a banda, con el
  centro en 50): con exactamente 4 defensas, los dos del medio ordenados de banda a banda; con otro número, los 2 más cerca de 50. Medido en 2022-2026:
  en 65 de 1643 partidos con 4 defensas la línea entera estaba corrida a un costado y «los más cerca de 50» elegía un lateral. Si a algún defensa
  titular le falta ``average_y`` el partido queda fuera: no se adivina quién es lateral.
- **Mediocampo.** El bloque son los titulares ``position == 'M'``; el equipo-partido solo entra con exactamente 3 o 4 (con menos o con 5 o más queda fuera y se
  cuenta). Dentro del bloque, ``medios`` son todas las **duplas** (3 en un bloque de 3, 6 en uno de 4, ids «a,b»), ``trios`` todos los **tríos** (el bloque de 3 o los 4
  tríos de un bloque de 4, «a,b,c»). Un equipo-partido aporta varias unidades. Cada unidad
  exige sus propios 45 minutos: si un medio sale antes, caen las unidades que lo incluyen y las demás del bloque siguen contando (el equipo-partido se cuenta como «entra»
  en la cobertura si aporta al menos una unidad). Los ``trios`` solo en formaciones 4-2-3-1 y 4-3-3 (``LINE_FORMATIONS``); fuera de
  ellas el equipo-partido se cuenta como «formación fuera de…». **Delanteros.** La dupla solo con exactamente 2 titulares ``F``.
- **Métrica que ordena.** Centrales: goles recibidos por partido (menos es mejor). Medios y tríos: puntos por partido. Delanteros: goles a favor por partido.
- **Evidencia graduada.** ``p_better``: probabilidad bootstrap (misma semilla por combinación que el intervalo) de que la combinación sea **mejor** que su equipo sin ella en
  la métrica que ordena: en centrales ``diff < 0`` (menos goles recibidos), en las demás ``diff > 0``; las réplicas empatadas cuentan medio. Nula con menos de 2 partidos sin.
  ``z``: z de Welch de ``diff`` (con − sin, el signo crudo: en centrales negativo es bueno), con varianzas muestrales; nula con menos de 2 partidos en algún lado.
  En el resumen por línea, ``p_value_perm`` (``permutation_pvalues``) es el p-valor de la proporción favorable con un nulo por permutación dentro de cada equipo y
  temporada, que respeta que las combinaciones comparten jugadores y partidos; la binomial ``p_value_favorable`` lo ignora y es optimista.
- **Por minutos** (``line_minutes.py``, solo si se pasan ``incidents``): los sucesos del intervalo en que la combinación estuvo junta en cancha frente al resto del equipo.
- **Salvaguardas.** (1) Con y sin: la misma métrica del equipo en los partidos del alcance en que la combinación **no** empezó junta (falta al menos uno
  entre los titulares); los partidos en que empezaron juntos pero quedaron fuera por la regla de la línea (3 atrás, menos de 45 minutos…) no están en
  ningún grupo. En la carrera, el «sin» son los partidos del equipo en las temporadas en que la combinación sumó algún partido. (2) Intervalo del 95 %
  por bootstrap por partido (semilla fija por combinación, reproducible) y valor encogido hacia la media de la liga con ``n / (n + SHRINK)`` como en
  ``teammates``; ese puesto es ``rank_metric``. (3) ``sample`` «corta» con menos de ``SHORT_SAMPLE`` partidos juntos (y «suficiente» desde ahí) y ``distinguishable``
  cuando el IC95 de la diferencia con y sin no cruza el cero (hacen falta 2 partidos sin la combinación). Desde el 2026-12-19 quedan solo por compatibilidad: la API ya no
  los usa para ordenar ni para rotular.
- **Estadísticas de Torneo** (``line_score.py``, 2026-12-19). Mínimo 3 partidos juntos en todas las líneas. Variables nuevas por combinación (tiros, imbatidas, goles,
  asistencias, tiros y xG de los integrantes; on/off y proporción del equipo), su z y percentil frente a las demás combinaciones de la línea y alcance, y un puntaje con
  pesos de un ridge validado dejando una temporada fuera; ``rank`` es el puesto por ``score_shrunk`` (el puntaje encogido con un k empírico) y ``p_improves`` la
  probabilidad encogida de que la combinación mejore a su equipo. Los pesos de cada línea salen con ``build_lines(..., with_weights=True)`` (tabla ``line_weights``).

Una asociación no es una causa: el ranking de una dupla mide al equipo con esa dupla, no a la dupla.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import numpy as np
import pandas as pd
from scipy import sparse, stats

from gronestats.analysis import line_minutes, line_score
from gronestats.analysis.teammates import CAREER, SHRINK

LINES = ("centrales", "medios", "trios", "delanteros")
# partidos juntos como titulares: 3 en todas las líneas (Alvaro, 2026-12-19: «sacar conclusiones con pocos datos»); con pocos partidos el puntaje se encoge hacia la
# media (``line_score``) en vez de llevar una etiqueta. Antes 8 (2026-12-05).
MIN_MATCHES = {"centrales": 3, "medios": 3, "trios": 3, "delanteros": 3}
PUBLISHED_LINES = LINES
MIN_MINUTES = 45  # minutos de un titular para que el partido cuente «juntos»
SHORT_SAMPLE = 15  # partidos juntos por debajo de los cuales la muestra es «corta» (medio campeonato); no depende del mínimo publicado
CI_LEVEL = 0.95
# métrica que ordena, columna de ``team_match`` de la que sale y si menos es mejor
METRIC = {"centrales": ("ga_pg", "ga", True), "medios": ("points_pg", "points", False), "trios": ("points_pg", "points", False),
          "delanteros": ("gf_pg", "gf", False)}
# índice fijo de cada línea en la semilla: agregar líneas no cambia los intervalos ya publicados de centrales (0) y delanteros (2)
LINE_SEED = {"centrales": 0, "medios": 1, "delanteros": 2, "trios": 3}
MIDFIELD = {"medios": 2, "trios": 3}  # tamaño de la unidad dentro del bloque de medios
# formaciones en que se publica cada línea del mediocampo (Alvaro, 2026-12-06): los tríos con dos pivotes o tres medios; las duplas, sin límite
LINE_FORMATIONS = {"trios": ("4-2-3-1", "4-3-3")}
TREND = 0.80  # ``p_better`` desde el que una combinación «tiende» a mejorar a su equipo (y hasta 1 − TREND, a empeorarlo)
ENTERS = "entra"
N_PERM = 500  # permutaciones del p-valor de ``permutation_pvalues`` (error de Monte Carlo ±0,01 con p ≈ 0,05)
PERM_SEED = 104729  # sal de la semilla de las permutaciones: no coincide con la de ningún intervalo bootstrap
MIN_MINUTES_TOGETHER = line_minutes.MIN_MINUTES_TOGETHER

COLUMNS = [
    "season", "line", "team_id", "player_ids", "matches", "seasons", "metric", "value",
    "ga_pg", "gf_pg", "gd_pg", "points_pg", "win_share", "clean_sheet_share", "xg_pg", "xga_pg", "xg_matches",
    "n_without", "without_value", "without_ga_pg", "without_gf_pg", "without_points_pg",
    "diff", "diff_low", "diff_high", "ci_low", "ci_high", "league_mean", "shrunk", "rank", "sample", "distinguishable",
    "z", "p_better", *line_minutes.COLUMNS, *line_score.COLUMNS,
]
SUMMARY_COLUMNS = [
    "season", "line", "metric", "lower_is_better", "n_combos", "n_compared", "n_favorable", "share_favorable", "mean_diff", "mean_z",
    "n_trend_favorable", "n_trend_unfavorable", "share_trend_favorable", "expected_trend_by_chance", "p_value_favorable", "p_value_perm", "n_distinguishable",
    "n_combos_min", "n_favorable_min", "share_favorable_min", "mean_diff_xgd90", "mean_diff_gd90", "mean_z_min",
    "n_trend_favorable_min", "n_trend_unfavorable_min", "share_trend_favorable_min", "p_value_favorable_min", "n_distinguishable_min",
]


@dataclass
class _Context:
    results: pd.DataFrame  # una fila por equipo-partido de ``team_match`` (incluye los administrativos)
    starters: dict[tuple[int, int], pd.DataFrame]  # titulares de cada (match_id, team_id)
    starter_sets: dict[tuple[int, int], frozenset[int]]
    minutes: line_minutes.MinuteContext | None = None  # intervalos y sucesos para el contraste por minutos (None si no se pasaron ``incidents``)
    score: line_score.ScoreContext | None = None  # sucesos con autor y asistente para las Estadísticas de Torneo


def _ids(frame: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    frame = frame.copy()
    for column in columns:
        frame[column] = pd.to_numeric(frame[column]).astype("int64")
    return frame


def _context(stints: pd.DataFrame, player_match: pd.DataFrame, average_positions: pd.DataFrame, lineups: pd.DataFrame, team_match: pd.DataFrame,
             incidents: pd.DataFrame | None = None, shots: pd.DataFrame | None = None) -> _Context:
    results = _ids(team_match, ["season", "match_id", "team_id"])
    results["administrative"] = results.get("administrative", pd.Series(False, index=results.index)).fillna(False).astype(bool)
    for column in ("gf", "ga", "points"):
        results[column] = pd.to_numeric(results[column]).astype(float)
    results["gd"] = results["gf"] - results["ga"]
    results["win"] = results["win"].astype(float)
    results["clean_sheet"] = results["clean_sheet"].astype(float)
    for column in ("xg", "xga"):
        results[column] = pd.to_numeric(results[column], errors="coerce").astype(float) if column in results else np.nan
    starters = pd.DataFrame(columns=["match_id", "team_id", "player_id", "minutes", "position", "average_y", "formation"])
    if not stints.empty:
        started = stints[stints["is_starter"].fillna(False).astype(bool)]
        starters = _ids(started[["match_id", "team_id", "player_id", "minutes"]], ["match_id", "team_id", "player_id"])
        starters["minutes"] = pd.to_numeric(starters["minutes"]).astype(float)
        positions = _ids(player_match[["match_id", "player_id", "position"]], ["match_id", "player_id"]).drop_duplicates(["match_id", "player_id"])
        averages = _ids(average_positions[["match_id", "player_id", "average_y"]], ["match_id", "player_id"]).drop_duplicates(["match_id", "player_id"])
        formations = _ids(lineups[["match_id", "team_id", "formation"]], ["match_id", "team_id"]).drop_duplicates(["match_id", "team_id"])
        starters = (starters.merge(positions, on=["match_id", "player_id"], how="left")
                    .merge(averages, on=["match_id", "player_id"], how="left")
                    .merge(formations, on=["match_id", "team_id"], how="left"))
    groups = {(int(match), int(team)): group for (match, team), group in starters.groupby(["match_id", "team_id"])}
    sets = {key: frozenset(int(value) for value in group["player_id"]) for key, group in groups.items()}
    minutes = None if incidents is None or stints.empty else line_minutes.minute_context(stints, incidents, shots)
    score = line_score.score_context(minutes, incidents if minutes is not None else None, shots if minutes is not None else None, results)
    return _Context(results, groups, sets, minutes, score)


def _midfield(line: str, group: pd.DataFrame) -> tuple[str, list[list[int]] | None]:
    """Las unidades del bloque de medios: todas las combinaciones de ``MIDFIELD[line]`` titulares ``M`` cuyos integrantes jugaron al menos ``MIN_MINUTES``."""
    allowed = LINE_FORMATIONS.get(line)
    if allowed:
        formation = group["formation"].dropna()
        if formation.empty or str(formation.iloc[0]).strip() not in allowed:
            return "formación fuera de " + " y ".join(allowed), None
    block = group[group["position"] == "M"]
    size = MIDFIELD[line]
    low, high = 3, 4
    if len(block) < low:
        return f"menos de {low} mediocampistas titulares", None
    if len(block) > high:
        return "5 o más mediocampistas titulares", None
    long_enough = {int(row.player_id) for row in block.itertuples() if not pd.isna(row.minutes) and row.minutes >= MIN_MINUTES}
    ids = sorted(int(value) for value in block["player_id"])
    units = [list(unit) for unit in combinations(ids, size) if set(unit) <= long_enough]
    if not units:
        return f"integrante con menos de {MIN_MINUTES} min", None
    return ENTERS, units


def _members(line: str, group: pd.DataFrame) -> tuple[str, list[list[int]] | None]:
    """Motivo y unidades de la línea en un equipo-partido (``group``: sus titulares); cada unidad es la lista ordenada de sus integrantes."""
    if line in MIDFIELD:
        return _midfield(line, group)
    if line == "centrales":
        formation = group["formation"].dropna()
        if formation.empty:
            return "sin formación", None
        back = str(formation.iloc[0]).strip()[:1]
        if back != "4":
            return {"3": "defensa de 3", "5": "defensa de 5"}.get(back, "otra formación"), None
        defenders = group[group["position"] == "D"]
        if len(defenders) < 2:
            return "menos de 2 defensas", None
        if defenders["average_y"].isna().any():
            return "sin average_y", None
        if len(defenders) == 4:  # línea de 4: los dos del medio de banda a banda, aunque toda la línea esté corrida a un costado
            chosen = defenders.sort_values(["average_y", "player_id"]).iloc[1:3]
        else:  # 2, 3, 5 o más defensas: los dos más cerca del centro
            chosen = defenders.assign(gap=(defenders["average_y"] - 50).abs()).sort_values(["gap", "player_id"]).head(2)
    else:
        chosen = group[group["position"] == "F"]
        if len(chosen) != 2:
            return "no exactamente 2 delanteros", None
    if (chosen["minutes"].fillna(0) < MIN_MINUTES).any():
        return f"integrante con menos de {MIN_MINUTES} min", None
    return ENTERS, [sorted(int(value) for value in chosen["player_id"])]


def _units(context: _Context, line: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    if line not in LINES:
        raise ValueError(f"línea desconocida: {line!r} (use una de {LINES})")
    units, reasons = [], []
    for row in context.results.itertuples():
        key = (int(row.match_id), int(row.team_id))
        if row.administrative:
            reason, members = "administrativo", None
        elif key not in context.starters:
            reason, members = "sin titulares", None
        else:
            reason, members = _members(line, context.starters[key])
        reasons.append((int(row.season), reason))
        for unit in members or []:  # una fila por unidad: en el mediocampo un equipo-partido aporta varias
            units.append({"season": int(row.season), "match_id": key[0], "team_id": key[1], "player_ids": ",".join(str(value) for value in unit)})
    units_frame = pd.DataFrame(units, columns=["season", "match_id", "team_id", "player_ids"])
    counts = pd.DataFrame(reasons, columns=["season", "reason"]).value_counts().rename("team_matches").reset_index()
    career = counts.groupby("reason", as_index=False)["team_matches"].sum().assign(season=CAREER)
    coverage = pd.concat([counts, career], ignore_index=True).assign(line=line)[["season", "line", "reason", "team_matches"]]
    coverage["team_matches"] = coverage["team_matches"].astype("int64")
    return units_frame, coverage.sort_values(["season", "reason"]).reset_index(drop=True)


def line_units(stints: pd.DataFrame, player_match: pd.DataFrame, average_positions: pd.DataFrame, lineups: pd.DataFrame, team_match: pd.DataFrame, *, line: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Las unidades de ``line`` en cada equipo-partido que entra (``season, match_id, team_id, player_ids`` con los ids ordenados como números, «a,b»; en el
    mediocampo varias filas por equipo-partido) y la cobertura: cuántos equipos-partido entran y cuántos quedan fuera por cada motivo
    (``season, line, reason, team_matches``; ``season`` 0 suma todas)."""
    return _units(_context(stints, player_match, average_positions, lineups, team_match), line)


def _mean(values: np.ndarray) -> float:
    clean = values[~np.isnan(values)]
    return float(clean.mean()) if clean.size else np.nan


def _rng(seed: int, line: str, season: int, team_id: int, members: list[int]) -> np.random.Generator:
    """Generador propio de cada combinación: el intervalo no depende de qué otras filas se calculen ni de su orden."""
    return np.random.default_rng([int(seed), LINE_SEED[line], int(season), int(team_id), *members])


def _welch_z(together: np.ndarray, apart: np.ndarray) -> float:
    """z de Welch de la diferencia de medias (con − sin) con varianzas muestrales; nula con menos de 2 partidos en algún lado o sin varianza."""
    if len(together) < 2 or len(apart) < 2:
        return np.nan
    se = np.sqrt(together.var(ddof=1) / len(together) + apart.var(ddof=1) / len(apart))
    return float((together.mean() - apart.mean()) / se) if se > 0 else np.nan


def _scope(context: _Context, units: pd.DataFrame, season: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Los equipos-partido jugados (sin administrativos) y las unidades del alcance: una temporada o, con ``CAREER``, todas."""
    played = context.results[~context.results["administrative"]]
    if season != CAREER:
        played = played[played["season"] == season]
        units = units[units["season"] == season]
    return played, units


def _without(context: _Context, played: pd.DataFrame, team: int, group: pd.DataFrame, members: list[int]) -> pd.DataFrame:
    """El «sin» de una combinación (``group``: sus unidades del alcance): los partidos de su equipo, en las temporadas en que sumó alguno, en que no empezó junta."""
    seasons = {int(value) for value in group["season"]}
    scope = played[(played["team_id"] == team) & played["season"].isin(seasons)]
    member_set = frozenset(members)
    without_mask = [
        (int(m), team) in context.starter_sets and not member_set <= context.starter_sets[(int(m), team)]
        for m in scope["match_id"]
    ]
    return scope[np.array(without_mask, dtype=bool)] if len(scope) else scope


def _rank_scope(context: _Context, units: pd.DataFrame, line: str, season: int, minimum: int, n_boot: int, seed: int,
                min_minutes: float = MIN_MINUTES_TOGETHER) -> tuple[pd.DataFrame, dict]:
    """La tabla de un alcance con las columnas por partido y por minutos, las variables en bruto de ``line_score`` y ``rank_metric`` (el puesto por la métrica
    única encogida, el de antes); ``rank`` y el puntaje los pone ``line_score.finish``. Devuelve también los arreglos por partido de cada combinación."""
    metric, source, lower_better = METRIC[line]
    played, units = _scope(context, units, season)
    league = float(played[source].mean()) if len(played) else np.nan
    by_key = played.set_index(["match_id", "team_id"])
    alpha = (1 - CI_LEVEL) / 2 * 100
    rows, arrays = [], {}
    for (team, ids), group in units.groupby(["team_id", "player_ids"]):
        n = len(group)
        if n < minimum:
            continue
        members = [int(value) for value in ids.split(",")]
        team = int(team)
        together = by_key.loc[list(zip(group["match_id"], group["team_id"]))]
        seasons = sorted({int(value) for value in group["season"]})
        without = _without(context, played, team, group, members)
        values = together[source].to_numpy(dtype=float)
        apart = without[source].to_numpy(dtype=float)
        rng = _rng(seed, line, season, team, members)
        boot = values[rng.integers(0, n, size=(n_boot, n))].mean(axis=1)
        ci_low, ci_high = np.percentile(boot, [alpha, 100 - alpha])
        value = float(values.mean())
        diff = diff_low = diff_high = p_better = np.nan
        if len(apart):
            diff = value - float(apart.mean())
        if len(apart) >= 2:
            apart_boot = apart[rng.integers(0, len(apart), size=(n_boot, len(apart)))].mean(axis=1)
            gap = boot - apart_boot
            diff_low, diff_high = np.percentile(gap, [alpha, 100 - alpha])
            better = gap < 0 if lower_better else gap > 0
            p_better = float(better.mean() + 0.5 * (gap == 0).mean())  # réplicas empatadas: medio
        minute_columns = {column: np.nan for column in line_minutes.COLUMNS}
        if context.minutes is not None:
            minute_rng = np.random.default_rng([int(seed), LINE_SEED[line], int(season), team, *members, 7919])  # generador aparte: no mueve el intervalo por partido
            minute_columns = line_minutes.contrast(context.minutes, team, members, [int(m) for m in group["match_id"]], [int(m) for m in without["match_id"]],
                                                   minute_rng, n_boot, min_minutes)
        xg = together["xg"].to_numpy(dtype=float)
        combo = line_score.combo_arrays(context.score, team, members, [int(m) for m in group["match_id"]], [int(m) for m in without["match_id"]])
        arrays[(team, str(ids))] = combo
        rows.append({
            "season": season, "line": line, "team_id": team, "player_ids": ids, "matches": n,
            "seasons": ",".join(str(value) for value in seasons), "metric": metric, "value": value,
            "ga_pg": float(together["ga"].mean()), "gf_pg": float(together["gf"].mean()), "gd_pg": float(together["gd"].mean()),
            "points_pg": float(together["points"].mean()), "win_share": float(together["win"].mean()),
            "clean_sheet_share": float(together["clean_sheet"].mean()),
            "xg_pg": _mean(xg), "xga_pg": _mean(together["xga"].to_numpy(dtype=float)), "xg_matches": int((~np.isnan(xg)).sum()),
            "n_without": len(apart), "without_value": float(apart.mean()) if len(apart) else np.nan,
            "without_ga_pg": float(without["ga"].mean()) if len(apart) else np.nan,
            "without_gf_pg": float(without["gf"].mean()) if len(apart) else np.nan,
            "without_points_pg": float(without["points"].mean()) if len(apart) else np.nan,
            "diff": diff, "diff_low": float(diff_low), "diff_high": float(diff_high),
            "ci_low": float(ci_low), "ci_high": float(ci_high), "league_mean": league,
            "shrunk": league + n / (n + SHRINK) * (value - league),
            "sample": "corta" if n < SHORT_SAMPLE else "suficiente",
            "distinguishable": bool(not np.isnan(diff_low) and (diff_low > 0 or diff_high < 0)),
            "z": _welch_z(values, apart), "p_better": p_better, **minute_columns, **line_score.raw_columns(combo),
        })
    if not rows:
        return pd.DataFrame(columns=COLUMNS), arrays
    table = pd.DataFrame(rows)
    table["rank_metric"] = table["shrunk"].round(9).rank(method="min", ascending=lower_better).astype("int64")
    table["rank"] = table["rank_metric"]
    table = table.sort_values(["rank", "matches", "player_ids"], ascending=[True, False, True])
    return table.reindex(columns=COLUMNS).reset_index(drop=True), arrays


def _scored(context: _Context, units: pd.DataFrame, line: str, scopes: list[int], minimum: int, n_boot: int, seed: int,
            min_minutes: float = MIN_MINUTES_TOGETHER) -> tuple[dict[int, pd.DataFrame], line_score.LineModel]:
    """Las tablas de ``scopes`` con el puntaje y el modelo de ``line``. Los pesos se ajustan con todas las temporadas del contexto (con ``MIN_TRAIN`` partidos o
    más, sin importar ``minimum``); cada alcance se estandariza contra su población (``min(minimum, MIN_TRAIN)`` partidos o más) y luego se filtra a ``minimum``.
    ``rank`` es el puesto por ``score_shrunk`` (más es mejor; empates comparten puesto) entre las filas publicadas."""
    population = min(int(minimum), line_score.MIN_TRAIN)
    seasons = sorted({int(value) for value in context.results["season"]})
    built = {season: _rank_scope(context, units, line, season, population, n_boot, seed, min_minutes) for season in seasons}
    if CAREER in scopes:
        built[CAREER] = _rank_scope(context, units, line, CAREER, population, n_boot, seed, min_minutes)
    model = line_score.fit_line(line, {season: built[season] for season in seasons}, n_boot=n_boot, seed=seed, line_seed=LINE_SEED[line])
    out = {}
    for season in scopes:
        table, arrays = built.get(season, (pd.DataFrame(columns=COLUMNS), {}))
        table = line_score.finish(table, arrays, model, season, n_boot=n_boot, seed=seed, line_seed=LINE_SEED[line])
        table = table[pd.to_numeric(table["matches"]) >= int(minimum)].copy()
        if len(table):
            table["rank_metric"] = table["shrunk"].round(9).rank(method="min", ascending=METRIC[line][2]).astype("int64")
            # ``rank``: puesto por ``score_shrunk`` con empates compartidos (nulo si no hay puntaje); ``order``: posición única 1..n, desempatada por ``line_score.TIE_BREAK``
            table["rank"] = table["score_shrunk"].round(9).rank(method="min", ascending=False)
            table = table.assign(_tie=table["tie_break_z"].fillna(-np.inf), _team=table["team_id"].astype("int64"))
            table = table.sort_values(["rank", "_tie", "matches", "_team", "player_ids"], ascending=[True, False, False, True, True], na_position="last")
            table["order"] = np.arange(1, len(table) + 1, dtype="int64")
        out[season] = table.reindex(columns=COLUMNS).reset_index(drop=True)
    return out, model


def _season(season: int | None) -> int:
    return CAREER if season is None else int(season)


def rank_lines(stints: pd.DataFrame, player_match: pd.DataFrame, average_positions: pd.DataFrame, lineups: pd.DataFrame, team_match: pd.DataFrame, *,
               line: str, season: int | None = None, min_matches: int | None = None, n_boot: int = 2000, seed: int = 1,
               incidents: pd.DataFrame | None = None, shots: pd.DataFrame | None = None, min_minutes: float = MIN_MINUTES_TOGETHER) -> pd.DataFrame:
    """Ranking de ``line`` (una de ``LINES``) en una temporada o en la carrera (``season`` ``None`` o 0: 2022-2026 por equipo).
    Solo las combinaciones con ``min_matches`` partidos juntos o más (por omisión ``MIN_MATCHES[line]``); columnas ``COLUMNS``, ordenadas por puesto.
    Con ``incidents`` (``match_incidents``) y ``shots`` (``shot_events``) también el contraste por minutos (``line_minutes.COLUMNS``); sin ellos, esas columnas quedan nulas."""
    context = _context(stints, player_match, average_positions, lineups, team_match, incidents, shots)
    units, _ = _units(context, line)
    minimum = MIN_MATCHES[line] if min_matches is None else int(min_matches)
    scope = _season(season)
    tables, _ = _scored(context, units, line, [scope], minimum, n_boot, seed, min_minutes)
    return tables[scope]


def build_lines(stints: pd.DataFrame, player_match: pd.DataFrame, average_positions: pd.DataFrame, lineups: pd.DataFrame, team_match: pd.DataFrame, *,
                min_matches: dict[str, int] | None = None, n_boot: int = 2000, seed: int = 1, lines: tuple[str, ...] = PUBLISHED_LINES,
                incidents: pd.DataFrame | None = None, shots: pd.DataFrame | None = None, min_minutes: float = MIN_MINUTES_TOGETHER,
                with_weights: bool = False) -> tuple[pd.DataFrame, ...]:
    """La tabla completa (las líneas de ``lines``, por omisión las publicadas, cada temporada y la carrera con ``season`` 0; columnas ``COLUMNS``) y la cobertura de todas las líneas
    (``season, line, reason, team_matches``). ``min_matches`` cambia el mínimo de alguna línea; el puesto (``rank``, por ``score_shrunk``) se asigna dentro de cada temporada y
    línea. El resumen agregado sale aparte con ``line_summary(table)``. ``incidents`` y ``shots`` activan el contraste por minutos (ver ``rank_lines``). Con ``with_weights``
    devuelve además ``line_weights`` (``line_score.WEIGHT_COLUMNS``: los pesos del puntaje de cada línea y su validación)."""
    minimums = {**MIN_MATCHES, **(min_matches or {})}
    context = _context(stints, player_match, average_positions, lineups, team_match, incidents, shots)
    seasons = sorted({int(value) for value in context.results["season"]}) + [CAREER]
    tables, coverages, weights = [], [], []
    for line in lines:
        units, coverage = _units(context, line)
        coverages.append(coverage)
        scoped, model = _scored(context, units, line, seasons, minimums[line], n_boot, seed, min_minutes)
        tables.extend(scoped[season] for season in seasons)
        weights.append(model.frame())
    filled = [table for table in tables if not table.empty]
    table = pd.concat(filled, ignore_index=True) if filled else pd.DataFrame(columns=COLUMNS)
    if not with_weights:
        return table[COLUMNS], pd.concat(coverages, ignore_index=True)
    weight_table = pd.concat(weights, ignore_index=True) if weights else pd.DataFrame(columns=line_score.WEIGHT_COLUMNS)
    return table[COLUMNS], pd.concat(coverages, ignore_index=True), weight_table


def _favorable_counts(y: np.ndarray, together: sparse.csr_matrix, apart: sparse.csr_matrix, n_together: np.ndarray, n_apart: np.ndarray,
                      lower_better: bool) -> np.ndarray:
    """Cuántas combinaciones son favorables en cada fila de ``y`` (réplicas × equipos-partido). Las medias salen de sumas divididas por el número de
    partidos, como en ``_rank_scope``: con resultados enteros las sumas son exactas y un empate da ``diff`` 0 exacto, que no cuenta como favorable."""
    diff = (together @ y.T).T / n_together - (apart @ y.T).T / n_apart
    return ((diff < 0) if lower_better else (diff > 0)).sum(axis=1)


def _perm_pvalue(y: np.ndarray, block: np.ndarray, together: list[np.ndarray], apart: list[np.ndarray], lower_better: bool,
                 n_perm: int, rng: np.random.Generator, chunk: int = 100) -> float:
    """p por permutación de la proporción favorable: los resultados ``y`` se barajan dentro de cada ``block`` (equipo y temporada) y los índices
    «con»/«sin» de cada combinación quedan fijos. p = (1 + nº de permutaciones con tantas favorables como la observada o más) / (1 + ``n_perm``)."""
    if not together:
        return np.nan
    touched = np.unique(block[np.concatenate(together + apart)])
    universe = np.flatnonzero(np.isin(block, touched))  # solo los bloques que tocan las combinaciones: los demás no mueven nada
    local = np.full(len(y), -1)
    local[universe] = np.arange(len(universe))
    values = y[universe]
    _, blocks = np.unique(block[universe], return_inverse=True)

    def incidence(indices: list[np.ndarray]) -> sparse.csr_matrix:
        rows = np.concatenate([np.full(len(index), k) for k, index in enumerate(indices)])
        return sparse.csr_matrix((np.ones(len(rows)), (rows, local[np.concatenate(indices)])), shape=(len(indices), len(universe)))

    with_matrix, without_matrix = incidence(together), incidence(apart)
    n_with = np.array([len(index) for index in together], dtype=float)
    n_without = np.array([len(index) for index in apart], dtype=float)
    observed = int(_favorable_counts(values[None, :], with_matrix, without_matrix, n_with, n_without, lower_better)[0])
    home = np.argsort(blocks, kind="stable")  # posiciones de cada bloque, en orden de bloque
    hits, done = 0, 0
    while done < n_perm:
        size = min(chunk, n_perm - done)
        # ordenar por «bloque + ruido» deja cada bloque junto y barajado por dentro; en ``home`` vuelve a su sitio: una permutación dentro de cada bloque por fila
        order = np.argsort(2.0 * blocks[None, :] + rng.random((size, len(universe))), axis=1)
        shuffled = np.empty_like(order)
        shuffled[:, home] = order
        hits += int((_favorable_counts(values[shuffled], with_matrix, without_matrix, n_with, n_without, lower_better) >= observed).sum())
        done += size
    return (1 + hits) / (1 + n_perm)


def permutation_pvalues(stints: pd.DataFrame, player_match: pd.DataFrame, average_positions: pd.DataFrame, lineups: pd.DataFrame, team_match: pd.DataFrame,
                        table: pd.DataFrame, *, n_perm: int = N_PERM, seed: int = 1, min_matches: int | None = None) -> pd.DataFrame:
    """p-valor por permutación de la proporción favorable por partido de cada (``season``, ``line``) de ``table`` (la de ``build_lines`` con los mismos datos),
    incluida la carrera (``season`` 0). Columnas ``season, line, n_compared, p_value_perm``; se pasa a ``line_summary(table, p_perm=...)``.

    Corrige el optimismo de la binomial de ``p_value_favorable``: las combinaciones comparten jugadores y partidos, no son independientes. Aquí la dependencia
    se conserva tal cual: las combinaciones, sus partidos «con» y «sin» (los mismos de ``_rank_scope``, vía ``_without``) y cuáles tienen contraste (``diff`` no
    nula, ``n_compared``) quedan fijos, y lo que se baraja son los resultados (la métrica de ``METRIC[line]``) entre los partidos jugados de cada equipo en cada
    temporada; es decir, qué partidos del equipo «tocaron» a cada combinación, con el mismo número de partidos «con» y «sin». En cada permutación se cuentan las
    combinaciones favorables en el sentido de la línea (centrales ``diff < 0``, las demás ``diff > 0``; los empates no cuentan) y
    p = (1 + nº de permutaciones con al menos las favorables observadas) / (1 + ``n_perm``).

    Se baraja DENTRO de cada equipo y temporada, también en la carrera, porque el nivel del equipo cambia de un año a otro (plantel, técnico, rivales): barajar
    entre temporadas metería esas diferencias en el nulo, y una combinación que solo jugó en el buen año de su equipo parecería favorable por azar o al revés.
    Barajar entre equipos sería peor aún (el «con» de un equipo débil recibiría resultados de uno fuerte). El «sin» de la carrera ya se limita a las temporadas
    en que la combinación jugó, así que este nulo compara lo mismo que el observado.

    Semilla reproducible por (``seed``, línea, temporada): no depende de qué otros alcances se calculen. Con ``n_perm`` permutaciones el p más chico posible es
    1 / (``n_perm`` + 1) y su error de Monte Carlo es √(p(1−p)/``n_perm``) (±0,01 con p ≈ 0,05 y 500). ``min_matches`` filtra igual que en ``line_summary``.
    Sin combinaciones con contraste, p nulo."""
    columns = ["season", "line", "n_compared", "p_value_perm"]
    if min_matches is not None and len(table):
        table = table[pd.to_numeric(table["matches"]) >= int(min_matches)]
    if table.empty:
        return pd.DataFrame(columns=columns)
    context = _context(stints, player_match, average_positions, lineups, team_match)
    every = context.results[~context.results["administrative"]]
    position = {(int(m), int(t)): k for k, (m, t) in enumerate(zip(every["match_id"], every["team_id"]))}
    block = every.groupby(["team_id", "season"]).ngroup().to_numpy()
    rows = []
    for line in [name for name in LINES if name in set(table["line"])]:
        _, source, lower_better = METRIC[line]
        y = every[source].to_numpy(dtype=float)
        units, _ = _units(context, line)
        for season in sorted({int(value) for value in table.loc[table["line"] == line, "season"]}):
            played, scoped = _scope(context, units, season)
            groups = dict(iter(scoped.groupby(["team_id", "player_ids"])))
            chosen = table[(table["line"] == line) & (table["season"] == season) & pd.to_numeric(table["diff"], errors="coerce").notna()]
            together, apart = [], []
            for row in chosen.itertuples():
                team, ids = int(row.team_id), str(row.player_ids)
                group = groups[(team, ids)]
                without = _without(context, played, team, group, [int(value) for value in ids.split(",")])
                together.append(np.array([position[(int(m), team)] for m in group["match_id"]]))
                apart.append(np.array([position[(int(m), team)] for m in without["match_id"]]))
            rng = np.random.default_rng([int(seed), LINE_SEED[line], int(season), PERM_SEED])
            rows.append({"season": season, "line": line, "n_compared": len(together),
                         "p_value_perm": _perm_pvalue(y, block, together, apart, lower_better, int(n_perm), rng)})
    return pd.DataFrame(rows, columns=columns)


def _binomial_greater(successes: int, trials: int) -> float:
    return float(stats.binomtest(successes, trials, 0.5, alternative="greater").pvalue) if trials else np.nan


def _column(frame: pd.DataFrame, name: str) -> pd.Series:
    return pd.to_numeric(frame[name], errors="coerce") if name in frame else pd.Series(np.nan, index=frame.index, dtype=float)


def line_summary(table: pd.DataFrame, min_matches: int | None = None, *, p_perm: pd.DataFrame | None = None) -> pd.DataFrame:
    """Una fila por (``season``, ``line``) de ``table`` (la de ``build_lines``): ¿las combinaciones, en conjunto, mejoran a su equipo? Columnas ``SUMMARY_COLUMNS``.

    Por partido completo, sobre las combinaciones con contraste (``n_compared``: ``diff`` no nula, de ``n_combos``):

    - ``n_favorable`` / ``share_favorable``: ``diff`` en el sentido bueno (centrales < 0, las demás > 0); los empates exactos no cuentan como favorables.
    - ``mean_diff`` y ``mean_z``: medias simples de ``diff`` y de ``z`` con su **signo crudo** (con − sin; en centrales, negativo es bueno; ``lower_is_better`` lo dice).
    - ``n_trend_favorable`` (``p_better >= 0,80``), ``n_trend_unfavorable`` (``p_better <= 0,20``) y ``share_trend_favorable`` (sobre ``n_compared``).
    - ``expected_trend_by_chance`` = 0,20: si ninguna combinación cambiara a su equipo, ``1 − p_better`` se comporta como un p-valor de una cola (casi uniforme entre 0 y 1),
      así que ``p_better >= 0,80`` le toca al 20 % por azar (y otro 20 % queda en ``<= 0,20``). Más del 20 % en el sentido bueno y menos en el malo es señal agregada.
    - ``p_value_favorable``: prueba binomial de una cola de que la proporción favorable supera 0,5. Optimista (ver LIMITACIÓN).
    - ``p_value_perm``: la misma pregunta con un nulo por permutación que respeta la dependencia entre combinaciones (``permutation_pvalues``); se pasa en
      ``p_perm`` (su salida, calculada con el mismo ``min_matches``: si el ``n_compared`` no coincide, ``ValueError``). Sin ``p_perm``, nula. Es el p a leer.
    - ``n_distinguishable``: IC95 que no cruza el cero.

    Por minutos (si la tabla trae ``line_minutes.COLUMNS``), sobre las que tienen ``minutes_ok`` y ``diff_xgd90`` (``n_combos_min``): favorable es ``diff_xgd90 > 0`` en todas
    las líneas; ``mean_diff_xgd90``, ``mean_diff_gd90``, ``mean_z_min``, tendencias con ``p_better_min`` y el mismo binomial.

    LIMITACIÓN. Las combinaciones no son independientes: comparten jugadores (las 3 duplas de un bloque de 3, la dupla y su trío, el mismo central en varias duplas) y
    partidos, así que el p-valor binomial y la media de z sobrestiman la evidencia (el tamaño efectivo es menor que ``n_compared``). Además las combinaciones con muchos partidos
    son las habituales, las que el técnico elige cuando el equipo está bien (efecto de selección), y el «sin» mezcla lesiones, rotaciones y suspensiones. Es una asociación, no
    una causa. ``min_matches`` filtra antes de resumir (p. ej. 15)."""
    if min_matches is not None and len(table):
        table = table[pd.to_numeric(table["matches"]) >= int(min_matches)]
    rows = []
    for (season, line), group in table.groupby(["season", "line"], sort=True):
        metric, _, lower_better = METRIC[line]
        diff, z, p_better = _column(group, "diff"), _column(group, "z"), _column(group, "p_better")
        compared = diff.notna()
        favorable = int(((diff < 0) if lower_better else (diff > 0))[compared].sum())
        n_compared = int(compared.sum())
        trend_up = int((p_better[compared] >= TREND).sum())
        trend_down = int((p_better[compared] <= 1 - TREND).sum())
        ok = _column(group, "minutes_ok").fillna(0).astype(bool) & _column(group, "diff_xgd90").notna()
        diff_min, p_min = _column(group, "diff_xgd90")[ok], _column(group, "p_better_min")[ok]
        n_min = int(ok.sum())
        favorable_min = int((diff_min > 0).sum())
        share = (lambda count, total: count / total if total else np.nan)
        rows.append({
            "season": int(season), "line": line, "metric": metric, "lower_is_better": bool(lower_better),
            "n_combos": int(len(group)), "n_compared": n_compared, "n_favorable": favorable, "share_favorable": share(favorable, n_compared),
            "mean_diff": float(diff[compared].mean()) if n_compared else np.nan, "mean_z": float(z[compared].mean()) if z[compared].notna().any() else np.nan,
            "n_trend_favorable": trend_up, "n_trend_unfavorable": trend_down, "share_trend_favorable": share(trend_up, n_compared),
            "expected_trend_by_chance": 1 - TREND, "p_value_favorable": _binomial_greater(favorable, n_compared),
            "n_distinguishable": int(_column(group, "distinguishable").fillna(0).astype(bool)[compared].sum()),
            "n_combos_min": n_min, "n_favorable_min": favorable_min, "share_favorable_min": share(favorable_min, n_min),
            "mean_diff_xgd90": float(diff_min.mean()) if n_min else np.nan,
            "mean_diff_gd90": float(_column(group, "diff_gd90")[ok].mean()) if n_min else np.nan,
            "mean_z_min": float(_column(group, "z_min")[ok].mean()) if n_min and _column(group, "z_min")[ok].notna().any() else np.nan,
            "n_trend_favorable_min": int((p_min >= TREND).sum()), "n_trend_unfavorable_min": int((p_min <= 1 - TREND).sum()),
            "share_trend_favorable_min": share(int((p_min >= TREND).sum()), n_min), "p_value_favorable_min": _binomial_greater(favorable_min, n_min),
            "n_distinguishable_min": int(_column(group, "distinguishable_min").fillna(0).astype(bool)[ok].sum()),
        })
    if not rows:
        return pd.DataFrame(columns=SUMMARY_COLUMNS)
    summary = pd.DataFrame(rows).assign(p_value_perm=np.nan)
    if p_perm is not None and len(p_perm):
        keys = p_perm.assign(season=p_perm["season"].astype(int)).set_index(["season", "line"])
        for index, row in summary.iterrows():
            key = (int(row["season"]), row["line"])
            if key not in keys.index:
                continue
            if int(keys.loc[key, "n_compared"]) != int(row["n_compared"]):
                raise ValueError(f"p_perm de {key} se calculó con {int(keys.loc[key, 'n_compared'])} combinaciones y el resumen tiene {int(row['n_compared'])}: "
                                 "usa el mismo min_matches en permutation_pvalues y line_summary")
            summary.loc[index, "p_value_perm"] = float(keys.loc[key, "p_value_perm"])
    return summary[SUMMARY_COLUMNS]
