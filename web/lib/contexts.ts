import { BAND_HINTS, BAND_NAMES } from "./labels";

/** «Puede perder 2», etc.: lo que significa cada banda de importancia (la misma leyenda de la tira de partidos). */
export function bandHint(name: string): string | null {
  const index = (BAND_NAMES as readonly string[]).indexOf(name);
  return index < 0 ? null : BAND_HINTS[index];
}

export const CONTEXT_CAUTION =
  "El contexto no se reparte al azar: los candidatos juegan más partidos decisivos y los equipos grandes se enfrentan a rivales de otro nivel. Para ver si una diferencia se sostiene, contrasta con el historial por temporada.";

/** Aviso de los partidos que no entran en ningún grupo por faltar el dato, o `null` si no falta ninguno. */
export function unknownNote(count: number, what: "nivel del rival" | "banda de importancia"): string | null {
  if (count <= 0) return null;
  return `${count} ${count === 1 ? "partido jugado no tiene" : "partidos jugados no tienen"} ${what} y no ${count === 1 ? "entra" : "entran"} en ningún grupo.`;
}
