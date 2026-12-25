import { pct } from "./format";
import type { TeamKeeper } from "./types";

/** Por debajo de cualquiera de estos umbrales el % de paradas cambia mucho con un solo tiro. */

/** «recibidos · parados · convertidos» («7 · 0 · 6»); «sin penales» si no recibió ninguno o no se sabe. Una parte desconocida va con guion, nunca con un 0 inventado. */
export function penaltyText(keeper: TeamKeeper): string {
  if (!keeper.pens_faced) return "sin penales";
  const part = (n: number | null) => (n === null ? "—" : String(n));
  return `${keeper.pens_faced} · ${part(keeper.pens_saved)} · ${part(keeper.pens_scored)}`;
}

export function displayName(keeper: TeamKeeper): string {
  return keeper.name?.trim() || `Jugador ${keeper.player_id}`;
}

/** % de paradas a partir de la fracción 0-1 de la API; «s/d» sin dato. */
export function savePctText(value: number | null | undefined): string {
  return value === null || value === undefined || Number.isNaN(value) ? "s/d" : pct(value);
}

/** «+N sin atribuir» por los partidos que jugó pero no entran en el cálculo; null si no hay. */
export function excludedText(keeper: TeamKeeper): string | null {
  return keeper.excluded_matches > 0 ? `+${keeper.excluded_matches} sin atribuir` : null;
}

/** Por minutos, de más a menos; en empate se respeta el orden de llegada (sort es estable). No muta la entrada. */
export function sortKeepers(keepers: TeamKeeper[]): TeamKeeper[] {
  return [...keepers].sort((a, b) => b.minutes - a.minutes);
}
