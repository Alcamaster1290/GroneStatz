/** Hasta cuántos jugadores pueden compartir un extremo para que se marque: si lo comparten más, no es «el mejor» ni «el peor» de nadie en particular. */
export const MAX_TIED = 2;

export interface Extremes {
  best: number[];
  worst: number[];
}

/**
 * Los índices del mejor y del peor valor de una columna. `better` dice si más es mejor («high», como los goles) o menos («low», como las tarjetas).
 * Los datos que faltan (`null`) no cuentan. Sin variación (todos igual) no hay mejor ni peor, y un extremo que comparten más de `MAX_TIED` jugadores no se marca:
 * diez jugadores sin goles no son «los peores goleadores».
 */
export function extremes(values: (number | null)[], better: "high" | "low", maxTied: number = MAX_TIED): Extremes {
  const known = values.map((value, index) => ({ value, index })).filter((item): item is { value: number; index: number } => item.value !== null);
  if (known.length === 0) return { best: [], worst: [] };
  const high = Math.max(...known.map((item) => item.value));
  const low = Math.min(...known.map((item) => item.value));
  if (high === low) return { best: [], worst: [] };
  const holders = (target: number) => known.filter((item) => item.value === target).map((item) => item.index);
  const top = holders(high);
  const bottom = holders(low);
  const best = better === "high" ? top : bottom;
  const worst = better === "high" ? bottom : top;
  return { best: best.length <= maxTied ? best : [], worst: worst.length <= maxTied ? worst : [] };
}
