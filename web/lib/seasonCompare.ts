import type { SeasonCompare, SeasonMetric } from "@/lib/types";

const DASH = "—";
const MINUS = "−";

/** Las métricas de la tabla «Objetivo contra referencia», en el orden en que se muestran. */
export const METRIC_ORDER = ["points", "gd", "gf", "ga", "xg", "xga", "xgd", "clean_sheet", "xpts"] as const;

/** Qué se mide en cada métrica, para la frase de lectura («+0,66 goles por partido en contra»). */
const UNITS: Record<string, string> = {
  points: "puntos por partido",
  gd: "goles por partido de diferencia",
  gf: "goles por partido a favor",
  ga: "goles por partido en contra",
  xg: "xG por partido a favor",
  xga: "xG por partido en contra",
  xgd: "xG por partido de diferencia",
  npxga: "xG sin penales por partido en contra",
  xpts: "xPts por partido",
  points_minus_xpts: "puntos por partido sobre los esperados",
  pens_against: "penales concedidos por partido",
  pen_goals_against: "goles de penal por partido en contra",
};

/** Métricas que son una proporción de partidos: se muestran en % y su diferencia en puntos porcentuales. */
const RATES = new Set(["clean_sheet"]);

function missing(value: number | null | undefined): value is null | undefined {
  return value === null || value === undefined || Number.isNaN(value);
}

/** Cifra con coma decimal y el signo menos tipográfico (como `verdict_reason`). */
export function plain(value: number | null | undefined, digits = 2): string {
  if (missing(value)) return DASH;
  const text = value.toFixed(digits);
  if (Number(text) === 0) return (0).toFixed(digits).replace(".", ",");
  return text.replace("-", MINUS).replace(".", ",");
}

/** «+0,66», «−1,35» o «0,00»: el cero (también el que sale de redondear) nunca lleva signo. */
export function signed(value: number | null | undefined, digits = 2): string {
  if (missing(value)) return DASH;
  const shown = Number(value.toFixed(digits));
  if (shown === 0) return plain(0, digits);
  return shown > 0 ? `+${plain(value, digits)}` : plain(value, digits);
}

function signedPct(value: number | null | undefined, digits = 1): string {
  return missing(value) ? DASH : `${plain(value * 100, digits)} %`;
}

/**
 * Las temporadas de un parámetro de la URL: admite «2023,2024», el parámetro repetido o ambos.
 * Ignora lo que no es un año entero o no está en `allowed`; devuelve la lista ordenada y sin repetidos.
 */
export function parseYears(raw: string | string[] | undefined, allowed: number[]): number[] {
  if (raw === undefined) return [];
  const pieces = (Array.isArray(raw) ? raw : [raw]).flatMap((value) => value.split(","));
  const ok = new Set(allowed);
  const years = new Set<number>();
  for (const piece of pieces) {
    const text = piece.trim();
    if (!/^\d{4}$/.test(text)) continue;
    const year = Number(text);
    if (ok.has(year)) years.add(year);
  }
  return Array.from(years).sort((a, b) => a - b);
}

/** La referencia por omisión: hasta las tres temporadas anteriores a la objetivo; si no hay anteriores, hasta tres posteriores. */
export function defaultReference(seasons: number[], target: number): number[] {
  const sorted = Array.from(new Set(seasons)).sort((a, b) => a - b);
  const before = sorted.filter((year) => year < target);
  if (before.length) return before.slice(-3);
  return sorted.filter((year) => year > target).slice(0, 3);
}

/** Las celdas de una fila de la tabla: promedios, diferencia e IC95 ya formateados. */
export function metricCells(metric: SeasonMetric): { target: string; reference: string; diff: string; ci: string } {
  if (RATES.has(metric.name)) {
    const ci = missing(metric.ci_low) || missing(metric.ci_high) ? DASH : `${signed(metric.ci_low * 100, 1)} a ${signed(metric.ci_high * 100, 1)} pp`;
    return {
      target: signedPct(metric.target_mean),
      reference: signedPct(metric.reference_mean),
      diff: missing(metric.diff) ? DASH : `${signed(metric.diff * 100, 1)} pp`,
      ci,
    };
  }
  return {
    target: plain(metric.target_mean),
    reference: plain(metric.reference_mean),
    diff: signed(metric.diff),
    ci: missing(metric.ci_low) || missing(metric.ci_high) ? DASH : `${signed(metric.ci_low)} a ${signed(metric.ci_high)}`,
  };
}

/**
 * Frase corta con el sentido y la cifra: «peor: +0,66 goles por partido en contra (IC95 +0,27 a +1,05)».
 * Las métricas descriptivas (`higher_is_better` nulo) no se juzgan; si el intervalo cruza el cero, se dice.
 */
export function readingOf(metric: SeasonMetric): string {
  if (missing(metric.diff)) return "sin datos suficientes para comparar";
  const rate = RATES.has(metric.name);
  const scale = rate ? 100 : 1;
  const digits = rate ? 1 : 2;
  const unit = rate ? "pp de partidos con portería a cero" : UNITS[metric.name] ?? `en ${metric.label}`;
  const sense = metric.higher_is_better === null ? "descriptiva" : metric.direction;
  const value = `${signed(metric.diff * scale, digits)} ${unit}`;
  if (missing(metric.ci_low) || missing(metric.ci_high)) return `${sense}: ${value} (sin intervalo)`;
  const crosses = metric.ci_low < 0 && metric.ci_high > 0;
  const ci = `IC95 ${signed(metric.ci_low * scale, digits)} a ${signed(metric.ci_high * scale, digits)}`;
  return `${sense}: ${value} (${ci}${crosses ? ", cruza el cero" : ""})`;
}

