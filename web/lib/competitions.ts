import { getJsonSafe } from "@/lib/api";
import type { CompGroup, CompMatchRow, CompPhase, CompetitionsIndex, Liga, SeriesAggregate } from "@/lib/competitionTypes";
import { isoDay } from "@/lib/matches";
import { first, type RawSearch } from "@/lib/players";
import { href, type Params } from "@/lib/query";

export const NO_DATA = "Sin dato en origen";
export const DRAFT_NOTICE = "Borrador: datos sin verificar";
/** Rótulo de la nota de cada jugador (escala de 0 a 20); no nombra la fuente. */
export const RATING_SCALE = "Nota (0-20)";
export const COMP_PAGE_SIZE = 40;

export const LIGA_LABEL: Record<Liga, string> = { "liga-2": "Liga 2", "liga-3": "Liga 3" };

export function isLiga(value: string | undefined | null): value is Liga {
  return value === "liga-2" || value === "liga-3";
}

/** Tabla y series de una temporada; `fase` solo si no es la de por defecto. */
/** La temporada más reciente de una liga en el índice de competiciones; `null` si no tiene ninguna. */
export function latestSeason(index: CompetitionsIndex, liga: Liga): number | null {
  const seasons = index.ligas.find((item) => item.liga === liga)?.temporadas.map((item) => item.season) ?? [];
  return seasons.length ? Math.max(...seasons) : null;
}

export function competitionHref(liga: Liga, season: number, fase?: string): string {
  return href(`/${liga}/${season}`, { fase });
}

export function matchesHref(liga: Liga, season: number, params: Params = {}): string {
  return href(`/${liga}/${season}/partidos`, params);
}

export function matchHref(liga: Liga, season: number, slug: string): string {
  return `/${liga}/${season}/partidos/${encodeURIComponent(slug)}`;
}

export function clubHref(liga: Liga, season: number, club: string): string {
  return `/${liga}/${season}/clubes/${encodeURIComponent(club)}`;
}

export interface CompMatchesView {
  fase: string;
  grupo: string;
  club: string;
  desde: string;
  hasta: string;
  pag: number;
}

function text(value: string | string[] | undefined): string {
  return (first(value) ?? "").trim().slice(0, 80);
}

/** Filtros de la lista de partidos a partir de la URL. Un valor inválido vuelve al valor por defecto; `grupo` solo vale con `fase`; si `desde` pasa a `hasta`, se descarta `hasta` (la API lo rechazaría). */
export function parseCompMatchesView(search: RawSearch): CompMatchesView {
  const fase = text(search.fase);
  const desde = isoDay(first(search.desde));
  let hasta = isoDay(first(search.hasta));
  if (desde && hasta && desde > hasta) hasta = "";
  const pag = Number(first(search.pag));
  return { fase, grupo: fase ? text(search.grupo) : "", club: text(search.club), desde, hasta, pag: Number.isInteger(pag) && pag >= 1 ? pag : 1 };
}

/** Parámetros de la URL de la lista; los valores por defecto se omiten. */
export function compMatchesParams(view: CompMatchesView): Params {
  const params: Params = { fase: view.fase, grupo: view.grupo, club: view.club, desde: view.desde, hasta: view.hasta, pag: view.pag === 1 ? undefined : view.pag };
  return Object.fromEntries(Object.entries(params).filter(([, value]) => value !== undefined && value !== ""));
}

/** Fase que se muestra por defecto: la última con un grupo de tabla; sin tablas, la última. */
export function defaultPhase(phases: CompPhase[]): string {
  const withTable = [...phases].reverse().find((phase) => phase.groups.some((group: CompGroup) => group.kind === "tabla"));
  return (withTable ?? phases[phases.length - 1])?.phase ?? "";
}

/** Global de una serie en una línea: no se inventa ganador si empata (D9) ni si la serie está incompleta.
 * Con el global empatado y una tanda de penales, la API ya entrega quién pasa (`leader`) y cómo (`definition`, «por penales (3–1)»): «A 6 – 6 B · pasa X por penales (3–1)». */
