import type { CompPlayerLine } from "@/lib/competitionTypes";
import { FULL_PITCH } from "@/lib/pitch";

/**
 * Alineación estimada de un club en Liga 2 y 3: la ficha no trae posición ni formación, así que la API deduce una posición aproximada de cada titular
 * por su lugar en la lista (de arquero a delanteros). Aquí solo se valida eso y se prepara el dibujo; no se calcula ni se muestra ninguna formación.
 */

export interface XiPlayer {
  /** `player_key` de la ficha: clave estable para el dibujo. */
  key: string;
  /** Lugar en la lista de la ficha (0 = primero). */
  seq: number;
  shirt: number | null;
  name: string;
  /** Posición estimada de 0 a 100, en las coordenadas de `average_x/average_y` de Liga 1 (la perspectiva del propio equipo). */
  x: number;
  y: number;
}

/** Un valor numérico finito dentro de la cancha (0 a 100); `undefined` y `null` (la API aún no lo trae, o el partido no se pudo estimar) no lo son. */
function inPitch(value: number | null | undefined): value is number {
  return typeof value === "number" && Number.isFinite(value) && value >= 0 && value <= 100;
}

/**
 * Los once titulares de un club con su posición estimada, en el orden de la ficha; `null` si no se puede dibujar con honestidad: no hay exactamente once titulares,
 * a alguno le falta la estimación o está fuera de 0 a 100, o el orden de la ficha no es válido (ausente, negativo, no entero o repetido).
 * Todo o nada: un once con huecos sugeriría una alineación que no se pudo deducir. Los suplentes no cuentan aunque la lista los traiga.
 */
export function estimatedXi(lineup: readonly CompPlayerLine[] | null | undefined): XiPlayer[] | null {
  const starters = (lineup ?? []).filter((player) => player.starter);
  if (starters.length !== 11) return null;
  const xi: XiPlayer[] = [];
  for (const player of starters) {
    const { seq, est_x: x, est_y: y } = player;
    if (typeof seq !== "number" || !Number.isInteger(seq) || seq < 0 || !inPitch(x) || !inPitch(y)) return null;
    xi.push({ key: player.player_key, seq, shirt: player.shirt, name: player.player.trim() || "Sin nombre", x, y });
  }
  if (new Set(xi.map((player) => player.seq)).size !== 11) return null;
  return xi.sort((a, b) => a.seq - b.seq);
}

/**
 * La alineación estimada de un partido, o `null` si no hay nada que mostrar: sin ficha (`has_sheet`) o sin estimación de ningún club (ni diez titulares ni una API anterior). Con ficha
 * y al menos un club estimable devuelve los dos lados, cada uno `null` si no se pudo estimar (se dibuja solo el otro). La página pinta la sección, y su enlace, solo si no es `null`.
 */
export function xiForMatch(match: { has_sheet: boolean; lineups: { home: readonly CompPlayerLine[]; away: readonly CompPlayerLine[] } }): { home: XiPlayer[] | null; away: XiPlayer[] | null } | null {
  if (!match.has_sheet) return null;
  const home = estimatedXi(match.lineups.home);
  const away = estimatedXi(match.lineups.away);
  return home === null && away === null ? null : { home, away };
}

/** Apellido para la etiqueta del dibujo: la última palabra del nombre (los nombres de una sola palabra quedan igual); vacío si el nombre lo está. */
export function surname(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  return parts.length > 0 ? parts[parts.length - 1] : "";
}

/** El apellido recortado con una elipsis a `max` caracteres, para que la etiqueta quepa junto al punto. El nombre completo sigue en la lista de texto. */
export function shortSurname(name: string, max = 11): string {
  const last = surname(name);
  return last.length <= max ? last : `${last.slice(0, max - 1).replace(/[-'’.]+$/, "")}…`;
}

/** Radio del punto de un jugador y tamaño de letra del apellido y del dorsal, en unidades del dibujo (525 × 340). A ~600 px de ancho (una cancha por club a 1280 px) miden 11,4 y 11,9 px. */
export const XI_DOT = 10;
export const LABEL_FONT = 10.5;
export const DORSAL_FONT = 11;

/** Aire alrededor de la cancha en el dibujo: un punto en la banda o en la línea de fondo (radio 10) no se corta. */
const XI_MARGIN = 14;
export const XI_VIEW = { x: -XI_MARGIN, y: -XI_MARGIN, width: FULL_PITCH.width + 2 * XI_MARGIN, height: FULL_PITCH.height + 2 * XI_MARGIN } as const;

/** Aire entre una etiqueta y cualquier punto, para que el apellido no quede pegado al borde del círculo. */
const CLEAR = 1.5;
/** Aire entre dos etiquetas, además del margen que ya lleva cada caja (`PAD` por lado): las cajas pueden tocarse y entre un texto y otro quedan unos 4 de dibujo. */
const GAP = 0;
/** Dos puntos a menos de esta distancia se disputan el sitio de sus etiquetas. */
const CROWD = 60;
/** Tope de pasos de la búsqueda de etiquetas: sobra para 11 puntos y acota el peor caso de una cancha con muchos más. */
const SEARCH_STEPS = 20000;

