import { first, type RawSearch } from "@/lib/players";
import { href, type Params } from "@/lib/query";
import { customGoals, type Hypothesis, parseGoals, PICKS, pickScore, type Outcome } from "@/lib/simulator";
import { pct } from "@/lib/format";
import type { FinalLeg, FinalStageData, FinalTie } from "@/lib/types";

/** Valor de `torneo` en la URL del simulador para las llaves de fin de año. */
export const FINAL_STAGE = "Llaves";
export const FINAL_STAGE_LABEL = "Llaves finales";

const PURPOSE: Record<FinalTie["purpose"], string> = { title: "por el título", runner_up: "por el subcampeonato y los cupos a la Libertadores" };
export const purposeLabel = (tie: Pick<FinalTie, "purpose">): string => PURPOSE[tie.purpose];

/** Hipótesis de la URL: `k_<llave>_<partido>` = L, E o V (por ejemplo `k_semi1_2=L`). Un valor inválido se ignora. */
export function parseFinalPicks(search: RawSearch): Record<string, Hypothesis> {
  const picks: Record<string, Hypothesis> = {};
  const goals: Record<string, { h?: number; a?: number }> = {};
  for (const [key, raw] of Object.entries(search)) {
    const value = first(raw);
    const match = /^k_([a-z]+[0-9]?)_([12])$/.exec(key);
    if (match && value !== undefined && (PICKS as string[]).includes(value)) picks[`${match[1]}.${match[2]}`] = value;
    const field = /^k_([a-z]+[0-9]?)_([12])([ha])$/.exec(key);
    const count = parseGoals(value);
    if (field && count !== null) goals[`${field[1]}.${field[2]}`] = { ...goals[`${field[1]}.${field[2]}`], [field[3]]: count };
  }
  for (const [key, score] of Object.entries(goals)) if (score.h !== undefined && score.a !== undefined) picks[key] = `${score.h}-${score.a}`; // el marcador manda sobre el botón
  return picks;
}

/** Las hipótesis como las pide la API: `llave.partido:goles-goles` separadas por coma, en orden. */
export function finalHypotheses(picks: Record<string, Hypothesis>): string {
  return Object.entries(picks)
    .sort((a, b) => a[0].localeCompare(b[0]))
    .map(([key, pick]) => `${key}:${pickScore(pick)}`)
    .join(",");
}

export function finalApiPath(season: number, picks: Record<string, Hypothesis>): string {
  return href(`/v1/seasons/${season}/final-stage`, { h: finalHypotheses(picks) });
}

export function finalParams(season: number, picks: Record<string, Hypothesis>): Params {
  const params: Params = { season, torneo: FINAL_STAGE };
  for (const [key, pick] of Object.entries(picks)) {
    const [tie, leg] = key.split(".");
    const goals = customGoals(pick);
    if (goals) {
      params[`k_${tie}_${leg}h`] = goals.home;
      params[`k_${tie}_${leg}a`] = goals.away;
    } else params[`k_${tie}_${leg}`] = pick;
  }
  return params;
}

export function finalHref(season: number, picks: Record<string, Hypothesis> = {}): string {
  return href("/simulador", finalParams(season, picks));
}

/** La opción elegida de un partido: solo una hipótesis es una opción; lo demás (real o Elo) es la base. */
export function legPick(leg: Pick<FinalLeg, "source" | "score">): Outcome | null {
  if (leg.source !== "hipotesis" || !leg.score) return null;
  const { home, away } = leg.score;
  return home === 1 && away === 0 ? "L" : home === 0 && away === 0 ? "E" : home === 0 && away === 1 ? "V" : null;
}

/** El marcador elegido que no es 1-0, 0-0 ni 0-1: lo que se muestra en los campos de goles. */
export function legGoals(leg: Pick<FinalLeg, "source" | "score">): { home: number; away: number } | null {
  if (leg.source !== "hipotesis" || !leg.score || legPick(leg) !== null) return null;
  return { home: leg.score.home, away: leg.score.away };
}

/** Goles de cada equipo de la llave en los dos partidos, si los dos tienen marcador. */
export function aggregateGoals(tie: Pick<FinalTie, "a" | "b" | "legs">): { a: number; b: number } | null {
  if (!tie.a || !tie.b || tie.legs.length === 0 || tie.legs.some((leg) => !leg.score || !leg.home)) return null;
  let a = 0;
  let b = 0;
  for (const leg of tie.legs) {
    const homeIsA = leg.home!.team_id === tie.a.team_id;
    a += homeIsA ? leg.score!.home : leg.score!.away;
    b += homeIsA ? leg.score!.away : leg.score!.home;
  }
  return { a, b };
}

