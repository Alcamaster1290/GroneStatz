import { renderToStaticMarkup } from "react-dom/server";
import AdminFootnote from "./AdminFootnote";
import { ADMIN_FOOTNOTE } from "@/lib/adminResult";
import type { ResultOverride } from "@/lib/resultOverride";

const CHANGED: ResultOverride = { field: { home: 1, away: 1 }, official: { home: 0, away: 3 } };
const SAME: ResultOverride = { field: { home: 2, away: 0 }, official: { home: 2, away: 0 } };

describe("AdminFootnote", () => {
  it("pone el pie atenuado con el texto exacto cuando hay una fila con el resultado cambiado", () => {
    expect(renderToStaticMarkup(<AdminFootnote rows={[{ result_override: null }, { result_override: CHANGED }]} />)).toBe(`<p class="mt-2 text-xs text-muted">${ADMIN_FOOTNOTE}</p>`);
  });

  it("sale una sola vez aunque haya varias filas marcadas, no una por fila", () => {
    const markup = renderToStaticMarkup(<AdminFootnote rows={[{ result_override: CHANGED }, { result_override: CHANGED }, { result_override: CHANGED }]} />);
    expect(markup.match(/<p /g)).toHaveLength(1);
    expect(markup.match(/\(\*\)/g)).toHaveLength(1);
  });

  it.each([
    ["sin filas", []],
    ["con una API anterior, sin el campo", [{}, {}]],
    ["con todas en null", [{ result_override: null }, { result_override: null }]],
    ["con marcadores iguales", [{ result_override: SAME }]],
    ["con un cambio malformado", [{ result_override: { field: { home: 1 }, official: { home: 0, away: 3 } } as unknown as ResultOverride }]],
  ])("no pone el pie %s", (_name, rows) => {
    expect(renderToStaticMarkup(<AdminFootnote rows={rows} />)).toBe("");
  });
});