/** Distancia mínima entre los centros de dos puntos (los círculos se tocan a 20; dos de aire para que se vea el contorno) y cuánto se puede mover uno como máximo. */
export const MIN_APART = 2 * XI_DOT + 2;
export const MAX_SHIFT = 12;

/** Lleva `to` hasta `from` como mucho `MAX_SHIFT` y la deja dentro de la cancha (proyectar sobre un rectángulo nunca aleja del punto de origen, que ya está dentro). */
function limited(from: { cx: number; cy: number }, to: { cx: number; cy: number }, bounds: { width: number; height: number }): { cx: number; cy: number } {
  const shift = Math.hypot(to.cx - from.cx, to.cy - from.cy);
  const k = shift > MAX_SHIFT ? MAX_SHIFT / shift : 1;
  return { cx: Math.min(Math.max(from.cx + (to.cx - from.cx) * k, 0), bounds.width), cy: Math.min(Math.max(from.cy + (to.cy - from.cy) * k, 0), bounds.height) };
}

/**
 * Separa los puntos que se taparían (los lugares 5 a 10 de la tabla caen juntos en el centro, por ejemplo): los que están a menos de `MIN_APART` se alejan sobre la línea que los une,
 * cada uno la mitad, y los que coinciden exactos lo hacen a lo ancho de la cancha (el primero de la lista queda arriba). Ningún punto se mueve más de `MAX_SHIFT` (unos 2 m) ni sale de la cancha,
 * muy por debajo del error de una posición estimada; los que no se tocan quedan donde estaban. Determinista; no modifica la entrada.
 */
export function spreadDots<T extends { cx: number; cy: number }>(dots: readonly T[], bounds: { width: number; height: number }): T[] {
  const origin = dots.map(({ cx, cy }) => ({ cx, cy }));
  const now = origin.map((point) => ({ ...point }));
  for (let round = 0; round < 40; round += 1) {
    let moved = false;
    for (let i = 0; i < now.length; i += 1) {
      for (let j = i + 1; j < now.length; j += 1) {
        const dx = now[j].cx - now[i].cx;
        const dy = now[j].cy - now[i].cy;
        const distance = Math.hypot(dx, dy);
        if (distance >= MIN_APART - 1e-9) continue;
        const [ux, uy] = distance > 1e-9 ? [dx / distance, dy / distance] : [0, 1];
        const push = (MIN_APART - distance) / 2;
        now[i] = limited(origin[i], { cx: now[i].cx - ux * push, cy: now[i].cy - uy * push }, bounds);
        now[j] = limited(origin[j], { cx: now[j].cx + ux * push, cy: now[j].cy + uy * push }, bounds);
        moved = true;
      }
    }
    if (!moved) break;
  }
  return dots.map((dot, index) => (now[index].cx === origin[index].cx && now[index].cy === origin[index].cy ? dot : { ...dot, ...now[index] }));
}

export interface LabelDot {
  id: string;
  /** Centro del punto en el dibujo. */
  cx: number;
  cy: number;
  /** El apellido que se escribiría (ya recortado). */
  text: string;
}

/** Dónde va el apellido respecto del punto: debajo, encima, a un lado o en una esquina, cuando arriba y abajo hay otros puntos o se saldría de la cancha. */
export type LabelSpot = "below" | "above" | "right" | "left" | "belowRight" | "belowLeft" | "aboveRight" | "aboveLeft";

/** Lugares en el orden en que se prueban. Las esquinas son el último recurso: en un racimo de puntos son las que quedan libres. */
const SPOTS: readonly LabelSpot[] = ["below", "above", "right", "left", "belowRight", "belowLeft", "aboveRight", "aboveLeft"];

