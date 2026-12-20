import { number, pct, shownPercentile } from "@/lib/format";
import type { LineFeature, LineKey, LineModel, LinePlayer, LineRow, LineWeight } from "@/lib/linesTypes";

const DASH = "—";
const MINUS = "−";

export type RawSearch = Record<string, string | string[] | undefined>;

export const LINE_KEYS: LineKey[] = ["centrales", "medios", "trios", "delanteros"];
/** Rótulo de la pastilla de cada línea. */
export const LINE_LABEL: Record<LineKey, string> = {
  centrales: "Centrales",
  medios: "Medios (duplas)",
  trios: "Tríos de medios",
  delanteros: "Delanteros",
};
/** Título de la sección por línea. */
export const LINE_TITLE: Record<LineKey, string> = {
  centrales: "Duplas de centrales",
  medios: "Duplas de mediocampistas",
  trios: "Tríos de mediocampistas",
  delanteros: "Duplas de delanteros",
};
/** Jugadores de cada combinación. */
export const LINE_SIZE: Record<LineKey, number> = { centrales: 2, medios: 2, trios: 3, delanteros: 2 };
/** Mínimo de partidos juntos como titulares si la API no lo trae (Alvaro, 2026-12-19: 3, fijo). */
export const DEFAULT_MINIMUM: Record<LineKey, number> = { centrales: 3, medios: 3, trios: 3, delanteros: 3 };
/** Mínimos que ofrecía la página antigua: solo se leen de la URL para no romper los enlaces viejos (ya no hay pastillas para elegirlos). */
export const MIN_CHOICES = [15, 20, 30] as const;

interface Noun {
  one: string;
  many: string;
  /** Femenino («dupla») o masculino («trío»). */
  fem: boolean;
}
const DUPLA: Noun = { one: "dupla", many: "duplas", fem: true };
export const LINE_NOUN: Record<LineKey, Noun> = {
  centrales: DUPLA,
  medios: DUPLA,
  trios: { one: "trío", many: "tríos", fem: false },
  delanteros: DUPLA,
};

export interface LinesView {
  line: LineKey;
  /** 0 = toda la carrera. */
  season: number;
  /** Mínimo de partidos juntos de un enlace antiguo; `null` = el de la línea. */
  min: number | null;
}

function first(value: string | string[] | undefined): string {
  return (Array.isArray(value) ? value[0] : value) ?? "";
}

function isNum(value: number | null | undefined): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

/** Filtros de la URL (`?linea=&season=&min=`; `line` es un alias de `linea`). Lo que no es una línea, una temporada que existe o un mínimo que se ofrecía cae al valor por omisión. */
export function parseLinesView(search: RawSearch, seasons: number[]): LinesView {
  const asked = (first(search.linea) || first(search.line)).toLowerCase();
  const line = (LINE_KEYS as string[]).includes(asked) ? (asked as LineKey) : "centrales";
  const raw = first(search.season).trim();
  const value = /^\d+$/.test(raw) ? Number(raw) : 0;
  const minRaw = first(search.min).trim();
  const minValue = /^\d+$/.test(minRaw) ? Number(minRaw) : 0;
  return { line, season: seasons.includes(value) ? value : 0, min: (MIN_CHOICES as readonly number[]).includes(minValue) ? minValue : null };
}

/** Parámetros de la URL sin los valores por omisión (la dirección corta es la de centrales en la carrera). */
export function linesParams(view: LinesView): { linea: string | undefined; season: number | undefined; min: number | undefined } {
  return { linea: view.line === "centrales" ? undefined : view.line, season: view.season === 0 ? undefined : view.season, min: view.min ?? undefined };
}

/** «Carrera 2022-2026» o la temporada. */
export function scopeLabel(season: number, seasons: number[]): string {
  if (season !== 0) return String(season);
  if (seasons.length === 0) return "Carrera";
  return `Carrera ${Math.min(...seasons)}-${Math.max(...seasons)}`;
}

