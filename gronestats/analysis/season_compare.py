"""Receta fija para «¿el equipo X jugó peor en la temporada (o conjunto) A que en B?» (E8 de ``docs/plan-respuesta-rapida-comparar-temporadas.md``).

Existe para que dos analistas den la misma respuesta. El método no se elige caso a caso:

1. Base: ``team_match`` (fase regular; «partido jugado» = la fila está en ``team_match``). La fase final queda aparte.
2. Cada métrica es una media por partido. Las temporadas de cada grupo se juntan partido a partido (no media de medias).
   Un dato nulo (xG de un partido sin tiros) se descarta solo en esa métrica y cada métrica informa su ``n``.
3. Diferencia objetivo − referencia con IC95 por bootstrap percentil (remuestreo independiente en cada grupo), p de una prueba de permutación
   bilateral («¿distinto?») y unilateral hacia «peor» (la que usó el caso Universitario de referencia), y p de Mann-Whitney bilateral. Los remuestreos dependen solo de ``seed`` y de los tamaños de muestra: la misma llamada da las mismas cifras.
4. Contexto: valor, puesto y z de cada temporada dentro de su liga (``team_season_table``), y el azar: puntos − xPts.
5. La brecha de goles en contra se parte en tres sumandos exactos: goles de penal en contra + xGA sin penales + finalización/portería sin penales (el resto).
6. Veredicto (plan §4): (1) si el IC95 de la diferencia de gol por partido no cruza el cero, SÍ/NO según el signo; (2) si lo cruza, decide la diferencia de xG;
   (3) si tampoco, EN PARTE cuando ataque o defensa tienen una diferencia significativa y «sin diferencia distinguible» si no. Los puntos nunca deciden.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

import numpy as np
import pandas as pd
from scipy import stats

from gronestats.analysis.team_tables import team_season_table

VERDICT_WORSE = "SÍ, peor"
VERDICT_BETTER = "NO, mejor"
PARTLY = "EN PARTE"
NO_DIFFERENCE = "sin diferencia distinguible"

MIN_MATCHES = 15  # por debajo, el IC95 de una media por partido es demasiado ancho para fiarse
PARTIAL_SHARE = 0.9  # temporada parcial: el equipo jugó menos del 90 % de los partidos del que más jugó en su liga
ALPHA = 0.05


@dataclass(frozen=True)
class MetricSpec:
    name: str
    label: str
    column: str
    higher_is_better: bool | None  # None = descriptiva (penales a favor, etc.)
    component: str | None = None  # ataque | defensa | None


METRICS: tuple[MetricSpec, ...] = (
    MetricSpec("points", "Puntos", "points", True),
    MetricSpec("gd", "Diferencia de gol", "gd", True),
    MetricSpec("gf", "Goles a favor", "gf", True, "ataque"),
    MetricSpec("ga", "Goles en contra", "ga", False, "defensa"),
    MetricSpec("xg", "xG a favor", "xg", True, "ataque"),
    MetricSpec("xga", "xG en contra", "xga", False, "defensa"),
    MetricSpec("xgd", "Diferencia de xG", "xgd", True),
    MetricSpec("npxga", "xGA sin penales", "npxga", False),
    MetricSpec("clean_sheet", "Portería a cero", "clean_sheet", True),
    MetricSpec("xpts", "xPts", "xpts", True),
    MetricSpec("points_minus_xpts", "Puntos − xPts", "points_minus_xpts", None),
    MetricSpec("pens_against", "Penales concedidos", "pens_against", False),
    MetricSpec("pen_goals_against", "Goles de penal en contra", "pen_goals_against", False),
)
METRIC_NAMES = tuple(spec.name for spec in METRICS)

# métricas de team_season_table que se publican por temporada con su puesto y z
_SEASON_CONTEXT = {
    "points": "points_per_match", "gd": "gd_per_match", "gf": "gf_per_match", "ga": "ga_per_match", "xg": "xg_per_match", "xga": "xga_per_match",
    "xgd": "xgd_per_match", "npxga": "npxga_per_match", "xpts": "xpts_per_match",
}


@dataclass(frozen=True)
class MetricDiff:
    name: str
    label: str
    target_mean: float
    reference_mean: float
    diff: float  # objetivo − referencia
    ci_low: float
    ci_high: float
    p_perm: float  # bilateral: ¿distinto?
    p_mw: float  # Mann-Whitney bilateral
    n_target: int
    n_reference: int
    higher_is_better: bool | None
    p_perm_worse: float = float("nan")  # unilateral: ¿el objetivo es peor? (nulo en las descriptivas)
    boot_sd: float = float("nan")  # desviación de la diferencia en el bootstrap: mide el error Monte Carlo de los extremos del IC

    @property
    def significant(self) -> bool:
        """El IC95 no cruza el cero."""
        return bool(np.isfinite(self.ci_low) and np.isfinite(self.ci_high) and (self.ci_low > 0 or self.ci_high < 0))

    @property
    def direction(self) -> str:
        """«peor», «mejor» o «sin diferencia» (solo si es significativa; las descriptivas, «sin diferencia»)."""
        if not self.significant or self.higher_is_better is None:
            return "sin diferencia"
        return "mejor" if (self.diff > 0) == self.higher_is_better else "peor"


@dataclass(frozen=True)
class GaDecomposition:
    """Brecha de goles en contra por partido (objetivo − referencia) en tres sumandos exactos, sobre los partidos con tiros (xG) en ambos grupos."""

    n_target: int
    n_reference: int
    gap: float
    penalties: float  # goles de penal en contra
    npxga: float  # xGA sin penales
    finishing: float  # resto: definición rival y portería sin penales
    shares: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class SeasonComparison:
    team_id: int
    target: tuple[int, ...]
    reference: tuple[int, ...]
    n_boot: int
    seed: int
    metrics: dict[str, MetricDiff]
    seasons: pd.DataFrame
    ga_decomposition: GaDecomposition
    verdict: str
    verdict_reason: str
    components: dict[str, str]
    warnings: tuple[str, ...]
    borderline: bool = False  # algún IC95 que la regla consultó toca el cero dentro del error Monte Carlo


def _seasons(value: int | Iterable[int]) -> tuple[int, ...]:
    if isinstance(value, (int, np.integer)):
        return (int(value),)
    return tuple(sorted(int(v) for v in value))


def _prepared(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    for column in ("gf", "ga", "points", "xg", "xga", "npxga", "xpts", "pens_against", "pen_goals_against"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce").astype(float) if column in frame.columns else np.nan
    frame["gd"] = frame["gf"] - frame["ga"]
    frame["xgd"] = frame["xg"] - frame["xga"]
    frame["clean_sheet"] = (frame["ga"] == 0).astype(float) if "clean_sheet" not in frame.columns else frame["clean_sheet"].astype(float)
    frame["points_minus_xpts"] = (frame["points"] - frame["xpts"]).where(frame["xpts"].notna())
    return frame


def _indices(seed: int, n_target: int, n_reference: int, n_boot: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Remuestreos del bootstrap y permutaciones; dependen solo de la semilla y los tamaños (reproducibles y sin depender del orden de las métricas)."""
    rng = np.random.default_rng([seed, n_target, n_reference])
    boot_t = rng.integers(0, n_target, size=(n_boot, n_target))
    boot_r = rng.integers(0, n_reference, size=(n_boot, n_reference))
    perm = np.argsort(rng.random((n_boot, n_target + n_reference)), axis=1)
    return boot_t, boot_r, perm