export interface LabelRect {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

/** Alto del texto sobre y bajo su línea base (mayúsculas con tilde; caída de la «g» y la «y») y margen para el halo a cada lado. */
const ASCENT = LABEL_FONT * 0.95;
const DESCENT = LABEL_FONT * 0.27;
const PAD = 2;
/** Cuánto se separa de cada eje la esquina más cercana de una etiqueta en diagonal, para que quede a la distancia justa del círculo (radio más aire, sobre √2). */
const CORNER = (XI_DOT + CLEAR) / Math.SQRT2 + 0.2;

/** Ancho que ocuparía el apellido con su margen: se estima por la cantidad de letras (0,6 em por letra), sin medir la tipografía. */
function labelWidth(text: string): number {
  return text.length * LABEL_FONT * 0.6 + 2 * PAD;
}

/** Dónde se escribe el apellido de un punto (`x`, línea base `y` y `anchor` del texto): `EstimatedXI` dibuja con esto y `labelBox` calcula su rectángulo con lo mismo. */
export function labelPlace(dot: Pick<LabelDot, "cx" | "cy">, spot: LabelSpot): { x: number; y: number; anchor: "start" | "middle" | "end" } {
  switch (spot) {
    case "below":
      return { x: dot.cx, y: dot.cy + XI_DOT + 2 + ASCENT, anchor: "middle" };
    case "above":
      return { x: dot.cx, y: dot.cy - XI_DOT - 1.5 - DESCENT, anchor: "middle" };
    case "right":
      return { x: dot.cx + XI_DOT + 5, y: dot.cy + (ASCENT - DESCENT) / 2, anchor: "start" };
    case "left":
      return { x: dot.cx - XI_DOT - 5, y: dot.cy + (ASCENT - DESCENT) / 2, anchor: "end" };
    case "belowRight":
      return { x: dot.cx + CORNER + PAD, y: dot.cy + CORNER + ASCENT, anchor: "start" };
    case "belowLeft":
      return { x: dot.cx - CORNER - PAD, y: dot.cy + CORNER + ASCENT, anchor: "end" };
    case "aboveRight":
      return { x: dot.cx + CORNER + PAD, y: dot.cy - CORNER - DESCENT, anchor: "start" };
    case "aboveLeft":
      return { x: dot.cx - CORNER - PAD, y: dot.cy - CORNER - DESCENT, anchor: "end" };
  }
}

/** El rectángulo que ocuparía el apellido de un punto en ese lugar (el texto más su margen para el halo). */
export function labelBox(dot: LabelDot, spot: LabelSpot): LabelRect {
  const { x, y, anchor } = labelPlace(dot, spot);
  const width = labelWidth(dot.text);
  const x0 = anchor === "middle" ? x - width / 2 : anchor === "start" ? x - PAD : x + PAD - width;
  return { x0, y0: y - ASCENT, x1: x0 + width, y1: y + DESCENT };
}

/** Distancia del centro de un punto al rectángulo más cercano (0 si el centro cae dentro). */
function distanceToRect(cx: number, cy: number, rect: LabelRect): number {
  return Math.hypot(cx - Math.min(Math.max(cx, rect.x0), rect.x1), cy - Math.min(Math.max(cy, rect.y0), rect.y1));
}

/**
 * Dónde cabe el apellido de cada punto: debajo, si no encima, si no a un lado, si no en una esquina y, si tampoco, en ningún lado (`null`; el apellido sigue en la lista de texto
 * y en el texto emergente del punto). Cabe si queda dentro de la cancha, a distancia de todos los puntos y sin pisar otra etiqueta. Esta función no mueve ningún punto: de separar
 * los que se taparían se encarga `spreadDots` antes (hasta `MAX_SHIFT`, unos 2 m, muy por debajo del error de la estimación), y aquí las etiquetas se acomodan a lo que quede. Se busca la asignación con más apellidos visibles (primero los puntos más rodeados, que tienen menos opciones, y cada
 * uno con sus lugares en orden de preferencia, así que sin apuros sale lo mismo que poniéndolos uno a uno); la búsqueda tiene tope de pasos y es determinista.
 */
export function placeLabels(dots: readonly LabelDot[], bounds: { width: number; height: number }): Record<string, LabelSpot | null> {
  // dónde puede ir cada apellido sin mirar a los demás apellidos: dentro de la cancha y lejos de todos los puntos
  const options = dots.map((dot) =>
    SPOTS.flatMap((spot) => {
      const box = labelBox(dot, spot);
      const inside = box.x0 >= 0 && box.y0 >= 0 && box.x1 <= bounds.width && box.y1 <= bounds.height;
      return inside && dots.every((other) => distanceToRect(other.cx, other.cy, box) >= XI_DOT + CLEAR) ? [{ spot, box }] : [];
    }),
  );
  const crowding = (dot: LabelDot) => dots.filter((other) => other !== dot && Math.hypot(other.cx - dot.cx, other.cy - dot.cy) < CROWD).length;
  const order = dots.map((dot, index) => ({ index, crowd: crowding(dot) })).sort((a, b) => b.crowd - a.crowd || a.index - b.index).map((item) => item.index);
  const apart = (a: LabelRect, b: LabelRect) => a.x1 + GAP <= b.x0 || b.x1 + GAP <= a.x0 || a.y1 + GAP <= b.y0 || b.y1 + GAP <= a.y0;

  const chosen: (LabelSpot | null)[] = dots.map(() => null);
  let best = [...chosen];
  let bestCount = -1;
  let budget = SEARCH_STEPS;
  const taken: LabelRect[] = [];
  const visit = (k: number, count: number): void => {
    if (budget <= 0 || bestCount === dots.length) return;
    budget -= 1;
    if (count + (order.length - k) <= bestCount) return; // aunque se coloquen todos los que faltan no mejora lo ya encontrado
    if (k === order.length) {
      best = [...chosen];
      bestCount = count;
      return;
    }
    const dot = order[k];
    for (const { spot, box } of options[dot]) {
      if (!taken.every((other) => apart(box, other))) continue;
      chosen[dot] = spot;
      taken.push(box);
      visit(k + 1, count + 1);
      taken.pop();
      chosen[dot] = null;
    }
    visit(k + 1, count); // y sin apellido, si no cupo en ninguno
  };
  visit(0, 0);
  return Object.fromEntries(dots.map((dot, index) => [dot.id, best[index]]));
}
