import type { LeagueRow } from "./types";

export type Kind = "count" | "goals" | "decimal" | "percent" | "signed";
export type Better = "max" | "min";

/** Lo que hace falta de una columna de la tabla de liga para escribir su cifra y decidir quién va mejor. */
export interface ColumnSpec {
  key: keyof LeagueRow & string;
  kind: Kind;
  /** Decimales cuando la columna es un promedio por partido y cuando es un total. */
  digits?: [number, number];
  /** Qué es mejor: el mayor o el menor valor; `null` si la columna no se compara (partidos jugados). */
  better: Better | null;
}

/** Decimales con los que `LeagueTable` escribe la cifra: el verde se decide con lo que se ve, no con el decimal oculto. */
export function shownDigits(column: ColumnSpec, values: string): number {
  if (column.kind === "percent") return 1; // 72,5 %
  if (column.kind === "signed" || column.kind === "count") return 0;
  const [average, total] = column.digits ?? [1, 0];
  return values === "promedio" || column.key === "possession" ? average : total; // la posesión siempre es un promedio
}

/**
 * Los clubes con la mejor y con la peor cifra de la columna, en la vista que se está mirando (promedio o total, con sus filtros).
 * Los empates al redondear a lo que se muestra marcan a todos los empatados; con menos de dos cifras, o todas iguales, no hay mejor ni peor.
 */
export function extremeTeams(rows: LeagueRow[], column: ColumnSpec, values: string): { best: Set<number>; worst: Set<number> } {
  const none = { best: new Set<number>(), worst: new Set<number>() };
  if (column.better === null) return none;
  const digits = shownDigits(column, values);
  const scale = column.kind === "percent" ? 100 : 1;
  const shown = rows.flatMap((row) => {
    const value = row[column.key] as number | null | undefined;
    return value === null || value === undefined || !Number.isFinite(value) ? [] : [{ id: row.team_id, value: Number((value * scale).toFixed(digits)) }];
  });
  if (shown.length < 2) return none;
  const numbers = shown.map((item) => item.value);
  const high = Math.max(...numbers);
  const low = Math.min(...numbers);
  if (high === low) return none;
  const [best, worst] = column.better === "max" ? [high, low] : [low, high];
  const at = (target: number) => new Set(shown.filter((item) => item.value === target).map((item) => item.id));
  return { best: at(best), worst: at(worst) };
}

export const bestTeams = (rows: LeagueRow[], column: ColumnSpec, values: string): Set<number> => extremeTeams(rows, column, values).best;
export const worstTeams = (rows: LeagueRow[], column: ColumnSpec, values: string): Set<number> => extremeTeams(rows, column, values).worst;

/** Las dos columnas que son totales en todas las vistas, aun en «promedio por partido»: puntos y diferencia de gol. */
const TOTALS_IN_EVERY_VIEW = ["pts", "dg"];

/**
 * Las filas con todo expresado por partido jugado, para decidir quién va mejor y quién peor: un club con menos partidos no es peor por haber jugado menos.
 * Parte de las filas del promedio por partido (los goles, las estadísticas y la efectividad ya lo son) y pasa los puntos y la diferencia de gol a por partido.
 */
export function perMatchRows(rows: LeagueRow[]): LeagueRow[] {
  return rows.map((row) => ({ ...row, pts: row.pj > 0 ? row.pts / row.pj : Number.NaN, dg: row.pj > 0 ? row.dg / row.pj : Number.NaN }));
}

/** La columna tal como se compara sobre `perMatchRows`: puntos y diferencia de gol por partido, con dos decimales; las demás, igual. */
export function rankingColumn(column: ColumnSpec): ColumnSpec {
  return TOTALS_IN_EVERY_VIEW.includes(column.key) ? { ...column, kind: "decimal", digits: [2, 2] } : column;
}
