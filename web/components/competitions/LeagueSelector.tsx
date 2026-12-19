"use client";

import { usePathname } from "next/navigation";
import Pills from "@/components/Pills";
import type { Liga } from "@/lib/competitionTypes";
import { ligaOf } from "@/lib/nav";

export interface LeagueTarget {
  liga: Liga | "liga-1";
  label: string;
  href: string;
}

/** Selector de liga del encabezado: marca `aria-current` según la ruta (la pública o la reescrita). Liga 1 es la liga de toda ruta que no es de Liga 2 o 3. */
export default function LeagueSelector({ targets }: { targets: LeagueTarget[] }) {
  const pathname = usePathname() ?? "/";
  const current = ligaOf(pathname) ?? "liga-1";
  // `keepScroll={false}`: cambiar de liga lleva a otra competición (otra entidad, como el menú), no a otra vista de la misma página: empieza arriba.
  return <Pills label="Liga" emphasis="strong" keepScroll={false} items={targets.map((item) => ({ label: item.label, href: item.href, active: item.liga === current }))} />;
}