def _compare(spec: MetricSpec, target: np.ndarray, reference: np.ndarray, n_boot: int, seed: int, cache: dict) -> MetricDiff:
    target, reference = target[~np.isnan(target)], reference[~np.isnan(reference)]
    n_t, n_r = len(target), len(reference)
    nan = float("nan")
    if n_t == 0 or n_r == 0:
        return MetricDiff(spec.name, spec.label, float(target.mean()) if n_t else nan, float(reference.mean()) if n_r else nan, nan, nan, nan, nan, nan, n_t, n_r, spec.higher_is_better)
    diff = float(target.mean() - reference.mean())
    if n_t < 2 or n_r < 2:
        return MetricDiff(spec.name, spec.label, float(target.mean()), float(reference.mean()), diff, nan, nan, nan, nan, n_t, n_r, spec.higher_is_better)
    key = (n_t, n_r)
    if key not in cache:
        cache[key] = _indices(seed, n_t, n_r, n_boot)
    boot_t, boot_r, perm = cache[key]
    boots = target[boot_t].mean(axis=1) - reference[boot_r].mean(axis=1)
    low, high = np.percentile(boots, [100 * ALPHA / 2, 100 * (1 - ALPHA / 2)])
    pooled = np.concatenate([target, reference])[perm]
    perm_diffs = pooled[:, :n_t].mean(axis=1) - pooled[:, n_t:].mean(axis=1)
    p_perm = float((np.sum(np.abs(perm_diffs) >= abs(diff) - 1e-12) + 1) / (n_boot + 1))
    if spec.higher_is_better is None:
        p_worse = nan
    elif spec.higher_is_better:
        p_worse = float((np.sum(perm_diffs <= diff + 1e-12) + 1) / (n_boot + 1))
    else:
        p_worse = float((np.sum(perm_diffs >= diff - 1e-12) + 1) / (n_boot + 1))
    try:
        p_mw = float(stats.mannwhitneyu(target, reference, alternative="two-sided").pvalue)
    except ValueError:
        p_mw = nan
    if np.isnan(p_mw):
        p_mw = 1.0 if np.array_equal(np.unique(target), np.unique(reference)) and len(np.unique(target)) == 1 else p_mw
    return MetricDiff(
        spec.name, spec.label, float(target.mean()), float(reference.mean()), diff, float(low), float(high), p_perm, p_mw, n_t, n_r, spec.higher_is_better, p_worse, float(boots.std(ddof=1))
    )


