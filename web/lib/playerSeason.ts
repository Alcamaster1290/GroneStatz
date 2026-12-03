import type { PillItem } from "@/components/Pills";

/** Valor de `?season=` que pide todas las temporadas juntas. */
export const ALL_SEASONS = "todas";

export const isAllSeasons = (raw: string | string[] | undefined): boolean => (Array.isArray(raw) ? raw[0] : raw)?.trim().toLowerCase() === ALL_SEASONS;

/** La consulta `?season=…` para la API del jugador: vacía si no se pidió temporada (la API toma la última). */
export const profileSeasonQuery = (raw: string | undefined): string => (raw ? `?season=${encodeURIComponent(raw)}` : "");

/** Una pastilla por temporada y, si hay más de una, «Todas» al final. `selected` es la temporada abierta (`null` en «Todas»). */
export function seasonPills(seasons: number[], base: string, selected: number | null, all: boolean): PillItem[] {
  const items = seasons.map((season) => ({ label: String(season), href: `${base}?season=${season}`, active: !all && season === selected }));
  return seasons.length > 1 ? [...items, { label: "Todas", href: `${base}?season=${ALL_SEASONS}`, active: all }] : items;
}
