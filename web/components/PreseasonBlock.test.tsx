import { renderToStaticMarkup } from "react-dom/server";
import PreseasonBlock from "./PreseasonBlock";
import type { PreseasonClub, PreseasonData } from "@/lib/preseason";

function club(name: string, positions: number[], overrides: Partial<PreseasonClub> = {}): PreseasonClub {
  return {
    club_id: name, team_id: null, name, crest: null, color: "#123456", source: "liga-1", in_dispute: false, points_mean: 30.04, points_low: 22, points_high: 38, position_mean: 1.5,
    p_first: positions[0], p_top_half: 0.9, p_bottom_half: 0.1, positions, ...overrides,
  };
}

const DATA: PreseasonData = {
  liga: "liga-1", season: 2027, tournament: "Apertura", n_clubs: 4, n_sim: 40000, format: "todos-contra-todos-una-vuelta", backtest: null, disputed_out: [],
  params: { promoted_gamma: 0, promoted_offset: -100, sigma: 60 }, dispute_sensitivity: null,
  clubs: [
    club("Alfa", [0.6, 0.3, 0.1, 0]),
    club("Beta", [0.3, 0.4, 0.2, 0.1], { in_dispute: true }),
    club("Gamma", [0.1, 0.2, 0.4, 0.3]),
    club("Delta", [0, 0.1, 0.3, 0.6], { source: "liga-2", p_first: 0.0004 }),
  ],
};

describe("PreseasonBlock", () => {
  it("sin datos no pinta nada", () => {
    expect(renderToStaticMarkup(<PreseasonBlock data={null} />)).toBe("");
    expect(renderToStaticMarkup(<PreseasonBlock data={{ ...DATA, clubs: [] }} />)).toBe("");
  });

  it("es una tabla semántica: título, leyenda oculta, encabezados de columna y el club como encabezado de fila", () => {
    const html = renderToStaticMarkup(<PreseasonBlock data={DATA} />);
    expect(html).toContain('<h2 id="simulacion"');
    expect(html).toContain("Apertura 2027: tabla simulada");
    expect(html).toContain('<caption class="sr-only">');
    expect(html.match(/<th scope="col"/g)).toHaveLength(7);
    expect(html.match(/<th scope="row"/g)).toHaveLength(4);
    expect(html).toContain("1.º a 2.º"); // la columna de la mitad de arriba se rotula con sus puestos
  });

  it("marca al que sube y al de la plaza en disputa, y no redondea a 0 % una probabilidad pequeña", () => {
    const html = renderToStaticMarkup(<PreseasonBlock data={DATA} />);
    expect(html).toContain(">Sube<");
    expect(html).toContain(">Plaza en disputa<");
    expect(html).toContain("&lt;1 %");
    expect(html).toContain("30,0"); // puntos con coma decimal
    expect(html).toContain("(22–38)");
  });

  it("las barras de puestos dicen su rango con palabras y pintan en acento solo el 80 % central", () => {
    const html = renderToStaticMarkup(<PreseasonBlock data={DATA} />);
    const alfa = html.slice(html.indexOf(">Alfa<"), html.indexOf(">Beta<")); // la fila de Alfa (los supuestos de arriba también nombran a Beta)
    expect(alfa).toContain('aria-label="En al menos 8 de cada 10 simulaciones termina entre el 1.º y el 2.º puesto"'); // 0,6 + 0,3 llega al 90 % en el 2.º
    expect(alfa.match(/fill="var\(--accent\)"/g)).toHaveLength(2);
    const gamma = html.slice(html.indexOf(">Gamma<"), html.indexOf(">Delta<"));
    expect(gamma).toContain("entre el 2.º y el 4.º puesto"); // el 1.º reúne justo el 10 % de abajo: queda fuera del 80 % central
    expect(gamma.match(/fill="var\(--accent\)"/g)).toHaveLength(3);
  });

  it("los supuestos están a la vista, no escondidos", () => {
    const html = renderToStaticMarkup(<PreseasonBlock data={DATA} />);
    expect(html).toContain("No hay calendario");
    expect(html).toContain("no se puede comprobar si estos porcentajes están bien calibrados");
    expect(html).toContain("fijada por diseño");
    expect(html).toContain("al menos 8 de cada 10 simulaciones.");
    expect(html).not.toContain("<details");
  });
});
