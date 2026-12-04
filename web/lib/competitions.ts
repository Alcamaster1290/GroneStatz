import { getJsonSafe } from "@/lib/api";
import type { CompGroup, CompPhase, CompetitionsIndex, Liga, SeriesAggregate } from "@/lib/competitionTypes";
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

/** Global de una serie en una línea: no se inventa ganador si empata (D9) ni si la serie está incompleta. */
export function aggregateLabel(series: SeriesAggregate): string {
  if (series.aggregate.length === 0) return NO_DATA;
  const [one, two] = series.aggregate;
  const name = (club: { name: string } | null | undefined) => club?.name ?? NO_DATA;
  const base = two ? `${name(one.club)} ${one.goals} – ${two.goals} ${name(two.club)}` : `${name(one.club)} ${one.goals}`;
  if (series.leader) return `${base} · pasa ${series.leader.name}`;
  return `${base} · ${series.complete ? (series.definition ?? "definición no registrada en el origen") : "serie incompleta"}`;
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

/** GET opcional: `null` si la API de competiciones no responde, no está disponible (404) o falla. Ni `getJson` ni `getJsonSafe` atrapan una API apagada, por eso el `try/catch`. */
export async function getOptional<T>(path: string): Promise<T | null> {
  try {
    const result = await getJsonSafe<T>(path);
    return result.ok ? result.data : null;
  } catch {
    return null;
  }
}

/** Texto de la API listo para mostrar: la web no nombra a la fuente de los datos, así que su nombre (que aparece en algunos motivos y avisos) se sustituye por «la fuente». */
export function scrub(text: string | null | undefined): string {
  return (text ?? "").replace(/dechalaca(\.com)?/gi, "la fuente");
}
