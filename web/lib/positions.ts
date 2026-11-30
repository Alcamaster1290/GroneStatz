import type { PositionCount, PositionGame } from "@/lib/types";

/** Cancha de referencia vertical, de 68 × 105 m a razón de 2 por metro: el arco rival arriba y el propio abajo. */
export const REF_PITCH = { width: 136, height: 210 };

/**
 * Dónde se dibuja cada posición estándar (fracciones del ancho y del alto). El que ataca va hacia arriba, así que su derecha queda a la derecha del dibujo:
 * el lateral derecho (LD) a la derecha y el izquierdo (LI) a la izquierda, igual que la cancha vertical de Streamlit (`y` = 0 a la derecha).
 */
export const SPOTS: Record<string, { fx: number; fy: number }> = {
  POR: { fx: 0.5, fy: 0.93 },
  LD: { fx: 0.85, fy: 0.76 },
  DFC: { fx: 0.5, fy: 0.8 },
  LI: { fx: 0.15, fy: 0.76 },
  MCD: { fx: 0.5, fy: 0.66 },
  MC: { fx: 0.5, fy: 0.52 },
  MCO: { fx: 0.5, fy: 0.38 },
  MD: { fx: 0.83, fy: 0.5 },
  MI: { fx: 0.17, fy: 0.5 },
  ED: { fx: 0.85, fy: 0.24 },
  EI: { fx: 0.15, fy: 0.24 },
  DC: { fx: 0.5, fy: 0.1 },
};

export const SPOT_ORDER = ["EI", "DC", "ED", "MI", "MCO", "MD", "MC", "MCD", "LI", "DFC", "LD", "POR"];

/** Radio de un punto según la parte de los partidos que jugó ahí: de 8 a 15, para que el principal destaque sin tapar al vecino. */
export function spotRadius(share: number): number {
  return 8 + 7 * Math.sqrt(Math.min(Math.max(share, 0), 1));
}

/** «30 partidos como DFC · 20 como LI»: lo más usado primero y, desde el segundo, solo el número y la posición. */
export function positionsSentence(items: Pick<PositionCount, "code" | "matches">[], limit = 3): string {
  return items
    .slice(0, limit)
    .map((item, index) => (index === 0 ? `${item.matches} ${item.matches === 1 ? "partido" : "partidos"} como ${item.code}` : `${item.matches} como ${item.code}`))
    .join(" · ");
}

/** G, E o P desde el punto de vista del jugador; sin marcador (aplazado, anulado), nada. */
export function gameResult(game: Pick<PositionGame, "goals_for" | "goals_against">): "G" | "E" | "P" | null {
  if (game.goals_for === null || game.goals_against === null) return null;
  return game.goals_for > game.goals_against ? "G" : game.goals_for < game.goals_against ? "P" : "E";
}

/** «Apertura · fecha 3» (o solo «Fecha 3» si el torneo no viene). */
export function gameRound(game: Pick<PositionGame, "tournament" | "round_number">): string | null {
  if (game.round_number === null) return game.tournament;
  return game.tournament ? `${game.tournament} · fecha ${game.round_number}` : `Fecha ${game.round_number}`;
}
