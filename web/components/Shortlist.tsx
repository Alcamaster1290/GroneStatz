"use client";

import Link from "next/link";
import { useCallback, useMemo, useSyncExternalStore } from "react";
import { MAX_COMPARED, playerCompareHref } from "@/lib/compare";
import { MAX_SHORTLIST, shortlistHref } from "@/lib/players";
import { parseIds, toggleId } from "@/lib/shortlist";

const KEY = "gronestats:lista-corta";
const EVENT = "gronestats:lista-corta";
const EMPTY = "[]";

function read(): string {
  try {
    return window.localStorage.getItem(KEY) ?? EMPTY;
  } catch {
    return EMPTY; // sin almacenamiento (ventana privada, bloqueado): la lista queda vacía
  }
}

function subscribe(callback: () => void): () => void {
  window.addEventListener("storage", callback); // otra pestaña
  window.addEventListener(EVENT, callback); // esta pestaña
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(EVENT, callback);
  };
}

/** La lista corta de este navegador. En el servidor siempre es vacía, así que la primera pintura coincide y luego se completa. */
export function useShortlist(): { ids: number[]; toggle: (id: number) => void } {
  const raw = useSyncExternalStore(subscribe, read, () => EMPTY);
  const ids = useMemo(() => parseIds(raw), [raw]);
  const toggle = useCallback((id: number) => {
    try {
      window.localStorage.setItem(KEY, JSON.stringify(toggleId(parseIds(read()), id)));
    } catch {
      return;
    }
    window.dispatchEvent(new Event(EVENT));
  }, []);
  return { ids, toggle };
}

/** Estrella para agregar o quitar un jugador de la lista corta. */
export function ShortlistToggle({ id, name }: { id: number; name: string }) {
  const { ids, toggle } = useShortlist();
  const on = ids.includes(id);
  const full = !on && ids.length >= MAX_SHORTLIST;
  return (
    <button
      type="button"
      aria-pressed={on}
      aria-label={on ? `Quitar a ${name} de la lista corta` : `Agregar a ${name} a la lista corta`}
      title={full ? `La lista corta admite ${MAX_SHORTLIST} jugadores` : on ? "Quitar de la lista corta" : "Agregar a la lista corta"}
      disabled={full}
      onClick={() => toggle(id)}
      className={`shrink-0 text-lg leading-none ${on ? "text-accent" : "text-muted hover:text-ink"} disabled:opacity-40`}
    >
      <span aria-hidden>{on ? "★" : "☆"}</span>
    </button>
  );
}

/** Enlace del encabezado a la página de la lista corta, con el número de jugadores marcados. `className` es el de los demás enlaces del menú, para que midan lo mismo con el dedo. */
export function ShortlistLink({ season, className = "hover:text-ink" }: { season: number; className?: string }) {
  const { ids } = useShortlist();
  return (
    <Link href={shortlistHref(ids, season)} className={className}>
      Lista corta{ids.length > 0 ? ` (${ids.length})` : ""}
    </Link>
  );
}

/** Enlace para comparar los primeros jugadores de la lista corta de este navegador (hacen falta al menos dos). */
export function CompareShortlistLink({ season }: { season: number }) {
  const { ids } = useShortlist();
  if (ids.length < 2) return null;
  const chosen = ids.slice(0, MAX_COMPARED);
  return (
    <Link href={playerCompareHref(chosen, season)} className="btn btn-secondary">
      Comparar mi lista corta ({chosen.length})
    </Link>
  );
}