/** «2022,2023,2025» → «2022-2023, 2025». */
export function seasonsText(seasons: string): string {
  const years = seasons
    .split(",")
    .map((item) => Number(item.trim()))
    .filter((item) => Number.isInteger(item) && item > 0)
    .sort((a, b) => a - b);
  const runs: [number, number][] = [];
  for (const year of years) {
    const last = runs[runs.length - 1];
    if (last && year === last[1] + 1) last[1] = year;
    else runs.push([year, year]);
  }
  return runs.map(([from, to]) => (from === to ? String(from) : `${from}-${to}`)).join(", ");
}

function fold(text: string): string {
  return text.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

/** Apellido para el nombre de la combinación: el nombre corto sin las iniciales («J. M. Manzaneda» → «Manzaneda»); sin él, el último token del nombre.
 * Si el nombre corto perdió una tilde que el nombre completo tiene («R. Garces» de «Renzo Garcés»), se toma la del nombre completo. */
export function surname(player: Pick<LinePlayer, "name" | "short_name">): string {
  const nameTokens = player.name.trim().split(/\s+/).filter(Boolean);
  const rest = (player.short_name ?? "")
    .trim()
    .split(/\s+/)
    .filter((token) => token && !/^\p{L}{1,2}\.$/u.test(token));
  if (rest.length === 0) return nameTokens[nameTokens.length - 1] ?? player.name;
  const tail = nameTokens.slice(-rest.length);
  if (tail.length === rest.length && fold(tail.join(" ")) === fold(rest.join(" "))) return tail.join(" ");
  return rest.join(" ");
}

function joinList(parts: string[]): string {
  if (parts.length <= 1) return parts.join("");
  return `${parts.slice(0, -1).join(", ")} y ${parts[parts.length - 1]}`;
}

/** «Míguez & Vílchez» para una dupla; «A, B y C» para un trío. Con otro número de jugadores, `null`. */
export function comboName(players: Pick<LinePlayer, "name" | "short_name">[]): string | null {
  if (players.length === 2) return `${surname(players[0])} & ${surname(players[1])}`;
  if (players.length === 3) return joinList(players.map(surname));
  return null;
}

/** Las filas con el número de jugadores de la línea, por puesto; a igual puesto, por `order` (posición única de la API) o, sin ella, por puntaje encogido (sin puntaje, al final). */
export function comboRows(rows: LineRow[], line: LineKey): LineRow[] {
  const score = (item: LineRow) => (isNum(item.score_shrunk) ? item.score_shrunk : -Infinity);
  const order = (item: LineRow) => (isNum(item.order) ? item.order : Infinity);
  const rank = (item: LineRow) => (isNum(item.rank) ? item.rank : Infinity);
  const fits = rows.filter((item) => item.players.length === LINE_SIZE[line]);
  const cmp = (x: number, y: number) => (x === y ? 0 : x < y ? -1 : 1); // sin restas: dos nulos (Infinity) no dan NaN
  if (fits.every((item) => isNum(item.order))) return fits.sort((a, b) => cmp(order(a), order(b))); // `order` es único: manda aunque el puesto sea nulo
  return fits.sort((a, b) => cmp(rank(a), rank(b)) || cmp(order(a), order(b)) || cmp(score(b), score(a)));
}

/** Diferencia con signo y el menos tipográfico: «−0,30», «+0,10»; lo que se ve como cero va sin signo. */
export function signedDiff(value: number | null | undefined): string {
  if (!isNum(value)) return DASH;
  const shown = Number(value.toFixed(2));
  if (shown === 0) return "0,00";
  return `${shown > 0 ? "+" : MINUS}${number(Math.abs(value), 2)}`;
}

/** El puntaje (puntos por partido sobre el promedio de las combinaciones del alcance) con signo: «+0,21». */
export function scoreText(value: number | null | undefined): string {
  return signedDiff(value);
}

/** El puesto como entero; sin puesto (sin puntaje), un guion. */
export function rankText(rank: number | null | undefined): string {
  return isNum(rank) ? String(Math.round(rank)) : DASH;
}

/** El «% de mejora» de la fila si la API lo publica (en esa línea); `null` si no: no se muestra ni se inventa un 50 %. */
export function improveShown(item: Pick<LineRow, "p_improves">): string | null {
  return isNum(item.p_improves) ? improveText(item.p_improves) : null;
}

/** El aviso breve de la línea: el `notice` de la API (solo viene si la línea no tiene señal). */
export function lineNotice(data: { notice?: string | null }): string | null {
  return data.notice?.trim() || null;
}

/** «85 %»; los extremos no se redondean a 100 % ni a 0 %. */
export function improveText(p: number | null | undefined): string {
  if (!isNum(p)) return DASH;
  if (p >= 0.995) return "más de 99 %";
  if (p < 0.005) return "menos de 1 %";
  return pct(p, 0);
}

/** Rótulo de cada variable, como encabezado. */
export const FEATURE_LABEL: Record<LineFeature, string> = {
  ga_pg: "Goles recibidos por partido",
  gf_pg: "Goles a favor por partido",
  points_pg: "Puntos por partido",
  clean_sheet_share: "Porterías imbatidas",
  ga90: "Goles recibidos por 90 min",
  xga90: "xG en contra por 90 min",
  sa90: "Tiros en contra por 90 min",
  gf90: "Goles a favor por 90 min",
  xgf90: "xG a favor por 90 min",
  sf90: "Tiros a favor por 90 min",
  xgd90: "Diferencia de xG por 90 min",
  member_goals90: "Goles de sus integrantes",
  member_assists90: "Asistencias de sus integrantes",
  member_shots90: "Tiros de sus integrantes por 90 min",
  member_xg90: "xG de sus integrantes por 90 min",
};
/** La variable dentro de una frase, con su artículo. */
const FEATURE_SPOKEN: Record<LineFeature, string> = {
  ga_pg: "los goles recibidos por partido",
  gf_pg: "los goles a favor por partido",
  points_pg: "los puntos por partido",
  clean_sheet_share: "el porcentaje de porterías imbatidas",
  ga90: "los goles recibidos por 90 min",
  xga90: "el xG en contra por 90 min",
  sa90: "los tiros en contra por 90 min",
  gf90: "los goles a favor por 90 min",
  xgf90: "el xG a favor por 90 min",
  sf90: "los tiros a favor por 90 min",
  xgd90: "la diferencia de xG por 90 min",
  member_goals90: "los goles de sus integrantes por 90 min",
  member_assists90: "las asistencias de sus integrantes por 90 min",
  member_shots90: "los tiros de sus integrantes por 90 min",
  member_xg90: "el xG de sus integrantes por 90 min",
};

function isFeature(value: string | null | undefined): value is LineFeature {
  return typeof value === "string" && value in FEATURE_LABEL;
}

/** Rótulo de una variable de la API; una que la web no conoce se muestra con su nombre. */
export function featureLabel(variable: string | null | undefined): string {
  return isFeature(variable) ? FEATURE_LABEL[variable] : (variable ?? DASH);
}

function spoken(variable: string | null | undefined): string {
  return isFeature(variable) ? FEATURE_SPOKEN[variable] : (variable ?? DASH);
}

function plain(variable: string | null | undefined): string {
  const label = featureLabel(variable);
  return label.startsWith("xG") ? label : `${label.charAt(0).toLowerCase()}${label.slice(1)}`;
}

/** Variables que se muestran en cada línea: las que pidió Alvaro (centrales: imbatidas y lo que concede; medios: oportunidades creadas, asistencias y puntos; delanteros: goles, tiros y xG de los dos). */
export const LINE_STATS: Record<LineKey, LineFeature[]> = {
  centrales: ["clean_sheet_share", "ga_pg", "xga90", "sa90"],
  medios: ["sf90", "xgf90", "member_assists90", "points_pg"],
  trios: ["sf90", "xgf90", "member_assists90", "points_pg"],
  delanteros: ["member_goals90", "member_shots90", "member_xg90", "gf_pg"],
};

export interface StatView {
  key: LineFeature;
  label: string;
  /** La cifra con la combinación. */
  value: string;
  /** Contexto: la misma cifra sin ellos, o su parte de lo del equipo. */
  detail: string | null;
  /** Percentil 1-99 frente a las demás combinaciones del alcance (más es mejor); `null` sin dato. */
  pct: number | null;
}

type Pair = [number | null | undefined, number | null | undefined];

/** La cifra con y sin la combinación de cada variable de equipo. */
function withWithout(item: LineRow, key: LineFeature): Pair | null {
  switch (key) {
    case "ga_pg":
      return [item.ga_pg, item.without_ga_pg];
    case "gf_pg":
      return [item.gf_pg, item.without_gf_pg];
    case "points_pg":
      return [item.points_pg, item.without_points_pg];
    case "ga90":
      return [item.on_ga90, item.off_ga90];
    case "xga90":
      return [item.on_xga90, item.off_xga90];
    case "sa90":
      return [item.on_sa90, item.off_sa90];
    case "gf90":
      return [item.on_gf90, item.off_gf90];
    case "xgf90":
      return [item.on_xgf90, item.off_xgf90];
    case "sf90":
      return [item.on_sf90, item.off_sf90];
    case "xgd90":
      return [item.on_xgd90, item.off_xgd90];
    default:
      return null;
  }
}

function share(value: number | null | undefined): string {
  return pct(value, 0);
}

function count(value: number | null | undefined, digits = 0): string {
  return isNum(value) ? number(value, digits) : DASH;
}

function stat(item: LineRow, key: LineFeature): StatView {
  const raw = item[`pct_${key}`];
  const base = { key, label: FEATURE_LABEL[key], pct: isNum(raw) ? shownPercentile(raw) : null };
  if (key === "clean_sheet_share") {
    const value = isNum(item.clean_sheets) ? `${count(item.clean_sheets)} de ${item.matches} (${share(item.clean_sheet_share)})` : DASH;
    return { ...base, value, detail: isNum(item.without_clean_sheet_share) ? `sin ellos ${share(item.without_clean_sheet_share)}` : null };
  }
  if (key === "member_goals90") {
    const value = isNum(item.member_goals) ? `${count(item.member_goals)} (${number(item.member_goals90, 2)} por 90 min)` : DASH;
    const fair = isNum(item.fair_share) ? share(item.fair_share) : null;
    const detail = isNum(item.member_goal_share)
      ? `${share(item.member_goal_share)} de los del equipo con ellos${fair ? `; les tocaría ${fair}` : ""}`
      : fair
        ? `les tocaría ${fair} de los goles del equipo`
        : null;
    return { ...base, value, detail };
  }
  if (key === "member_assists90") {
    const value = isNum(item.member_assists) ? `${count(item.member_assists)} (${number(item.member_assists90, 2)} por 90 min)` : DASH;
    return { ...base, value, detail: isNum(item.member_assist_share) ? `${share(item.member_assist_share)} de los goles del equipo con ellos` : null };
  }
  if (key === "member_shots90") {
    const parts = [isNum(item.member_shots) ? `${count(item.member_shots)} tiros` : null, isNum(item.member_shot_share) ? `${share(item.member_shot_share)} de los del equipo` : null].filter(Boolean);
    return { ...base, value: count(item.member_shots90, 2), detail: parts.length ? parts.join(", ") : null };
  }
  if (key === "member_xg90") {
    const parts = [isNum(item.member_xg) ? `${number(item.member_xg, 2)} en total` : null, isNum(item.member_xg_share) ? `${share(item.member_xg_share)} del xG del equipo` : null].filter(Boolean);
    return { ...base, value: count(item.member_xg90, 2), detail: parts.length ? parts.join(", ") : null };
  }
  const pair = withWithout(item, key);
  const show = key === "xgd90" ? signedDiff : (value: number | null | undefined) => count(value, 2);
  if (!pair || !isNum(pair[0])) return { ...base, value: DASH, detail: null };
  return { ...base, value: show(pair[0]), detail: isNum(pair[1]) ? `sin ellos ${show(pair[1])}` : null };
}

/** Las variables con peso en el puntaje, de mayor a menor peso. */
export function supportVariables(weights: LineWeight[] | null | undefined): string[] {
  return (weights ?? [])
    .filter((item) => isNum(item.weight) && item.weight > 0)
    .sort((a, b) => b.weight - a.weight)
    .map((item) => item.variable);
}

/** Las variables de la fila: las de la línea y, al final, las que sostienen el puntaje si no estaban ya (así el puntaje nunca se apoya en algo que no se ve). */
export function lineStats(item: LineRow, line: LineKey, weights?: LineWeight[] | null): StatView[] {
  const keys = [...LINE_STATS[line]];
  for (const variable of supportVariables(weights)) if (isFeature(variable) && !keys.includes(variable)) keys.push(variable);
  return keys.map((key) => stat(item, key));
}

export interface WeightRow {
  variable: string;
  label: string;
  direction: "más es mejor" | "menos es mejor";
  /** Puntos por partido por cada desviación por encima del promedio, con tres decimales; «0» si no pesa. */
  weight: string;
  /** Es la métrica con que se ordenaba antes la línea (`LinesData.metric`). */
  previous: boolean;
  active: boolean;
}

/** La tabla de pesos tal como la publica la API, en palabras. La métrica anterior es `is_current_metric`; `previousMetric` solo sirve si la API no lo trae. */
export function weightRows(weights: LineWeight[] | null | undefined, previousMetric?: string | null): WeightRow[] {
  return (weights ?? []).map((item) => {
    const active = isNum(item.weight) && item.weight > 0;
    return {
      variable: item.variable,
      label: featureLabel(item.variable),
      direction: item.higher_is_better ? "más es mejor" : "menos es mejor",
      weight: active ? number(item.weight, 3) : "0",
      previous: typeof item.is_current_metric === "boolean" ? item.is_current_metric : Boolean(previousMetric) && item.variable === previousMetric,
      active,
    };
  });
}

export interface CvSeason {
  season: number;
  model: number;
  baseline: number;
  xgd: number;
}

/** «2022: modelo 0.401, base 0.378, xGD 0.397; …» → una fila por temporada de prueba. Lo que no entiende, fuera. */
export function parseCvDetail(text: string | null | undefined): CvSeason[] {
  if (!text) return [];
  const found: CvSeason[] = [];
  for (const match of text.matchAll(/(\d{4}):\s*modelo\s*(-?[\d.]+),\s*base\s*(-?[\d.]+),\s*xGD\s*(-?[\d.]+)/g)) {
    const [model, baseline, xgd] = [match[2], match[3], match[4]].map(Number);
    if ([model, baseline, xgd].every(Number.isFinite)) found.push({ season: Number(match[1]), model, baseline, xgd });
  }
  return found;
}

function capital(text: string): string {
  return `${text.charAt(0).toUpperCase()}${text.slice(1)}`;
}

const NO_SIGNAL = "En esta línea el puntaje no predijo los puntos de las temporadas no vistas mejor que el promedio: el orden describe lo que pasó, no anticipa lo que pasará.";

const NO_IMPROVES = "No se publica un porcentaje de mejora por combinación: con temporadas no vistas, la diferencia entre jugar con ellos y sin ellos no se repitió de una mitad de los partidos a la otra.";

/** La validación del puntaje en frases, solo con lo que trae la API (`model` y `weights`): en qué se apoya, contra qué se comparó y cuánto acercan los pocos partidos.
 * `previousMetric` es la métrica con que se ordenaba antes la línea (`metric` de la API). */
export function methodTexts(model: LineModel | null | undefined, weights: LineWeight[] | null | undefined, previousMetric?: string | null): string[] {
  if (!model) return ["La validación del puntaje no está disponible para esta línea."];
  const support = supportVariables(weights);
  const texts: string[] = [];
  const main = support[0] ?? model.prior_variable;
  if (model.fallback) texts.push(`Hubo pocos datos para ajustar el modelo: el puntaje es ${spoken(main)}.`);
  else if (support.length === 0) texts.push("Ninguna variable tiene peso en el puntaje de esta línea.");
  else if (support.length === 1 && (model.alpha_infinite ?? model.alpha === null))
    texts.push(
      `En la prueba con temporadas no vistas, combinar más variables no predijo mejor que usar solo ${spoken(main)}; por eso el puntaje se apoya en esa variable y las demás variables se muestran como contexto.`,
    );
  else if (support.length === 1) texts.push(`El puntaje se apoya en ${spoken(main)}.`);
  else texts.push(`El puntaje combina ${joinList(support.map(spoken))} con los pesos de la tabla: en la prueba con temporadas no vistas, esa combinación predijo mejor que una sola variable.`);

  const previous = (weights ?? []).find((item) => item.is_current_metric)?.variable ?? previousMetric ?? model.baseline_variable;
  const compared = typeof model.beats_current_metric === "boolean" || (isNum(model.cv_spearman_model) && isNum(model.cv_spearman_baseline));
  if (previous && main && previous !== main && support.length === 1 && compared) {
    const better = typeof model.beats_current_metric === "boolean" ? model.beats_current_metric : (model.cv_spearman_model as number) > (model.cv_spearman_baseline as number);
    texts.push(`Antes esta línea se ordenaba por ${spoken(previous)}; con temporadas no vistas, ${spoken(main)} ordenó ${better ? "mejor" : "igual o peor"} a las combinaciones.`);
  }
  const comparators = (values: [number | null | undefined, number | null | undefined, number | null | undefined], digits: number) =>
    `puntaje ${number(values[0], digits)}; ${plain(previous)} ${number(values[1], digits)}; ${plain("xgd90")} ${number(values[2], digits)}`;
  if (isNum(model.cv_spearman_model))
    texts.push(
      `Parecido entre el orden que predice cada cifra y el de los puntos reales en la temporada no vista (1 = el mismo orden; 0 = ninguna relación): ${comparators([model.cv_spearman_model, model.cv_spearman_baseline, model.cv_spearman_xgd], 2)}.`,
    );
  if (isNum(model.cv_rmse_model))
    texts.push(
      `Error al predecir los puntos por partido (menos es mejor): ${comparators([model.cv_rmse_model, model.cv_rmse_baseline, model.cv_rmse_xgd], 3)}; el promedio, sin ninguna variable, ${number(model.cv_rmse_null, 3)}.`,
    );
  const flags = [model.beats_null, model.signal_score].filter((value): value is boolean => typeof value === "boolean");
  const noSignal = flags.length ? flags.includes(false) : isNum(model.cv_rmse_model) && isNum(model.cv_rmse_null) && model.cv_rmse_model >= model.cv_rmse_null; // sin los campos nuevos, se deduce del error
  if (noSignal) texts.push(NO_SIGNAL);
  if (model.signal_improves === false) texts.push(NO_IMPROVES);
  if (isNum(model.shrink_k))
    texts.push(`Con pocos partidos juntos el puntaje se acerca al promedio: con ${number(model.shrink_k, 0)} partidos juntos queda a mitad de camino entre lo medido y el promedio.`);
  if (isNum(model.n_obs) && isNum(model.n_combos))
    texts.push(`El ajuste usa ${model.n_obs} mitades de ${model.n_combos} combinaciones${model.train_seasons ? ` de ${seasonsText(model.train_seasons)}` : ""}.`);
  return texts.map(capital);
}

/** Estado vacío: ninguna combinación llega al mínimo en el alcance. */
export function emptyText(minimum: number, scope: string, line: LineKey): string {
  const where = scope.startsWith("Carrera") ? `la ${scope.charAt(0).toLowerCase()}${scope.slice(1)}` : scope;
  const noun = LINE_NOUN[line];
  return `${noun.fem ? "Ninguna" : "Ningún"} ${noun.one} alcanza los ${minimum} partidos juntos como titulares en ${where}.`;
}

/** Temporada con que se abre la ficha del jugador: la del alcance o, en la carrera, la última en que la combinación jugó junta. */
export function linkSeason(item: LineRow, season: number): number | null {
  if (season !== 0) return season;
  const years = item.seasons
    .split(",")
    .map((value) => Number(value.trim()))
    .filter((value) => Number.isInteger(value) && value > 0);
  return years.length ? Math.max(...years) : null;
}
