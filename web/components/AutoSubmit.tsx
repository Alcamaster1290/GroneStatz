"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useTransition } from "react";

/** Los campos que cambian de torneo o de fecha invalidan las hipótesis (son de otros partidos): al cambiarlos se parte de cero. */
const RESET_ON_CHANGE: Record<string, string[]> = { season: ["fecha", "m"], torneo: ["fecha", "m"] };

/**
 * Mejora progresiva de un formulario GET: al cambiar cualquier campo vuelve a pedir la página con los valores del formulario, sin recargar ni perder el lugar donde se está.
 * Sin JavaScript el formulario sigue funcionando con su botón. Va dentro del formulario y solo dice «Calculando…» mientras llega la respuesta.
 */
export default function AutoSubmit({ action }: { action: string }) {
  const router = useRouter();
  const marker = useRef<HTMLSpanElement>(null);
  const [pending, startTransition] = useTransition();

  useEffect(() => {
    const form = marker.current?.closest("form");
    if (!form) return;
    const onChange = (event: Event) => {
      const params = new URLSearchParams();
      new FormData(form).forEach((value, key) => {
        if (typeof value === "string" && value !== "") params.set(key, value);
      });
      const changed = (event.target as HTMLInputElement | HTMLSelectElement | null)?.name ?? "";
      for (const prefix of RESET_ON_CHANGE[changed] ?? []) {
        for (const key of [...params.keys()]) if (key === prefix || (prefix === "m" && /^m\d+$/.test(key))) params.delete(key);
      }
      startTransition(() => router.replace(`${action}?${params.toString()}`, { scroll: false }));
    };
    form.addEventListener("change", onChange);
    return () => form.removeEventListener("change", onChange);
  }, [action, router]);

  return (
    <span ref={marker} role="status" aria-live="polite" className="text-xs text-muted">
      {pending ? "Calculando…" : ""}
    </span>
  );
}
