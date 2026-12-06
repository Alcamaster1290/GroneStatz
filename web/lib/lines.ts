import { number, pct } from "@/lib/format";
import type { LineCoverage, LineKey, LinePlayer, LineRow } from "@/lib/linesTypes";

const DASH = "—";
const MINUS = "−";

export type RawSearch = Record<string, string | string[] | undefined>;

export const LINE_KEYS: LineKey[] = ["centrales", "delanteros"];
export const LINE_LABEL: Record<LineKey, string> = { centrales: "Duplas de centrales", delanteros: "Duplas de delanteros" };
/** Métrica que ordena cada línea, en palabras. */
export const METRIC_LABEL: Record<LineKey, string> = { centrales: "goles recibidos por partido", delanteros: "goles a favor por partido" };
/** Por debajo de estos partidos sin la dupla, el contraste con el equipo se marca como corto. */
export const FEW_WITHOUT = 10;

/** Mínimos de partidos juntos que la página ofrece además del de la tabla (8): sirven para subir el umbral y ver solo muestras más largas. */
export const MIN_CHOICES = [15, 20, 30] as const;

export interface LinesView {
  line: LineKey;
  /** 0 = toda la carrera 2022-2026. */
  season: number;
  /** Mínimo de partidos juntos elegido en la URL; `null` = el de la tabla (8). */
  min: number | null;
}

function first(value: string | string[] | undefined): string {
  return (Array.isArray(value) ? value[0] : value) ?? "";
}

