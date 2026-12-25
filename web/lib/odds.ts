import { pendingStatusLabel } from "@/lib/movements";
import { gameResult } from "@/lib/positions";
import type { OddsFixture, OddsTeam, OddsTournament, TitleOddsData } from "@/lib/types";

export const ODDS_VIEW = { width: 560, height: 280, left: 44, right: 12, top: 12, bottom: 30 } as const;

/** Qué mide cada pestaña, dicho con palabras. */
export function tabDescription(tournament: string): string {
  return tournament === "Acumulada"
    ? "Probabilidad de terminar primero en la tabla acumulada (Apertura y Clausura juntos) tras cada fecha del año."
    : `Probabilidad de ganar el ${tournament} tras cada fecha, con el estado completo del torneo en ese momento.`;
}

/** Eje vertical: llega al mayor valor de la serie redondeado a la décima (mínimo 20 %), con marcas cada 10 o 20 puntos. */
export function oddsAxis(teams: OddsTeam[]): { yMax: number; ticks: number[] } {
  const maxP = Math.max(0, ...teams.flatMap((team) => team.p));
  const yMax = Math.min(1, Math.max(0.2, Math.ceil(maxP * 10 - 1e-9) / 10));
  const step = yMax <= 0.5 ? 0.1 : 0.2;
  return { yMax, ticks: Array.from({ length: Math.floor(yMax / step + 1e-9) + 1 }, (_, index) => Number((index * step).toFixed(2))) };
}

/** Posición horizontal de una fecha dentro del dibujo; una serie de una sola fecha cae al inicio. */
export function oddsX(round: number, rounds: number[], width = ODDS_VIEW.width): number {
  const first = rounds[0] ?? 0;
  const span = Math.max((rounds[rounds.length - 1] ?? 0) - first, 1);
  return ODDS_VIEW.left + ((round - first) / span) * (width - ODDS_VIEW.left - ODDS_VIEW.right);
}

export function oddsY(p: number, yMax: number, height = ODDS_VIEW.height): number {
  return ODDS_VIEW.top + (1 - p / yMax) * (height - ODDS_VIEW.top - ODDS_VIEW.bottom);
}

/** Puntos de la línea de un equipo para un `<polyline>`. */
export function oddsLine(team: OddsTeam, rounds: number[], yMax: number): string {
  return team.p.map((value, index) => `${oddsX(rounds[index], rounds).toFixed(1)},${oddsY(value, yMax).toFixed(1)}`).join(" ");
}

/** Índice de una fecha en la serie: la pedida si existe, si no la más cercana hacia atrás (y la primera si es anterior a todas). */
export function indexAt(rounds: number[], round: number | undefined): number {
  if (round === undefined || rounds.length === 0) return Math.max(rounds.length - 1, 0);
  let found = 0;
  rounds.forEach((value, index) => {
    if (value <= round) found = index;
  });
  return found;
}

export interface LegendRow {
  team: OddsTeam["team"];
  p: number;
  points: number;
  /** Partidos pendientes del equipo en esa fecha (un aplazado que todavía no cuenta): se marca con «*». */
  pending: number;
}

/** La leyenda en una fecha: cada equipo con su probabilidad y sus puntos, de mayor a menor probabilidad (y a igualdad, más puntos y por nombre). */
export function legendAt(tournament: OddsTournament, round: number | undefined): LegendRow[] {
  const index = indexAt(tournament.rounds, round);
  return tournament.teams
    .map((team) => ({ team: team.team, p: team.p[index], points: team.points[index], pending: team.pending?.[index] ?? 0 }))
    .sort((a, b) => b.p - a.p || b.points - a.points || (a.team.name ?? "").localeCompare(b.team.name ?? "", "es"));
}

/** El favorito en una fecha (el primero de la leyenda), para destacar su línea cuando nadie eligió otro. */
export function favouriteAt(tournament: OddsTournament, round: number | undefined): number | null {
  return legendAt(tournament, round)[0]?.team.team_id ?? null;
}

/** La fecha de la tabla solo vale en la pestaña del torneo que se está viendo; la acumulada y las demás se leen en su última fecha. */
export function markedRound(tab: string, viewed: string, round: number | undefined): number | undefined {
  return tab === viewed && viewed !== "Acumulada" ? round : undefined;
}

/** Pestañas a mostrar: las de la temporada, en orden, y la inicial si no existe cae a la primera. */
export function initialTab(tournaments: OddsTournament[], wanted: string): string {
  return tournaments.some((item) => item.tournament === wanted) ? wanted : (tournaments[0]?.tournament ?? wanted);
}

export interface LineHit {
  teamId: number;
  index: number;
}

/** Índice de la fecha más cercana en horizontal a un punto del dibujo (para elegir una fecha con el cursor). */
export function nearestIndex(rounds: number[], x: number): number {
  let index = 0;
  let best = Infinity;
  rounds.forEach((round, position) => {
    const gap = Math.abs(oddsX(round, rounds) - x);
    if (gap < best) {
      best = gap;
      index = position;
    }
  });
  return index;
}

