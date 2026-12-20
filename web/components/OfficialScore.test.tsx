import { renderToStaticMarkup } from "react-dom/server";
import OfficialScore from "./OfficialScore";
import { overrideView } from "@/lib/resultOverride";

const view = overrideView({ field: { home: 1, away: 1 }, official: { home: 0, away: 3 } });

function html(): string {
  if (!view) throw new Error("la vista debería existir");
  return renderToStaticMarkup(<OfficialScore view={view} scoreClassName="text-3xl" />);
}

describe("OfficialScore", () => {
  it("tacha el marcador de cancha y solo ese: el oficial no va dentro del tachado", () => {
    const markup = html();
    expect(markup).toContain('<s class="text-base">1 – 1</s>');
    expect(markup.match(/<s[ >]/g)).toHaveLength(1);
    const struck = markup.slice(markup.indexOf("<s "), markup.indexOf("</s>"));
    expect(struck).not.toContain("0 – 3");
  });

  it("pone el rótulo, el oficial en el tamaño que le dé la página y la frase «en cancha, anulado»", () => {
    const markup = html();
    expect(markup).toContain("Resultado oficial");
    expect(markup).toContain("num font-semibold text-3xl");
    expect(markup).toContain("en cancha, anulado");
    expect(markup.indexOf("Resultado oficial")).toBeLessThan(markup.indexOf("0 – 3"));
    expect(markup.indexOf("0 – 3")).toBeLessThan(markup.indexOf("<s "));
  });

  it("para lectores de pantalla dice cada dato una sola vez: el oficial con palabras, el de cancha como anulado, y oculta lo visual repetido", () => {
    const markup = html();
    expect(markup).toContain('<span aria-hidden="true">0 – 3</span><span class="sr-only">0 a 3</span>'); // el marcador visible se oculta, su lectura no
    expect(markup).toContain('aria-hidden="true"><s'); // la línea del tachado se oculta
    expect(markup).toContain('<p class="sr-only">Resultado en cancha 1 a 1, anulado</p>');
    expect(markup).not.toContain("aria-label"); // un <p> no admite nombre accesible
  });
});
