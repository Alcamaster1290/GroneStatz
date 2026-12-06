/**
 * Geometría de la cancha en coordenadas Opta (100 × 100), verificadas con el código de Streamlit
 * (docs/recursos-dashboard/coordenadas-y-orientacion.md):
 * - Tiros: `x` es la distancia a la línea de fondo del arco que se ataca (0 = línea de gol), igual para local y visita; `y` de 0 a 100, centro 50.
 * - Heatmap y posiciones medias: `x` va en dirección de ataque (0 = arco propio, 100 = arco rival).
 * - `y` es la del tipo de cancha `opta` de mplsoccer, el que usa Streamlit y también SofaScore: en una cancha horizontal que ataca hacia la derecha, `y` = 0 está abajo
 *   (en la vertical de Streamlit, con el ataque hacia arriba, `y` = 0 queda a la derecha: `VerticalPitch(pitch_type="opta")` dibuja el eje con xlim (104, -4)).
 */

/** Medidas del dibujo de la cancha completa horizontal (el viewBox de los SVG de heatmap y posiciones). */
export const FULL_PITCH = { width: 525, height: 340 } as const;
export const OPTA = {
  spot: 11.5,
  box: { depth: 17, y0: 21.1, y1: 78.9 },
  six: { depth: 5.8, y0: 36.8, y1: 63.2 },
  goal: { y0: 44.2, y1: 55.8 },
} as const;

/** La media cancha ofensiva llega a x = 50. */
export const HALF = 50;

/** Un tiro sobre una media cancha con el arco arriba: `y` reparte el ancho y `x` la distancia al arco. */
export function shotToHalfPitch(x: number, y: number, width: number, height: number): { cx: number; cy: number } {
  const lateral = Math.min(Math.max(y, 0), 100) / 100;
  const depth = Math.min(Math.max(x, 0), HALF) / HALF;
  return { cx: lateral * width, cy: depth * height };
}

/** Celda de la cuadrícula del heatmap sobre la cancha completa, atacando hacia la derecha. La fila 0 (`y` de 0 a 100 / filas) queda abajo, como en la cancha `opta`. */
export function heatCell(ix: number, iy: number, cols: number, rows: number, width: number, height: number): { x: number; y: number; width: number; height: number } {
  const cellWidth = width / cols;
  const cellHeight = height / rows;
  return { x: ix * cellWidth, y: (rows - 1 - iy) * cellHeight, width: cellWidth, height: cellHeight };
}

/**
 * Posición media de un jugador sobre la cancha completa horizontal, con el local atacando hacia la derecha y la visita hacia la izquierda.
 * Es el dibujo de Streamlit (el local con los valores crudos, la visita con `100 − x` y `100 − y`) girado un cuarto de vuelta, sin espejo:
 * donde Streamlit pone el ataque hacia arriba, aquí va hacia la derecha.
 */
export function averagePositionToPitch(side: "home" | "away", x: number, y: number, width: number, height: number): { cx: number; cy: number } {
  const forward = side === "home" ? x : 100 - x; // distancia hacia la derecha, en unidades Opta
  const up = side === "home" ? y : 100 - y; // `y` = 0 abajo
  return { cx: (forward / 100) * width, cy: ((100 - up) / 100) * height };
}

/** Medialuna del área: el arco de 9,15 m alrededor del punto penal que queda fuera del área. `side` es el arco que defiende (izquierda o derecha del dibujo). */
export function penaltyArc(side: "left" | "right", width: number, height: number): string {
  const perMeter = width / 105;
  const radius = 9.15 * perMeter;
  const spot = (OPTA.spot / 100) * width;
  const edge = (OPTA.box.depth / 100) * width;
  const dy = Math.sqrt(Math.max(radius * radius - (edge - spot) ** 2, 0));
  const mid = height / 2;
  const f = (value: number) => Number(value.toFixed(2));
  return side === "left"
    ? `M ${f(edge)} ${f(mid - dy)} A ${f(radius)} ${f(radius)} 0 0 1 ${f(edge)} ${f(mid + dy)}`
    : `M ${f(width - edge)} ${f(mid - dy)} A ${f(radius)} ${f(radius)} 0 0 0 ${f(width - edge)} ${f(mid + dy)}`;
}

/** Envolvente convexa (cadena monótona) de unos puntos: el contorno de la «forma» de un equipo. Menos de tres puntos distintos no forman un polígono. */
export function convexHull(points: { x: number; y: number }[]): { x: number; y: number }[] {
  const sorted = [...points].sort((a, b) => a.x - b.x || a.y - b.y);
  if (sorted.length < 3) return sorted;
  const cross = (o: { x: number; y: number }, a: { x: number; y: number }, b: { x: number; y: number }) => (a.x - o.x) * (b.y - o.y) - (a.y - o.y) * (b.x - o.x);
  const build = (list: { x: number; y: number }[]) => {
    const chain: { x: number; y: number }[] = [];
    for (const point of list) {
      while (chain.length >= 2 && cross(chain[chain.length - 2], chain[chain.length - 1], point) <= 0) chain.pop();
      chain.push(point);
    }
    chain.pop();
    return chain;
  };
  return [...build(sorted), ...build([...sorted].reverse())];
}

