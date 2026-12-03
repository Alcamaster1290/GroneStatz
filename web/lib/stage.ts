/** Valor de `torneo` que pide «la última etapa del año»: las llaves si la temporada las tiene y, si no, el último torneo. */
export const LAST_STAGE = "ultima";

const EXPLICIT = ["Apertura", "Clausura"];

/** Qué abre el simulador: `finals` (las llaves) o `tournament` (un torneo corto). Un torneo explícito manda; sin él (o con un valor desconocido) se abre la última etapa. */
export function defaultStage(requested: string | undefined, hasFinalStage: boolean): "finals" | "tournament" {
  if (requested === "Llaves") return "finals";
  if (requested !== undefined && EXPLICIT.includes(requested)) return "tournament";
  return hasFinalStage ? "finals" : "tournament";
}
