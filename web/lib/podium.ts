/** El podio de una temporada terminada (campeón, segundo y tercero) con el criterio de cada puesto. Funciones puras: la página trae los datos de la API y aquí solo se arman.
 * Si algo no está decidido o no cuadra (sin campeón, temporada en curso, dos «Final», un ganador que contradice al campeón), `null`: no se muestra en vez de inventar un puesto. */
import { slug } from "./format"; // relativo: los tests de lib/ no dependen del alias `@/`
import { flattenMovements, type MovementsData } from "./movements";
import type { CompClub, CompGroup, CompSeasonView, SeriesGroup } from "./competitionTypes";
import type { FinalStageData, FinalTie, Team } from "./types";

export type PodiumLiga = "liga-1" | "liga-2" | "liga-3";
export type Place = 1 | 2 | 3;

export interface PodiumPlace {
  place: Place;
  /** `team_id` (Liga 1) o `club_key` (Liga 2 y 3). */
  id: string;
  clubName: string;
  /** Ruta de la API (`/assets/teams/<id>.<ext>`); la filial «B» ya llega con el escudo de su club principal. `null`: monograma. */
  crest: string | null;
  color: string | null;
  href: string | null;
  /** «Campeón», «Subcampeón», «Ascendido», «Tercero» o «Semifinalista». */
  label: string;
  /** Cómo llegó a ese puesto, en una línea. */
  detail: string | null;
  points: number | null;
  /** Sube de división (movimiento «ascenso» de esta misma edición). */
  promoted: boolean;
  /** Dos clubes comparten el puesto (no hubo partido por el tercero). */
  shared: boolean;
}

export interface Podium {
  liga: PodiumLiga;
  season: number;
  /** Cómo se definió el título, para el subtítulo. */
  criterion: string;
  /** De qué son los puntos («en la acumulada»); `null` si no se muestran. */
  pointsNote: string | null;
  facts: { term: string; detail: string }[];
  places: PodiumPlace[];
}

export const LIGA_NAME: Record<PodiumLiga, string> = { "liga-1": "Liga 1", "liga-2": "Liga 2", "liga-3": "Liga 3" };
/** A qué división sube el que asciende; Liga 1 no tiene a dónde. */
export const PROMOTES_TO: Record<PodiumLiga, string | null> = { "liga-1": null, "liga-2": "Liga 1", "liga-3": "Liga 2" };

/** Sin tildes, en minúsculas y sin espacios de sobra: «Final por el segundo ascenso» y « final  por el Segundo ascenso» son lo mismo. */
const fold = (text: string): string => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replace(/\s+/g, " ").trim();

// ---------- Liga 1 ----------

function liga1Place(team: Team, place: Place, label: string, detail: string | null, points: number | null, season: number): PodiumPlace {
  return {
    place, id: String(team.team_id), clubName: team.name, crest: team.crest, color: team.color,
    href: `/equipos/${slug(team.team_id, team.name)}?season=${season}`, label, detail, points, promoted: false, shared: false,
  };
}

function loserOf(tie: FinalTie | undefined): Team | null {
  if (!tie?.winner || !tie.a || !tie.b) return null;
  return tie.a.team_id === tie.winner.team_id ? tie.b : tie.a;
}

/**
 * Global de una llave, contado por equipo (en la vuelta cambia el local) y con el que pasa primero: «Alianza Lima 1–1 Universitario (global) · por penales (6–5)».
 * La tanda se cuenta a favor de cada equipo según quién era el local de ese partido. `null` si falta un equipo, un partido o un marcador.
 */
