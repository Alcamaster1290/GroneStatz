import { first } from "@/lib/players";
import type { AltitudeClub, AltitudeCuts, AltitudeMatch } from "@/lib/types";

export type AltitudeFilter = "todas" | "llano" | "altura";

export const ALTITUDES: [AltitudeFilter, string][] = [
  ["todas", "Todas"],
  ["llano", "Llano"],
  ["altura", "Altura"],
];

/** Lo que significa cada opción; los cortes son los de la API (`gronestats/analysis/altitude.py`). */
export const ALTITUDE_HINT = "Según la altitud del estadio donde se jugó: llano es menos de 1.500 m y altura, 2.000 m o más.";

/** El filtro de altura de la URL (`altura=`). Un valor inválido vuelve a «todas». */
export function parseAltitude(value: string | string[] | undefined): AltitudeFilter {
  const wanted = first(value);
  return ALTITUDES.some(([key]) => key === wanted) ? (wanted as AltitudeFilter) : "todas";
}

/** Valor para la URL: el por defecto («todas») se omite para que las rutas queden limpias. */
export const altitudeParam = (value: string): string | undefined => (value === "todas" ? undefined : value);

/** Porcentaje entero con las mitades hacia arriba (12,5 → 13), igual que la API; el épsilon evita que 14,4999… por coma flotante baje. */
export const roundPct = (value: number): number => Math.floor(value * 100 + 0.5 + 1e-9);

export const pctText = (value: number | null | undefined): string => (value === null || value === undefined || Number.isNaN(value) ? "—" : `${roundPct(value)} %`);

/** El efecto altura en puntos porcentuales: positivo si el club saca menos puntos allí que en su sede. */
export function effectText(effect: number | null | undefined): string {
  if (effect === null || effect === undefined || Number.isNaN(effect)) return "—";
  const points = Math.round(Math.abs(effect) * 100);
  return points === 0 ? "0 pp" : `${effect > 0 ? "+" : "−"}${points} pp`;
}

export const recordText = (club: Pick<AltitudeClub, "wins" | "draws" | "losses">): string => `${club.wins}G-${club.draws}E-${club.losses}D`;

/** Llano, altura o media (entre los cortes) según los cortes que informa la API; `null` sin altitud. */
export function bandOf(meters: number | null | undefined, cuts: AltitudeCuts): "llano" | "altura" | "media" | null {
  if (meters === null || meters === undefined || Number.isNaN(meters)) return null;
  return meters < cuts.llano_max_m ? "llano" : meters >= cuts.altura_min_m ? "altura" : "media";
}

/** El partido figura de local pero se jugó en una sede de otro tipo que la habitual del club (sede cedida o fixture con el local cambiado: la fuente no lo aclara). */
export function playedAwayFromHome(match: Pick<AltitudeMatch, "home" | "altitude_m">, club: Pick<AltitudeClub, "base_altitude_m">, cuts: AltitudeCuts): boolean {
  return match.home && bandOf(match.altitude_m, cuts) !== bandOf(club.base_altitude_m, cuts);
}

export const ALTITUDE_CAUTION = "Son pocos partidos por club: una diferencia de unos puntos porcentuales puede ser azar, así que mira cuántos partidos hay detrás de cada cifra antes de comparar.";