export function aggregateLabel(series: SeriesAggregate): string {
  if (series.aggregate.length === 0) return NO_DATA;
  const [one, two] = series.aggregate;
  const name = (club: { name: string } | null | undefined) => club?.name ?? NO_DATA;
  const base = two ? `${name(one.club)} ${one.goals} – ${two.goals} ${name(two.club)}` : `${name(one.club)} ${one.goals}`;
  if (series.leader) return `${base} · pasa ${series.leader.name}${series.definition ? ` ${series.definition}` : ""}`;
  return `${base} · ${series.complete ? (series.definition ?? "definición no registrada en el origen") : "serie incompleta"}`;
}

function isPens(value: number | null | undefined): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

/** La tanda de penales de un partido para pintarla junto al marcador: «3–1 pen.» (local–visita). `null` si falta alguno de los dos números: no hubo tanda o es una respuesta antigua sin esos campos. */
export function pensLabel(homePens: number | null | undefined, awayPens: number | null | undefined): string | null {
  return isPens(homePens) && isPens(awayPens) ? `${homePens}–${awayPens} pen.` : null;
}

/** La misma tanda para lectores de pantalla: «penales 3 a 1»; `null` si no la hay. */
export function pensSpoken(homePens: number | null | undefined, awayPens: number | null | undefined): string | null {
  return isPens(homePens) && isPens(awayPens) ? `penales ${homePens} a ${awayPens}` : null;
}

/** Una etiqueta de lector de pantalla (`aria-label`) con la tanda al final si la hay: «Marcador 2 a 2, penales 3 a 1». Sin tanda, la etiqueta queda como estaba. */
export function labelWithPens(label: string, homePens: number | null | undefined, awayPens: number | null | undefined): string {
  const spoken = pensSpoken(homePens, awayPens);
  return spoken ? `${label}, ${spoken}` : label;
}

/** La tanda de la ficha de un partido: la API la entrega arriba, junto a `home` y `away` (el `score` de cada lado sigue siendo solo de goles). `null` si no se decidió por penales o es una respuesta antigua sin esos campos. */
export function matchPens(match: { home_pens?: number | null; away_pens?: number | null }): { home: number; away: number } | null {
  return isPens(match.home_pens) && isPens(match.away_pens) ? { home: match.home_pens, away: match.away_pens } : null;
}

/** La tanda de un partido del club vista desde su lado: sus penales primero. La API la entrega como el partido (local primero); `null` si no hubo tanda o falta un lado. */
export function clubPens(match: { condition: "local" | "visita"; home_pens?: number | null; away_pens?: number | null }): { club: number; rival: number } | null {
  const { home_pens: home, away_pens: away } = match;
  if (!isPens(home) || !isPens(away)) return null;
  return match.condition === "local" ? { club: home, rival: away } : { club: away, rival: home };
}

/** Si alguno de los partidos de la serie tiene marcador. Sin ninguno, el global sería un «0 – 0» que nadie jugó y no se muestra. */
export function hasResults(series: { matches: Pick<CompMatchRow, "home_score" | "away_score">[] }): boolean {
  return series.matches.some((match) => match.home_score !== null && match.away_score !== null);
}

/** La fecha de hoy en Lima (UTC−5, sin horario de verano), como «AAAA-MM-DD». */
export function todayLima(now: Date = new Date()): string {
  return new Date(now.getTime() - 5 * 3600_000).toISOString().slice(0, 10);
}

/** Lo que dice la casilla de un partido programado: «por jugar» mientras su fecha no haya pasado y «sin resultado» cuando ya pasó y no hay marcador cargado (no se sabe si se jugó). */
export function pendingLabel(kickoff: string | null | undefined, today: string): "por jugar" | "sin resultado" {
  const day = kickoff ? /^(\d{4}-\d{2}-\d{2})/.exec(kickoff)?.[1] : undefined;
  return day !== undefined && day < today ? "sin resultado" : "por jugar";
}

