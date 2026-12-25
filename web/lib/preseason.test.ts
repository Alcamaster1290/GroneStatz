import { assumptions, backtestLine, promotedText, barScale, joinNames, positionRange, rangeText, share, thousands, type PreseasonClub, type PreseasonData } from "./preseason";

function club(name: string, overrides: Partial<PreseasonClub> = {}): PreseasonClub {
  return {
    club_id: name, team_id: null, name, crest: null, color: null, source: "liga-1", in_dispute: false, points_mean: 20, points_low: 12, points_high: 28, position_mean: 2,
    p_first: 0.3, p_top_half: 0.5, p_bottom_half: 0.5, positions: [0.3, 0.4, 0.3], ...overrides,
  };
}

function data(overrides: Partial<PreseasonData> = {}): PreseasonData {
  return {
    liga: "liga-1", season: 2027, tournament: "Apertura", n_clubs: 3, n_sim: 40000, format: "todos-contra-todos-una-vuelta", disputed_out: [],
    params: { promoted_gamma: 0, promoted_offset: -100, sigma: 60 }, dispute_sensitivity: null,
    backtest: {
      temporadas: [2024, 2025, 2026],
      metodos: {
        modelo: { mae_puntos: 4.821, spearman: 0.689, brier_primero: 0.811, rps_puestos: 0.119 },
        todos_iguales: { mae_puntos: 7.011, spearman: 0, brier_primero: 0.945, rps_puestos: 0.176 },
        tabla_anterior: { mae_puntos: 5.092, spearman: 0.673, brier_primero: 1.333, rps_puestos: 0.191 },
      },
    },
    clubs: [club("A"), club("B", { source: "liga-2" }), club("C", { in_dispute: true })],
    ...overrides,
  };
}

describe("positionRange", () => {
  it("da los puestos del 80 % central: el primero que pasa del 10 % acumulado y el primero que llega al 90 %", () => {
    expect(positionRange([0.05, 0.1, 0.2, 0.3, 0.25, 0.1])).toEqual([2, 5]);
    expect(positionRange([0.3, 0.4, 0.3])).toEqual([1, 3]);
  });
  it("un club seguro de un puesto tiene un solo puesto", () => {
    expect(positionRange([0, 1, 0])).toEqual([2, 2]);
    expect(rangeText([2, 2])).toBe("2.º");
    expect(rangeText([1, 6])).toBe("1.º a 6.º");
  });
});

describe("share", () => {
  it("no redondea a 0 ni a 100 lo que no lo es", () => {
    expect(share(0)).toBe("0 %");
    expect(share(0.0005)).toBe("<1 %");
    expect(share(0.33)).toBe("33 %");
    expect(share(0.996)).toBe(">99 %");
    expect(share(1)).toBe("100 %");
  });
});

describe("textos", () => {
  it("separa los miles con un espacio que no se parte y une los nombres con «y»", () => {
    expect(thousands(40000)).toBe("40 000");
    expect(joinNames(["A"])).toBe("A");
    expect(joinNames(["A", "B", "C"])).toBe("A, B y C");
  });

  it("los supuestos nombran a los que suben, a los que están en disputa (dentro y fuera), el formato y que no hay calendario ni reglas", () => {
    const text = assumptions(data({ disputed_out: [{ club_id: "X", name: "Binacional" }] })).join(" ");
    expect(text).toContain("los 3 de la plantilla deportiva, 2 que siguen y B, que suben");
    expect(text).toContain("C se incluye aunque su plaza está en disputa");
    expect(text).toContain("Binacional no se incluye: su plaza sigue en disputa");
    expect(text).toContain("todos contra todos a una vuelta, como el Apertura 2026");
    expect(text).toContain("40 000 simulaciones");
    expect(text).toContain("no se calcula clasificación a torneos, finales ni descensos");
  });

  it("lo de los ascendidos sale del parámetro ajustado, no de un texto fijo", () => {
    expect(promotedText(data())).toBe(
      "Con los pocos ascendidos de 2024-2026 no se vio que su campaña en la Liga 2 ayudara a predecir: los que suben entran con la fuerza media de los ascendidos anteriores.",
    );
    expect(promotedText(data({ params: { promoted_gamma: 0.25, promoted_offset: -100, sigma: 60 } }))).toContain("pesa 25 %");
    expect(promotedText(data({ params: null }))).toContain("descuento");
  });

  it("si hay plazas en disputa dice cuánto cambiaría la tabla al resolverlas al revés", () => {
    const text = assumptions(data({ dispute_sensitivity: { out: ["C"], in: ["X"], max_points: 0.15, max_position: 0.07 } })).join(" ");
    expect(text).toContain("cambiarían como mucho 0,15 y su puesto esperado 0,07");
    expect(assumptions(data({ clubs: [club("A")], dispute_sensitivity: { out: [], in: [], max_points: 1, max_position: 1 } })).join(" ")).not.toContain("al revés");
  });

  it("sin disputas no las menciona", () => {
    const text = assumptions(data({ clubs: [club("A"), club("B")] })).join(" ");
    expect(text).not.toContain("disputa");
    expect(text).toContain("los 2 de la plantilla deportiva, 2 que siguen.");
  });

  it("la retroprueba se cuenta con las cifras de la respuesta y frente a las dos referencias", () => {
    const line = backtestLine(data());
    expect(line).toContain("los Aperturas 2024 a 2026");
    expect(line).toContain("4,8 puntos por club");
    expect(line).toContain("(7,0 si se supone a todos iguales)");
    expect(line).toContain("correlación de 0,69");
    expect(line).toContain("(0,67)");
    expect(backtestLine(data({ backtest: null }))).toBeNull();
  });

  it("la escala de las barras es la probabilidad mayor de toda la tabla", () => {
    expect(barScale([club("A", { positions: [0.2, 0.8] }), club("B", { positions: [0.9, 0.1] })])).toBe(0.9);
  });

  it("ningún texto nombra una fuente de datos", () => {
    const text = [...assumptions(data()), backtestLine(data())].join(" ").toLowerCase();
    for (const source of ["sofascore", "dechalaca", "transfermarkt"]) expect(text).not.toContain(source);
  });
});
