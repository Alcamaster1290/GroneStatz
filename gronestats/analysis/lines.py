"""Mejores líneas: duplas de centrales, tríos de mediocampistas y duplas de delanteros de un mismo equipo (``docs/plan-mejores-lineas.md``).

Reglas (decisiones confirmadas el 2026-12-05):

- **Partidos.** Solo los de ``team_match`` (fase regular), sin los administrativos. Una combinación cuenta un partido cuando **todos** sus integrantes
  fueron titulares y jugaron al menos ``MIN_MINUTES`` (la primera parte). El partido cuenta una vez por combinación y siempre dentro de un mismo equipo:
  un jugador que cambia de club no une sus partidos.
- **Centrales.** Solo equipos-partido con formación de 4 atrás (``lineups.formation`` empieza por «4»); los de 3 o 5 atrás quedan fuera y se cuentan.
  De los defensas titulares (``player_match.position == 'D'``) se toman los 2 centrales por ``average_y`` (el eje va de 0 a 100 de banda a banda, con el
  centro en 50): con exactamente 4 defensas, los dos del medio ordenados de banda a banda; con otro número, los 2 más cerca de 50. Medido en 2022-2026:
  en 65 de 1643 partidos con 4 defensas la línea entera estaba corrida a un costado y «los más cerca de 50» elegía un lateral. Si a algún defensa
  titular le falta ``average_y`` el partido queda fuera: no se adivina quién es lateral.
- **Medios.** El trío solo cuando el equipo-partido tiene exactamente 3 titulares ``M``. **Delanteros.** La dupla solo con exactamente 2 titulares ``F``.
- **Métrica que ordena.** Centrales: goles recibidos por partido (menos es mejor). Medios: puntos por partido. Delanteros: goles a favor por partido.
- **Salvaguardas.** (1) Con y sin: la misma métrica del equipo en los partidos del alcance en que la combinación **no** empezó junta (falta al menos uno
  entre los titulares); los partidos en que empezaron juntos pero quedaron fuera por la regla de la línea (3 atrás, menos de 45 minutos…) no están en
  ningún grupo. En la carrera, el «sin» son los partidos del equipo en las temporadas en que la combinación sumó algún partido. (2) Intervalo del 95 %
  por bootstrap por partido (semilla fija por combinación, reproducible) y valor encogido hacia la media de la liga con ``n / (n + SHRINK)`` como en
  ``teammates``; el puesto se asigna por el valor encogido. (3) ``sample`` «corta» con menos de ``SHORT_SAMPLE`` partidos juntos (y «suficiente» desde ahí) y ``distinguishable``
  cuando el IC95 de la diferencia con y sin no cruza el cero (hacen falta 2 partidos sin la combinación).

Una asociación no es una causa: el ranking de una dupla mide al equipo con esa dupla, no a la dupla.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from gronestats.analysis.teammates import CAREER, SHRINK

LINES = ("centrales", "medios", "delanteros")
MIN_MATCHES = {"centrales": 8, "medios": 8, "delanteros": 8}  # partidos juntos como titulares: desde 8 ya se nota una tendencia (Alvaro, 2026-12-05); lo fiable lo dicen el IC95 y ``sample``
PUBLISHED_LINES = ("centrales", "delanteros")  # medios no se publica: el trío exacto casi no existe (SofaScore marca M a extremos y mediapunta); el cálculo sigue disponible con ``lines=LINES``
MIN_MINUTES = 45  # minutos de un titular para que el partido cuente «juntos»
SHORT_SAMPLE = 15  # partidos juntos por debajo de los cuales la muestra es «corta» (medio campeonato); no depende del mínimo publicado
CI_LEVEL = 0.95
# métrica que ordena, columna de ``team_match`` de la que sale y si menos es mejor
METRIC = {"centrales": ("ga_pg", "ga", True), "medios": ("points_pg", "points", False), "delanteros": ("gf_pg", "gf", False)}
ENTERS = "entra"

COLUMNS = [
    "season", "line", "team_id", "player_ids", "matches", "seasons", "metric", "value",
    "ga_pg", "gf_pg", "gd_pg", "points_pg", "win_share", "clean_sheet_share", "xg_pg", "xga_pg", "xg_matches",
    "n_without", "without_value", "without_ga_pg", "without_gf_pg", "without_points_pg",
    "diff", "diff_low", "diff_high", "ci_low", "ci_high", "league_mean", "shrunk", "rank", "sample", "distinguishable",
]


@dataclass
class _Context:
    results: pd.DataFrame  # una fila por equipo-partido de ``team_match`` (incluye los administrativos)
    starters: dict[tuple[int, int], pd.DataFrame]  # titulares de cada (match_id, team_id)
    starter_sets: dict[tuple[int, int], frozenset[int]]


def _ids(frame: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    frame = frame.copy()
    for column in columns:
        frame[column] = pd.to_numeric(frame[column]).astype("int64")
    return frame


def _context(stints: pd.DataFrame, player_match: pd.DataFrame, average_positions: pd.DataFrame, lineups: pd.DataFrame, team_match: pd.DataFrame) -> _Context:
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
    return _Context(results, groups, sets)


def _members(line: str, group: pd.DataFrame) -> tuple[str, list[int] | None]:
    """Motivo e integrantes de la línea en un equipo-partido (``group``: sus titulares)."""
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
        code, size, reason = ("M", 3, "no exactamente 3 medios") if line == "medios" else ("F", 2, "no exactamente 2 delanteros")
        chosen = group[group["position"] == code]
        if len(chosen) != size:
            return reason, None
    if (chosen["minutes"].fillna(0) < MIN_MINUTES).any():
        return f"integrante con menos de {MIN_MINUTES} min", None
    return ENTERS, sorted(int(value) for value in chosen["player_id"])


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
        if members is not None:
            units.append({"season": int(row.season), "match_id": key[0], "team_id": key[1], "player_ids": ",".join(str(value) for value in members)})
    units_frame = pd.DataFrame(units, columns=["season", "match_id", "team_id", "player_ids"])
    counts = pd.DataFrame(reasons, columns=["season", "reason"]).value_counts().rename("team_matches").reset_index()
    career = counts.groupby("reason", as_index=False)["team_matches"].sum().assign(season=CAREER)
    coverage = pd.concat([counts, career], ignore_index=True).assign(line=line)[["season", "line", "reason", "team_matches"]]
    coverage["team_matches"] = coverage["team_matches"].astype("int64")
    return units_frame, coverage.sort_values(["season", "reason"]).reset_index(drop=True)


def line_units(stints: pd.DataFrame, player_match: pd.DataFrame, average_positions: pd.DataFrame, lineups: pd.DataFrame, team_match: pd.DataFrame, *, line: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Los integrantes de ``line`` en cada equipo-partido que entra (``season, match_id, team_id, player_ids`` con los ids ordenados «a,b») y la
    cobertura: cuántos equipos-partido entran y cuántos quedan fuera por cada motivo (``season, line, reason, team_matches``; ``season`` 0 suma todas)."""
    return _units(_context(stints, player_match, average_positions, lineups, team_match), line)


