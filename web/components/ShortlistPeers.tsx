"use client";

import Link from "next/link";
import { useShortlist } from "@/components/Shortlist";
import { type CompanionView, peersHref } from "@/lib/teammates";

/**
 * Los jugadores de la lista corta de este navegador (vive en `localStorage`, el servidor no la ve) como candidatos para comparar: el enlace pone sus ids en la URL (`lista`) y la
 * página los muestra con sus datos. Con la lista ya abierta ofrece cerrarla.
 */
export default function ShortlistPeers({ path, season, view }: { path: string; season: number; view: CompanionView }) {
  const { ids } = useShortlist();
  return (
    <div>
      <p className="mb-1 text-xs uppercase tracking-wide text-muted">De tu lista corta</p>
      {ids.length === 0 ? (
        <p className="text-sm text-muted">Tu lista corta está vacía: marca jugadores con la estrella ☆ de su perfil y aparecerán aquí.</p>
      ) : view.list.length > 0 ? (
        <p className="flex flex-wrap items-center gap-3 text-sm">
          <Link href={peersHref(path, season, { ...view, list: ids })} className="rounded-md border border-line px-2.5 py-1 hover:border-accent">
            Actualizar ({ids.length})
          </Link>
          <Link href={peersHref(path, season, { ...view, list: [] })} className="text-muted underline hover:text-ink">
            Ocultar
          </Link>
        </p>
      ) : (
        <Link href={peersHref(path, season, { ...view, list: ids })} className="inline-block rounded-md border border-line px-2.5 py-1 text-sm hover:border-accent">
          Ver mi lista corta ({ids.length})
        </Link>
      )}
    </div>
  );
}
