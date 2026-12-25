"use client";

import Link from "next/link";
import { type FocusEvent, useEffect, useRef, useState } from "react";

export type QuickIcon = "partidos" | "jugadores" | "altura" | "simulador" | "comparar" | "tabla" | "lista" | "club" | "llaves" | "ficha";

export interface QuickLink {
  /** Lo que se lee en el botón: corto (hasta unos 28 caracteres); el contexto va en `title`. */
  label: string;
  href: string;
  icon: QuickIcon;
  /** La frase completa («Todos los partidos del Clausura»): aparece al dejar el puntero encima. En una pantalla táctil no existe, así que el botón debe entenderse sin ella. */
  title?: string;
}

// Iconos de línea de 24×24 (trazo de 1,75, sin relleno): se pintan con el color de enlace.
const PATHS: Record<QuickIcon, string[]> = {
  partidos: ["M4 6.5A1.5 1.5 0 0 1 5.5 5h13A1.5 1.5 0 0 1 20 6.5v12a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 18.5z", "M4 10h16", "M8.5 3.5v3", "M15.5 3.5v3"],
  jugadores: ["M9 11a3.25 3.25 0 1 0 0-6.5A3.25 3.25 0 0 0 9 11z", "M3 19.5c.4-3 2.9-5 6-5s5.6 2 6 5", "M16.5 10.5a2.6 2.6 0 1 0-1-5", "M17 14.6c2.2.2 3.7 1.8 4 4.4"],
  altura: ["M3 19.5 9.5 8l4 7 2.5-4 5 8.5z", "M9.5 8 11 10.6"],
  simulador: ["M4 7h9", "M17 7h3", "M4 17h3", "M11 17h9", "M15 9.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z", "M9 19.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z"],
  comparar: ["M5 8h13", "M14.5 4.5 18 8l-3.5 3.5", "M19 16H6", "M9.5 12.5 6 16l3.5 3.5"],
  tabla: ["M4 6.5A1.5 1.5 0 0 1 5.5 5h13A1.5 1.5 0 0 1 20 6.5v11a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 17.5z", "M4 10.5h16", "M4 15h16", "M9.5 10.5V19"],
  lista: ["M9 6.5h11", "M9 12h11", "M9 17.5h11", "M4.5 6.5h.01", "M4.5 12h.01", "M4.5 17.5h.01"],
  club: ["M12 3.5 5 6v5.2c0 4.2 2.7 7.4 7 9.3 4.3-1.9 7-5.1 7-9.3V6z"],
  llaves: ["M5 5.5h4.5v5H5z", "M5 13.5h4.5v5H5z", "M14.5 9.5H19v5h-4.5z", "M9.5 8H12v8H9.5", "M12 12h2.5"],
  ficha: ["M7 3.5h7.5L19 8v12.5H7z", "M14.5 3.5V8H19", "M10 12.5h6", "M10 16h6"],
};

function Icon({ name }: { name: QuickIcon }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className="h-4 w-4 shrink-0 text-accent" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
      {PATHS[name].map((d) => (
        <path key={d} d={d} />
      ))}
    </svg>
  );
}

// Sin relleno blanco: así no se confunde con la pieza activa de `Pills` (que es blanca con anillo). El icono lleva el color de los enlaces (`accent`).
// El anillo de foco queda dentro del botón: la fila recorta lo que sobresale cuando se desplaza.
const CHIP =
  "group inline-flex min-h-9 max-w-full items-center gap-2 rounded-lg border border-line px-3 text-sm font-medium text-ink transition-colors duration-150 hover:border-line-strong hover:bg-wash active:bg-line focus-visible:outline-offset-[-2px] motion-reduce:transition-none [@media(pointer:coarse)]:min-h-11";

// Lo que tapa por la derecha el degradado que avisa de que hay más (ver `w-10` abajo) y lo que se deja libre por la izquierda (el margen de la página).
const FADE = 40;
const LEFT_GUTTER = 16;

/** Accesos a otras pantallas desde una página (la tabla, los partidos, el simulador): botones con icono, no una frase con enlaces subrayados.
 * No son pestañas de la misma página: ninguno está «activo». Para cambiar de vista dentro de la página están `Pills` (`tabs`) y `CompareTabs`.
 * Con un dedo y menos de `md`, la fila llega hasta el borde (el margen de la página, `px-4` del `main`, se compensa) y se desplaza en horizontal sin barra visible; mientras quede algo
 * a la derecha, un chevron sobre un degradado del color de la página (la fila va sobre ese fondo, no dentro de una tarjeta) lo avisa y se va al llegar al final. Con ratón (que no puede
 * desplazar sin barra) o desde `md`, los botones se acomodan en varias filas. Al enfocar un botón con el teclado la fila lo trae a la vista contando el degradado. */
export default function QuickLinks({ items, label, className = "" }: { items: QuickLink[]; label: string; className?: string }) {
  const list = useRef<HTMLUListElement>(null);
  const [more, setMore] = useState(false);
  const signature = items.map((item) => `${item.href}|${item.label}`).join("\n"); // cambia con los botones, no solo con su número

  useEffect(() => {
    const element = list.current;
    if (!element) return;
    const update = () => setMore(element.scrollWidth - element.clientWidth - element.scrollLeft > 4);
    update();
    element.addEventListener("scroll", update, { passive: true });
    const observer = new ResizeObserver(update);
    observer.observe(element);
    return () => {
      element.removeEventListener("scroll", update);
      observer.disconnect();
    };
  }, [signature]);

  // El navegador no desplaza un botón que ya se ve en parte, aunque el degradado lo tape: se hace aquí.
  const reveal = (event: FocusEvent<HTMLAnchorElement>) => {
    const element = list.current;
    if (!element || element.scrollWidth <= element.clientWidth + 1) return;
    const link = event.currentTarget.getBoundingClientRect();
    const box = element.getBoundingClientRect();
    const hiddenRight = link.right + FADE - box.right;
    const hiddenLeft = box.left + LEFT_GUTTER - link.left;
    if (hiddenRight > 0) element.scrollBy({ left: hiddenRight });
    else if (hiddenLeft > 0) element.scrollBy({ left: -hiddenLeft });
  };

  if (items.length === 0) return null;
  return (
    <nav aria-label={label} className={className}>
      <div className="relative -mx-4 md:mx-0 [@media(pointer:fine)]:mx-0">
        <ul
          ref={list}
          className="-my-0.5 flex gap-2 overflow-x-auto px-4 py-0.5 [scrollbar-width:none] md:flex-wrap md:overflow-visible md:px-0 [&::-webkit-scrollbar]:hidden [@media(pointer:fine)]:flex-wrap [@media(pointer:fine)]:overflow-visible [@media(pointer:fine)]:px-0"
        >
          {items.map((item) => (
            <li key={`${item.href}|${item.label}`} className="min-w-0 shrink-0 md:shrink [@media(pointer:fine)]:shrink">
              <Link href={item.href} title={item.title} onFocus={reveal} className={CHIP}>
                <Icon name={item.icon} />
                <span className="truncate">{item.label}</span>
              </Link>
            </li>
          ))}
        </ul>
        <span
          aria-hidden="true"
          data-more={more}
          className={`pointer-events-none absolute inset-y-0 right-0 flex w-10 items-center justify-end bg-gradient-to-l from-bg from-35% to-transparent pr-2 text-muted transition-opacity duration-150 motion-reduce:transition-none md:hidden [@media(pointer:fine)]:hidden ${more ? "opacity-100" : "opacity-0"}`}
        >
          <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="m9 6 6 6-6 6" />
          </svg>
        </span>
      </div>
    </nav>
  );
}
