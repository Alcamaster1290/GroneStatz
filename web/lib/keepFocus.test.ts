import { FOCUS_RETRY_MS, FOCUS_TTL_MS, focusStep, forgetsOnKey, memoFromClick, normalizeText, pickLink, type FocusMemo, type MemoLink } from "./keepFocus";
import type { PointerClick } from "./navPending";

const PAGE = "http://127.0.0.1:3000/liga/2026/Clausura";
const PLAIN: PointerClick = { button: 0, ctrlKey: false, metaKey: false, shiftKey: false, altKey: false };
const TAB: MemoLink = { href: "/liga/2025/Clausura", target: null, download: false, text: "2025", nav: "Temporada", inMain: true };

describe("memoFromClick: ¿se recuerda este clic para devolver el foco?", () => {
  it("un enlace de un nav con etiqueta dentro de main: se recuerda el nav y el texto", () => {
    expect(memoFromClick(PLAIN, TAB, PAGE)).toEqual({ nav: "Temporada", text: "2025" });
  });
  it("el texto se normaliza (espacios y saltos de línea de JSX)", () => {
    expect(memoFromClick(PLAIN, { ...TAB, text: "  Siguiente\n   partido " }, PAGE)).toEqual({ nav: "Temporada", text: "Siguiente partido" });
  });
  it("sin nav con etiqueta, o con el nav fuera de main (el encabezado), no", () => {
    expect(memoFromClick(PLAIN, { ...TAB, nav: null }, PAGE)).toBeNull();
    expect(memoFromClick(PLAIN, { ...TAB, nav: "" }, PAGE)).toBeNull();
    expect(memoFromClick(PLAIN, { ...TAB, nav: "Principal", inMain: false }, PAGE)).toBeNull();
  });
  it("sin texto no hay con qué reconocer el enlace", () => {
    expect(memoFromClick(PLAIN, { ...TAB, text: "  \n " }, PAGE)).toBeNull();
  });
  it.each([["Ctrl", { ctrlKey: true }], ["Cmd", { metaKey: true }], ["Mayús", { shiftKey: true }], ["Alt", { altKey: true }], ["botón central", { button: 1 }]])("con %s no", (_name, extra) => {
    expect(memoFromClick({ ...PLAIN, ...extra }, TAB, PAGE)).toBeNull();
  });
  it("target, download, otro origen y la misma URL no", () => {
    expect(memoFromClick(PLAIN, { ...TAB, target: "_blank" }, PAGE)).toBeNull();
    expect(memoFromClick(PLAIN, { ...TAB, download: true }, PAGE)).toBeNull();
    expect(memoFromClick(PLAIN, { ...TAB, href: "https://example.com/2025" }, PAGE)).toBeNull();
    expect(memoFromClick(PLAIN, { ...TAB, href: "/liga/2026/Clausura#tabla" }, PAGE)).toBeNull();
  });
});

describe("pickLink: qué enlace se enfoca entre varios", () => {
  const memo: FocusMemo = { nav: "Temporada", text: "2025" };
  it("el enlace con aria-current cuyo texto coincide", () => {
    expect(pickLink([{ text: "2027", current: false }, { text: "2025", current: true }, { text: "2024", current: false }], memo)).toBe(1);
  });
  it("si el de igual texto no es el actual (todavía no se pintó el nuevo), no hay", () => {
    expect(pickLink([{ text: "2026", current: true }, { text: "2025", current: false }], memo)).toBe(-1);
  });
  it("si el actual tiene otro texto, no hay", () => {
    expect(pickLink([{ text: "2026", current: true }, { text: "2025", current: false }], { nav: "Temporada", text: "2024" })).toBe(-1);
  });
  it("sin enlaces, no hay", () => {
    expect(pickLink([], memo)).toBe(-1);
  });
  it("con dos coincidencias (el mismo nav pintado dos veces) toma la primera", () => {
    expect(pickLink([{ text: "2025", current: true }, { text: "2025", current: true }], memo)).toBe(0);
  });
  it("compara el texto normalizado", () => {
    expect(pickLink([{ text: " 2025\n", current: true }], memo)).toBe(0);
  });
});

describe("forgetsOnKey: otra tecla significa que el usuario ya decidió dónde está", () => {
  it("las teclas modificadoras solas no cuentan", () => {
    for (const key of ["Shift", "Control", "Alt", "Meta", "AltGraph", "CapsLock"]) expect(forgetsOnKey(key)).toBe(false);
  });
  it("cualquier otra sí (Tab, flechas, letras, Enter sobre otro enlace)", () => {
    for (const key of ["Tab", "ArrowDown", "a", "Enter", "Escape", " "]) expect(forgetsOnKey(key)).toBe(true);
  });
});

describe("normalizeText", () => {
  it("junta espacios y recorta", () => {
    expect(normalizeText(" a \n  b\t c ")).toBe("a b c");
  });
});

describe("focusStep: qué hacer en cada intento", () => {
  const base = { clickedAt: 1000, changedAt: 4000, now: 4000, focusFree: true, found: true };

  it("el foco cayó al body y el enlace ya está: enfocar", () => {
    expect(focusStep(base)).toBe("focus");
  });
  it("el foco cayó al body y el nav todavía no existe: reintentar", () => {
    expect(focusStep({ ...base, found: false })).toBe("retry");
    expect(focusStep({ ...base, found: false, now: 4000 + FOCUS_RETRY_MS - 1 })).toBe("retry");
  });
  it("pasados ~2 s sin que aparezca el enlace: olvidar", () => {
    expect(focusStep({ ...base, found: false, now: 4000 + FOCUS_RETRY_MS })).toBe("forget");
  });
  it("si el usuario ya movió el foco, nunca se lo quita: olvidar, haya o no enlace", () => {
    expect(focusStep({ ...base, focusFree: false })).toBe("forget");
    expect(focusStep({ ...base, focusFree: false, found: false })).toBe("forget");
  });
  it("un recuerdo vencido se olvida aunque el foco esté libre (el clic fue a la pestaña activa, o la página no cambió)", () => {
    expect(focusStep({ ...base, now: 1000 + FOCUS_TTL_MS + 1 })).toBe("forget");
    expect(focusStep({ ...base, changedAt: 1000 + FOCUS_TTL_MS, now: 1000 + FOCUS_TTL_MS + 5 })).toBe("forget");
  });
  it("los plazos son los pedidos: reintento de ~2 s y vencimiento mayor que la API lenta", () => {
    expect(FOCUS_RETRY_MS).toBe(2000);
    expect(FOCUS_TTL_MS).toBeGreaterThanOrEqual(10000);
  });
});
