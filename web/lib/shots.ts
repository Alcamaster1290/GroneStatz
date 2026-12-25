/** Lo que dice la fuente de cada tiro, traducido y agrupado para filtrar el mapa de tiros. */
export interface ShotFacts {
  is_goal: boolean;
  xg?: number | null;
  shot_type?: string | null;
  body_part?: string | null;
  situation?: string | null;
}

export type Dimension = "result" | "part" | "group";

export const DIMENSIONS: { dim: Dimension; title: string; order: string[]; label: Record<string, string> }[] = [
  {
    dim: "result",
    title: "Resultado",
    order: ["goal", "save", "post", "miss", "block", "unknown"],
    label: { goal: "Gol", save: "Atajado", post: "Palo", miss: "Fuera", block: "Bloqueado", unknown: "Sin dato" },
  },
  {
    dim: "part",
    title: "Cuerpo",
    order: ["right", "left", "head", "other", "unknown"],
    label: { right: "Pie derecho", left: "Pie izquierdo", head: "Cabeza", other: "Otra parte", unknown: "Sin dato" },
  },
  {
    dim: "group",
    title: "Origen",
    order: ["open", "set", "penalty", "unknown"],
    label: { open: "Juego abierto", set: "Pelota parada", penalty: "Penal", unknown: "Sin dato" },
  },
];

const RESULT: Record<string, string> = { save: "save", post: "post", miss: "miss", block: "block", goal: "goal" };
const PART: Record<string, string> = { "right-foot": "right", "left-foot": "left", head: "head", other: "other" };
const GROUP: Record<string, string> = {
  assisted: "open",
  regular: "open",
  "fast-break": "open",
  "set-piece": "set",
  "free-kick": "set",
  corner: "set",
  "throw-in-set-piece": "set",
  penalty: "penalty",
};

/** Cómo empezó la jugada, en palabras del hincha; el grupo («Juego abierto», «Pelota parada», «Penal») sale de aquí. */
const SITUATION: Record<string, string> = {
  assisted: "tras pase",
  regular: "jugada",
  "fast-break": "contraataque",
  "set-piece": "pelota parada",
  "free-kick": "tiro libre",
  corner: "córner",
  "throw-in-set-piece": "saque lateral",
  penalty: "penal",
};

/** El valor de un tiro en cada dimensión de filtro. Un gol manda sobre `shot_type` (la fuente ya lo marca como gol en los dos). */
export function shotKeys(shot: ShotFacts): Record<Dimension, string> {
  return {
    result: shot.is_goal ? "goal" : (RESULT[shot.shot_type ?? ""] ?? "unknown"),
    part: PART[shot.body_part ?? ""] ?? "unknown",
    group: GROUP[shot.situation ?? ""] ?? "unknown",
  };
}

export function situationLabel(situation: string | null | undefined): string | null {
  return situation ? (SITUATION[situation] ?? situation) : null;
}

/** Valores apagados por dimensión: un tiro se ve si ninguno de sus valores está apagado. */
export type Off = Record<Dimension, string[]>;

export const NOTHING_OFF: Off = { result: [], part: [], group: [] };

export function isShown(shot: ShotFacts, off: Off): boolean {
  const keys = shotKeys(shot);
  return (Object.keys(keys) as Dimension[]).every((dim) => !off[dim].includes(keys[dim]));
}

export function countBy(shots: ShotFacts[], dim: Dimension): Map<string, number> {
  const counts = new Map<string, number>();
  for (const shot of shots) {
    const key = shotKeys(shot)[dim];
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }
  return counts;
}

export function summarize(shots: ShotFacts[]): { count: number; goals: number; xg: number } {
  return { count: shots.length, goals: shots.filter((shot) => shot.is_goal).length, xg: shots.reduce((sum, shot) => sum + (shot.xg ?? 0), 0) };
}

/** Distancia aproximada al centro del arco, en metros: `x` es el % del largo de la cancha (105 m) y `y` el % del ancho (68 m). */
export function shotDistance(x: number, y: number): number {
  return Math.hypot(Math.max(x, 0) * 1.05, (y - 50) * 0.68);
}
