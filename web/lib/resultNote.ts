/** El rótulo de la nota del resultado. Siempre «Motivo»: el aviso de arriba ya dice si el partido está anulado o se dio de oficio, y repetirlo no aporta. */
export const RESULT_NOTE_LABEL = "Motivo";

/**
 * La nota de un resultado administrativo (`result_note` de la API: «<motivo> Fuente: <fuente>.») con su rótulo, para la línea bajo el marcador.
 * `null` sin nota: la página queda como estaba, también con una API anterior que no la trae.
 */
export function resultNoteLine(note: string | null | undefined): { label: string; text: string } | null {
  const text = note?.trim();
  return text ? { label: RESULT_NOTE_LABEL, text } : null;
}
