/** Lo que hace falta saber de un clic para decidir si inicia una navegación: el botón y las teclas modificadoras (un `MouseEvent` lo cumple tal cual). */
export interface PointerClick {
  button: number;
  ctrlKey: boolean;
  metaKey: boolean;
  shiftKey: boolean;
  altKey: boolean;
}

/** El enlace pulsado, con sus atributos tal como están en el HTML (el `href` sin resolver: puede ser relativo). */
export interface ClickedLink {
  href: string | null;
  target: string | null;
  download: boolean;
}

/** La ruta y la consulta de una URL, sin origen ni `#hash`, con la codificación normalizada; `null` si no se puede leer (o si es relativa y falta la base). */
export function routeOf(url: string, base?: string): string | null {
  try {
    const parsed = new URL(url, base);
    return parsed.pathname + parsed.search;
  } catch {
    return null;
  }
}

/**
 * ¿Este clic inicia una navegación dentro de la app, de las que tardan en llegar (y que por eso merecen la barra de «cargando»)?
 * Sí si es un clic izquierdo sin modificadores sobre un enlace del mismo origen, que se abre en esta ventana, no descarga, y cuya ruta o consulta difiere de la de `pageUrl`.
 * No: Ctrl/Cmd/Mayús/Alt (el navegador abre otra pestaña o ventana, o descarga), botón central o derecho, `target` distinto de `_self`, `download`, otro origen (también `mailto:`, `tel:`
 * y `javascript:`, que no tienen origen) y la misma ruta con la misma consulta, aunque cambie el `#hash` (saltar dentro de la página no espera a nadie).
 */
export function startsNavigation(click: PointerClick, link: ClickedLink, pageUrl: string): boolean {
  const hit = internalClick(click, link, pageUrl);
  return hit !== null && routeKey(hit.target) !== routeKey(hit.page);
}

/**
 * ¿Este clic vuelve a la página que ya se mira? Mismas condiciones que `startsNavigation` pero con la misma ruta y consulta (el `#hash` no cuenta). Importa con una espera en marcha: Next descarta la
 * navegación pendiente cuando llega otra (`action-queue.js`: «Navigations take priority over any pending actions»), y si la nueva vuelve a esta misma ruta la ruta nunca cambia, así que la llegada
 * de la primera no se detectaría y la barra esperaría hasta el vencimiento.
 */
export function returnsToPage(click: PointerClick, link: ClickedLink, pageUrl: string): boolean {
  const hit = internalClick(click, link, pageUrl);
  return hit !== null && routeKey(hit.target) === routeKey(hit.page);
}

/** La página y el destino de un clic izquierdo sin modificadores sobre un enlace del mismo origen que se abre en esta ventana y no descarga; `null` si es cualquier otra cosa o la URL no se puede leer. */
function internalClick(click: PointerClick, link: ClickedLink, pageUrl: string): { page: URL; target: URL } | null {
  if (click.button !== 0 || click.ctrlKey || click.metaKey || click.shiftKey || click.altKey) return null;
  if (link.href === null || link.download) return null;
  if (link.target && link.target !== "_self") return null;
  try {
    const page = new URL(pageUrl);
    const target = new URL(link.href, page);
    return target.origin === page.origin ? { page, target } : null;
  } catch {
    return null;
  }
}

const routeKey = (url: URL): string => url.pathname + url.search;

/**
 * Cuánto se espera antes de enseñar la barra: las navegaciones rápidas llegan antes y no parpadean. Medido en Edge contra el servidor de desarrollo, pasar de año en Liga 2 tarda ~0,28 s
 * (con 150 ms la barra asomaba, completaba y se desvanecía durante ~0,5 s: un destello que no ayuda) y en Liga 1 ~3 s; 400 ms deja las primeras sin barra y la señal de las segundas
 * llega bien antes de que alguien dude de que el clic funcionó.
 */
export const SHOW_DELAY_MS = 400;
/** Vencimiento de seguridad: si la página no llega en este tiempo (o nunca cambia la ruta) la barra se apaga sola en vez de quedarse pegada. */
export const MAX_PENDING_MS = 15000;
/** Hasta dónde crece la barra mientras espera; el resto es de la llegada de la página. */
export const PROGRESS_CEILING = 0.85;
/** Constante de tiempo del crecimiento: a 1,5 s lleva el 63 % del recorrido, a 3 s el 86 %. */
const PROGRESS_TAU_MS = 1500;

/** Fracción de la barra (0 a `PROGRESS_CEILING`) tras `elapsedMs` desde que empezó la espera: crece rápido al principio y desacelera sin llegar nunca al tope. */
export function progressAt(elapsedMs: number): number {
  if (!(elapsedMs > 0)) return 0;
  return PROGRESS_CEILING * (1 - Math.exp(-elapsedMs / PROGRESS_TAU_MS));
}

/** `idle`: nada pendiente. `waiting`: pendiente pero aún sin barra (demora). `showing`: la barra crece. `finishing`: llegó la página, se completa y se desvanece. */
export type PendingPhase = "idle" | "waiting" | "showing" | "finishing";
/** `start`: un clic o un envío inicia una navegación. `delay`: venció la demora. `arrive`: cambió la ruta (llegó la página). `expire`: venció la seguridad. `faded`: terminó el desvanecimiento. */
export type PendingEvent = "start" | "delay" | "arrive" | "expire" | "faded";

/**
 * Fase siguiente de la barra. Los eventos que no vienen a cuento (un temporizador rezagado, una llegada sin salida como el botón «atrás») se ignoran: la fase no cambia.
 * Otro `start` con la espera en marcha no la reinicia (la barra no retrocede); durante el desvanecimiento sí empieza una nueva.
 */
export function nextPhase(phase: PendingPhase, event: PendingEvent): PendingPhase {
  switch (phase) {
    case "idle":
      return event === "start" ? "waiting" : "idle";
    case "waiting":
      if (event === "delay") return "showing";
      return event === "arrive" || event === "expire" ? "idle" : "waiting";
    case "showing":
      return event === "arrive" || event === "expire" ? "finishing" : "showing";
    case "finishing":
      if (event === "faded") return "idle";
      return event === "start" ? "waiting" : "finishing";
  }
}
