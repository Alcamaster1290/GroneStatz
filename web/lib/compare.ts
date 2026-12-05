import { ALTITUDES } from "@/lib/altitude";
import { number } from "@/lib/format";
import { first, numberOf, type RawSearch } from "@/lib/players";
import { href, type Params } from "@/lib/query";
import { parseIds } from "@/lib/shortlist";

export const TOURNAMENTS = ["Acumulada", "Apertura", "Clausura"];
export const CONDITIONS = ["general", "local", "visita"];
export const SIDES = ["favor", "contra"];
export const MAX_COMPARED = 4; // lo que admite la API

const HEIGHTS = ALTITUDES.map(([key]) => key as string);

/** Cada club se mide en su propio contexto: condición (general, local, visita) y altura de la sede (todas, llano, altura). El torneo y lo que se mide son comunes. */
export interface ClubView {
  season: number;
  a: number | null;
  b: number | null;
  tournament: string;
  side: string;
  condA: string;
  condB: string;
  altA: string;
  altB: string;
}

function positiveInt(value: string | undefined): number | null {
  const parsed = numberOf(value);
  return parsed !== null && Number.isInteger(parsed) && parsed > 0 ? parsed : null;
}

const pick = (value: string | undefined, allowed: string[]): string | undefined => (value !== undefined && allowed.includes(value) ? value : undefined);

/**
 * Filtros del comparador de clubes a partir de la URL; un valor inválido vuelve al valor por defecto.
 * `cond` y `altura` valen para los dos clubes (los enlaces antiguos siguen funcionando); `cond_a`, `cond_b`, `altura_a` y `altura_b` los anulan en cada club.
 */
export function parseClubView(search: RawSearch, season: number): ClubView {
  const tournament = first(search.torneo) ?? "";
  const side = first(search.lado) ?? "";
  const condition = pick(first(search.cond), CONDITIONS) ?? "general";
  const height = pick(first(search.altura), HEIGHTS) ?? "todas";
  return {
    season: positiveInt(first(search.season)) ?? season,
    a: positiveInt(first(search.a)),
    b: positiveInt(first(search.b)),
    tournament: TOURNAMENTS.includes(tournament) ? tournament : "Acumulada",
    side: SIDES.includes(side) ? side : "favor",
    condA: pick(first(search.cond_a), CONDITIONS) ?? condition,
    condB: pick(first(search.cond_b), CONDITIONS) ?? condition,
    altA: pick(first(search.altura_a), HEIGHTS) ?? height,
    altB: pick(first(search.altura_b), HEIGHTS) ?? height,
  };
}

/** Parámetros de la URL del comparador de clubes; los valores por defecto se omiten (la temporada y los clubes siempre van) y, si los dos clubes comparten contexto, va la forma corta. */
export function clubParams(view: ClubView): Params {
  const sameCondition = view.condA === view.condB;
  const sameHeight = view.altA === view.altB;
  const keep = (value: string, standard: string) => (value === standard ? undefined : value);
  return {
    season: view.season,
    a: view.a ?? undefined,
    b: view.b ?? undefined,
    torneo: view.tournament === "Acumulada" ? undefined : view.tournament,
    cond: sameCondition ? keep(view.condA, "general") : undefined,
    cond_a: sameCondition ? undefined : keep(view.condA, "general"),
    cond_b: sameCondition ? undefined : keep(view.condB, "general"),
    altura: sameHeight ? keep(view.altA, "todas") : undefined,
    altura_a: sameHeight ? undefined : keep(view.altA, "todas"),
    altura_b: sameHeight ? undefined : keep(view.altB, "todas"),
    lado: view.side === "favor" ? undefined : view.side,
  };
}

/** El contexto de un club dicho en pocas palabras: «De local», «De visita · sedes de llano», «Todos sus partidos». */
export function contextLabel(condition: string, altitude: string): string {
  const parts = [condition === "local" ? "De local" : condition === "visita" ? "De visita" : null, altitude === "llano" ? "sedes de llano" : altitude === "altura" ? "sedes de altura" : null].filter((part): part is string => part !== null);
  if (parts.length === 0) return "Todos sus partidos";
  const text = parts.join(" · ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export interface PlayerCompareView {
  season: number;
  ids: number[];
  q: string;
}

export function parsePlayerCompare(search: RawSearch, season: number): PlayerCompareView {
  return {
    season: positiveInt(first(search.season)) ?? season,
    ids: parseIds(first(search.ids)).slice(0, MAX_COMPARED),
    q: (first(search.q) ?? "").trim().slice(0, 80),
  };
}

export function playerCompareParams(view: PlayerCompareView): Params {
  return { season: view.season, ids: view.ids.length ? view.ids.join(",") : undefined, q: view.q || undefined };
}

export function playerCompareHref(ids: number[], season: number): string {
  return href("/comparador/jugadores", playerCompareParams({ season, ids, q: "" }));
}

/** Parte del primero en la barra de dos lados (0 a 1); sin dato en alguno no hay barra. */
export function sideShare(a: number | null, b: number | null): number | null {
  if (a === null || b === null) return null;
  const total = a + b;
  return total === 0 ? 0.5 : a / total;
}

const round = (value: number, digits: number) => Number(value.toFixed(digits));

/** Quién va mejor en una estadística. Un empate al redondear a los decimales que se muestran, o un dato ausente, no tiene ganador. */
export function winner(a: number | null, b: number | null, lowerIsBetter: boolean, digits: number): "a" | "b" | null {
  if (a === null || b === null) return null;
  const left = round(a, digits);
  const right = round(b, digits);
  if (left === right) return null;
  return (left > right) !== lowerIsBetter ? "a" : "b";
}

export function metricText(value: number | null | undefined, unit: string, digits: number): string {
  if (value === null || value === undefined) return "—";
  return unit === "%" ? `${number(value, 1)} %` : number(value, digits);
}