/** Qué le falta a una métrica cuando no todos los partidos tienen el dato (p. ej., xG ausente); `null` si los cubre todos. */
export function shortfall(metric: SeasonMetric, matchesTarget: number, matchesReference: number): string | null {
  const t = metric.n_target < matchesTarget;
  const r = metric.n_reference < matchesReference;
  if (t && r) return `con dato en ${metric.n_target} de ${matchesTarget} partidos del objetivo y ${metric.n_reference} de ${matchesReference} de la referencia`;
  if (t) return `con dato en ${metric.n_target} de ${matchesTarget} partidos del objetivo`;
  if (r) return `con dato en ${metric.n_reference} de ${matchesReference} partidos de la referencia`;
  return null;
}

const VERDICT_CLASS: Record<SeasonCompare["verdict"], string> = {
  "SÍ, peor": "border-loss text-loss",
  "NO, mejor": "border-win text-win",
  "EN PARTE": "border-[color:var(--warn)] text-[color:var(--warn)]",
  "sin diferencia distinguible": "border-line-strong text-muted",
};

/** La etiqueta del veredicto: el texto dice el resultado; el color y el borde solo lo refuerzan (discontinuo en la frontera). */
export function verdictTone(verdict: SeasonCompare["verdict"], status: SeasonCompare["verdict_status"]): { label: string; className: string } {
  const frontier = status === "frontera";
  return {
    label: frontier ? `${verdict} (en la frontera)` : verdict,
    className: `inline-flex items-center rounded-md border-2 bg-surface px-2.5 py-1 text-sm font-semibold ${frontier ? "border-dashed" : "border-solid"} ${VERDICT_CLASS[verdict] ?? "border-line-strong text-ink"}`,
  };
}

type ShareKey = "penales" | "xga_sin_penales" | "finalizacion";

export interface GaPart {
  key: ShareKey;
  label: string;
  /** Goles por partido de esta parte, con signo. */
  goals: string;
  /** Su porcentaje de la brecha, o `null` si la brecha no se reparte. */
  share: string | null;
  /** Ancho en la barra apilada (0–100); suma 100 entre las tres cuando hay reparto. */
  width: number;
}

const PARTS: { key: ShareKey; field: "penalties" | "npxga" | "finishing"; label: string }[] = [
  { key: "penales", field: "penalties", label: "Penales" },
  { key: "xga_sin_penales", field: "npxga", label: "Ocasiones concedidas sin penales" },
  { key: "finalizacion", field: "finishing", label: "Finalización y portería sin penales" },
];

/**
 * Las tres partes de la brecha de goles en contra. Sin `shares` (brecha casi cero) no hay reparto: `split` falso y anchos en cero.
 * Si alguna parte tiene signo contrario a la brecha (`mixedSigns`), la barra usa el tamaño de cada parte y el texto conserva el signo.
 */
export function gaSegments(decomposition: SeasonCompare["ga_decomposition"]): { split: boolean; mixedSigns: boolean; parts: GaPart[] } {
  const shares = decomposition.shares ?? {};
  const split = PARTS.some((part) => !missing(shares[part.key]));
  const sizes = PARTS.map((part) => (split ? Math.abs(shares[part.key] ?? 0) : 0));
  const total = sizes.reduce((sum, size) => sum + size, 0);
  const mixedSigns = split && PARTS.some((part) => (shares[part.key] ?? 0) < 0);
  return {
    split,
    mixedSigns,
    parts: PARTS.map((part, i) => ({
      key: part.key,
      label: part.label,
      goals: signed(decomposition[part.field]),
      share: split ? signedPct(shares[part.key] ?? 0) : null,
      width: split && total > 0 ? (sizes[i] / total) * 100 : 0,
    })),
  };
}

/** Enlace a la comparación: conserva los parámetros de la página y repite `referencia` por cada temporada (sin el objetivo). */
export function compareHref(base: string, params: Record<string, string | undefined>, target: number, reference: number[]): string {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === "" || key === "objetivo" || key === "referencia") continue;
    query.append(key, value);
  }
  query.append("objetivo", String(target));
  for (const year of Array.from(new Set(reference)).sort((a, b) => a - b)) {
    if (year !== target) query.append("referencia", String(year));
  }
  return `${base}?${query.toString()}`;
}

/**
 * Qué temporadas compara la ficha: el objetivo (la temporada de la ficha salvo que se elija otra) y la referencia (lo elegido o, si queda vacío, las anteriores).
 * Solo se ofrecen las temporadas que el club jugó (`clubSeasons`); sin ese dato, las de la liga.
 */
export function compareSelection(input: {
  clubSeasons: number[];
  leagueSeasons: number[];
  pageSeason: number;
  objetivo?: string | string[];
  referencia?: string | string[];
}): { options: number[]; target: number; reference: number[]; usedDefault: boolean; emptiedByTarget: boolean } {
  const options = (input.clubSeasons.length > 0 ? input.clubSeasons : input.leagueSeasons).slice().sort((a, b) => a - b);
  const target = parseYears(input.objetivo, options)[0] ?? (options.includes(input.pageSeason) ? input.pageSeason : options[options.length - 1]);
  const chosen = parseYears(input.referencia, options);
  const reference = chosen.filter((year) => year !== target);
  if (reference.length > 0) return { options, target, reference, usedDefault: false, emptiedByTarget: false };
  return { options, target, reference: defaultReference(options, target), usedDefault: true, emptiedByTarget: chosen.length > 0 };
}