MIN_GAP_FOR_SHARES = 0.1  # con una brecha menor (goles por partido) el reparto en porcentajes se dispara y no dice nada
MC_ERRORS_BORDERLINE = 3  # errores Monte Carlo de margen para avisar «en el borde»


def is_borderline(metric: MetricDiff, n_boot: int) -> bool:
    """El extremo del IC95 más cercano al cero está a menos de tres errores Monte Carlo del percentil: otra semilla puede cambiar si «cruza el cero».

    Error del percentil q con ``n_boot`` remuestreos (aproximación normal): sd · sqrt(q(1−q)/n_boot) / φ(z_q).
    """
    if not (np.isfinite(metric.ci_low) and np.isfinite(metric.ci_high) and np.isfinite(metric.boot_sd)):
        return False
    q = ALPHA / 2
    mc_error = metric.boot_sd * np.sqrt(q * (1 - q) / n_boot) / stats.norm.pdf(stats.norm.ppf(1 - q))
    return bool(min(abs(metric.ci_low), abs(metric.ci_high)) < MC_ERRORS_BORDERLINE * mc_error)


def _decompose(target: pd.DataFrame, reference: pd.DataFrame) -> GaDecomposition:
    """GC = goles de penal en contra + xGA sin penales + (GC − goles de penal − xGA sin penales); la diferencia de medias reparte igual, sin resto."""
    def usable(frame: pd.DataFrame) -> pd.DataFrame:
        return frame[frame["npxga"].notna() & frame["pen_goals_against"].notna()]

    t, r = usable(target), usable(reference)
    if t.empty or r.empty:
        nan = float("nan")
        return GaDecomposition(len(t), len(r), nan, nan, nan, nan, {})

    def parts(frame: pd.DataFrame) -> tuple[float, float, float, float]:
        ga, pen, npxga = frame["ga"].mean(), frame["pen_goals_against"].mean(), frame["npxga"].mean()
        return ga, pen, npxga, ga - pen - npxga

    ga_t, pen_t, np_t, fin_t = parts(t)
    ga_r, pen_r, np_r, fin_r = parts(r)
    gap, penalties, npxga, finishing = ga_t - ga_r, pen_t - pen_r, np_t - np_r, fin_t - fin_r
    shares = {"penales": penalties / gap, "xga_sin_penales": npxga / gap, "finalizacion": finishing / gap} if abs(gap) >= MIN_GAP_FOR_SHARES else {}
    return GaDecomposition(len(t), len(r), float(gap), float(penalties), float(npxga), float(finishing), {k: float(v) for k, v in shares.items()})