export function tieGlobal(tie: FinalTie): string | null {
  const { a, b } = tie;
  if (!a || !b || tie.legs.length === 0) return null;
  const side = { a: { team: a, goals: 0, pens: 0 }, b: { team: b, goals: 0, pens: 0 } };
  for (const leg of tie.legs) {
    if (!leg.score || !leg.home) return null;
    const aHome = leg.home.team_id === a.team_id;
    side.a.goals += aHome ? leg.score.home : leg.score.away;
    side.b.goals += aHome ? leg.score.away : leg.score.home;
  }
  const shootout = tie.reason === "penales" ? [...tie.legs].reverse().find((leg) => leg.pens && leg.home) : undefined;
  if (shootout?.pens && shootout.home) {
    const aHome = shootout.home.team_id === a.team_id;
    side.a.pens = aHome ? shootout.pens.home : shootout.pens.away;
    side.b.pens = aHome ? shootout.pens.away : shootout.pens.home;
  }
  const [first, second] = tie.winner?.team_id === b.team_id ? [side.b, side.a] : [side.a, side.b];
  const shootoutText = tie.reason === "penales" ? (shootout ? ` · por penales (${first.pens}–${second.pens})` : " · por penales") : "";
  return `${first.team.name} ${first.goals}–${second.goals} ${second.team.name}${tie.legs.length > 1 ? " (global)" : ""}${shootoutText}`;
}

/**
 * Podio de Liga 1 desde `/v1/seasons/{s}/final-stage`. Solo con la fase final completa y un campeón.
 * 2.º: quien perdió la final; si el campeón ganó los dos torneos, quien ganó la llave por el subcampeonato (o, sin llave, el 2.º de la acumulada).
 * 3.º: el mejor de la acumulada que no sea ni el 1.º ni el 2.º (o el perdedor de la llave por el subcampeonato), con ese criterio escrito en el rótulo: la API no da un tercero.
 */
export function podiumLiga1(data: FinalStageData | null | undefined): Podium | null {
  if (!data || data.status !== "ok" || data.state !== "complete" || !data.champion) return null;
  const { season, champion } = data;
  const points = new Map<number, number>();
  const rank = new Map<number, number>();
  for (const row of data.aggregate ?? []) {
    if (!row.team) continue;
    points.set(row.team.team_id, row.pts);
    rank.set(row.team.team_id, row.pos);
  }
  for (const row of data.qualified ?? []) {
    if (!row.team) continue;
    if (row.points !== null && !points.has(row.team.team_id)) points.set(row.team.team_id, row.points);
    if (row.rank !== null && !rank.has(row.team.team_id)) rank.set(row.team.team_id, row.rank);
  }
  const ptsOf = (team: Team) => points.get(team.team_id) ?? null;
  const rankText = (team: Team) => (rank.has(team.team_id) ? `${rank.get(team.team_id)}.º de la acumulada` : null);
  // el orden es el de la API (puntos y desempates oficiales): nunca se reordena por puntos aquí
  const table = [...(data.aggregate ?? [])].sort((x, y) => x.pos - y.pos).flatMap((row) => (row.team ? [row.team] : []));

  const facts: Podium["facts"] = [];
  let second: { team: Team; detail: string | null } | null = null;
  let third: { team: Team; detail: string | null } | null = null;
  let criterion: string;
  let championDetail: string;

  if (data.outcome === "playoffs") {
    const final = data.ties.find((tie) => tie.id === "final");
    if (!final?.winner || final.winner.team_id !== champion.team_id) return null;
    const loser = loserOf(final);
    if (loser) second = { team: loser, detail: "Perdió la final" };
    const global = tieGlobal(final);
    if (global) facts.push({ term: "Final", detail: global });
    criterion = final.legs.length > 1 ? "Lo decidió la final a ida y vuelta." : "Lo decidió la final.";
    championDetail = "Ganó la final";
  } else if (data.outcome === "same_winner") {
    criterion = "Ganó el Apertura y el Clausura: campeón sin jugar la final.";
    championDetail = "Ganó el Apertura y el Clausura";
    const decider = data.ties.find((tie) => tie.id === "fase2");
    if (decider) {
      if (!decider.winner || decider.winner.team_id === champion.team_id) return null; // llave sin decidir o que contradice al campeón
      second = { team: decider.winner, detail: "Ganó la llave por el subcampeonato" };
      const loser = loserOf(decider);
      if (loser) third = { team: loser, detail: "Perdió la llave por el subcampeonato" };
      const global = tieGlobal(decider);
      if (global) facts.push({ term: "Llave por el subcampeonato", detail: global });
    } else {
      const next = table.find((team) => team.team_id !== champion.team_id);
      if (next) second = { team: next, detail: rankText(next) };
    }
  } else {
    return null;
  }
  if (!third) {
    const taken = new Set([champion.team_id, second?.team.team_id]);
    const next = table.find((team) => !taken.has(team.team_id));
    if (next) third = { team: next, detail: rankText(next) };
  }

  const places = [liga1Place(champion, 1, "Campeón", championDetail, ptsOf(champion), season)];
  if (second) places.push(liga1Place(second.team, 2, "Subcampeón", second.detail, ptsOf(second.team), season));
  if (third) places.push(liga1Place(third.team, 3, "Tercero", third.detail, ptsOf(third.team), season));
  return { liga: "liga-1", season, criterion, pointsNote: "en la acumulada", facts, places };
}

