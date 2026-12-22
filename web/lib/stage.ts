/** Valor de `torneo` que pide «la última etapa del año»: las llaves si la temporada las tiene y, si no, el último torneo. */
export const LAST_STAGE = "ultima";

const EXPLICIT = ["Apertura", "Clausura"];

export interface StageOption {
  value: string;
  label: string;
}

/** Las opciones del filtro «Torneo»: los torneos de la temporada y, si tiene los dos, las llaves finales. No hay una «última etapa» aparte: abría lo mismo que las llaves (o que el último torneo) y se
 * repetía en la lista; ahora el filtro marca la etapa que se abrió de verdad y `LAST_STAGE` sigue valiendo solo en los enlaces que ya lo traen. */
export function stageOptions(tournaments: readonly string[], finalStage: StageOption | null): StageOption[] {
  return [...tournaments.map((name) => ({ value: name, label: name })), ...(finalStage ? [finalStage] : [])];
}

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
