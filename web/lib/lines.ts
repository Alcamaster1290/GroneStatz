import { number, pct } from "@/lib/format";
import type { LineCoverage, LineKey, LinePlayer, LineRow, LineSummary } from "@/lib/linesTypes";

const DASH = "—";
const MINUS = "−";

export type RawSearch = Record<string, string | string[] | undefined>;

export const LINE_KEYS: LineKey[] = ["centrales", "medios", "trios", "cuartetos", "delanteros"];
/** Rótulo de la pastilla de cada línea. */
export const LINE_LABEL: Record<LineKey, string> = {
  centrales: "Centrales",
  medios: "Medios (duplas)",
  trios: "Tríos de medios",
  cuartetos: "Cuartetos de medios",
  delanteros: "Delanteros",
};
/** Título de la página por línea. */
export const LINE_TITLE: Record<LineKey, string> = {
  centrales: "Mejores duplas de centrales",
  medios: "Mejores duplas de mediocampistas",
  trios: "Mejores tríos de mediocampistas",
  cuartetos: "Mejores cuartetos de mediocampistas",
  delanteros: "Mejores duplas de delanteros",
};
/** Métrica que ordena cada línea, en palabras. */
export const METRIC_LABEL: Record<LineKey, string> = {
  centrales: "goles recibidos por partido",
  medios: "puntos por partido",
  trios: "puntos por partido",
  cuartetos: "puntos por partido",
  delanteros: "goles a favor por partido",
};
/** Rótulo corto de la casilla de la métrica en cada fila. */
export const BOX_LABEL: Record<LineKey, string> = {
  centrales: "goles recibidos por partido",
  medios: "pts por partido",
  trios: "pts por partido",
  cuartetos: "pts por partido",
  delanteros: "goles a favor por partido",
};
/** Jugadores de cada combinación. */
export const LINE_SIZE: Record<LineKey, number> = { centrales: 2, medios: 2, trios: 3, cuartetos: 4, delanteros: 2 };
/** Mínimo de partidos juntos de cada línea si la API no lo trae. */
export const DEFAULT_MINIMUM: Record<LineKey, number> = { centrales: 8, medios: 8, trios: 8, cuartetos: 5, delanteros: 8 };

interface Noun {
  one: string;
  many: string;
  /** Femenino («dupla») o masculino («trío», «cuarteto»). */
  fem: boolean;
}
const DUPLA: Noun = { one: "dupla", many: "duplas", fem: true };
export const LINE_NOUN: Record<LineKey, Noun> = {
  centrales: DUPLA,
  medios: DUPLA,
  trios: { one: "trío", many: "tríos", fem: false },
  cuartetos: { one: "cuarteto", many: "cuartetos", fem: false },
  delanteros: DUPLA,
};
/** Qué hizo una combinación favorable frente a su equipo sin ella. */
const FAVORABLE_VERB: Record<LineKey, string> = {
  centrales: "concedieron menos goles",
  medios: "sumaron más puntos",
  trios: "sumaron más puntos",
  cuartetos: "sumaron más puntos",
  delanteros: "marcaron más goles",
};

/** Por debajo de estos partidos sin la combinación, el contraste con el equipo se marca como corto. */
export const FEW_WITHOUT = 10;
/** Umbrales de la evidencia graduada de cada fila (fracción de remuestreos en que sale mejor que su equipo sin ellos). */
export const TREND_HIGH = 0.8;
export const TREND_LOW = 0.2;
/** Con menos combinaciones comparadas, el resultado agregado no permite concluir. */
export const FEW_COMPARED = 20;

/** Mínimos de partidos juntos que la página ofrece además del de la tabla: sirven para subir el umbral y ver solo muestras más largas. */
export const MIN_CHOICES = [15, 20, 30] as const;

export interface LinesView {
  line: LineKey;
  /** 0 = toda la carrera 2022-2026. */
  season: number;
  /** Mínimo de partidos juntos elegido en la URL; `null` = el de la línea. */
  min: number | null;
}

function first(value: string | string[] | undefined): string {
  return (Array.isArray(value) ? value[0] : value) ?? "";
}

function isNum(value: number | null | undefined): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

