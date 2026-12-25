import { MAX_PENDING_MS, nextPhase, PROGRESS_CEILING, progressAt, returnsToPage, routeOf, SHOW_DELAY_MS, startsNavigation, type ClickedLink, type PendingEvent, type PendingPhase, type PointerClick } from "./navPending";

const PAGE = "http://127.0.0.1:3000/liga/2026/Clausura?cond=Local#tabla";
const PLAIN: PointerClick = { button: 0, ctrlKey: false, metaKey: false, shiftKey: false, altKey: false };
const link = (href: string | null, extra: Partial<ClickedLink> = {}): ClickedLink => ({ href, target: null, download: false, ...extra });

describe("startsNavigation: ¿este clic inicia una navegación que tarda en llegar?", () => {
  it("un clic izquierdo normal sobre un enlace interno a otra ruta, sí", () => {
    expect(startsNavigation(PLAIN, link("/liga/2025/Clausura"), PAGE)).toBe(true);
  });
  it("una URL relativa se resuelve contra la página actual", () => {
    expect(startsNavigation(PLAIN, link("../2025/Clausura"), PAGE)).toBe(true);
    expect(startsNavigation(PLAIN, link("Apertura"), PAGE)).toBe(true);
    expect(startsNavigation(PLAIN, link("?cond=Visita"), PAGE)).toBe(true); // misma ruta, otra consulta
  });
  it("una URL absoluta del mismo origen, sí", () => {
    expect(startsNavigation(PLAIN, link("http://127.0.0.1:3000/estado"), PAGE)).toBe(true);
  });

  it.each([["Ctrl", { ctrlKey: true }], ["Cmd", { metaKey: true }], ["Mayús", { shiftKey: true }], ["Alt", { altKey: true }]])("con %s no: el navegador abre otra pestaña o descarga", (_name, modifier) => {
    expect(startsNavigation({ ...PLAIN, ...modifier }, link("/estado"), PAGE)).toBe(false);
  });
  it.each([[1, "central"], [2, "derecho"]])("el botón %s (%s) no", (button) => {
    expect(startsNavigation({ ...PLAIN, button }, link("/estado"), PAGE)).toBe(false);
  });

  it("target=_blank no; tampoco un nombre de ventana ni _top o _parent", () => {
    for (const target of ["_blank", "_top", "_parent", "ventana"]) expect(startsNavigation(PLAIN, link("/estado", { target }), PAGE)).toBe(false);
  });
  it("target=_self o vacío sí", () => {
    expect(startsNavigation(PLAIN, link("/estado", { target: "_self" }), PAGE)).toBe(true);
    expect(startsNavigation(PLAIN, link("/estado", { target: "" }), PAGE)).toBe(true);
  });
  it("un enlace con download no", () => {
    expect(startsNavigation(PLAIN, link("/datos.csv", { download: true }), PAGE)).toBe(false);
  });

  it("otro origen no (otro dominio, otro puerto, otro protocolo)", () => {
    expect(startsNavigation(PLAIN, link("https://example.com/"), PAGE)).toBe(false);
    expect(startsNavigation(PLAIN, link("http://127.0.0.1:3001/estado"), PAGE)).toBe(false);
    expect(startsNavigation(PLAIN, link("https://127.0.0.1:3000/estado"), PAGE)).toBe(false);
    expect(startsNavigation(PLAIN, link("//example.com/estado"), PAGE)).toBe(false);
  });
  it("mailto:, tel: y javascript: no", () => {
    for (const href of ["mailto:a@b.pe", "tel:+51999999999", "javascript:void(0)"]) expect(startsNavigation(PLAIN, link(href), PAGE)).toBe(false);
  });

  it("la misma URL no (no hay a dónde ir)", () => {
    expect(startsNavigation(PLAIN, link("/liga/2026/Clausura?cond=Local"), PAGE)).toBe(false);
    expect(startsNavigation(PLAIN, link(PAGE), PAGE)).toBe(false);
  });
  it("si solo cambia el #hash no: es saltar dentro de la misma página", () => {
    expect(startsNavigation(PLAIN, link("#goleadores"), PAGE)).toBe(false);
    expect(startsNavigation(PLAIN, link("/liga/2026/Clausura?cond=Local#otro"), PAGE)).toBe(false);
    expect(startsNavigation(PLAIN, link("#"), PAGE)).toBe(false);
  });
  it("la misma ruta con otra consulta sí, y la misma consulta en otra ruta también", () => {
    expect(startsNavigation(PLAIN, link("/liga/2026/Clausura"), PAGE)).toBe(true); // se quita la consulta
    expect(startsNavigation(PLAIN, link("/liga/2026/Apertura?cond=Local"), PAGE)).toBe(true);
  });
  it("sin href, o con una URL imposible de leer, no", () => {
    expect(startsNavigation(PLAIN, link(null), PAGE)).toBe(false);
    expect(startsNavigation(PLAIN, link("http://"), PAGE)).toBe(false);
    expect(startsNavigation(PLAIN, link("/estado"), "no es una url")).toBe(false);
  });
  it("una codificación distinta de la misma ruta es la misma ruta", () => {
    expect(startsNavigation(PLAIN, link("/equipos/Alianza Lima"), "http://127.0.0.1:3000/equipos/Alianza%20Lima")).toBe(false);
  });
});

