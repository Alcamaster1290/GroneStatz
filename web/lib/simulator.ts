import { number } from "@/lib/format";
import { first, numberOf, type RawSearch } from "@/lib/players";
import { href, type Params } from "@/lib/query";
import type { SimFixture } from "@/lib/types";

/** Solo los torneos cortos: el campeón del año sale de una final que el bundle no tiene. */
export const SIM_TOURNAMENTS = ["Apertura", "Clausura"];

/** Resultado hipotético de un partido, como en una quiniela: gana el local (1), empate (X) o gana la visita (2). */
export type Outcome = "L" | "E" | "V";
export const PICKS: Outcome[] = ["L", "E", "V"];
export const PICK_SCORE: Record<Outcome, string> = { L: "1-0", E: "0-0", V: "0-1" }; // la diferencia de gol del marcador desempata: un gol de diferencia
export const PICK_LABEL: Record<Outcome, { short: string; long: string }> = {
  L: { short: "1", long: "Gana el local" },
  E: { short: "X", long: "Empate" },
  V: { short: "2", long: "Gana la visita" },
};

/** Una hipótesis: un resultado mínimo (L, E, V) o un marcador `goles-goles` (por ejemplo `2-1`). */
export type Hypothesis = string;
export const MAX_GOALS = 15; // el mismo máximo que la API: un marcador que la página deja escribir no puede dar un error

/** Los goles de un campo de la URL: un entero de 0 a `MAX_GOALS`; vacío o inválido es `null`. */
export function parseGoals(value: string | undefined): number | null {
  if (value === undefined || !/^\d{1,2}$/.test(value.trim())) return null;
  const goals = Number(value);
  return goals <= MAX_GOALS ? goals : null;
}

/** El marcador de una hipótesis: el de un resultado mínimo, o el que se escribió. */
export const pickScore = (pick: Hypothesis): string => PICK_SCORE[pick as Outcome] ?? pick;

/** Los goles de una hipótesis que no es un resultado mínimo; `null` si es L, E o V. */
export function customGoals(pick: Hypothesis): { home: number; away: number } | null {
  if ((PICKS as string[]).includes(pick)) return null;
  const match = /^(\d+)-(\d+)$/.exec(pick);
  return match ? { home: Number(match[1]), away: Number(match[2]) } : null;
}

export interface SimView {
  season: number;
  tournament: string;
  round: number | null; // null = la fecha por omisión de la API (la actual, o cuatro antes del final si el torneo terminó)
  real: boolean; // partir de los resultados reales de lo que faltaba en esa fecha
  picks: Record<number, Hypothesis>;
}

function positiveInt(value: string | undefined): number | null {
  const parsed = numberOf(value);
  return parsed !== null && Number.isInteger(parsed) && parsed > 0 ? parsed : null;
}

/** Escenario a partir de la URL: `season`, `torneo`, `fecha`, `real=1` y un `m<partido>` = L, E o V por cada hipótesis. Un valor inválido vuelve al valor por defecto. */
export function parseSimView(search: RawSearch, season: number, tournament: string): SimView {
  const requested = first(search.torneo) ?? "";
  const round = numberOf(first(search.fecha));
  const picks: Record<number, Hypothesis> = {};
  const goals: Record<number, { h?: number; a?: number }> = {};
  for (const [key, raw] of Object.entries(search)) {
    const value = first(raw);
    const match = /^m(\d{1,12})$/.exec(key);
    if (match && value !== undefined && (PICKS as string[]).includes(value)) picks[Number(match[1])] = value;
    const field = /^m(\d{1,12})([ha])$/.exec(key);
    const count = parseGoals(value);
    if (field && count !== null) goals[Number(field[1])] = { ...goals[Number(field[1])], [field[2]]: count };
  }
  for (const [id, score] of Object.entries(goals)) if (score.h !== undefined && score.a !== undefined) picks[Number(id)] = `${score.h}-${score.a}`; // el marcador manda sobre el botón
  return {
    season: positiveInt(first(search.season)) ?? season,
    tournament: SIM_TOURNAMENTS.includes(requested) ? requested : tournament,
    round: round !== null && Number.isInteger(round) && round >= 0 ? round : null,
    real: ["1", "true"].includes(first(search.real) ?? ""),
    picks,
  };
}

