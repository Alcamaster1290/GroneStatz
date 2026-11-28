import { number } from "@/lib/format";
import { first, numberOf, type RawSearch } from "@/lib/players";
import { href, type Params } from "@/lib/query";
import { parseIds } from "@/lib/shortlist";

export const TOURNAMENTS = ["Acumulada", "Apertura", "Clausura"];
export const CONDITIONS = ["general", "local", "visita"];
export const SIDES = ["favor", "contra"];
export const MAX_COMPARED = 4; // lo que admite la API

export interface ClubView {
  season: number;
  a: number | null;
  b: number | null;
  tournament: string;
  condition: string;
  side: string;
}

function positiveInt(value: string | undefined): number | null {
  const parsed = numberOf(value);
  return parsed !== null && Number.isInteger(parsed) && parsed > 0 ? parsed : null;
}

/** Filtros del comparador de clubes a partir de la URL; un valor inválido vuelve al valor por defecto. */
export function parseClubView(search: RawSearch, season: number): ClubView {
  const tournament = first(search.torneo) ?? "";
  const condition = first(search.cond) ?? "";
  const side = first(search.lado) ?? "";
  return {
    season: positiveInt(first(search.season)) ?? season,
    a: positiveInt(first(search.a)),
    b: positiveInt(first(search.b)),
    tournament: TOURNAMENTS.includes(tournament) ? tournament : "Acumulada",
    condition: CONDITIONS.includes(condition) ? condition : "general",
    side: SIDES.includes(side) ? side : "favor",
  };
}

/** Parámetros de la URL del comparador de clubes; los valores por defecto se omiten (la temporada y los clubes siempre van). */
export function clubParams(view: ClubView): Params {
  return {
    season: view.season,
    a: view.a ?? undefined,
    b: view.b ?? undefined,
    torneo: view.tournament === "Acumulada" ? undefined : view.tournament,
    cond: view.condition === "general" ? undefined : view.condition,
    lado: view.side === "favor" ? undefined : view.side,
  };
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
