import { number, pct } from "@/lib/format";
import { first, type RawSearch } from "@/lib/players";
import { href, type Params } from "@/lib/query";
import type { SynergyVerdict, Teammate } from "@/lib/types";

/** Cancha de referencia vertical de «Con quién juega»: la misma de las posiciones, con el ataque hacia arriba. */
export const NET_PITCH = { width: 136, height: 210 };

export type Scope = "carrera" | "temporada";

/**
 * Dónde se dibuja una posición media (`x` 0 = arco propio, 100 = arco rival; `y` 0 = derecha del que ataca) en una cancha vertical con el ataque hacia arriba:
 * el arco rival queda arriba y la derecha del que ataca, a la derecha del dibujo (igual que `PositionPitch`).
 */
export function netPoint(pos: { x: number; y: number }, width = NET_PITCH.width, height = NET_PITCH.height): { cx: number; cy: number } {
  const clamp = (value: number) => Math.min(Math.max(value, 0), 100);
  return { cx: (1 - clamp(pos.y) / 100) * width, cy: (1 - clamp(pos.x) / 100) * height };
}

/** Grosor de la línea a un compañero según sus minutos juntos frente al que más tiene: de 1 a 5. */
export function edgeWidth(minutes: number, maxMinutes: number): number {
  if (maxMinutes <= 0) return 1;
  return 1 + 4 * Math.sqrt(Math.min(Math.max(minutes / maxMinutes, 0), 1));
}

export const VERDICT_LABEL: Record<SynergyVerdict, string> = {
  better: "Mejor juntos",
  worse: "Peor juntos",
  unclear: "Sin diferencia clara",
  none: "Sin partidos para comparar",
};

/** El color de una pareja: solo cuando el intervalo no cruza el cero; el resto, gris. */
export const VERDICT_COLOR: Record<SynergyVerdict, string> = { better: "var(--win)", worse: "var(--loss)", unclear: "var(--draw)", none: "var(--line)" };

const signed = (value: number, digits = 2): string => `${value > 0 ? "+" : value < 0 ? "−" : ""}${number(Math.abs(value), digits)}`;

/** «+0,41 puntos por partido sobre lo esperado (de −0,30 a +1,12)»; sin sinergia, por qué. */
export function synergyText(mate: Pick<Teammate, "synergy" | "synergy_low" | "synergy_high" | "n_with" | "n_one">): string {
  if (mate.synergy === null || mate.synergy_low === null || mate.synergy_high === null) {
    return mate.n_one === 0 ? "Casi nunca jugó uno sin el otro: no hay con qué comparar." : "Pocos partidos de uno solo para comparar.";
  }
  return `${signed(mate.synergy)} puntos por partido sobre lo esperado (de ${signed(mate.synergy_low)} a ${signed(mate.synergy_high)})`;
}

/** La frase de cautela que acompaña a toda sinergia. */
export const SYNERGY_CAUTION = "Es una asociación de resultados, no una causa: los dos suelen coincidir porque el entrenador los pone juntos, y lo que pasa cuando falta uno también depende de quién lo reemplaza. No mide pases (la fuente de datos no los trae).";

/** «Juntos 2,03 pts por partido · uno solo 3,00» o un guion si falta. */
export function pointsPair(mate: Pick<Teammate, "pts_with" | "pts_one">): string {
  const together = mate.pts_with === null ? "—" : number(mate.pts_with, 2);
  const alone = mate.pts_one === null ? "—" : number(mate.pts_one, 2);
  return `${together} / ${alone}`;
}

/** «33 m entre sí · 25 % de solapamiento» o lo que haya. */
export function zoneText(mate: Pick<Teammate, "distance_m" | "heat_overlap">): string {
  const parts = [];
  if (mate.distance_m !== null) parts.push(`${number(mate.distance_m, 0)} m entre sí`);
  if (mate.heat_overlap !== null) parts.push(`${pct(mate.heat_overlap, 0)} de solapamiento`);
  return parts.length > 0 ? parts.join(" · ") : "sin posición media";
}

/** La zona dicha con palabras: cerca y solapados comparten zona; lejos y con otro heatmap se reparten el campo. */
export function zoneVerdict(mate: Pick<Teammate, "distance_m" | "heat_overlap">): string | null {
  if (mate.distance_m === null || mate.heat_overlap === null) return null;
  if (mate.heat_overlap >= 0.6 && mate.distance_m <= 25) return "Ocupan la misma zona";
  if (mate.heat_overlap <= 0.3 || mate.distance_m >= 35) return "Se reparten el campo";
  return "Zonas cercanas";
}

/** Parámetros de la página del jugador que se conservan al elegir con quién compararse y el alcance de los compañeros. */
export interface CompanionView {
  scope: Scope;
  vs: number[] | null; // null = los parecidos sugeridos
  search: string;
  list: number[];
}

const MAX_VS = 5;
const EMPTY_VS = "-"; // «comparar con nadie»: un valor vacío se perdería en la URL

function ids(value: string | undefined): number[] {
  return [...new Set((value ?? "").split(",").map((token) => Number(token.trim())).filter((id) => Number.isInteger(id) && id > 0))];
}

/** `alcance`, `vs` (con quién comparar), `buscar` (el buscador) y `lista` (los de la lista corta que se ofrecen) de la URL; un valor inválido vuelve al valor por defecto. */
export function parseCompanions(search: RawSearch): CompanionView {
  const vs = first(search.vs);
  return {
    scope: first(search.alcance) === "temporada" ? "temporada" : "carrera",
    vs: vs === undefined ? null : ids(vs).slice(0, MAX_VS),
    search: (first(search.buscar) ?? "").trim().slice(0, 60),
    list: ids(first(search.lista)).slice(0, 50),
  };
}

export function companionParams(base: Params, view: CompanionView): Params {
  return {
    ...base,
    alcance: view.scope === "carrera" ? undefined : view.scope,
    vs: view.vs === null ? undefined : view.vs.length > 0 ? view.vs.join(",") : EMPTY_VS,
    buscar: view.search || undefined,
    lista: view.list.length > 0 ? view.list.join(",") : undefined,
  };
}

/** Enlace de la página con otra elección; deja la temporada y lo demás como está y baja a la sección de los parecidos. */
export function peersHref(path: string, season: number | null, view: CompanionView, anchor = "parecidos"): string {
  return `${href(path, companionParams({ season: season ?? undefined }, view))}#${anchor}`;
}

/** La elección con otro jugador agregado (hasta cinco) o quitado; parte de los sugeridos si todavía no se había elegido nada. */
export function toggledVs(current: number[] | null, suggested: number[], id: number): number[] {
  const base = current ?? suggested;
  return base.includes(id) ? base.filter((item) => item !== id) : [...base, id].slice(0, MAX_VS);
}
