import { number } from "./format";
import type { StyleBlock } from "./types";

export const valueText = (value: number | null | undefined, digits: number): string => number(value, digits);

/** La diferencia con el promedio del torneo, con signo: «+0,50», «−0,70» o «=» si no pasa de la mitad del último decimal. Vacío si falta alguno de los dos. */
export function deltaText(value: number | null | undefined, base: number | null | undefined, digits: number): string {
  if (value === null || value === undefined || base === null || base === undefined) return "";
  const diff = value - base;
  const rounded = Number(Math.abs(diff).toFixed(digits));
  if (rounded === 0) return "=";
  return `${diff > 0 ? "+" : "−"}${number(rounded, digits)}`;
}

/** «Fechas 1–5», «Fecha 17» o «Bloque 3» cuando cruza de torneo (las fechas reinician en cada uno y no dirían nada). */
export function blockLabel(block: Pick<StyleBlock, "first_round" | "last_round" | "tournament" | "complete" | "index">): string {
  if (block.tournament === null || block.first_round === null || block.last_round === null) return `Bloque ${block.index}`;
  return block.first_round === block.last_round ? `Fecha ${block.first_round}` : `Fechas ${block.first_round}–${block.last_round}`;
}

export const STYLE_NOTE =
  "Cada bloque son cinco partidos seguidos del torneo (el último puede quedar corto). Con tan pocos partidos una cifra se mueve mucho por azar, así que debajo de cada valor va la diferencia con el torneo entero. Describe cómo jugó, no por qué.";
