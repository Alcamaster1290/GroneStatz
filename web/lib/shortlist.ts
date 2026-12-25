import { MAX_SHORTLIST } from "@/lib/players";

/** Ids de jugador desde JSON (`[3, 9]`) o desde texto separado por comas (`3,9`); lo que no es un id entero positivo y los repetidos se descartan. */
export function parseIds(raw: string | null | undefined): number[] {
  if (!raw) return [];
  let items: unknown[];
  try {
    const parsed: unknown = JSON.parse(raw);
    items = Array.isArray(parsed) ? parsed : [parsed];
  } catch {
    items = raw.split(",");
  }
  const ids: number[] = [];
  for (const item of items) {
    const value = typeof item === "number" ? item : typeof item === "string" && item.trim() !== "" ? Number(item) : NaN;
    if (Number.isInteger(value) && value > 0 && !ids.includes(value)) ids.push(value);
    if (ids.length === MAX_SHORTLIST) break;
  }
  return ids;
}

/** Agrega el jugador al final de la lista o lo quita si ya estaba; con la lista llena no agrega. */
export function toggleId(ids: number[], id: number): number[] {
  if (ids.includes(id)) return ids.filter((value) => value !== id);
  return ids.length >= MAX_SHORTLIST ? ids : [...ids, id];
}
