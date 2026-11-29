"use client";

import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { ShortlistLink } from "@/components/Shortlist";
import { contextSeason, type NavSeason, navItems, sectionOf } from "@/lib/nav";

const BASE = "hover:text-ink";
const ACTIVE = "font-semibold text-ink underline decoration-accent decoration-2 underline-offset-8";

/** Menú principal: marca la sección donde estás y lleva la temporada que miras, no siempre la última. */
export default function HeaderNav({ seasons }: { seasons: NavSeason[] }) {
  const pathname = usePathname() ?? "/";
  const search = useSearchParams();
  const query = search ?? new URLSearchParams();
  const items = navItems(pathname, query, seasons);
  const onStatus = sectionOf(pathname) === "estado";
  return (
    <nav aria-label="Principal" className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted">
      {items.map((item) => (
        <Link key={item.section} href={item.href} aria-current={item.active ? "page" : undefined} className={item.active ? ACTIVE : BASE}>
          {item.label}
        </Link>
      ))}
      <ShortlistLink season={contextSeason(pathname, query, seasons)} />
      <Link href="/estado" aria-current={onStatus ? "page" : undefined} className={onStatus ? ACTIVE : BASE}>
        Estado de los datos
      </Link>
    </nav>
  );
}
