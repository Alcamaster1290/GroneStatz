"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { formatDate } from "@/lib/format";
import { ligaOf } from "@/lib/nav";

/** Pie de todas las pantallas: bajo Liga 2 y Liga 3 informa del release de competiciones (no del de Liga 1); en el resto muestra el de Liga 1, tal cual. */
export default function FooterNote({ liga1, competitions }: { liga1: React.ReactNode; competitions: { release_id: string; data_as_of: string | null; draft: boolean } | null }) {
  const pathname = usePathname() ?? "/";
  if (!competitions || !ligaOf(pathname)) return <>{liga1}</>;
  return (
    <p>
      Datos hasta el {formatDate(competitions.data_as_of)} · release <span className="num">{competitions.release_id}</span>
      {competitions.draft ? " (borrador)" : ""} ·{" "}
      <Link href="/estado" className="underline">
        estado de los datos
      </Link>
    </p>
  );
}