describe("returnsToPage: ¿este clic vuelve a la página que ya se mira? (Next descarta la navegación pendiente y la ruta no llega a cambiar)", () => {
  it("un clic normal a la misma ruta y consulta, sí, con o sin #hash", () => {
    expect(returnsToPage(PLAIN, link("/liga/2026/Clausura?cond=Local"), PAGE)).toBe(true);
    expect(returnsToPage(PLAIN, link("#goleadores"), PAGE)).toBe(true);
    expect(returnsToPage(PLAIN, link(PAGE), PAGE)).toBe(true);
  });
  it("otra ruta o consulta no: ahí decide startsNavigation", () => {
    expect(returnsToPage(PLAIN, link("/liga/2025/Clausura"), PAGE)).toBe(false);
    expect(returnsToPage(PLAIN, link("/liga/2026/Clausura"), PAGE)).toBe(false); // sin la consulta es otra URL
  });
  it("lo que no es una navegación de la app no, aunque apunte a la misma ruta", () => {
    for (const modifier of [{ ctrlKey: true }, { metaKey: true }, { shiftKey: true }, { altKey: true }, { button: 1 }, { button: 2 }]) expect(returnsToPage({ ...PLAIN, ...modifier }, link(PAGE), PAGE)).toBe(false);
    expect(returnsToPage(PLAIN, link(PAGE, { target: "_blank" }), PAGE)).toBe(false);
    expect(returnsToPage(PLAIN, link(PAGE, { download: true }), PAGE)).toBe(false);
    expect(returnsToPage(PLAIN, link("http://127.0.0.1:3001/liga/2026/Clausura?cond=Local"), PAGE)).toBe(false);
    expect(returnsToPage(PLAIN, link(null), PAGE)).toBe(false);
    expect(returnsToPage(PLAIN, link(PAGE), "no es una url")).toBe(false);
  });
  it("un clic normal sobre un enlace interno es exactamente una de las dos: inicia una navegación o vuelve a la página", () => {
    for (const href of ["/liga/2025/Clausura", "/liga/2026/Clausura?cond=Local", "#x", "?cond=Visita", "/estado"]) {
      expect(startsNavigation(PLAIN, link(href), PAGE) !== returnsToPage(PLAIN, link(href), PAGE)).toBe(true);
    }
  });
});

describe("routeOf: la ruta y la consulta, sin origen ni #hash", () => {
  it("normaliza", () => {
    expect(routeOf("http://127.0.0.1:3000/jugadores?season=2026#x")).toBe("/jugadores?season=2026");
    expect(routeOf("/equipos/Alianza Lima", "http://127.0.0.1:3000/")).toBe("/equipos/Alianza%20Lima");
    expect(routeOf("/")).toBeNull(); // sin base no se puede resolver
  });
});