export function ratingLabel(rating: number | null | undefined): string {
  return rating === null || rating === undefined || Number.isNaN(rating) ? NO_DATA : rating.toFixed(1).replace(".", ",");
}

export function minutesLabel(minutes: number | null | undefined): string {
  return minutes === null || minutes === undefined || Number.isNaN(minutes) ? NO_DATA : String(Math.round(minutes));
}

const GAP_LABELS: Record<string, string> = {
  retiro: "Retiro",
  descalificacion: "Descalificación",
  descenso_administrativo: "Descenso administrativo",
  no_disponible_en_origen: "No disponible en origen",
  sin_descargar: "Sin descargar",
  por_jugar: "Por jugar",
  sin_explicar: "Sin explicar",
};

export function gapCategoryLabel(category: string | null | undefined): string {
  if (!category) return GAP_LABELS.sin_explicar;
  return GAP_LABELS[category] ?? category;
}

const GAP_KIND_LABELS: Record<string, string> = { partido_faltante: "Partido faltante", hoja_faltante: "Hoja faltante", error_calidad: "Error de calidad" };

export function gapKindLabel(kind: string): string {
  return GAP_KIND_LABELS[kind] ?? kind;
}

/** Título de la pestaña de la ficha de un partido de Liga 2 o 3 (la del historial del navegador): «Local 2–1 Visita · Liga 2 2026», como en la ficha de Liga 1; sin marcador de los dos lados, «Local contra Visita».
 * Un partido que una resolución adjudicó lleva el resultado OFICIAL (`result_override.official`), el mismo que pinta la ficha: `home.score` sigue siendo el de cancha, anulado. */
export function matchTitle(
  match: { home: { club: { name: string } | null; score: number | null }; away: { club: { name: string } | null; score: number | null }; result_override?: { official?: { home?: number | null; away?: number | null } | null } | null },
  liga: Liga,
  season: number,
): string {
  const home = match.home.club?.name ?? "Local";
  const away = match.away.club?.name ?? "Visita";
  const official = match.result_override?.official;
  const adjudicated = typeof official?.home === "number" && typeof official?.away === "number";
  const homeScore = adjudicated ? official.home : match.home.score;
  const awayScore = adjudicated ? official.away : match.away.score;
  const scored = homeScore !== null && homeScore !== undefined && awayScore !== null && awayScore !== undefined;
  return `${scored ? `${home} ${homeScore}–${awayScore} ${away}` : `${home} contra ${away}`} · ${LIGA_LABEL[liga]} ${season}`;
}

/** Título de la pestaña de la ficha de un club de Liga 2 o 3: «ADA Jaén · Liga 2 2026». */
export function clubTitle(name: string, liga: Liga, season: number): string {
  return `${name} · ${LIGA_LABEL[liga]} ${season}`;
}

/** GET opcional: `null` si la API de competiciones no responde, no está disponible (404) o falla. Ni `getJson` ni `getJsonSafe` atrapan una API apagada, por eso el `try/catch`. */
export async function getOptional<T>(path: string): Promise<T | null> {
  try {
    const result = await getJsonSafe<T>(path);
    return result.ok ? result.data : null;
  } catch {
    return null;
  }
}

/** Texto de la API listo para mostrar: la web no nombra a las fuentes de los datos (DeChalaca, SofaScore ni Transfermarkt), así que su nombre (que aparece en algunos motivos y en los avisos
 * del constructor) se sustituye por «la fuente» (DeChalaca, la principal) o «la fuente de respaldo» (SofaScore), para que una comparación entre las dos siga entendiéndose, y un archivo
 * de apoyo que lleva ese nombre (`sofascore_fases.csv`) por «un archivo de apoyo». */
export function scrub(text: string | null | undefined): string {
  return (text ?? "").replace(/\b(?:dechalaca|sofascore)\w*\.csv\b/gi, "un archivo de apoyo").replace(/dechalaca(\.com)?/gi, "la fuente").replace(/sofascore(\.com)?/gi, "la fuente de respaldo").replace(/transfermarkt(\.\w+)?/gi, "la fuente");
}
