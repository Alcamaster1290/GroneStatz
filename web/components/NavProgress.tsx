"use client";

import { usePathname, useSearchParams } from "next/navigation";
import { useEffect, useRef } from "react";
import { MAX_PENDING_MS, nextPhase, type PendingEvent, type PendingPhase, progressAt, returnsToPage, routeOf, SHOW_DELAY_MS, startsNavigation } from "@/lib/navPending";

/** Lo que dura el desvanecimiento tras completar la barra (ver `.nav-progress` en `globals.css`: 150 ms de llenado y 250 ms de desvanecimiento). */
const FADE_MS = 420;

/**
 * Barra fina fija arriba que dice «está cargando» en las navegaciones lentas (pasar de año en Liga 1 tarda ~3 s y no hay otra señal). Montada una sola vez en el layout.
 *
 * Empieza con un clic principal sin modificadores en un enlace interno que cambia la ruta o la consulta, con el envío de un formulario GET que `KeepScrollForms` navega sin recargar (lo
 * delata su `aria-busy`) y con «atrás» y «adelante». Solo se ve si la espera pasa de `SHOW_DELAY_MS`: las rápidas no parpadean. Mientras espera crece con desaceleración hasta el 85 %
 * (`progressAt`); al cambiar la ruta o la consulta (llegó la página) se completa, se desvanece y desaparece. Si nada llega en `MAX_PENDING_MS` se apaga sola, y un clic que vuelve a la página que se mira con otra navegación esperando la da por terminada (Next descarta la pendiente). Mientras tanto `<main>` lleva
 * `aria-busy="true"`. La barra es decorativa (`aria-hidden`) y solo anima `transform` y `opacity`; con «reducir movimiento» queda quieta a ancho completo. Las transiciones de fase
 * (qué pasa si llega antes de la demora, si se pulsa otra vez…) son `nextPhase` en `lib/navPending.ts`; este componente solo las ejecuta sobre el DOM, sin renderizar de nuevo.
 */
export default function NavProgress() {
  const pathname = usePathname();
  const search = useSearchParams();
  const route = `${pathname}?${search?.toString() ?? ""}`;
  const bar = useRef<HTMLDivElement>(null);
  const send = useRef<(event: PendingEvent) => void>(() => undefined);
  /** La ruta que muestra la página ahora, leída del navegador: «atrás» y «adelante» se comparan con ella para saber si de verdad cambian de página. */
  const committed = useRef<string | null>(null);

  useEffect(() => {
    const element = bar.current;
    if (!element) return;
    let phase: PendingPhase = "idle";
    let startedAt = 0;
    let delayTimer = 0;
    let expireTimer = 0;
    let fadeTimer = 0;
    let frame = 0;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    const main = () => document.querySelector("main");

    const setBusy = (busy: boolean) => {
      if (busy) main()?.setAttribute("aria-busy", "true");
      else main()?.removeAttribute("aria-busy");
    };
    const grow = (now: number) => {
      element.style.transform = `scaleX(${progressAt(now - startedAt)})`;
      frame = requestAnimationFrame(grow);
    };
    const show = (value: PendingPhase) => {
      phase = value;
      element.dataset.phase = value;
    };

    send.current = (event) => {
      const previous = phase;
      const next = nextPhase(previous, event);
      if (event === "start") {
        // Otro clic con la espera en marcha solo renueva el vencimiento; la barra no retrocede.
        clearTimeout(expireTimer);
        expireTimer = window.setTimeout(() => send.current("expire"), MAX_PENDING_MS);
        setBusy(true);
        if (next === previous) return;
        clearTimeout(fadeTimer);
        cancelAnimationFrame(frame);
        startedAt = performance.now();
        element.style.transform = "scaleX(0)";
        show(next);
        delayTimer = window.setTimeout(() => send.current("delay"), SHOW_DELAY_MS);
        return;
      }
      if (next === previous) return;
      if (event === "delay") {
        show(next);
        if (!reduced.matches) frame = requestAnimationFrame(grow);
        return;
      }
      // arrive, expire o faded: la espera terminó (o el desvanecimiento).
      clearTimeout(delayTimer);
      if (event !== "faded") {
        clearTimeout(expireTimer);
        setBusy(false);
      }
      cancelAnimationFrame(frame);
      if (next === "finishing") {
        show(next);
        if (event === "arrive") element.style.transform = "scaleX(1)"; // llegó: se completa y se desvanece; si venció, solo se desvanece donde iba
        fadeTimer = window.setTimeout(() => send.current("faded"), FADE_MS);
        return;
      }
      show(next);
      element.style.transform = "scaleX(0)";
    };

    const onClick = (event: MouseEvent) => {
      const link = event.target instanceof Element ? event.target.closest("a[href]") : null;
      if (!link) return;
      const clicked = { href: link.getAttribute("href"), target: link.getAttribute("target"), download: link.hasAttribute("download") };
      if (startsNavigation(event, clicked, window.location.href)) send.current("start");
      // Next descarta la navegación pendiente al llegar otra: si esta vuelve a la página que se mira, la ruta no cambia y la espera terminó sin que llegue nada.
      else if (phase !== "idle" && returnsToPage(event, clicked, window.location.href)) send.current("arrive");
    };
    // `KeepScrollForms` navega los formularios GET de la misma página con `router.push` y los marca con `aria-busy` hasta que llega la página (y lo quita al terminar).
    const observer = new MutationObserver((records) => {
      for (const record of records) {
        if (!(record.target instanceof HTMLFormElement)) continue;
        send.current(record.target.getAttribute("aria-busy") === "true" ? "start" : "arrive");
      }
    });
    // «Atrás» y «adelante»: la URL ya cambió pero la página tarda en llegar. Si solo cambia el #hash, la ruta es la misma y no hay nada que esperar.
    const onPopState = () => {
      if (routeOf(window.location.href) !== committed.current) send.current("start");
    };
    document.addEventListener("click", onClick, true);
    window.addEventListener("popstate", onPopState);
    observer.observe(document.body, { attributes: true, attributeFilter: ["aria-busy"], subtree: true });
    return () => {
      document.removeEventListener("click", onClick, true);
      window.removeEventListener("popstate", onPopState);
      observer.disconnect();
      clearTimeout(delayTimer);
      clearTimeout(expireTimer);
      clearTimeout(fadeTimer);
      cancelAnimationFrame(frame);
      send.current = () => undefined;
      setBusy(false);
    };
  }, []);

  // Cambió la ruta o la consulta: llegó la página.
  useEffect(() => {
    committed.current = routeOf(window.location.href);
    send.current("arrive");
  }, [route]);

  return <div ref={bar} className="nav-progress" data-phase="idle" aria-hidden="true" />;
}
