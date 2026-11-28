import Link from "next/link";
import { ShortlistLink } from "@/components/Shortlist";

/** Navegación principal: las secciones de la web. `ligaHref` es la tabla del torneo más reciente; `latestSeason` ancla la lista corta. */
export default function Header({ latestSeason, ligaHref }: { latestSeason: number; ligaHref: string }) {
  const items: [string, string][] = [
    ["Liga", ligaHref],
    ["Partidos", `/partidos?season=${latestSeason}`],
    ["Jugadores", `/jugadores?season=${latestSeason}`],
    ["Comparador", "/comparador/clubes"],
    ["Simulador", `/simulador?season=${latestSeason}`],
  ];
  return (
    <header className="border-b border-line bg-surface">
      <div className="mx-auto flex w-full max-w-7xl flex-wrap items-center gap-x-6 gap-y-1 px-4 py-3">
        <Link href={ligaHref} className="text-lg font-bold tracking-tight">
          Grone<span className="text-accent">Stats</span>
        </Link>
        <nav aria-label="Principal" className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted">
          {items.map(([label, href]) => (
            <Link key={label} href={href} className="hover:text-ink">
              {label}
            </Link>
          ))}
          <ShortlistLink season={latestSeason} />
          <Link href="/estado" className="hover:text-ink">
            Estado de los datos
          </Link>
        </nav>
      </div>
    </header>
  );
}