def _mean(values: np.ndarray) -> float:
    clean = values[~np.isnan(values)]
    return float(clean.mean()) if clean.size else np.nan


def _rng(seed: int, line: str, season: int, team_id: int, members: list[int]) -> np.random.Generator:
    """Generador propio de cada combinación: el intervalo no depende de qué otras filas se calculen ni de su orden."""
    return np.random.default_rng([int(seed), LINES.index(line), int(season), int(team_id), *members])


def _rank_scope(context: _Context, units: pd.DataFrame, line: str, season: int, minimum: int, n_boot: int, seed: int) -> pd.DataFrame:
    metric, source, lower_better = METRIC[line]
    played = context.results[~context.results["administrative"]]
    if season != CAREER:
        played = played[played["season"] == season]
        units = units[units["season"] == season]
    league = float(played[source].mean()) if len(played) else np.nan
    by_key = played.set_index(["match_id", "team_id"])
    alpha = (1 - CI_LEVEL) / 2 * 100
    rows = []
    for (team, ids), group in units.groupby(["team_id", "player_ids"]):
        n = len(group)
        if n < minimum:
            continue
        members = [int(value) for value in ids.split(",")]
        team = int(team)
        together = by_key.loc[list(zip(group["match_id"], group["team_id"]))]
        seasons = sorted({int(value) for value in group["season"]})
        scope = played[(played["team_id"] == team) & played["season"].isin(seasons)]
        member_set = frozenset(members)
        without_mask = [
            (int(m), team) in context.starter_sets and not member_set <= context.starter_sets[(int(m), team)]
            for m in scope["match_id"]
        ]
        without = scope[np.array(without_mask, dtype=bool)] if len(scope) else scope
        values = together[source].to_numpy(dtype=float)
        apart = without[source].to_numpy(dtype=float)
        rng = _rng(seed, line, season, team, members)
        boot = values[rng.integers(0, n, size=(n_boot, n))].mean(axis=1)
        ci_low, ci_high = np.percentile(boot, [alpha, 100 - alpha])
        value = float(values.mean())
        diff = diff_low = diff_high = np.nan
        if len(apart):
            diff = value - float(apart.mean())
        if len(apart) >= 2:
            apart_boot = apart[rng.integers(0, len(apart), size=(n_boot, len(apart)))].mean(axis=1)
            diff_low, diff_high = np.percentile(boot - apart_boot, [alpha, 100 - alpha])
        xg = together["xg"].to_numpy(dtype=float)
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
        })
    if not rows:
        return pd.DataFrame(columns=COLUMNS)
    table = pd.DataFrame(rows)
    table["rank"] = table["shrunk"].round(9).rank(method="min", ascending=lower_better).astype("int64")
    table = table.sort_values(["rank", "matches", "player_ids"], ascending=[True, False, True])
    return table[COLUMNS].reset_index(drop=True)


