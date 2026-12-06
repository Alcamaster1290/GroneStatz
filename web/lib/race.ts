import type { PointsRaceData, RaceGame, RaceTeam } from "@/lib/types";

/** «Jornada 7 de 17»; en la acumulada, a qué torneo pertenece el partido: «Jornada 20 de 34 · Clausura, partido 3». */
export function frameLabel(frame: number, total: number, split: number | null, tournament: string): string {
  const base = `Jornada ${frame} de ${total}`;
  if (tournament !== "Acumulada" || split === null) return base;
  return frame <= split ? `${base} · Apertura, partido ${frame}` : `${base} · Clausura, partido ${frame - split}`;
}

/** Lo que dejó el partido: «+3», «+1» o «0»; con la sanción aplicada en ese partido, «+3 · sanción −3». Sin partido, nada. */
export function gainText(game: RaceGame | null | undefined): string {
  if (!game) return "";
  const gained = game.pts === 0 ? "0" : `+${game.pts}`;
  return game.adj !== 0 ? `${gained} · sanción ${game.adj < 0 ? "−" : "+"}${Math.abs(game.adj)}` : gained;
}

/** Cuántos puestos subió o bajó el equipo respecto de la jornada anterior. */
export function moveText(team: RaceTeam, frame: number): { text: string; kind: "up" | "down" | "same" } {
  if (frame <= 1) return { text: "", kind: "same" };
  const change = team.pos[frame - 2] - team.pos[frame - 1];
  if (change > 0) return { text: `▲${change}`, kind: "up" };
  if (change < 0) return { text: `▼${-change}`, kind: "down" };
  return { text: "", kind: "same" };
}

export function leaderAt(data: PointsRaceData, frame: number): RaceTeam | undefined {
  return data.teams.find((team) => team.pos[frame - 1] === 1);
}

/** Ancho de una barra como porcentaje del máximo de la escala. */
export function barWidth(points: number, max: number): number {
  if (max <= 0) return 0;
  return Math.max(0, Math.min(100, (points / max) * 100));
}

export function nextFrame(frame: number, total: number): { frame: number; done: boolean } {
  const next = Math.min(frame + 1, total);
  return { frame: next, done: next >= total };
}

/** Una frase con lo que le pasó al equipo en la jornada: el partido, los puntos, y dónde quedó. */
export function summarize(data: PointsRaceData, team: RaceTeam, frame: number): string {
  const game = team.games[frame - 1];
  const tail = `${team.points[frame - 1]} pts, puesto ${team.pos[frame - 1]}`;
  if (!game) return `${team.name} no jugó su partido ${frame}: sigue con ${tail}.`;
  const rival = data.teams.find((other) => other.team_id === game.o)?.name ?? "su rival";
  const verb = game.pts === 3 ? "ganó" : game.pts === 1 ? "empató" : "perdió";
  const preposition = verb === "ganó" ? "a" : verb === "empató" ? "con" : "ante";
  return `${team.name} ${verb} ${game.gf}–${game.gc} ${preposition} ${rival} ${game.h ? "de local" : "de visita"}: ${gainText(game)} → ${tail}.`;
}
