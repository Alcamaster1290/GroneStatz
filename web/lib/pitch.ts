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
