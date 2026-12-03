import Link from "next/link";
import HeaderNav from "@/components/HeaderNav";
import type { NavSeason } from "@/lib/nav";

/** Encabezado: el logo lleva a la liga más reciente y el menú (cliente) marca la sección activa y conserva la temporada que se mira. */
export default function Header({ seasons, ligaHref }: { seasons: NavSeason[]; ligaHref: string }) {
  return (
    <header className="border-b border-line bg-surface">
      <div className="mx-auto flex w-full max-w-7xl flex-wrap items-center gap-x-6 gap-y-1 px-4 py-3">
        <Link href={ligaHref} className="text-lg font-semibold tracking-tight">
          Grone<span className="text-accent">Stats</span>
        </Link>
        <HeaderNav seasons={seasons} />
      </div>
    </header>
  );
}
