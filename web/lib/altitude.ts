import { first } from "@/lib/players";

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
