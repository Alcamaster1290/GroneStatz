import { pctText } from "./altitude";
import { BAND_NAMES } from "./labels";
import type { AltitudeSplit, TeamHistorySeason } from "./types";

export type HistoryBlock = "altitud" | "rival" | "importancia";

export interface HistoryCell {
  season: number;
  /** `null` cuando esa temporada no tuvo ese grupo (una banda de importancia sin partidos no se lista). */
  record: AltitudeSplit | null;
}

export interface HistoryRow {
  key: string;
  label: string;
  cells: HistoryCell[];
  /** Todas las temporadas sumadas: más partidos detrás de la cifra que cualquiera de ellas. */
  total: AltitudeSplit;
}

const ALTITUDE_LABELS: [keyof Pick<TeamHistorySeason["altitude"], "llano" | "altura">, string][] = [
  ["llano", "En el llano"],
  ["altura", "En la altura"],
];

/** Suma los récords de varias temporadas; el porcentaje de puntos sale de la suma, no del promedio de los porcentajes. */
export function pool(records: (AltitudeSplit | null)[]): AltitudeSplit {
  const present = records.filter((record): record is AltitudeSplit => record !== null);
  const sum = (pick: (record: AltitudeSplit) => number) => present.reduce((total, record) => total + pick(record), 0);
  const played = sum((record) => record.played);
  const points = sum((record) => record.points);
  return {
    played,
    wins: sum((record) => record.wins),
    draws: sum((record) => record.draws),
    losses: sum((record) => record.losses),
    points,
    pct: played > 0 ? points / (3 * played) : null,
    goals_for: sum((record) => record.goals_for),
    goals_against: sum((record) => record.goals_against),
  };
}

/** El texto de una celda: el porcentaje de puntos y los partidos detrás; un guion si no hubo partidos. */
export function cellText(record: AltitudeSplit | null): { main: string; sub: string } {
  if (record === null || record.played === 0) return { main: "—", sub: "" };
  return { main: pctText(record.pct), sub: `${record.played} PJ` };
}

function row(key: string, label: string, seasons: TeamHistorySeason[], pick: (season: TeamHistorySeason) => AltitudeSplit | null): HistoryRow {
  const cells = seasons.map((item) => ({ season: item.season, record: pick(item) }));
  return { key, label, cells, total: pool(cells.map((cell) => cell.record)) };
}

/** Las filas de un bloque del historial (altitud, nivel del rival o importancia): un grupo por fila, una celda por temporada y el total. */
export function historyRows(block: HistoryBlock, seasons: TeamHistorySeason[]): HistoryRow[] {
  if (block === "altitud") return ALTITUDE_LABELS.map(([key, label]) => row(key, label, seasons, (item) => item.altitude[key]));
  const listed = (item: TeamHistorySeason) => (block === "rival" ? item.rival_level : item.importance);
  const keys: string[] = [];
  for (const item of seasons) for (const group of listed(item)) if (!keys.includes(group.key)) keys.push(group.key);
  if (block === "importancia") keys.sort((a, b) => (BAND_NAMES as readonly string[]).indexOf(a) - (BAND_NAMES as readonly string[]).indexOf(b));
  return keys.map((key) => row(key, key, seasons, (item) => listed(item).find((group) => group.key === key) ?? null));
}
