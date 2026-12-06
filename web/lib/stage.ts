/** Valor de `torneo` que pide «la última etapa del año»: las llaves si la temporada las tiene y, si no, el último torneo. */
export const LAST_STAGE = "ultima";

const EXPLICIT = ["Apertura", "Clausura"];

/** Si las llaves siguen siendo lo que se abre tras ver lo que dice la API: por omisión solo cuando ya están armadas (`ok`); mientras un torneo está en juego (`pending`) se abre el torneo y no una página vacía. Pedirlas con `torneo=Llaves` se respeta siempre. */
export function keepFinalStage(requested: string | undefined, status: "ok" | "pending" | "no_rule"): boolean {
  return requested === "Llaves" || status === "ok";
}

/** Qué abre el simulador: `finals` (las llaves) o `tournament` (un torneo corto). Un torneo explícito manda; sin él (o con un valor desconocido) se abre la última etapa. */
export function defaultStage(requested: string | undefined, hasFinalStage: boolean): "finals" | "tournament" {
  if (requested === "Llaves") return "finals";
  if (requested !== undefined && EXPLICIT.includes(requested)) return "tournament";
  return hasFinalStage ? "finals" : "tournament";
}