def _season_table(prepared: pd.DataFrame, team_match: pd.DataFrame, team_id: int, target: tuple[int, ...], reference: tuple[int, ...]) -> pd.DataFrame:
    seasons = (*reference, *target)
    league = team_match[team_match["season"].isin(seasons)]
    ranks = team_season_table(league)
    ranks = ranks[(ranks["tournament"] == "Acumulada") & (ranks["team_id"] == team_id)].set_index(["season", "metric"])
    played = league.groupby(["season", "team_id"]).size().groupby("season").max()
    rows = []
    for season in sorted(seasons):
        own = prepared[prepared["season"] == season]
        row = {"season": season, "group": "objetivo" if season in target else "referencia", "matches": len(own), "league_max_matches": int(played.get(season, 0))}
        row["partial"] = bool(row["matches"] < PARTIAL_SHARE * row["league_max_matches"])
        for name in ("points", "gf", "ga", "gd", "xg", "xga", "xgd", "npxga", "xpts", "clean_sheet", "pens_against", "pen_goals_against"):
            row[name] = float(own[name].mean()) if own[name].notna().any() else float("nan")
        with_xpts = own[own["xpts"].notna()]
        row["xpts_matches"] = len(with_xpts)
        row["points_minus_xpts"] = float((with_xpts["points"] - with_xpts["xpts"]).mean()) if len(with_xpts) else float("nan")
        for short, metric in _SEASON_CONTEXT.items():
            key = (season, metric)
            row[f"z_{short}"] = float(ranks.loc[key, "z"]) if key in ranks.index else float("nan")
            row[f"rank_{short}"] = ranks.loc[key, "rank"] if key in ranks.index else pd.NA
        pool_key = (season, "gd_per_match")
        row["pool"] = int(ranks.loc[pool_key, "pool"]) if pool_key in ranks.index else 0
        rows.append(row)
    table = pd.DataFrame(rows)
    for column in table.columns:
        if column.startswith("rank_"):
            table[column] = table[column].astype("Int64")
    return table


def _component(metrics: dict[str, MetricDiff], names: tuple[str, str]) -> str:
    directions = {metrics[name].direction for name in names} - {"sin diferencia"}
    if not directions:
        return "sin diferencia"
    return directions.pop() if len(directions) == 1 else "mixto"


def _fmt(value: float, signed: bool = False) -> str:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "s/d"
    text = f"{value:+.2f}" if signed else f"{value:.2f}"
    if float(text) == 0:
        text = "0.00"  # un valor que redondea a cero no lleva signo (−0,00 no existe)
    return text.replace("-", "−").replace(".", ",")


def _ci(metric: MetricDiff) -> str:
    return f"{_fmt(metric.diff, True)} (IC95 {_fmt(metric.ci_low, True)} a {_fmt(metric.ci_high, True)})"


def _p(value: float) -> str:
    if value is None or np.isnan(value):
        return "s/d"
    return "<0,001" if value < 0.001 else f"{value:.3f}".replace(".", ",")


def _components_text(metrics: dict[str, MetricDiff], components: dict[str, str]) -> str:
    detail = {"ataque": (("GF", "gf"), ("xG", "xg")), "defensa": (("GC", "ga"), ("xGA", "xga"))}
    parts = []
    for component, status in components.items():
        (goals_label, goals), (xg_label, xg) = detail[component]
        parts.append(f"{component} {status} ({goals_label} {_ci(metrics[goals])}; {xg_label} {_ci(metrics[xg])})")
    return "; ".join(parts)


def _verdict(metrics: dict[str, MetricDiff], components: dict[str, str]) -> tuple[str, str]:
    gd, xgd, points = metrics["gd"], metrics["xgd"], metrics["points"]
    points_note = f" Los puntos no deciden: {_ci(points)}; p de permutación {_p(points.p_perm)} bilateral, {_p(points.p_perm_worse)} unilateral hacia «peor»."
    comp_note = f" Componentes: {_components_text(metrics, components)}."
    if gd.significant:
        verdict = VERDICT_WORSE if gd.diff < 0 else VERDICT_BETTER
        return verdict, f"Regla 1: la diferencia de gol por partido es {_ci(gd)} y el intervalo no cruza el cero.{comp_note}{points_note}"
    first = f"Regla 1: la diferencia de gol por partido es {_ci(gd)} y el intervalo cruza el cero."
    if xgd.significant:
        verdict = VERDICT_WORSE if xgd.diff < 0 else VERDICT_BETTER
        return verdict, f"{first} Regla 2: la diferencia de xG (xGD) por partido es {_ci(xgd)} y no cruza el cero: decide el rendimiento subyacente.{comp_note}{points_note}"
    second = f" Regla 2: la xGD es {_ci(xgd)} y tampoco decide." if xgd.n_target and xgd.n_reference else " Regla 2: no hay xG para comparar."
    significant = [name for name, status in components.items() if status != "sin diferencia"]
    if significant:
        return PARTLY, f"{first}{second} Regla 3: hay diferencia significativa en {' y '.join(significant)}.{comp_note}{points_note}"
    return NO_DIFFERENCE, f"{first}{second} Ni el ataque ni la defensa muestran una diferencia significativa.{comp_note}{points_note}"


