import { type ClickedLink, type PointerClick, startsNavigation } from "./navPending";

/** Lo que se recuerda del enlace activado: la etiqueta (`aria-label`) de su `nav` y su texto, que es lo que identifica al enlace en la página nueva. */
export interface FocusMemo {
  nav: string;
  text: string;
}

/** El enlace pulsado y dónde está: el `aria-label` del `nav` más cercano (o `null`) y si ese `nav` está dentro de `<main>`. */
export interface MemoLink extends ClickedLink {
  text: string;
  nav: string | null;
  inMain: boolean;
}

/** Un enlace de la página nueva, como lo ve `pickLink`: su texto y si es el de la página actual (`aria-current="page"`). */
export interface NavLink {
  text: string;
  current: boolean;
}

/** Cuánto vive un recuerdo desde el clic: cubre la API lenta (~3 s) con holgura; el recuerdo de un clic que no cambió nada (la pestaña ya activa) no se queda esperando para siempre. */
export const FOCUS_TTL_MS = 15000;
/** Cuánto se reintenta, desde que cambió la ruta, mientras el `nav` aún no existe (la página se está transmitiendo). */
export const FOCUS_RETRY_MS = 2000;

/** Texto de un enlace sin los espacios y saltos de línea que deja el JSX. */
export function normalizeText(text: string): string {
  return text.replace(/\s+/g, " ").trim();
}

/**
 * ¿Se recuerda este clic para devolver el foco al enlace cuando llegue la página nueva? Solo si inicia una navegación (`startsNavigation`: clic principal sin modificadores, mismo origen,
 * sin `target` ni `download`, otra ruta o consulta) y el enlace está en un `nav` con etiqueta dentro de `<main>`: los selectores de la página (temporada, torneo, fase…). Los menús
 * del encabezado viven en el layout, no se remontan y no pierden el foco; el resto de los enlaces (fichas, partidos) llevan a otra página y no hay a dónde devolver nada.
 */
export function memoFromClick(click: PointerClick, link: MemoLink, pageUrl: string): FocusMemo | null {
  if (!link.nav || !link.inMain) return null;
  const text = normalizeText(link.text);
  if (text === "") return null;
  return startsNavigation(click, link, pageUrl) ? { nav: link.nav, text } : null;
}

/** El índice del enlace al que devolver el foco: el primero que es la página actual y cuyo texto es el recordado; `-1` si todavía no está. */
export function pickLink(links: readonly NavLink[], memo: FocusMemo): number {
  return links.findIndex((link) => link.current && normalizeText(link.text) === memo.text);
}

const MODIFIER_KEYS = new Set(["Shift", "Control", "Alt", "Meta", "AltGraph", "CapsLock"]);

/** ¿Pulsar esta tecla anula el recuerdo? Cualquiera menos las modificadoras solas: Tab, una flecha o una letra significan que el usuario ya decidió dónde estar. */
export function forgetsOnKey(key: string): boolean {
  return !MODIFIER_KEYS.has(key);
}

export type FocusStep = "focus" | "retry" | "forget";

/**
 * Qué hacer en cada intento de devolver el foco. Todos los tiempos son del mismo reloj (`performance.now()`):
 * `clickedAt` el clic, `changedAt` cuando cambió la ruta, `now` el intento. `focusFree` es que el foco está en el `body` (o en nada): si el usuario ya lo movió a otro elemento, nunca se
 * lo quitamos. `found` es que el enlace recordado ya está en la página.
 */
export function focusStep(input: { clickedAt: number; changedAt: number; now: number; focusFree: boolean; found: boolean }): FocusStep {
  if (input.now - input.clickedAt > FOCUS_TTL_MS) return "forget";
  if (!input.focusFree) return "forget";
  if (input.found) return "focus";
  return input.now - input.changedAt >= FOCUS_RETRY_MS ? "forget" : "retry";
}