/** Las hipótesis como las pide la API: `partido:goles-goles` separadas por coma, en orden de partido. */
export function hypothesesParam(picks: Record<number, Hypothesis>): string {
  return Object.entries(picks)
    .map(([id, pick]) => [Number(id), pick] as const)
    .sort((a, b) => a[0] - b[0])
    .map(([id, pick]) => `${id}:${pickScore(pick)}`)
    .join(",");
}

/** Parámetros de la URL de la pantalla; solo lo que se aparta del valor por defecto. */
export function simParams(view: SimView): Params {
  const params: Params = { season: view.season, torneo: view.tournament, fecha: view.round ?? undefined, real: view.real ? 1 : undefined };
  for (const [id, pick] of Object.entries(view.picks)) {
    const goals = customGoals(pick);
    if (goals) {
      params[`m${id}h`] = goals.home;
      params[`m${id}a`] = goals.away;
    } else params[`m${id}`] = pick;
  }
  return params;
}

export function simHref(view: SimView): string {
  return href("/simulador", simParams(view));
}

/** Ruta de la API para el escenario. */
export function apiPath(view: SimView): string {
  return href(`/v1/seasons/${view.season}/simulator`, { tournament: view.tournament, round: view.round ?? undefined, real: view.real ? "true" : undefined, h: hypothesesParam(view.picks) });
}

/** El escenario sin hipótesis ni resultados reales (la fecha y el torneo se conservan). */
export function clearScenario(view: SimView): SimView {
  return { ...view, picks: {}, real: false };
}

/** La opción elegida de un partido: solo una hipótesis es una opción; lo demás (Elo o resultado real) es la base. */
export function pickOf(fixture: Pick<SimFixture, "fixed">): Outcome | null {
  if (!fixture.fixed || fixture.fixed.source !== "hipotesis") return null;
  const { home, away } = fixture.fixed;
  return home === 1 && away === 0 ? "L" : home === 0 && away === 0 ? "E" : home === 0 && away === 1 ? "V" : null;
}

/** El marcador de una hipótesis que no es 1-0, 0-0 ni 0-1: lo que se muestra en los campos de goles. */
export function goalsOf(fixture: Pick<SimFixture, "fixed">): { home: number; away: number } | null {
  if (!fixture.fixed || fixture.fixed.source !== "hipotesis" || pickOf(fixture) !== null) return null;
  return { home: fixture.fixed.home, away: fixture.fixed.away };
}

/** Cambio en puntos porcentuales de la probabilidad frente a la base. */
export function deltaPoints(probability: number, base: number): number {
  return (probability - base) * 100;
}

/** «+7,0 pp», «−23,6 pp» o «sin cambio» si no llega a la décima mostrada. La flecha acompaña al color: nunca es lo único que dice el sentido. */
export function deltaText(delta: number): string {
  if (Math.abs(delta) < 0.05) return "sin cambio";
  return `${delta > 0 ? "▲ +" : "▼ −"}${number(Math.abs(delta), 1)} pp`;
}

export function roundLabel(round: number): string {
  return round === 0 ? "Antes del torneo" : `Tras la fecha ${round}`;
}

/** El resultado real de un partido de la lista, o nada si todavía no se jugó. */
export function realText(fixture: Pick<SimFixture, "real">): string {
  return fixture.real ? `${fixture.real.home}–${fixture.real.away}` : "";
}

/** Agrupa los partidos que faltan por fecha, en orden de fecha; un partido sin fecha de torneo (aplazado sin asignar) va al final. */
export function groupByRound<T extends { round: number | null }>(fixtures: T[]): { round: number | null; fixtures: T[] }[] {
  const groups = new Map<number | null, T[]>();
  for (const fixture of fixtures) groups.set(fixture.round, [...(groups.get(fixture.round) ?? []), fixture]);
  return [...groups.entries()].sort((a, b) => (a[0] ?? Infinity) - (b[0] ?? Infinity)).map(([round, items]) => ({ round, fixtures: items }));
}
