export type RankBand = "top" | "mid" | "low";

function valid(rank: number | null | undefined, pool: number | null | undefined): rank is number {
  return rank !== null && rank !== undefined && pool !== null && pool !== undefined && Number.isInteger(rank) && Number.isInteger(pool) && pool > 0 && rank >= 1 && rank <= pool;
}

/** «7 de 67»: el puesto del jugador entre los de su posición en la temporada (1 = el mejor). Sin dato válido, un guion. */
export function rankText(rank: number | null | undefined, pool: number | null | undefined): string {
  return valid(rank, pool) ? `${rank} de ${pool}` : "—";
}

/** El tercio del grupo en que está el puesto: arriba (los mejores), medio y abajo. Sin dato válido, `null`. */
export function rankBand(rank: number | null | undefined, pool: number | null | undefined): RankBand | null {
  if (!valid(rank, pool)) return null;
  const third = rank / (pool as number);
  return third <= 1 / 3 ? "top" : third <= 2 / 3 ? "mid" : "low";
}