def compare_seasons(
    team_match: pd.DataFrame,
    team_id: int,
    target: int | Iterable[int] = (2026,),
    reference: int | Iterable[int] = (2023, 2024, 2025),
    *,
    n_boot: int = 10000,
    seed: int = 1,
) -> SeasonComparison:
    """Compara las temporadas ``target`` del equipo con las ``reference`` (juntas, partido a partido) con el método fijo del plan §3-E8 y §4."""
    target_seasons, reference_seasons = _seasons(target), _seasons(reference)
    if not target_seasons or not reference_seasons:
        raise ValueError("Hacen falta temporadas objetivo y de referencia.")
    if set(target_seasons) & set(reference_seasons):
        raise ValueError(f"Las temporadas objetivo y de referencia se solapan: {sorted(set(target_seasons) & set(reference_seasons))}.")
    own = _prepared(team_match[team_match["team_id"] == team_id])
    desk = int(own["administrative"].astype(bool).sum()) if "administrative" in own.columns else 0
    if desk:
        own = own[~own["administrative"].astype(bool)]  # el resultado de escritorio no es un partido jugado (plan E8.2)
    if own.empty:
        raise ValueError(f"El equipo {team_id} no tiene partidos en team_match.")
    target_frame = own[own["season"].isin(target_seasons)]
    reference_frame = own[own["season"].isin(reference_seasons)]
    if target_frame.empty or reference_frame.empty:
        raise ValueError(f"El equipo {team_id} no tiene partidos en {'la referencia' if target_frame.size else 'el objetivo'}.")

    cache: dict = {}
    metrics = {spec.name: _compare(spec, target_frame[spec.column].to_numpy(float), reference_frame[spec.column].to_numpy(float), n_boot, seed, cache) for spec in METRICS}
    components = {"ataque": _component(metrics, ("gf", "xg")), "defensa": _component(metrics, ("ga", "xga"))}
    verdict, reason = _verdict(metrics, components)
    seasons = _season_table(own[own["season"].isin((*target_seasons, *reference_seasons))], team_match, team_id, target_seasons, reference_seasons)

    warnings = []
    if desk:
        warnings.append(f"{desk} resultado(s) administrativo(s) (adjudicado, aplazado o cancelado) quedan fuera: no son partidos jugados.")
    for label, frame in (("objetivo", target_frame), ("referencia", reference_frame)):
        if len(frame) < MIN_MATCHES:
            warnings.append(f"El grupo {label} tiene pocos partidos ({len(frame)} < {MIN_MATCHES}): el IC95 es ancho y el veredicto, frágil.")
    for row in seasons.itertuples():
        if row.matches == 0:
            warnings.append(f"{row.season}: el equipo no tiene partidos en esa temporada.")
        elif row.partial:
            warnings.append(f"{row.season}: temporada parcial ({row.matches} de {row.league_max_matches} partidos del que más jugó).")
    for name in ("xg", "xga"):
        metric = metrics[name]
        if metric.n_target < len(target_frame) or metric.n_reference < len(reference_frame):
            warnings.append(
                f"xG ausente en algunos partidos ({metric.label}: {metric.n_target}/{len(target_frame)} en el objetivo, {metric.n_reference}/{len(reference_frame)} en la referencia); "
                "esas métricas promedian solo los partidos con dato."
            )
            break
    consulted = ["gd"]
    if not metrics["gd"].significant:
        consulted.append("xgd")
        if not metrics["xgd"].significant:
            consulted += ["gf", "xg", "ga", "xga"]
    edge = [metrics[name].label for name in consulted if is_borderline(metrics[name], n_boot)]
    if edge:
        warnings.append(
            f"Veredicto en el borde: el IC95 de {', '.join(edge)} toca el cero dentro del error del bootstrap; otra semilla puede cambiarlo. Léase como frontera."
        )
    decomposition = _decompose(target_frame, reference_frame)
    return SeasonComparison(
        team_id=int(team_id), target=target_seasons, reference=reference_seasons, n_boot=n_boot, seed=seed, metrics=metrics, seasons=seasons,
        ga_decomposition=decomposition, verdict=verdict, verdict_reason=reason, components=components, warnings=tuple(warnings), borderline=bool(edge),
    )