// ---------- Liga 2 y Liga 3 ----------

const isSeries = (group: CompGroup): group is SeriesGroup => group.kind === "serie";
/**
 * Las fases cuya «Final» decide el título (Liga 2 y Liga 3 de 2025 y 2026). En el «reducido» de la Liga 2 de 2023 y 2024 la «Final» decide el otro ascenso y el campeón sale de la tabla:
 * tomarla por la del título daría un campeón falso. Lista cerrada a propósito: una fase con otro nombre no genera podio hasta que alguien revise qué decide su «Final».
 */
const TITLE_PHASES: readonly string[] = ["definiciones"];
const decided = (series: SeriesGroup | undefined): SeriesGroup | undefined => (series && series.complete && series.leader ? series : undefined);

/** El club de la serie que no pasó. */
function otherClub(series: SeriesGroup): CompClub | null {
  const key = series.leader?.key;
  return series.aggregate.map((row) => row.club).find((club) => club && club.key !== key) ?? series.clubs.find((club) => club && club.key !== key) ?? null;
}

/** «Universidad San Martín 4–2 ADA Jaén (global)»: el que pasa primero (la API da el global en otro orden) y, si la decidió la tanda, su definición. */
function seriesGlobal(series: SeriesGroup): string | null {
  if (series.aggregate.length !== 2) return null;
  const [one, two] = series.aggregate[1].club?.key === series.leader?.key ? [series.aggregate[1], series.aggregate[0]] : series.aggregate;
  if (!one.club || !two.club) return null;
  return `${one.club.name} ${one.goals}–${two.goals} ${two.club.name}${(series.legs ?? 1) > 1 ? " (global)" : ""}${series.definition ? ` · ${series.definition}` : ""}`;
}

/** Cómo se nombra la serie por el segundo puesto en una frase: «la final por el segundo ascenso» (2026, a partido único), «la serie por el segundo ascenso» (2025, ida y vuelta) o «el partido por…» si fue uno solo. */
function seriesPhrase(series: SeriesGroup): string {
  const name = series.name.trim().replace(/\s+/g, " ").toLowerCase();
  if (fold(series.name).startsWith("final")) return `la ${name}`;
  return (series.legs ?? 1) > 1 ? `la serie por el ${name}` : `el partido por el ${name}`;
}

/**
 * Podio de Liga 2 o Liga 3 desde la vista de la temporada y los movimientos. Necesita una sola serie «Final» completa y con ganador.
 * 2.º: el ganador de la serie por el segundo ascenso o el subcampeonato si existe («Ascendido» si sube); si no, el finalista.
 * 3.º: el perdedor de esa serie, el ganador del partido por el tercer puesto o, sin él, los dos semifinalistas eliminados (compartido).
 */