/** Escala del heatmap: de transparente (sin toques) a amarillo y rojo (los más frecuentes). `t` va de 0 a 1. */
const HEAT_STOPS: { t: number; rgb: [number, number, number]; alpha: number }[] = [
  { t: 0, rgb: [42, 157, 143], alpha: 0 },
  { t: 0.25, rgb: [42, 157, 143], alpha: 0.45 },
  { t: 0.5, rgb: [244, 211, 94], alpha: 0.7 },
  { t: 0.75, rgb: [240, 138, 36], alpha: 0.85 },
  { t: 1, rgb: [229, 56, 59], alpha: 0.95 },
];

export function heatColor(t: number): { color: string; alpha: number } {
  const value = Math.min(Math.max(t, 0), 1);
  const upper = HEAT_STOPS.findIndex((stop) => stop.t >= value);
  const high = HEAT_STOPS[upper <= 0 ? 1 : upper];
  const low = HEAT_STOPS[upper <= 0 ? 0 : upper - 1];
  const span = high.t - low.t || 1;
  const k = (value - low.t) / span;
  const mix = (a: number, b: number) => Math.round(a + (b - a) * k);
  return { color: `rgb(${mix(low.rgb[0], high.rgb[0])}, ${mix(low.rgb[1], high.rgb[1])}, ${mix(low.rgb[2], high.rgb[2])})`, alpha: Number((low.alpha + (high.alpha - low.alpha) * k).toFixed(3)) };
}

/** Lo que se dice de un defensa cuyo promedio lo deja como el punto más adelantado de su equipo; nada si no está marcado. */
export function aheadOfRoleNote(player: { position: string | null; ahead_of_role: boolean }): string | null {
  return player.ahead_of_role ? "Defensa declarado que fue el punto más adelantado de su equipo: jugó de atacante como mínimo" : null;
}

/** Lo que se dice de un delantero declarado cuyo promedio queda por detrás de la línea de defensas; los datos no distinguen qué rol fue. */
export function behindDefenseNote(player: { behind_defense: boolean }): string | null {
  return player.behind_defense ? "Delantero declarado que jugó por detrás de su línea de defensas: falso 9, mediocentro ofensivo o posición declarada dudosa" : null;
}

export const THIRDS = ["Tercio defensivo", "Tercio medio", "Tercio ofensivo"] as const;
/** Carriles vistos desde el jugador que ataca hacia la derecha: `y` = 0 (abajo del dibujo) es su derecha. */
export const LANES = ["Carril derecho", "Carril central", "Carril izquierdo"] as const;

/** A cuál de las tres franjas pertenece un índice de la cuadrícula: se mira el centro de la celda, así los extremos quedan parejos. */
function bandOf(index: number, count: number): number {
  return Math.min(Math.floor(((index + 0.5) * 3) / count), 2);
}

/** Tercio (0 defensivo, 1 medio, 2 ofensivo) y carril (0 derecha, 1 centro, 2 izquierda) de una celda de la cuadrícula del heatmap. */
export function zoneOf(ix: number, iy: number, cols: number, rows: number): { third: number; lane: number } {
  return { third: bandOf(ix, cols), lane: bandOf(iy, rows) };
}

/** Celdas que abarca una franja (0, 1 o 2) en una cuadrícula de `count` celdas: de `start` incluida a `end` excluida. Es lo mismo que se cuenta en `zoneShares`. */
export function bandRange(band: number, count: number): { start: number; end: number } {
  const inside = Array.from({ length: count }, (_, index) => index).filter((index) => bandOf(index, count) === band);
  return inside.length > 0 ? { start: inside[0], end: inside[inside.length - 1] + 1 } : { start: 0, end: 0 };
}

/** Parte de los toques en cada tercio y en cada carril (suman 1 cada una; sin toques, todo en cero). */
export function zoneShares(cells: { ix: number; iy: number; n: number }[], cols: number, rows: number): { thirds: number[]; lanes: number[] } {
  const thirds = [0, 0, 0];
  const lanes = [0, 0, 0];
  let total = 0;
  for (const cell of cells) {
    const zone = zoneOf(cell.ix, cell.iy, cols, rows);
    thirds[zone.third] += cell.n;
    lanes[zone.lane] += cell.n;
    total += cell.n;
  }
  return total > 0 ? { thirds: thirds.map((value) => value / total), lanes: lanes.map((value) => value / total) } : { thirds, lanes };
}