/** Filtros de la URL (`?linea=&season=&min=`). Lo que no es una línea publicada, una temporada que existe o un mínimo que se ofrece cae al valor por omisión: centrales, la carrera y el mínimo de la línea. */
export function parseLinesView(search: RawSearch, seasons: number[]): LinesView {
  const asked = (first(search.linea) || first(search.line)).toLowerCase(); // `linea` manda; `line` es un alias por si se escribe en inglés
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

/** «Galeano & Deneumostier» para una dupla; «A, B y C» para un trío y «A, B, C y D» para un cuarteto. Con otro número de jugadores, `null`. */
export function comboName(players: Pick<LinePlayer, "name" | "short_name">[]): string | null {
  if (players.length === 2) return `${surname(players[0])} & ${surname(players[1])}`;
  if (players.length === 3 || players.length === 4) return joinList(players.map(surname));
  return null;
}

/** Solo las filas con el número de jugadores de la línea (2, 3 o 4). */
export function comboRows(rows: LineRow[], line: LineKey): LineRow[] {
  return rows.filter((item) => item.players.length === LINE_SIZE[line]);
}

/** La métrica con coma decimal y dos cifras. */
export function metricText(value: number | null | undefined): string {
  return number(value, 2);
}

/** «IC 0,35 a 1,00»; sin un extremo, `null`. */
export function ciText(low: number | null | undefined, high: number | null | undefined): string | null {
  if (low === null || low === undefined || high === null || high === undefined) return null;
  return `IC ${number(low, 2)} a ${number(high, 2)}`;
}

/** Diferencia con signo y el menos tipográfico: «−0,30», «+0,10»; lo que se ve como cero va sin signo. */
export function signedDiff(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return DASH;
  const shown = Number(value.toFixed(2));
  if (shown === 0) return "0,00";
  return `${shown > 0 ? "+" : MINUS}${number(Math.abs(value), 2)}`;
}

function share(value: number | null | undefined): string {
  return pct(value, 0);
}

function thousands(n: number): string {
  return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
}

/** Datos de contexto de la fila: PJ juntos y, según la línea, % sin recibir gol (centrales), xG por partido (delanteros) o goles a favor y en contra (medios), y % de victorias. */
export function contextFacts(item: LineRow): string[] {
  const together = `${item.matches} PJ juntos`;
  const wins = `${share(item.win_share)} victorias`;
  if (item.line === "delanteros") {
    const partial = item.xg_pg !== null && item.xg_matches !== null && item.xg_matches < item.matches ? ` (en ${item.xg_matches} PJ)` : "";
    return [together, `xG ${metricText(item.xg_pg)} por partido${partial}`, wins];
  }
  if (item.line === "centrales") return [together, `${share(item.clean_sheet_share)} sin recibir gol`, wins];
  return [together, wins, `${metricText(item.gf_pg)} goles a favor y ${metricText(item.ga_pg)} en contra por partido`];
}

/** «Sin ellos: 1,43 (n=40) · diferencia −0,55 (IC −0,90 a −0,20)»: la misma métrica del equipo en los partidos sin la combinación. */
export function contrastText(item: LineRow): string {
  if (item.without_value === null || item.without_value === undefined) return "Sin ellos: no hay partidos para comparar";
  const base = `Sin ellos: ${metricText(item.without_value)} (n=${item.n_without})`;
  if (item.diff === null || item.diff === undefined) return base;
  const range = item.diff_low !== null && item.diff_high !== null ? ` (IC ${signedDiff(item.diff_low)} a ${signedDiff(item.diff_high)})` : "";
  return `${base} · diferencia ${signedDiff(item.diff)}${range}`;
}

export interface RowTag {
  key: "distingue" | "tendencia-favorable" | "tendencia-desfavorable" | "sin-tendencia" | "sin-contraste" | "corta" | "pocos-sin";
  text: string;
  tone: "win" | "loss" | "neutral" | "warn";
}

/** «91 %», sin redondear los extremos a 100 % o 0 %. */
function probabilityText(p: number): string {
  if (p >= 0.995) return "más de 99 %";
  if (p < 0.005) return "menos de 1 %";
  return pct(p, 0);
}

/** «el 91 % de los remuestreos», «más del 99 % de los remuestreos»: la fracción de remuestreos (bootstrap) en que la combinación sale mejor; NO es la probabilidad de que lo sea. */
function resamplesText(p: number): string {
  if (p >= 0.995) return "más del 99 % de los remuestreos";
  if (p < 0.005) return "menos del 1 % de los remuestreos";
  return `el ${pct(p, 0)} de los remuestreos`;
}

/** Evidencia graduada de la fila desde `p_better` (el sentido ya viene resuelto por línea): tendencia favorable desde 0,80, desfavorable hasta 0,20 y sin tendencia clara entre medias. Sin probabilidad, `null`. */
export function evidenceTag(item: LineRow): RowTag | null {
  const p = item.p_better;
  if (!isNum(p)) return null;
  const detail = `sale mejor que su equipo sin ellos en ${resamplesText(p)}`;
  // el bootstrap está calibrado como un p-valor de una cola: sin ningún efecto real, 1 de cada 5 combinaciones llega al 80 %, así que no es «la probabilidad de ser mejor»
  if (p >= TREND_HIGH) return { key: "tendencia-favorable", text: `tendencia favorable (${detail}; por azar, 1 de cada 5 llega al 80 %)`, tone: "win" };
  if (p <= TREND_LOW) return { key: "tendencia-desfavorable", text: `tendencia desfavorable (${detail})`, tone: "loss" };
  return { key: "sin-tendencia", text: `sin tendencia clara (${detail})`, tone: "neutral" };
}

/** Etiquetas de texto de la fila (no dependen del color): si se distingue de su equipo sin ellos (IC95), su tendencia, si la muestra es corta y si el «sin ellos» es corto. */
export function rowTags(item: LineRow): RowTag[] {
  const tags: RowTag[] = [];
  const comparable = item.without_value !== null && item.without_value !== undefined;
  if (!comparable) tags.push({ key: "sin-contraste", text: "sin partidos sin ellos para comparar", tone: "neutral" });
  else {
    if (item.distinguishable) tags.push({ key: "distingue", text: "se distingue de su equipo sin ellos", tone: "win" });
    const evidence = evidenceTag(item);
    if (evidence) tags.push(evidence);
  }
  if (item.sample === "corta") tags.push({ key: "corta", text: "muestra corta", tone: "warn" });
  if (comparable && item.n_without < FEW_WITHOUT) tags.push({ key: "pocos-sin", text: `solo ${item.n_without} ${item.n_without === 1 ? "partido" : "partidos"} sin ellos`, tone: "warn" });
  return tags;
}

function count(n: number, one: string, many: string): string {
  return `${n} ${n === 1 ? one : many}`;
}

/** Contraste por minutos en cancha: «Juntos 3.664 min · xGD/90 +0,12 con ellos, −0,05 sin ellos (diferencia +0,17, IC −0,03 a +0,38) · goles a favor 48 y en contra 47 en esos minutos · tarjetas: 7 amarillas y 1 roja propias».
 * Sin `minutes_ok`, sin minutos o sin xGD, `null` (nunca un 0 inventado). */
export function minutesText(item: LineRow): string | null {
  const minutes = item.minutes_together;
  if (item.minutes_ok !== true || !isNum(minutes) || minutes <= 0) return null;
  if (!isNum(item.on_xgd90) || !isNum(item.off_xgd90) || !isNum(item.diff_xgd90)) return null;
  const range = isNum(item.diff_xgd90_low) && isNum(item.diff_xgd90_high) ? `, IC ${signedDiff(item.diff_xgd90_low)} a ${signedDiff(item.diff_xgd90_high)}` : "";
  const parts = [
    `Juntos ${thousands(Math.round(minutes))} min`,
    `xGD/90 ${signedDiff(item.on_xgd90)} con ellos, ${signedDiff(item.off_xgd90)} sin ellos (diferencia ${signedDiff(item.diff_xgd90)}${range})`,
  ];
  if (isNum(item.on_gf) && isNum(item.on_ga)) parts.push(`goles a favor ${Math.round(item.on_gf)} y en contra ${Math.round(item.on_ga)} en esos minutos`);
  const cards: string[] = [];
  if (isNum(item.on_yellows_own)) cards.push(count(Math.round(item.on_yellows_own), "amarilla", "amarillas"));
  if (isNum(item.on_reds_own)) cards.push(count(Math.round(item.on_reds_own), "roja", "rojas"));
  if (cards.length) parts.push(`tarjetas del equipo: ${joinList(cards)}`);
  return parts.join(" · ");
}

/** «p = 0,002», «p = 0,15» o «p < 0,001». Sin dato, `null`. */
export function pValueText(p: number | null | undefined): string | null {
  if (!isNum(p)) return null;
  if (p < 0.001) return "p < 0,001";
  return `p = ${number(p, p < 0.01 ? 3 : 2)}`;
}

export interface Verdict {
  key: "senal" | "borde" | "sin-senal" | "pocas";
  text: string;
}

/** El p-valor que decide el veredicto: la permutación (que respeta que las combinaciones comparten jugadores) y, si falta, la binomial. */
export function summaryP(summary: LineSummary): { value: number | null | undefined; method: "permutación" | "binomial" } {
  return isNum(summary.p_value_perm) ? { value: summary.p_value_perm, method: "permutación" } : { value: summary.p_value_favorable, method: "binomial" };
}

/** Franja de p en torno a 0,05 en que el veredicto es «en el borde» (por debajo, señal; por encima, sin señal clara). */
const EDGE_LOW = 0.04;
const EDGE_HIGH = 0.06;

/** Máximo p por minutos para no contradecir la señal por partidos (el contraste por minutos es el más cercano a la exposición real de la combinación). */
const MINUTES_AGREE_P = 0.1;

/** Veredicto en texto del resultado agregado: pocas combinaciones (menos de 20 comparadas), señal (por partidos p < 0,05 con más de la mitad favorable, y que el contraste por minutos no la contradiga) o sin señal clara. */
export function summaryVerdict(summary: LineSummary | null | undefined): Verdict | null {
  if (!summary) return null;
  if (!(summary.n_compared >= FEW_COMPARED)) return { key: "pocas", text: "Pocas combinaciones para concluir" };
  const p = summaryP(summary).value;
  const favorable = summary.share_favorable;
  const minutesAgree = !isNum(summary.p_value_favorable_min) || !isNum(summary.share_favorable_min) || (summary.share_favorable_min > 0.5 && summary.p_value_favorable_min < MINUTES_AGREE_P);
  if (isNum(p) && isNum(favorable) && favorable > 0.5 && minutesAgree) {
    if (p < EDGE_LOW) return { key: "senal", text: "Hay señal en conjunto" };
    if (p < EDGE_HIGH) return { key: "borde", text: "Señal en el borde (p cerca de 0,05)" }; // la permutación tiene error de Monte Carlo (±0,005 con 2000): ahí no se afirma ni se niega
  }
  return { key: "sin-senal", text: "Sin señal clara en conjunto" };
}

export interface SummaryTexts {
  /** Cuántas combinaciones mejoraron a su equipo sin ellas, frente al 50 % que daría el azar. */
  favorable: string | null;
  /** Cuántas tienen tendencia favorable (probabilidad ≥ 80 %), frente al 20 % que daría el azar. */
  trend: string | null;
  /** Lo mismo mirando solo los minutos en que estuvieron juntos en cancha. */
  minutes: string | null;
}

/** Frases del bloque «En conjunto». Sin resumen o sin combinaciones comparadas, `null`. */
export function summaryTexts(summary: LineSummary | null | undefined, line: LineKey, minimum: number): SummaryTexts | null {
  if (!summary || !(summary.n_compared > 0)) return null;
  const noun = LINE_NOUN[line];
  const them = noun.fem ? "ellas" : "ellos";
  const it = noun.fem ? "ella" : "él";

  let favorable: string | null = null;
  if (isNum(summary.share_favorable)) {
    const test = summaryP(summary);
    const p = pValueText(test.value);
    favorable =
      `De ${count(summary.n_compared, noun.one, noun.many)} con al menos ${minimum} partidos juntos, el ${share(summary.share_favorable)} ${FAVORABLE_VERB[line]} que su equipo sin ${them}; ` +
      `sin ningún efecto serían alrededor del 50 %${p ? ` (${test.method === "permutación" ? "prueba por permutación" : "prueba binomial"}: ${p})` : ""}.`;
  }

  let trend: string | null = null;
  const k = summary.n_trend_favorable;
  if (isNum(k) && isNum(summary.share_trend_favorable)) {
    const chance = share(isNum(summary.expected_trend_by_chance) ? summary.expected_trend_by_chance : TREND_LOW);
    const threshold = share(TREND_HIGH);
    const head =
      k === 1
        ? `1 ${noun.one} (${share(summary.share_trend_favorable)}) sale mejor que su equipo sin ${it}`
        : k === 0
          ? `${noun.fem ? "Ninguna" : "Ningún"} ${noun.one} sale mejor que su equipo sin ${it}`
          : `${k} ${noun.many} (${share(summary.share_trend_favorable)}) salen mejores que su equipo sin ${them}`;
    trend = `${head} en al menos el ${threshold} de los remuestreos; por puro azar se esperaría alrededor del ${chance}.`;
    const against = summary.n_trend_unfavorable;
    if (isNum(against)) trend += ` En sentido contrario (${share(TREND_LOW)} o menos) ${against === 0 ? `no hay ${noun.fem ? "ninguna" : "ninguno"}` : `hay ${against}`}.`;
  }

  let minutes: string | null = null;
  const nMin = summary.n_combos_min;
  if (isNum(nMin) && nMin > 0 && isNum(summary.share_favorable_min) && isNum(summary.mean_diff_xgd90)) {
    const shown = Number(summary.mean_diff_xgd90.toFixed(2));
    const delta = shown > 0 ? `mejor en ${signedDiff(summary.mean_diff_xgd90)}` : shown < 0 ? `peor en ${signedDiff(summary.mean_diff_xgd90)}` : "sin diferencia (0,00)";
    const p = pValueText(summary.p_value_favorable_min);
    minutes =
      `Mirando solo los minutos en que estuvieron juntos en cancha (${count(nMin, noun.one, noun.many)}): ${share(summary.share_favorable_min)} favorables, ` +
      `xGD por 90 ${delta}${p ? ` (prueba binomial: ${p})` : ""}.`;
  }

  return { favorable, trend, minutes };
}

/** Aviso cuando toda la lista es de muestra corta (como los cuartetos): sin filas o con alguna suficiente, `null`. */
export function shortListNote(rows: LineRow[], line: LineKey): string | null {
  if (rows.length === 0 || rows.some((item) => item.sample !== "corta")) return null;
  const noun = LINE_NOUN[line];
  return noun.fem
    ? `Todas las ${noun.many} de la lista son de muestra corta (menos de 15 partidos juntos): léelas por su intervalo.`
    : `Todos los ${noun.many} de la lista son de muestra corta (menos de 15 partidos juntos): léelos por su intervalo.`;
}

const REASON_TEXT: Record<string, string> = {
  "defensa de 3": "con defensa de 3",
  "defensa de 5": "con defensa de 5",
  "sin titulares": "sin alineación titular",
  administrativo: "con resultado administrativo",
  "sin average_y": "sin posiciones medias para reconocer a los centrales",
  "menos de 2 defensas": "con menos de 2 defensas",
  "no exactamente 2 delanteros": "sin exactamente 2 delanteros titulares",
  "5 o más mediocampistas titulares": "con 5 o más mediocampistas titulares",
  "menos de 3 mediocampistas titulares": "con menos de 3 mediocampistas titulares",
  "menos de 4 mediocampistas titulares": "con menos de 4 mediocampistas titulares",
};

/** «Entran 2.299 de 3.236 equipo-partido; quedan fuera 450 con defensa de 3, …»: de dónde sale la lista. Sin cobertura, `null`. */
export function coverageSummary(coverage: LineCoverage[], line: LineKey = "centrales"): string | null {
  if (coverage.length === 0) return null;
  const noun = LINE_NOUN[line];
  const member = `en que un titular ${noun.fem ? "de la" : "del"} ${noun.one} jugó menos de 45 minutos`;
  const total = coverage.reduce((sum, item) => sum + item.team_matches, 0);
  const entered = coverage.filter((item) => item.reason === "entra").reduce((sum, item) => sum + item.team_matches, 0);
  const out = coverage.filter((item) => item.reason !== "entra" && item.team_matches > 0);
  if (out.length === 0) return `Entran los ${thousands(total)} equipo-partido.`;
  const excluded = total - entered;
  const parts = out.map((item) => `${thousands(item.team_matches)} ${item.reason === "integrante con menos de 45 min" ? member : (REASON_TEXT[item.reason] ?? item.reason)}`);
  return `${entered === 1 ? "Entra" : "Entran"} ${thousands(entered)} de ${thousands(total)} equipo-partido; ${excluded === 1 ? "queda" : "quedan"} fuera ${joinList(parts)}.`;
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