/** Filtros de la URL (`?linea=&season=&min=`). Lo que no es una línea publicada, una temporada que existe o un mínimo que se ofrece cae al valor por omisión: centrales, la carrera y el mínimo de la tabla. */
export function parseLinesView(search: RawSearch, seasons: number[]): LinesView {
  const asked = first(search.linea).toLowerCase();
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

/** Apellido para «Apellido & Apellido»: el nombre corto sin las iniciales («J. M. Manzaneda» → «Manzaneda»); sin él, el último token del nombre.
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

/** «Galeano & Deneumostier». Solo duplas: con otro número de jugadores, `null`. */
export function pairName(players: Pick<LinePlayer, "name" | "short_name">[]): string | null {
  if (players.length !== 2) return null;
  return `${surname(players[0])} & ${surname(players[1])}`;
}

/** Solo las filas que son duplas (la página no publica tríos). */
export function pairRows(rows: LineRow[]): LineRow[] {
  return rows.filter((item) => item.players.length === 2);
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

/** Datos de contexto de la fila: PJ juntos y, según la línea, % sin recibir gol y de victorias, o xG por partido y % de victorias. */
export function contextFacts(item: LineRow): string[] {
  const together = `${item.matches} PJ juntos`;
  const wins = `${share(item.win_share)} victorias`;
  if (item.line === "delanteros") {
    const partial = item.xg_pg !== null && item.xg_matches !== null && item.xg_matches < item.matches ? ` (en ${item.xg_matches} PJ)` : "";
    return [together, `xG ${metricText(item.xg_pg)} por partido${partial}`, wins];
  }
  return [together, `${share(item.clean_sheet_share)} sin recibir gol`, wins];
}

/** «Sin ellos: 1,43 (n=40) · diferencia −0,55 (IC −0,90 a −0,20)»: la misma métrica del equipo en los partidos sin la dupla. */
export function contrastText(item: LineRow): string {
  if (item.without_value === null || item.without_value === undefined) return "Sin ellos: no hay partidos para comparar";
  const base = `Sin ellos: ${metricText(item.without_value)} (n=${item.n_without})`;
  if (item.diff === null || item.diff === undefined) return base;
  const range = item.diff_low !== null && item.diff_high !== null ? ` (IC ${signedDiff(item.diff_low)} a ${signedDiff(item.diff_high)})` : "";
  return `${base} · diferencia ${signedDiff(item.diff)}${range}`;
}

export interface RowTag {
  key: "distingue" | "no-distingue" | "sin-contraste" | "corta" | "pocos-sin";
  text: string;
  tone: "win" | "neutral" | "warn";
}

/** Etiquetas de texto de la fila (no dependen del color): si se distingue de su equipo sin ellos, si la muestra es corta y si el «sin ellos» es corto. */
export function rowTags(item: LineRow): RowTag[] {
  const tags: RowTag[] = [];
  const comparable = item.without_value !== null && item.without_value !== undefined;
  if (!comparable) tags.push({ key: "sin-contraste", text: "sin partidos sin ellos para comparar", tone: "neutral" });
  else if (item.distinguishable) tags.push({ key: "distingue", text: "se distingue de su equipo sin ellos", tone: "win" });
  else tags.push({ key: "no-distingue", text: "no se distingue de su equipo sin ellos", tone: "neutral" });
  if (item.sample === "corta") tags.push({ key: "corta", text: "muestra corta", tone: "warn" });
  if (comparable && item.n_without < FEW_WITHOUT) tags.push({ key: "pocos-sin", text: `solo ${item.n_without} ${item.n_without === 1 ? "partido" : "partidos"} sin ellos`, tone: "warn" });
  return tags;
}

const REASON_TEXT: Record<string, string> = {
  "defensa de 3": "con defensa de 3",
  "defensa de 5": "con defensa de 5",
  "sin titulares": "sin alineación titular",
  "integrante con menos de 45 min": "en que un titular de la dupla jugó menos de 45 minutos",
  administrativo: "con resultado administrativo",
  "sin average_y": "sin posiciones medias para reconocer a los centrales",
  "menos de 2 defensas": "con menos de 2 defensas",
  "no exactamente 2 delanteros": "sin exactamente 2 delanteros titulares",
};

function thousands(n: number): string {
  return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
}

function joinList(parts: string[]): string {
  if (parts.length <= 1) return parts.join("");
  return `${parts.slice(0, -1).join(", ")} y ${parts[parts.length - 1]}`;
}

/** «Entran 2.299 de 3.236 equipo-partido; quedan fuera 450 con defensa de 3, …»: de dónde sale la lista. Sin cobertura, `null`. */
export function coverageSummary(coverage: LineCoverage[]): string | null {
  if (coverage.length === 0) return null;
  const total = coverage.reduce((sum, item) => sum + item.team_matches, 0);
  const entered = coverage.filter((item) => item.reason === "entra").reduce((sum, item) => sum + item.team_matches, 0);
  const out = coverage.filter((item) => item.reason !== "entra" && item.team_matches > 0);
  if (out.length === 0) return `Entran los ${thousands(total)} equipo-partido.`;
  const excluded = total - entered;
  const parts = out.map((item) => `${thousands(item.team_matches)} ${REASON_TEXT[item.reason] ?? item.reason}`);
  return `${entered === 1 ? "Entra" : "Entran"} ${thousands(entered)} de ${thousands(total)} equipo-partido; ${excluded === 1 ? "queda" : "quedan"} fuera ${joinList(parts)}.`;
}

/** «Solo 1 de 15 duplas se distingue de su equipo sin ella.» Lista vacía, `null`. */
export function distinguishSummary(rows: LineRow[]): string | null {
  const total = rows.length;
  if (total === 0) return null;
  const yes = rows.filter((item) => item.distinguishable).length;
  if (total === 1) return yes === 1 ? "La única dupla se distingue de su equipo sin ella." : "La única dupla no se distingue de su equipo sin ella.";
  if (yes === 0) return `Ninguna de las ${total} duplas se distingue de su equipo sin ella.`;
  if (yes === total) return `Las ${total} duplas se distinguen de su equipo sin ellas.`;
  if (yes === 1) return `Solo 1 de ${total} duplas se distingue de su equipo sin ella.`;
  return `${yes} de ${total} duplas se distinguen de su equipo sin ellas.`;
}

/** Estado vacío: ninguna dupla llega al mínimo en el alcance. */
export function emptyText(minimum: number, scope: string): string {
  const where = scope.startsWith("Carrera") ? `la ${scope.charAt(0).toLowerCase()}${scope.slice(1)}` : scope;
  return `Ninguna dupla alcanza los ${minimum} partidos juntos como titulares en ${where}.`;
}

/** Temporada con que se abre la ficha del jugador: la del alcance o, en la carrera, la última en que la dupla jugó junta. */
export function linkSeason(item: LineRow, season: number): number | null {
  if (season !== 0) return season;
  const years = item.seasons
    .split(",")
    .map((value) => Number(value.trim()))
    .filter((value) => Number.isInteger(value) && value > 0);
  return years.length ? Math.max(...years) : null;
}
