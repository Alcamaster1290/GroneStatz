"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useTransition } from "react";
import { sameViewHref } from "@/lib/formHref";

/** Atributos del botón que cambian a dónde o cómo se envía el formulario: si los trae, lo resuelve el navegador. */
const SUBMITTER_OVERRIDES = ["formaction", "formmethod", "formtarget", "formenctype"];

/**
 * Mejora progresiva de todos los formularios GET de la app (filtros, buscadores, «Comparar»…), montada una sola vez en el layout: si el formulario envía a la página en la que ya se está
 * (`sameViewHref`) es un control de la vista, así que se navega con `router.push(…, { scroll: false })` y no se vuelve al inicio. Sin JavaScript esto no existe y el formulario se envía
 * con su botón como siempre; con JavaScript la URL queda igual de compartible (los campos vacíos se omiten).
 *
 * No interviene si: el método no es GET, el formulario o el botón apuntan a otro destino (`target`, `formaction`…), el envío lleva Ctrl/Cmd/Mayús/Alt (el usuario pide otra pestaña),
 * alguien ya canceló el envío, o el formulario envía a otra página (eso es navegar: empieza arriba, como un enlace a una ficha).
 * Mientras llega la página nueva marca el formulario con `aria-busy` (ver `globals.css`): al no recargar, el navegador ya no muestra su indicador de carga.
 */
export default function KeepScrollForms() {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const busy = useRef<HTMLFormElement | null>(null);

  useEffect(() => {
    if (pending || !busy.current) return;
    busy.current.removeAttribute("aria-busy");
    busy.current = null;
  }, [pending]);

  useEffect(() => {
    let modified = false;
    // El `submit` de un clic llega en la misma tarea que el clic, antes del temporizador: ahí se ve si iba con una tecla modificadora.
    const onClick = (event: MouseEvent) => {
      modified = event.ctrlKey || event.metaKey || event.shiftKey || event.altKey;
      window.setTimeout(() => {
        modified = false;
      }, 0);
    };
    const onSubmit = (event: SubmitEvent) => {
      const form = event.target;
      if (event.defaultPrevented || modified || !(form instanceof HTMLFormElement)) return;
      const submitter = event.submitter;
      if (submitter && SUBMITTER_OVERRIDES.some((name) => submitter.hasAttribute(name))) return;
      if ((form.getAttribute("method") ?? "get").toLowerCase() !== "get") return;
      const target = form.getAttribute("target");
      if (target && target !== "_self") return;

      const entries: [string, FormDataEntryValue][] = [];
      new FormData(form).forEach((value, name) => entries.push([name, value]));
      if ((submitter instanceof HTMLButtonElement || submitter instanceof HTMLInputElement) && submitter.name) entries.push([submitter.name, submitter.value]);
      const url = sameViewHref(form.getAttribute("action") ?? "", window.location.href, entries);
      if (url === null) return;

      event.preventDefault();
      busy.current?.removeAttribute("aria-busy");
      busy.current = form;
      form.setAttribute("aria-busy", "true");
      startTransition(() => router.push(url, { scroll: false }));
    };
    document.addEventListener("click", onClick, true);
    document.addEventListener("submit", onSubmit);
    return () => {
      document.removeEventListener("click", onClick, true);
      document.removeEventListener("submit", onSubmit);
    };
  }, [router]);

  return null;
}