/** Goles de cada equipo de la llave en los partidos que ya tienen marcador (con solo la ida, el acumulado hasta ahora) y cuántos son; nulo si ninguno. */
export function aggregateSoFar(tie: Pick<FinalTie, "a" | "b" | "legs">): { a: number; b: number; played: number } | null {
  if (!tie.a || !tie.b) return null;
  let a = 0;
  let b = 0;
  let played = 0;
  for (const leg of tie.legs) {
    if (!leg.score || !leg.home) continue;
    const homeIsA = leg.home.team_id === tie.a.team_id;
    a += homeIsA ? leg.score.home : leg.score.away;
    b += homeIsA ? leg.score.away : leg.score.home;
    played += 1;
  }
  return played > 0 ? { a, b, played } : null;
}

/** «goles», «penales (4–5)». */
export function reasonText(tie: Pick<FinalTie, "reason" | "legs">): string {
  const last = [...tie.legs].reverse().find((leg) => leg.pens);
  return tie.reason === "penales" && last?.pens ? `penales (${last.pens.home}–${last.pens.away})` : (tie.reason ?? "");
}

/** Dónde está la fase final, dicho con palabras. */
export function stateText(data: Pick<FinalStageData, "status" | "state" | "outcome" | "ties" | "season">): string {
  if (data.status === "pending") return `Los dos torneos de ${data.season} todavía no terminan: las llaves se arman cuando termine el último.`;
  if (data.status === "no_rule") return "Las bases no dicen cómo se cruzan los clasificados en este caso.";
  if (data.outcome === "same_winner") {
    return data.ties.length > 0 ? "Un solo equipo ganó los dos torneos: es campeón sin jugar. Las llaves son por el subcampeonato." : "Un solo equipo ganó los dos torneos: es campeón sin jugar llaves.";
  }
  return data.state === "complete" ? "Fase final terminada." : data.state === "in_progress" ? "Fase final en juego: lo jugado está fijo y lo que falta se simula." : "La fase final todavía no empieza: todo se simula.";
}

/** El aviso de los resultados elegidos que no se aplicaron: un partido ya jugado es fijo, y uno sin equipos conocidos aún no se puede elegir. `null` si no hubo ninguno. */
export function ignoredText(ignored: { tie: string; leg: number }[], ties: Pick<FinalTie, "id" | "legs">[]): string | null {
  if (ignored.length === 0) return null;
  const reasons = { played: 0, teams: 0, none: 0 };
  for (const item of ignored) {
    const target = ties.find((tie) => tie.id === item.tie)?.legs.find((leg) => leg.number === item.leg);
    if (!target) reasons.none += 1;
    else if (target.source === "real" && target.score) reasons.played += 1;
    else reasons.teams += 1;
  }
  const parts: [number, string][] = [
    [reasons.played, "ese partido ya se jugó y lo jugado no se cambia"],
    [reasons.teams, "aún no se saben los equipos"],
    [reasons.none, "no corresponde a ningún partido de las llaves"],
  ];
  const used = parts.filter(([count]) => count > 0);
  const subject = ignored.length === 1 ? "Se ignoró 1 resultado elegido" : `Se ignoraron ${ignored.length} resultados elegidos`;
  return used.length === 1 ? `${subject} porque ${used[0][1]}.` : `${subject}: ${used.map(([count, reason]) => `${count} porque ${reason}`).join(", ")}.`;
}

const sharesText = (items: { team: { name: string } | null; p: number }[]): string => items.map((item) => `${item.team?.name ?? "—"} ${pct(item.p, 0)}`).join(" · ");

/** El 1X2 del Elo de un partido. En uno jugado es el previo: lo que daba el modelo antes de jugarse (los ratings no ven las llaves). `null` si no hay 1X2. */
export function oddsText(leg: Pick<FinalLeg, "odds" | "score" | "source">): string | null {
  if (!leg.odds) return null;
  const label = leg.score && leg.source === "real" ? "Elo previo" : "Elo";
  return `${label}: 1 ${pct(leg.odds.p_home, 0)} · X ${pct(leg.odds.p_draw, 0)} · 2 ${pct(leg.odds.p_away, 0)}`;
}

/** La probabilidad de pasar que tenía la llave antes de su primer partido; `null` si no empezó o la API no la trae. */
export function beforeTieText(tie: Pick<FinalTie, "advance_before_tie">): string | null {
  const items = tie.advance_before_tie ?? [];
  return items.length > 0 ? `Antes de la llave: ${sharesText(items)}` : null;
}

/** Cómo estaba la llave justo antes de un partido jugado que no es el primero (el primero ya lo dice la llave). */
export function beforeLegText(leg: Pick<FinalLeg, "number" | "advance_before">): string | null {
  const items = leg.advance_before ?? [];
  return leg.number > 1 && items.length > 0 ? `Antes de este partido, prob. de pasar: ${sharesText(items)}` : null;
}

/** ¿Se muestra la probabilidad de campeón previa? Solo si hay llaves por el título ya empezadas (antes de empezar es la misma) y la API la trae. */
export function championBeforeVisible(data: Pick<FinalStageData, "outcome" | "state" | "teams">): boolean {
  return data.outcome === "playoffs" && data.state !== undefined && data.state !== "not_started" && data.teams.some((row) => typeof row.p_champion_before === "number");
}
