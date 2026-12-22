import { renderToStaticMarkup } from "react-dom/server";
import ThemeToggle from "./ThemeToggle";

describe("botón de tema", () => {
  const html = renderToStaticMarkup(<ThemeToggle />);

  it("es un botón con nombre accesible y sin estado hasta que el navegador sabe cuál es el tema", () => {
    expect(html).toMatch(/^<button type="button"/);
    expect(html).toContain("Tema oscuro");
    expect(html).not.toContain("aria-pressed");
  });

  it("lleva los dos iconos y la hoja de estilos muestra el que corresponde (sin saltos al cargar)", () => {
    expect(html).toContain("theme-icon-moon");
    expect(html).toContain("theme-icon-sun");
    expect(html.match(/aria-hidden="true"/g)).toHaveLength(2);
  });

  it("no nombra las fuentes de los datos", () => {
    expect(html.toLowerCase()).not.toMatch(/sofascore|dechalaca|transfermarkt/);
  });
});
