"use client";

import { usePathname, useSearchParams } from "next/navigation";
import Pills from "@/components/Pills";
import type { Liga } from "@/lib/competitionTypes";
import { leagueHref, ligaOf, viewedYear } from "@/lib/nav";

export interface LeagueTarget {
  liga: Liga | "liga-1";
  label: string;
  /** Adonde lleva cuando no se mira ninguna temporada que la liga tenga (2027, por empezar, mientras la API no la liste). */
  href: string;
  /** La tabla de cada temporada que tiene la liga, por año: cambiar de liga conserva el año que se mira. */
  years: Record<number, string>;
}

/** Selector de liga del encabezado: marca `aria-current` según la ruta (la pública o la reescrita). Liga 1 es la liga de toda ruta que no es de Liga 2 o 3.
 * Al cambiar de liga se conserva el año que se mira (el de la ruta o `?season=`) si la otra liga lo tiene; si no, abre la temporada por defecto. */
export default function LeagueSelector({ targets }: { targets: LeagueTarget[] }) {
  const pathname = usePathname() ?? "/";
  const search = useSearchParams();
  const current = ligaOf(pathname) ?? "liga-1";
  const year = viewedYear(pathname, search ?? new URLSearchParams());
  // `keepScroll={false}`: cambiar de liga lleva a otra competición (otra entidad, como el menú), no a otra vista de la misma página: empieza arriba.
  return <Pills label="Liga" emphasis="strong" keepScroll={false} items={targets.map((item) => ({ label: item.label, href: leagueHref(item, year, pathname), active: item.liga === current }))} />;
}
