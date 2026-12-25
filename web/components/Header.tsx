import Link from "next/link";
import HeaderNav from "@/components/HeaderNav";
import ThemeToggle from "@/components/ThemeToggle";
import LeagueSelector, { type LeagueTarget } from "@/components/competitions/LeagueSelector";
import { type CompNavIndex, leagueYears, type NavSeason } from "@/lib/nav";
import { defaultSeason } from "@/lib/previewSeason";

/** Encabezado: el logo lleva a la liga más reciente y el menú (cliente) marca la sección activa y conserva la temporada que se mira. Con competiciones, un selector de liga (que también conserva la temporada que se mira, si la otra liga la tiene) y, bajo Liga 2 y 3, el menú reducido. */
export default function Header({ seasons, ligaHref, competitions }: { seasons: NavSeason[]; ligaHref: string; competitions: CompNavIndex | null }) {
  const targets: LeagueTarget[] = competitions
    ? [
        { liga: "liga-1", label: "Liga 1", href: ligaHref, years: leagueYears("liga-1", seasons) },
        ...competitions.ligas
          .filter((item) => item.temporadas.length > 0)
          .map((item): LeagueTarget => ({ liga: item.liga, label: item.nombre, href: `/${item.liga}/${defaultSeason(item.liga, item.temporadas.map((entry) => entry.season)) ?? item.temporadas[0].season}`, years: leagueYears(item.liga, item.temporadas) })), // 2027 (por empezar) mientras la API no lo liste
      ]
    : [];
  return (
    <header className="border-b border-line bg-surface">
      <div className="mx-auto flex w-full max-w-7xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
        <Link href={ligaHref} className="text-lg font-semibold tracking-tight">
          Grone<span className="text-accent">Stats</span>
        </Link>
        {targets.length > 1 ? <LeagueSelector targets={targets} /> : null}
        <HeaderNav seasons={seasons} competitions={competitions} />
        <div className="ml-auto">
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}
