import { renderToStaticMarkup } from "react-dom/server";
import AdminMark from "./AdminMark";
import type { ResultOverride } from "@/lib/resultOverride";

const CHANGED: ResultOverride = { field: { home: 1, away: 1 }, official: { home: 0, away: 3 } };

describe("AdminMark", () => {
  it("pinta el asterisco con el marcador oficial en el tooltip y lo oculta a los lectores de pantalla", () => {
    expect(renderToStaticMarkup(<AdminMark override={CHANGED} />)).toBe(
      '<span aria-hidden="true" title="Resultado oficial 0 – 3">*</span><span class="sr-only">, resultado cambiado administrativamente</span>',
    );
  });

  it("para el lector de pantalla dice una sola vez que cambió: el asterisco visible no se lee", () => {
    const markup = renderToStaticMarkup(<AdminMark override={CHANGED} />);
    expect(markup.match(/resultado cambiado administrativamente/g)).toHaveLength(1);
    expect(markup.match(/\*/g)).toHaveLength(1);
    expect(markup.indexOf('aria-hidden="true"')).toBeLessThan(markup.indexOf("*"));
  });

  it.each([
    ["sin el campo (API anterior)", undefined],
    ["null", null],
    ["marcadores iguales", { field: { home: 2, away: 0 }, official: { home: 2, away: 0 } }],
    ["malformado", { field: { home: 1 }, official: { home: 0, away: 3 } } as unknown as ResultOverride],
  ])("no pinta nada %s", (_name, override) => {
    expect(renderToStaticMarkup(<AdminMark override={override} />)).toBe("");
  });
});
