import { overrideView, type ResultOverride } from "./resultOverride"; // relativo: los tests de lib/ no dependen del alias `@/`

/** El pie que explica el «*» de una lista de partidos: ahí se ve el resultado jugado, y la tabla de posiciones sigue con el oficial. Va una sola vez bajo la lista. */
export const ADMIN_FOOTNOTE = "(*) El resultado cambió administrativamente: aquí se muestra el que se jugó; en la tabla cuenta el oficial.";

/** Lo que dice la tarjeta de un resumen (G·E·P, goles) cuando alguna fila de la lista cambió en mesa: las filas muestran lo jugado pero la tarjeta cuenta el oficial. */
export const ADMIN_SUMMARY_HINT = "cuenta el resultado oficial";

/** Lo que lee un lector de pantalla en lugar del «*» (que se oculta). */
export const ADMIN_SPOKEN = "resultado cambiado administrativamente";

/**
 * Si alguna fila de la lista lleva un resultado cambiado en mesa y por eso necesita el «*» y el pie. Lo decide `overrideView`, igual que la ficha del partido: un cambio malformado
 * o con los dos marcadores iguales no cuenta (no hay nada que marcar), y una API anterior, sin `result_override`, deja la lista como estaba.
 */
export function hasAdminResult(rows: readonly { result_override?: ResultOverride | null }[]): boolean {
  return rows.some((row) => overrideView(row.result_override) !== null);
}

/**
 * El tooltip del «*»: el marcador oficial con su rótulo. Por defecto local primero, como el partido; en la fila de un club (página del club, tira del equipo) el marcador visible va club primero,
 * así que `side = "away"` (el club jugó de visita) lo da en ese orden y el tooltip no contradice lo que se ve. `null` si no hay un cambio válido y entonces no se pinta el «*».
 */
export function adminMarkTitle(override: ResultOverride | null | undefined, side: "home" | "away" = "home"): string | null {
  const view = overrideView(override);
  if (!view || !override) return null;
  const score = side === "away" ? `${override.official.away} – ${override.official.home}` : view.official;
  return `${view.label} ${score}`;
}

type Outcome = "G" | "E" | "P";

export interface OutcomeRow {
  is_home: boolean;
  goals_for: number | null;
  goals_against: number | null;
  result: Outcome | null;
  result_override?: ResultOverride | null;
}

/**
 * El resultado de una fila de la tira del equipo para los AGREGADOS (G·E·P, goles, puntos): el oficial, que es el que cuenta la tabla. La fila muestra lo jugado, así que si lleva un cambio
 * válido el oficial se orienta desde el club (`is_home`) y el G/E/P sale de comparar sus goles; sin cambio (o con uno inválido) devuelve la fila tal cual.
 */
export function officialOutcome(row: OutcomeRow): { goalsFor: number | null; goalsAgainst: number | null; result: Outcome | null } {
  const view = overrideView(row.result_override);
  if (!view || !row.result_override) return { goalsFor: row.goals_for, goalsAgainst: row.goals_against, result: row.result };
  const { home, away } = row.result_override.official;
  const goalsFor = row.is_home ? home : away;
  const goalsAgainst = row.is_home ? away : home;
  return { goalsFor, goalsAgainst, result: goalsFor > goalsAgainst ? "G" : goalsFor < goalsAgainst ? "P" : "E" };
}

/**
 * El `aria-label` de un enlace de marcador, con que el resultado cambió al final. Un `aria-label` tapa el texto de dentro del enlace, así que el «sr-only» del «*» no se leería ahí
 * (igual que la tanda de penales en `labelWithPens`). Sin cambio válido, la etiqueta queda como estaba.
 */
export function labelWithAdmin(label: string, override: ResultOverride | null | undefined): string {
  return overrideView(override) ? `${label}, ${ADMIN_SPOKEN}` : label;
}