def _season(season: int | None) -> int:
    return CAREER if season is None else int(season)


def rank_lines(stints: pd.DataFrame, player_match: pd.DataFrame, average_positions: pd.DataFrame, lineups: pd.DataFrame, team_match: pd.DataFrame, *,
               line: str, season: int | None = None, min_matches: int | None = None, n_boot: int = 2000, seed: int = 1) -> pd.DataFrame:
    """Ranking de ``line`` («centrales», «medios» o «delanteros») en una temporada o en la carrera (``season`` ``None`` o 0: 2022-2026 por equipo).
    Solo las combinaciones con ``min_matches`` partidos juntos o más (por omisión ``MIN_MATCHES[line]``); columnas ``COLUMNS``, ordenadas por puesto."""
    context = _context(stints, player_match, average_positions, lineups, team_match)
    units, _ = _units(context, line)
    minimum = MIN_MATCHES[line] if min_matches is None else int(min_matches)
    return _rank_scope(context, units, line, _season(season), minimum, n_boot, seed)


def build_lines(stints: pd.DataFrame, player_match: pd.DataFrame, average_positions: pd.DataFrame, lineups: pd.DataFrame, team_match: pd.DataFrame, *,
                min_matches: dict[str, int] | None = None, n_boot: int = 2000, seed: int = 1, lines: tuple[str, ...] = PUBLISHED_LINES) -> tuple[pd.DataFrame, pd.DataFrame]:
    """La tabla completa (las líneas de ``lines``, por omisión las publicadas, cada temporada y la carrera con ``season`` 0; columnas ``COLUMNS``) y la cobertura de todas las líneas
    (``season, line, reason, team_matches``). ``min_matches`` cambia el mínimo de alguna línea; el puesto se asigna dentro de cada temporada y línea."""
    minimums = {**MIN_MATCHES, **(min_matches or {})}
    context = _context(stints, player_match, average_positions, lineups, team_match)
    seasons = sorted({int(value) for value in context.results["season"]}) + [CAREER]
    tables, coverages = [], []
    for line in lines:
        units, coverage = _units(context, line)
        coverages.append(coverage)
        for season in seasons:
            tables.append(_rank_scope(context, units, line, season, minimums[line], n_boot, seed))
    filled = [table for table in tables if not table.empty]
    table = pd.concat(filled, ignore_index=True) if filled else pd.DataFrame(columns=COLUMNS)
    return table[COLUMNS], pd.concat(coverages, ignore_index=True)