export function podiumCompetition(view: CompSeasonView | null | undefined, movements: MovementsData | null): Podium | null {
  if (!view) return null;
  const liga = view.liga;
  const series = view.phases.filter((phase) => TITLE_PHASES.includes(phase.phase)).flatMap((phase) => phase.groups.filter(isSeries));
  const named = (test: (name: string) => boolean) => series.filter((group) => test(fold(group.name)));
  const finals = named((name) => name === "final");
  if (finals.length !== 1) return null; // sin final o con dos (formato desconocido)
  const final = decided(finals[0]);
  if (!final) return null; // temporada en curso o definición no registrada

  const up = new Set(
    flattenMovements(movements)
      .filter((move) => move.tipo === "ascenso" && move.liga === liga && move.season === view.season && move.club_key)
      .map((move) => move.club_key as string),
  );
  const to = PROMOTES_TO[liga];
  const make = (club: CompClub, place: Place, label: string, detail: string | null, shared = false): PodiumPlace => ({
    place, id: club.key, clubName: club.name, crest: club.crest, color: club.color,
    href: `/${liga}/${view.season}/clubes/${encodeURIComponent(club.key)}`, label, detail, points: null, promoted: up.has(club.key), shared,
  });

  const champion = final.leader as CompClub; // `decided` garantiza el líder
  const used = new Set([champion.key]);
  const places: PodiumPlace[] = [make(champion, 1, "Campeón", "Ganó la final")];
  const facts: Podium["facts"] = [];
  const finalText = seriesGlobal(final);
  if (finalText) facts.push({ term: "Final", detail: finalText });

  const runnerUps = named((name) => /segundo ascenso|subcampeon/.test(name));
  if (runnerUps.length > 1) return null; // dos series por el segundo puesto: formato desconocido
  const runnerUp = decided(runnerUps[0]);
  if (runnerUps.length === 1 && !runnerUp) return null; // la serie por el segundo puesto sigue sin decidir: la temporada no ha terminado
  if (runnerUp) {
    const winner = runnerUp.leader as CompClub;
    if (used.has(winner.key)) return null; // el campeón no juega por el segundo puesto: datos contradictorios
    const phrase = seriesPhrase(runnerUp);
    const promoted = up.has(winner.key);
    places.push(make(winner, 2, promoted ? "Ascendido" : "Subcampeón", `Ganó ${phrase}${promoted && to ? `; sube a la ${to}` : ""}`));
    used.add(winner.key);
    const loser = otherClub(runnerUp);
    if (loser && !used.has(loser.key)) {
      places.push(make(loser, 3, "Tercero", `Perdió ${phrase}`));
      used.add(loser.key);
    }
    const text = seriesGlobal(runnerUp);
    if (text) facts.push({ term: runnerUp.name, detail: text });
  } else {
    const finalist = otherClub(final);
    if (finalist) {
      places.push(make(finalist, 2, "Subcampeón", "Perdió la final"));
      used.add(finalist.key);
    }
  }

  if (!places.some((item) => item.place === 3)) {
    const thirdMatches = named((name) => /tercer (puesto|lugar)/.test(name));
    const thirdMatch = thirdMatches.length === 1 ? decided(thirdMatches[0]) : undefined;
    if (thirdMatch) {
      places.push(make(thirdMatch.leader as CompClub, 3, "Tercero", "Ganó el partido por el tercer puesto"));
    } else if (thirdMatches.length === 0) {
      // sin partido por el tercer puesto: los dos semifinalistas eliminados lo comparten
      const semis = named((name) => name.startsWith("semifinal"));
      if (semis.length === 2 && semis.every((group) => decided(group))) {
        const losers = semis.map(otherClub).filter((club): club is CompClub => club !== null && !used.has(club.key));
        const shared = losers.length > 1;
        for (const club of losers) places.push(make(club, 3, shared ? "Semifinalista" : "Tercero", shared ? "Perdió la semifinal; no hubo partido por el tercer puesto" : "Perdió la semifinal", shared));
      }
    }
  }

  return { liga, season: view.season, criterion: criterionOf(final, runnerUp), pointsNote: null, facts, places };
}

/** La frase de cómo se definió el título: «Lo decidió la final a ida y vuelta; el segundo puesto, la final por el segundo ascenso.» */
function criterionOf(final: SeriesGroup, runnerUp?: SeriesGroup): string {
  const legs = final.legs === null ? "" : final.legs > 1 ? " a ida y vuelta" : " a partido único";
  return `Lo decidió la final${legs}${runnerUp ? `; el segundo puesto, ${seriesPhrase(runnerUp)}` : ""}.`;
}
