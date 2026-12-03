import { altitudeParam, parseAltitude } from "@/lib/altitude";
import { first, numberOf, type RawSearch } from "@/lib/players";
import { href, type Params } from "@/lib/query";

export const MATCH_PAGE_SIZE = 40;
const TOURNAMENTS = ["Apertura", "Clausura"]; // «Acumulada» no es un torneo del catálogo: son todos los partidos
const CONDITIONS = ["general", "local", "visita"];
const RESULTS: Record<string, string> = { ganado: "win", empatado: "draw", perdido: "loss" };
const RESULT_URL: Record<string, string> = { win: "ganado", draw: "empatado", loss: "perdido" };
const STATES: Record<string, string> = { todos: "all", jugados: "played", pendientes: "pending" };
const STATE_URL: Record<string, string> = { all: "todos", played: "jugados", pending: "pendientes" };
const SORTS: Record<string, string> = { fecha: "date", goles: "goals", xg: "xg" };
const SORT_URL: Record<string, string> = { date: "fecha", goals: "goles", xg: "xg" };

export interface MatchView {
  season: number;
  tournament: string | null;
  round: number | null;
  team: number | null;
  rival: number | null;
  cond: string;
  res: string | null;
  /** Altura de la sede: todas, llano o altura. */
  alt: string;
  state: string;
  q: string;
  from: string;
  to: string;
  sort: string;
  dir: "asc" | "desc";
  page: number;
}

function positiveInt(value: string | undefined): number | null {
  const parsed = numberOf(value);
  return parsed !== null && Number.isInteger(parsed) && parsed > 0 ? parsed : null;
}

/** Una fecha AAAA-MM-DD real (2025-13-40 no lo es); si no, vacía. */
export function isoDay(value: string | undefined): string {
  const match = value ? /^(\d{4})-(\d{2})-(\d{2})$/.exec(value) : null;
  if (!match) return "";
  const date = new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3])));
  return date.getUTCFullYear() === Number(match[1]) && date.getUTCMonth() === Number(match[2]) - 1 && date.getUTCDate() === Number(match[3]) ? value! : "";
}

/** Filtros del catálogo a partir de la URL (en español). Un valor inválido vuelve al valor por defecto; la condición, el resultado y el rival solo valen con un equipo. */
export function parseMatchView(search: RawSearch, season: number): MatchView {
  const team = positiveInt(first(search.equipo));
  const tournament = first(search.torneo) ?? "";
  return {
    season: positiveInt(first(search.season)) ?? season,
    tournament: TOURNAMENTS.includes(tournament) ? tournament : null,
    round: positiveInt(first(search.fecha)),
    team,
    rival: team !== null ? positiveInt(first(search.rival)) : null,
    cond: team !== null && CONDITIONS.includes(first(search.cond) ?? "") ? (first(search.cond) as string) : "general",
    res: team !== null ? (RESULTS[first(search.res) ?? ""] ?? null) : null,
    alt: parseAltitude(search.altura),
    state: STATES[first(search.estado) ?? ""] ?? "all",
    q: (first(search.q) ?? "").trim().slice(0, 80),
    from: isoDay(first(search.desde)),
    to: isoDay(first(search.hasta)),
    sort: SORTS[first(search.orden) ?? ""] ?? "date",
    dir: first(search.dir) === "asc" ? "asc" : "desc",
    page: positiveInt(first(search.pag)) ?? 1,
  };
}

/** Parámetros de la URL del catálogo; los valores por defecto se omiten (la temporada siempre va). */
export function matchParams(view: MatchView): Params {
  return {
    season: view.season,
    torneo: view.tournament ?? undefined,
    fecha: view.round ?? undefined,
    equipo: view.team ?? undefined,
    rival: view.rival ?? undefined,
    cond: view.cond === "general" ? undefined : view.cond,
    res: view.res ? RESULT_URL[view.res] : undefined,
    altura: altitudeParam(view.alt),
    estado: view.state === "all" ? undefined : STATE_URL[view.state],
    q: view.q || undefined,
    desde: view.from || undefined,
    hasta: view.to || undefined,
    orden: view.sort === "date" ? undefined : SORT_URL[view.sort],
    dir: view.dir === "desc" ? undefined : view.dir,
    pag: view.page === 1 ? undefined : view.page,
  };
}

/** Pantalla de un partido. Lleva la temporada para que el menú siga en ella (la ruta sola no la dice). */
export function matchHref(matchId: number, season: number): string {
  return `/partidos/${matchId}?season=${season}`;
}

/** Enlace al catálogo con los parámetros que se pasen (los de la URL, en español). Es lo que usan las demás pantallas para llegar a «sus» partidos. */
export function catalogHref(params: Params): string {
  return href("/partidos", params);
}

/** Sentido al pulsar un encabezado: la fecha empieza por lo más reciente; la columna ya ordenada invierte el sentido. */
export function nextMatchDirection(current: string, chosen: string, direction: "asc" | "desc"): "asc" | "desc" {
  if (current !== chosen) return "desc";
  return direction === "desc" ? "asc" : "desc";
}

export const resultLabel = (result: "G" | "E" | "P"): string => (result === "G" ? "Ganó" : result === "E" ? "Empató" : "Perdió");

export function statusLabel(status: string | null | undefined): string | null {
  return status === "postponed" ? "Aplazado" : status === "annulled" ? "Anulado" : status === "awarded" ? "Adjudicado" : null;
}