def _years(seasons: tuple[int, ...]) -> str:
    if len(seasons) > 1 and list(seasons) == list(range(seasons[0], seasons[-1] + 1)):
        return f"{seasons[0]}-{str(seasons[-1])[-2:]}"
    return ", ".join(str(s) for s in seasons)


def _pct(value: float) -> str:
    return "s/d" if value is None or np.isnan(value) else f"{100 * value:.0f} %"


def render_markdown(result: SeasonComparison) -> str:
    """Informe estándar en Markdown (decimales con coma)."""
    target, reference = _years(result.target), _years(result.reference)
    lines = [
        f"# Equipo {result.team_id}: {target} frente a {reference}",
        "",
        f"**Veredicto: {result.verdict}{' (en la frontera)' if result.borderline else ''}.** {result.verdict_reason}",
        *(["", "El intervalo toca el cero dentro del error del bootstrap: con otra semilla el veredicto podría cambiar. Léase como frontera, no como conclusión firme."] if result.borderline else []),
        "",
        f"Base: fase regular, por partido; las temporadas de cada grupo se juntan partido a partido. IC95 por bootstrap ({result.n_boot} remuestreos, semilla {result.seed}); "
        "p de permutación bilateral («¿distinto?») y unilateral hacia «peor», y Mann-Whitney bilateral. Un dato nulo (xG sin tiros) se descarta solo en su métrica. "
        "El veredicto lo deciden los IC95, no las p.",
        "",
        "## Diferencias por partido",
        "",
        f"| Métrica | {target} | {reference} | Diferencia (IC95) | p perm. bilateral | p perm. «peor» | p MW | n |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for metric in result.metrics.values():
        flag = f" **{metric.direction}**" if metric.direction != "sin diferencia" else ""
        lines.append(
            f"| {metric.label} | {_fmt(metric.target_mean)} | {_fmt(metric.reference_mean)} | {_ci(metric)}{flag} | {_p(metric.p_perm)} | {_p(metric.p_perm_worse)} | {_p(metric.p_mw)} | "
            f"{metric.n_target} / {metric.n_reference} |"
        )
    lines += ["", f"Componentes: ataque **{result.components['ataque']}**, defensa **{result.components['defensa']}**.", ""]
    parts = result.ga_decomposition
    lines += [
        "## Brecha de goles en contra en tres partes",
        "",
        f"Sobre los partidos con tiros ({parts.n_target} / {parts.n_reference}). Brecha: {_fmt(parts.gap, True)} goles por partido.",
        "",
        "| Parte | Goles por partido | Peso |",
        "|---|---|---|",
        f"| Penales concedidos (goles de penal en contra) | {_fmt(parts.penalties, True)} | {_pct(parts.shares.get('penales', np.nan))} |",
        f"| xGA sin penales | {_fmt(parts.npxga, True)} | {_pct(parts.shares.get('xga_sin_penales', np.nan))} |",
        f"| Finalización y portería sin penales (resto) | {_fmt(parts.finishing, True)} | {_pct(parts.shares.get('finalizacion', np.nan))} |",
        "",
        "## Cada temporada en su liga (acumulada; puesto y z dentro de esa liga)",
        "",
        "| Temporada | Grupo | PJ | Pts | xPts | Pts − xPts | GF | GC | DG (puesto, z) | xG | xGA (puesto) |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in result.seasons.itertuples():
        rank_gd = "s/d" if pd.isna(row.rank_gd) else f"{int(row.rank_gd)}.º de {row.pool}"
        rank_xga = "s/d" if pd.isna(row.rank_xga) else f"{int(row.rank_xga)}.º"
        partial = " (parcial)" if row.partial else ""
        lines.append(
            f"| {row.season}{partial} | {row.group} | {row.matches} | {_fmt(row.points)} | {_fmt(row.xpts)} | {_fmt(row.points_minus_xpts, True)} | {_fmt(row.gf)} | {_fmt(row.ga)} | "
            f"{_fmt(row.gd, True)} ({rank_gd}, z {_fmt(row.z_gd, True)}) | {_fmt(row.xg)} | {_fmt(row.xga)} ({rank_xga}) |"
        )
    if result.warnings:
        lines += ["", "## Avisos", "", *[f"- {warning}" for warning in result.warnings]]
    return "\n".join(lines) + "\n"
