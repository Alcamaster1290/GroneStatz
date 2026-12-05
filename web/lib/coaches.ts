import type { TeamCoach } from "./types";

const MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
const MIN_MATCHES = 3; // con menos partidos los promedios por entrenador son frágiles
const MAX_POINTS = 3;

function dayOf(iso: string): string | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
  return match ? `${Number(match[3])} ${MONTHS[Number(match[2]) - 1]}` : null;
}

/** El periodo en que dirigió, sin año (la tabla ya es de una temporada): «1 feb a 19 abr»; con un solo día, «2 may». */
export function periodText(coach: Pick<TeamCoach, "first_date" | "last_date">): string {
  const first = dayOf(coach.first_date ?? "");
  const last = dayOf(coach.last_date ?? "");
  if (!first || !last) return "—";
  return first === last ? first : `${first} a ${last}`;
}

export function isFragile(coach: Pick<TeamCoach, "matches">): boolean {
  return coach.matches < MIN_MATCHES;
}

/** Ancho de la barra de puntos por partido, de 0 a 100 %. */
export function barWidth(pointsPerMatch: number): number {
  if (!Number.isFinite(pointsPerMatch)) return 0;
  return Math.round(Math.min(Math.max(pointsPerMatch / MAX_POINTS, 0), 1) * 100);
}

/** Por fecha del primer partido (el orden en que se sucedieron) y, a igual fecha, por nombre; no modifica la lista de entrada. */
export function sortedCoaches(coaches: TeamCoach[]): TeamCoach[] {
  return [...coaches].sort((a, b) => a.first_date.localeCompare(b.first_date) || a.name.localeCompare(b.name, "es"));
}