describe("progressAt: la barra crece con desaceleración y nunca llega al tope", () => {
  it("empieza en cero", () => {
    expect(progressAt(0)).toBe(0);
    expect(progressAt(-50)).toBe(0);
  });
  it("crece siempre, y cada tramo de igual duración avanza menos que el anterior", () => {
    const samples = [0, 250, 500, 1000, 2000, 3000, 5000, 8000, 15000].map(progressAt);
    for (let i = 1; i < samples.length; i++) expect(samples[i]).toBeGreaterThan(samples[i - 1]);
    const steps = [0, 500, 1000, 1500, 2000, 2500, 3000].map(progressAt);
    const gains = steps.slice(1).map((value, i) => value - steps[i]);
    for (let i = 1; i < gains.length; i++) expect(gains[i]).toBeLessThan(gains[i - 1]);
  });
  it("se queda por debajo del 85 %, incluso pasado el vencimiento", () => {
    expect(PROGRESS_CEILING).toBeCloseTo(0.85, 5);
    for (const ms of [100, 1000, 3000, 10000, MAX_PENDING_MS, 60000, 1e9]) expect(progressAt(ms)).toBeLessThanOrEqual(PROGRESS_CEILING);
    expect(progressAt(MAX_PENDING_MS)).toBeGreaterThan(0.8); // y se nota que casi llegó
  });
  it("a los 500 ms ya es visible con holgura y a los 3 s (la API lenta) pasa del 70 %", () => {
    expect(progressAt(500)).toBeGreaterThan(0.15);
    expect(progressAt(3000)).toBeGreaterThan(0.7);
  });
});

describe("nextPhase: la máquina de estados de la barra", () => {
  const run = (start: PendingPhase, ...events: PendingEvent[]) => events.reduce(nextPhase, start);
  it("la demora existe (nada de destellos en las rápidas) pero es corta (la lenta no queda sin señal)", () => {
    expect(SHOW_DELAY_MS).toBeGreaterThanOrEqual(150);
    expect(SHOW_DELAY_MS).toBeLessThanOrEqual(500);
    expect(MAX_PENDING_MS).toBeGreaterThanOrEqual(10000);
    expect(MAX_PENDING_MS).toBeLessThanOrEqual(20000);
  });
  it("una navegación rápida llega antes de la demora y la barra nunca se muestra", () => {
    expect(run("idle", "start")).toBe("waiting");
    expect(run("idle", "start", "arrive")).toBe("idle");
  });
  it("una lenta pasa la demora, se muestra y al llegar la página se completa y se desvanece", () => {
    expect(run("idle", "start", "delay")).toBe("showing");
    expect(run("idle", "start", "delay", "arrive")).toBe("finishing");
    expect(run("idle", "start", "delay", "arrive", "faded")).toBe("idle");
  });
  it("el vencimiento de seguridad apaga la barra esté o no a la vista", () => {
    expect(run("idle", "start", "expire")).toBe("idle");
    expect(run("idle", "start", "delay", "expire")).toBe("finishing"); // se desvanece, no se completa
  });
  it("otro clic mientras espera no reinicia la barra: sigue en la misma fase", () => {
    expect(run("idle", "start", "start")).toBe("waiting");
    expect(run("idle", "start", "delay", "start")).toBe("showing");
  });
  it("un clic durante el desvanecimiento empieza una navegación nueva", () => {
    expect(run("idle", "start", "delay", "arrive", "start")).toBe("waiting");
  });
  it("llegar sin que nada empezara (atrás y adelante, router.push de otro componente) no enciende nada", () => {
    expect(run("idle", "arrive")).toBe("idle");
    expect(run("idle", "expire")).toBe("idle");
    expect(run("idle", "delay")).toBe("idle"); // un temporizador que llega tarde
    expect(run("idle", "faded")).toBe("idle");
  });
  it("un temporizador rezagado no cambia nada fuera de su fase", () => {
    expect(run("showing", "delay")).toBe("showing");
    expect(run("finishing", "delay")).toBe("finishing");
    expect(run("waiting", "faded")).toBe("waiting");
    expect(run("showing", "faded")).toBe("showing");
    expect(run("finishing", "arrive")).toBe("finishing");
    expect(run("finishing", "expire")).toBe("finishing");
  });
});
