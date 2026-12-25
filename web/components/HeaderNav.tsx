"use client";

import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { ShortlistLink } from "@/components/Shortlist";
import { type CompNavIndex, competitionNavItems, contextSeason, type NavSeason, navItems, sectionOf, statsNavItem } from "@/lib/nav";

// Con puntero táctil cada enlace mide 44 px de alto (objetivo táctil, en móvil y en tableta); el subrayado sigue pegado al texto porque `underline-offset` cuenta desde él.
const TOUCH = "inline-flex min-h-6 items-center [@media(pointer:coarse)]:min-h-11";
const BASE = `${TOUCH} transition-colors duration-150 hover:text-ink motion-reduce:transition-none`;
const ACTIVE = `${TOUCH} transition-colors duration-150 motion-reduce:transition-none font-semibold text-ink underline decoration-accent decoration-2 underline-offset-8`;

/** Menú principal: marca la sección donde estás y lleva la temporada que miras, no siempre la última. Bajo Liga 2 y Liga 3 es el reducido (Tabla, Partidos, Clubes, Jugadores, Estadísticas de Torneo, Estado). */
export default function HeaderNav({ seasons, competitions }: { seasons: NavSeason[]; competitions: CompNavIndex | null }) {
  const pathname = usePathname() ?? "/";
  const search = useSearchParams();
  const query = search ?? new URLSearchParams();
  const reduced = competitions ? competitionNavItems(pathname, competitions) : null;
  if (reduced) {
    return (
      <nav aria-label="Principal" className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted">
        {reduced.map((item) => (
          <Link key={item.key} href={item.href} aria-current={item.active ? "page" : undefined} className={item.active ? ACTIVE : BASE}>
            {item.label}
          </Link>
        ))}
      </nav>
    );
  }
  const items = navItems(pathname, query, seasons);
  const onStatus = sectionOf(pathname) === "estado";
  const stats = statsNavItem(pathname);
  return (
    <nav aria-label="Principal" className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted">
      {items.map((item) => (
        <Link key={item.section} href={item.href} aria-current={item.active ? "page" : undefined} className={item.active ? ACTIVE : BASE}>
          {item.label}
        </Link>
      ))}
      {/* Las Estadísticas de Torneo abren en la carrera (el alcance con más combinaciones), no en la temporada que se mira. */}
      <Link href={stats.href} aria-current={stats.active ? "page" : undefined} className={stats.active ? ACTIVE : BASE}>
        {stats.label}
      </Link>
      <ShortlistLink season={contextSeason(pathname, query, seasons)} className={BASE} />
      <Link href="/estado" aria-current={onStatus ? "page" : undefined} className={onStatus ? ACTIVE : BASE}>
        Estado de los datos
      </Link>
    </nav>
  );
}