/**
 * La línea más cercana a un punto del dibujo: se toma la fecha más cercana en horizontal y, en esa fecha, el equipo cuyo valor queda más cerca en vertical.
 * Si ninguno está a `reach` o menos, no hay línea (el cursor está en un hueco del gráfico).
 */
export function nearestLine(teams: OddsTeam[], rounds: number[], yMax: number, x: number, y: number, reach = 16): LineHit | null {
  if (rounds.length === 0) return null;
  const index = nearestIndex(rounds, x);
  let hit: LineHit | null = null;
  let best = reach;
  for (const team of teams) {
    const gap = Math.abs(oddsY(team.p[index], yMax) - y);
    if (gap <= best) {
      best = gap;
      hit = { teamId: team.team.team_id, index };
    }
  }
  return hit;
}

/** Nombre de una fecha: «inicio» antes de jugar; en la acumulada, la fecha del torneo al que pertenece («Clausura, fecha 3»). */
export function roundLabel(tournament: OddsTournament, round: number): string {
  if (round === 0) return "inicio";
  if (tournament.tournament === "Acumulada" && tournament.split !== null) {
    return round <= tournament.split ? `Apertura, fecha ${round}` : `Clausura, fecha ${round - tournament.split}`;
  }
  return `fecha ${round}`;
}

/** La marca de un punto con partidos pendientes: «*» (la nota dice «* partido pendiente»). */
export function pendingMark(pending: number | undefined): string {
  return pending ? "*" : "";
}

/** Lo que dice el «*» con palabras: «1 partido pendiente», «2 partidos pendientes». */
export function pendingLabel(pending: number): string {
  return pending === 1 ? "1 partido pendiente" : `${pending} partidos pendientes`;
}

/** ¿Algún equipo de la pestaña tiene partidos pendientes en alguna fecha? Sin el campo (una API anterior) no hay nota. */
export function hasPending(tournament: OddsTournament): boolean {
  return tournament.teams.some((team) => (team.pending ?? []).some((value) => value > 0));
}

export interface NextFixture {
  fixture: OddsFixture;
  /** Fecha efectiva del partido en la numeración de la pestaña (en la acumulada, las del Clausura siguen a las del Apertura); `null` si no tiene número de fecha. */
  cut: number | null;
}

/**
 * El siguiente partido de un equipo tras el punto `round` de una pestaña: el primero, por fecha efectiva y luego por fecha y hora, cuya fecha efectiva es posterior (un aplazado
 * aparece en la jornada en que cuenta). Un partido sin número de fecha también puede serlo: va después de los que tienen número, por fecha. En la acumulada, las fechas del
 * Clausura siguen a las del Apertura. Sin `effective_round` (una API anterior) se usa el número de fecha. Sin partido posterior (o sin calendario en el bundle) no hay.
 */
export function nextFixture(schedule: TitleOddsData["schedule"], tournament: OddsTournament, teamId: number, round: number): NextFixture | null {
  const parts: [string, number][] = tournament.tournament === "Acumulada" ? [["Apertura", 0], ["Clausura", tournament.split ?? 0]] : [[tournament.tournament, 0]];
  const atLastPoint = tournament.rounds.length > 0 && round >= tournament.rounds[tournament.rounds.length - 1];
  let best: { fixture: OddsFixture; cut: number | null; key: number; time: number } | null = null;
  for (const [name, offset] of parts) {
    for (const fixture of schedule?.[name]?.[String(teamId)] ?? []) {
      const effective = fixture.effective_round !== undefined ? fixture.effective_round : fixture.round;
      const cut = effective === null ? null : effective + offset;
      if (cut !== null && cut <= round) continue;
      if (atLastPoint && fixture.goals_for !== null && fixture.goals_against !== null) continue; // en el último punto ya cuenta todo lo jugado, aunque su fecha efectiva (la jornada más cercana) aún no se juegue: no es «siguiente»
      const key = cut ?? Infinity;
      const time = fixture.date ? Date.parse(fixture.date) : Infinity;
      if (best === null || key < best.key || (key === best.key && time < best.time)) best = { fixture, cut, key, time };
    }
  }
  return best ? { fixture: best.fixture, cut: best.cut } : null;
}

/** Cómo va ese partido: el resultado si ya se jugó (visto desde el equipo, con «de oficio» si se adjudicó), «aplazado» o «anulado», o «por jugar». */
export function fixtureOutcome(fixture: OddsFixture): { text: string; result: "G" | "E" | "P" | null } {
  const result = gameResult(fixture);
  const label = pendingStatusLabel(fixture.calendar_status, fixture.status);
  if (result) return { text: `${result} ${fixture.goals_for}–${fixture.goals_against}${label === "de oficio" ? " · de oficio" : ""}`, result };
  return { text: label ?? "por jugar", result: null };
}
