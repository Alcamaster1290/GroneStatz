"use client";

import { usePathname, useSearchParams } from "next/navigation";
import { useEffect, useRef } from "react";
import { type FocusMemo, focusStep, forgetsOnKey, memoFromClick, pickLink } from "@/lib/keepFocus";

interface Pending {
  memo: FocusMemo;
  clickedAt: number;
  /** Cuándo cambió la ruta (`null` mientras la página nueva no ha llegado). */
  changedAt: number | null;
}

/** Los enlaces de los `nav` con esa etiqueta dentro de `<main>`, en el orden del documento. */
function navLinks(label: string): HTMLAnchorElement[] {
  const links: HTMLAnchorElement[] = [];
  document.querySelectorAll("main nav[aria-label]").forEach((nav) => {
    if (nav.getAttribute("aria-label") === label) nav.querySelectorAll<HTMLAnchorElement>("a[href]").forEach((link) => links.push(link));
  });
  return links;
}

/**
 * Devuelve el foco al selector que se acaba de usar. Al cambiar un segmento de la ruta (el año o el torneo de Liga 1, el año de Liga 2 y 3) Next remonta la página, el enlace que
 * tenía el foco desaparece y el foco cae al `body`: quien navega con el teclado vuelve al inicio del documento en cada cambio. Los controles que solo cambian la consulta (`?fase=`,
 * la paginación) y el menú del encabezado no remontan nada y ya conservan el foco.
 *
 * Montado una sola vez en el layout, como `KeepScrollForms`. Al activar (clic o Enter) un enlace de un `nav` con `aria-label` dentro de `<main>` recuerda el nav y el texto del enlace;
 * cuando llega la página nueva (cambia la ruta o la consulta) y el foco sigue en el `body`, enfoca en el nav de la página nueva el enlace con `aria-current="page"` de ese texto, sin mover el
 * scroll. Si el nav aún no existe (la página se está transmitiendo) reintenta cuadro a cuadro hasta ~2 s y olvida. Nunca le quita el foco a quien ya lo movió: el recuerdo se olvida si
 * el usuario pulsa otra tecla o hace otro clic, si el foco ya está en otro elemento, tras el primer enfoque, o a los 15 s del clic. La parte decidible está en `lib/keepFocus.ts`.
 */
export default function KeepFocusAfterNav() {
  const pathname = usePathname();
  const search = useSearchParams();
  const route = `${pathname}?${search?.toString() ?? ""}`;
  const pending = useRef<Pending | null>(null);
  const frame = useRef(0);

  const forget = () => {
    pending.current = null;
    cancelAnimationFrame(frame.current);
  };

  useEffect(() => {
    // La tecla llega antes que el clic que genera (Enter sobre un enlace): olvidar primero y recordar después deja el recuerdo del enlace activado.
    const onKeyDown = (event: KeyboardEvent) => {
      if (forgetsOnKey(event.key)) forget();
    };
    const onClick = (event: MouseEvent) => {
      forget();
      const link = event.target instanceof Element ? event.target.closest("a[href]") : null;
      if (!link) return;
      const nav = link.closest("nav[aria-label]");
      const memo = memoFromClick(
        event,
        { href: link.getAttribute("href"), target: link.getAttribute("target"), download: link.hasAttribute("download"), text: link.textContent ?? "", nav: nav?.getAttribute("aria-label") ?? null, inMain: Boolean(nav?.closest("main")) },
        window.location.href,
      );
      if (memo) pending.current = { memo, clickedAt: performance.now(), changedAt: null };
    };
    // En captura, como `KeepScrollForms`: `Link` cancela el clic (`preventDefault`) en la fase de burbujeo.
    document.addEventListener("keydown", onKeyDown, true);
    document.addEventListener("click", onClick, true);
    return () => {
      document.removeEventListener("keydown", onKeyDown, true);
      document.removeEventListener("click", onClick, true);
      forget();
    };
  }, []);

  // Cambió la ruta o la consulta: el DOM de la página nueva ya está (o se está transmitiendo).
  useEffect(() => {
    const current = pending.current;
    if (!current) return;
    current.changedAt = performance.now();
    const attempt = () => {
      if (pending.current !== current) return; // otro clic o tecla lo anuló
      const links = navLinks(current.memo.nav);
      const index = pickLink(links.map((link) => ({ text: link.textContent ?? "", current: link.getAttribute("aria-current") === "page" })), current.memo);
      const active = document.activeElement;
      const step = focusStep({ clickedAt: current.clickedAt, changedAt: current.changedAt ?? performance.now(), now: performance.now(), focusFree: active === null || active === document.body, found: index >= 0 });
      if (step === "focus") links[index].focus({ preventScroll: true });
      if (step === "retry") frame.current = requestAnimationFrame(attempt);
      else pending.current = null;
    };
    cancelAnimationFrame(frame.current);
    attempt();
    return () => cancelAnimationFrame(frame.current);
  }, [route]);

  return null;
}
