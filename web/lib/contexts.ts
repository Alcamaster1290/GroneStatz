import { BAND_HINTS, BAND_NAMES } from "./labels";

/** Con menos partidos que esto en un grupo, la cifra se atenúa y se marca: dos victorias no son una tendencia. */
export const SMALL_CONTEXT = 5;

/** «Puede perder 2», etc.: lo que significa cada banda de importancia (la misma leyenda de la tira de partidos). */
export function bandHint(name: string): string | null {
  const index = (BAND_NAMES as readonly string[]).indexOf(name);
  return index < 0 ? null : BAND_HINTS[index];
}

export const isSmall = (played: number): boolean => played > 0 && played < SMALL_CONTEXT;

export const CONTEXT_CAUTION =
  "Son pocos partidos por grupo y el contexto no se reparte al azar: los candidatos juegan más partidos decisivos y los equipos grandes se enfrentan a rivales de otro nivel. Mira cuántos partidos hay detrás de cada cifra antes de comparar.";

/** Aviso de los partidos que no entran en ningún grupo por faltar el dato, o `null` si no falta ninguno. */
export function unknownNote(count: number, what: "nivel del rival" | "banda de importancia"): string | null {
  if (count <= 0) return null;
  return `${count} ${count === 1 ? "partido jugado no tiene" : "partidos jugados no tienen"} ${what} y no ${count === 1 ? "entra" : "entran"} en ningún grupo.`;
}
