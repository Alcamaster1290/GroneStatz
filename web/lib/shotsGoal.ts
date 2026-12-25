/**
 * Dónde fue el tiro en la portería. Geometría y textos puros, sin React.
 *
 * Los datos (`goal_mouth_y`, `goal_mouth_z`) conservan la escala de la fuente, la misma que usa el dashboard de Streamlit:
 * `y` de 0 a 100 con el centro en 50, postes en 45,4 y 54,6 (la mayor `y` queda a la izquierda vista de frente, como en las
 * etiquetas `left` de la fuente); `z` es la altura, con el travesaño en 35,5. Las dos escalas no son iguales: se pasan a metros
 * con el ancho (7,32 m) y la altura (2,44 m) reglamentarios para dibujar el arco a escala real.
 */

export const GOAL = { y0: 45.4, y1: 54.6, top: 35.5, widthM: 7.32, heightM: 2.44 };

/** Metros por unidad de la fuente en cada eje. */
export const M_PER_Y = GOAL.widthM / (GOAL.y1 - GOAL.y0);
export const M_PER_Z = GOAL.heightM / GOAL.top;

/** Recuadro que se dibuja alrededor del arco, en unidades de la fuente; lo que cae fuera no se dibuja y se cuenta aparte. */
const VIEW = { y0: 38, y1: 62, zTop: 45 };
export const GOAL_VIEW = {
  ...VIEW,
  halfWidthM: ((VIEW.y1 - VIEW.y0) / 2) * M_PER_Y,
  heightM: VIEW.zTop * M_PER_Z,
};

export interface GoalPoint {
  /** Metros desde el centro del arco; positivo = a la derecha de quien mira el arco de frente. */
  h: number;
  /** Metros sobre el piso. */
  v: number;
  /** Dentro del marco (entre postes y bajo el travesaño). Un tiro al palo suele quedar justo en el borde o apenas fuera. */
  inside: boolean;
}

function finite(value: number | null | undefined): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

export function isInsideGoal(y: number, z: number): boolean {
  return y >= GOAL.y0 && y <= GOAL.y1 && z >= 0 && z <= GOAL.top;
}

/** Punto del tiro en metros sobre el arco visto de frente, o `null` si falta el dato o cae fuera del recuadro. */
export function goalPoint(y: number | null | undefined, z: number | null | undefined): GoalPoint | null {
  if (!finite(y) || !finite(z)) return null;
  if (y < VIEW.y0 || y > VIEW.y1 || z < 0 || z > VIEW.zTop) return null;
  return { h: (50 - y) * M_PER_Y, v: z * M_PER_Z, inside: isInsideGoal(y, z) };
}

const ZONES: Record<string, string> = {
  "low-left": "Abajo a la izquierda",
  "low-centre": "Abajo al centro",
  "low-right": "Abajo a la derecha",
  "high-left": "Arriba a la izquierda",
  "high-centre": "Arriba al centro",
  "high-right": "Arriba a la derecha",
  left: "Desviado por la izquierda",
  right: "Desviado por la derecha",
  high: "Por encima del travesaño",
  "close-left": "Rozando el poste izquierdo",
  "close-right": "Rozando el poste derecho",
  "close-high": "Rozando el travesaño",
  "close-high-left": "Rozando el ángulo izquierdo",
  "close-high-right": "Rozando el ángulo derecho",
  blocked: "Bloqueado",
};

/** Zona de texto de la fuente en castellano; una zona desconocida se muestra tal cual, nunca se inventa. */
export function goalZoneLabel(zone: string | null | undefined): string | null {
  if (!zone) return null;
  return ZONES[zone] ?? zone;
}

const BLOCKED = new Set(["block", "blocked-off-line"]);

/** Descripción de dónde fue el tiro: por geometría si hay coordenada, si no por la zona de texto. `null` si no hay nada que decir. */
export function goalPlacementLabel(y: number | null | undefined, z: number | null | undefined, shotType?: string | null, zone?: string | null): string | null {
  if (shotType && BLOCKED.has(shotType)) return "Bloqueado";
  if (finite(y) && finite(z)) {
    if (shotType === "post") return "Palo o travesaño";
    if (isInsideGoal(y, z)) {
      const vertical = z <= GOAL.top / 2 ? "Abajo" : "Arriba";
      const third = (GOAL.y1 - GOAL.y0) / 3;
      const horizontal = y > GOAL.y1 - third ? "a la izquierda" : y < GOAL.y0 + third ? "a la derecha" : "al centro";
      return `${vertical} ${horizontal}`;
    }
    const side = y > GOAL.y1 ? "por la izquierda" : y < GOAL.y0 ? "por la derecha" : null;
    const over = z > GOAL.top;
    if (over && side) return `Por encima y ${side}`;
    if (over) return "Por encima del travesaño";
    return `Desviado ${side}`;
  }
  return goalZoneLabel(zone);
}

export interface GoalMouthFacts {
  shot_type?: string | null;
  goal_mouth_y?: number | null;
  goal_mouth_z?: number | null;
  goal_mouth_zone?: string | null;
}

export interface GoalMouthCounts {
  total: number;
  drawn: number;
  blocked: number;
  noData: number;
  outOfView: number;
}

/** Cuántos tiros se dibujan en el arco y por qué no se dibujan los demás. */
export function countGoalMouth(shots: GoalMouthFacts[]): GoalMouthCounts {
  const counts: GoalMouthCounts = { total: shots.length, drawn: 0, blocked: 0, noData: 0, outOfView: 0 };
  for (const shot of shots) {
    if (goalPoint(shot.goal_mouth_y, shot.goal_mouth_z)) counts.drawn += 1;
    else if ((shot.shot_type && BLOCKED.has(shot.shot_type)) || shot.goal_mouth_zone === "blocked") counts.blocked += 1;
    else if (finite(shot.goal_mouth_y) && finite(shot.goal_mouth_z)) counts.outOfView += 1;
    else counts.noData += 1;
  }
  return counts;
}

/** Nota bajo el arco; `null` si todos los tiros se dibujan. */
export function goalMouthNote(counts: GoalMouthCounts): string | null {
  const parts: string[] = [];
  const missing = counts.blocked + counts.noData;
  if (missing > 0) parts.push(`${missing} ${missing === 1 ? "tiro sin ubicación en la portería: bloqueado o sin dato" : "tiros sin ubicación en la portería: bloqueados o sin dato"}.`);
  if (counts.outOfView > 0) parts.push(counts.outOfView === 1 ? "1 tiro pasó lejos del arco, fuera del recuadro." : `${counts.outOfView} tiros pasaron lejos del arco, fuera del recuadro.`);
  return parts.length > 0 ? parts.join(" ") : null;
}
