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

/** Recuadro del diagrama de red (unidades del SVG): el jugador al centro y los compañeros en una elipse; `rx` y `ry` dejan sitio a los rótulos a los lados. */
export const NETWORK_BOX = { width: 340, height: 300, rx: 88, ry: 108 };
export const LABEL_MAX_CHARS = 12;
export const LABEL_CHAR_WIDTH = 5.6; // ancho medio por carácter con la letra del diagrama (10 unidades), por exceso
const LABEL_GAP = 11;

export interface NetworkNode {
  x: number;
  y: number;
  /** Dónde se pone el rótulo y hacia dónde crece el texto: hacia afuera del centro. */
  lx: number;
  ly: number;
  anchor: "start" | "middle" | "end";
}

/**
 * Posiciones de `count` compañeros en una elipse alrededor del centro del recuadro: el primero arriba y el resto en sentido horario.
 * El rótulo queda hacia afuera (a la derecha en el lado derecho, a la izquierda en el izquierdo, encima o debajo en el eje vertical).
 */
export function networkLayout(count: number, box: { width: number; height: number; rx: number; ry: number } = NETWORK_BOX): NetworkNode[] {
  const cx = box.width / 2;
  const cy = box.height / 2;
  return Array.from({ length: count }, (_, index) => {
    const angle = -Math.PI / 2 + (2 * Math.PI * index) / count;
    const cos = Math.cos(angle);
    const sin = Math.sin(angle);
    const x = cx + box.rx * cos;
    const y = cy + box.ry * sin;
    if (cos > 0.25) return { x, y, lx: x + LABEL_GAP, ly: y + 3.5, anchor: "start" as const };
    if (cos < -0.25) return { x, y, lx: x - LABEL_GAP, ly: y + 3.5, anchor: "end" as const };
    return { x, y, lx: x, ly: sin < 0 ? y - 13 : y + 19, anchor: "middle" as const };
  });
}

/** Recorta un nombre a `max` caracteres con puntos suspensivos al final. */
export function clipName(name: string, max: number = LABEL_MAX_CHARS): string {
  return name.length <= max ? name : `${name.slice(0, max - 1).trimEnd()}…`;
}

/** Los compañeros que se dibujan en el diagrama: los `max` con más minutos juntos. */
export function networkMates<T extends { minutes_together: number }>(mates: T[], max = 12): T[] {
  return [...mates].sort((first, second) => second.minutes_together - first.minutes_together).slice(0, max);
}

/** Trazo de la conexión: solo «mejor» y «peor» llevan color de veredicto y línea continua; el resto va gris y a trazos, y un signo dentro del nodo no deja el significado solo al color. */
export function edgeStyle(verdict: SynergyVerdict): { color: string; dash: string | undefined; opacity: number; glyph: string } {
  if (verdict === "better") return { color: VERDICT_COLOR.better, dash: undefined, opacity: 1, glyph: "+" };
  if (verdict === "worse") return { color: VERDICT_COLOR.worse, dash: undefined, opacity: 1, glyph: "−" };
  return { color: VERDICT_COLOR[verdict], dash: "4 3", opacity: 0.85, glyph: "" };
}

/** Texto accesible de una conexión: nombre, veredicto, minutos y partidos juntos. */
export function connectionLabel(mate: Pick<Teammate, "name" | "verdict" | "minutes_together" | "n_with">): string {
  return `${mate.name}: ${VERDICT_LABEL[mate.verdict]}, ${number(mate.minutes_together)} minutos juntos, ${mate.n_with} ${mate.n_with === 1 ? "partido" : "partidos"}`;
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
