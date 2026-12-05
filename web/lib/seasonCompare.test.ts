import { compareHref, compareSelection, defaultReference, gaSegments, METRIC_ORDER, metricCells, parseYears, readingOf, shortfall, signed, verdictTone } from "./seasonCompare";
import type { SeasonCompare, SeasonMetric } from "./types";

function metric(over: Partial<SeasonMetric> = {}): SeasonMetric {
  return {
    name: "ga",
    label: "Goles en contra",
    target_mean: 1.2647,
    reference_mean: 0.6095,
    diff: 0.6552,
    ci_low: 0.2745,
    ci_high: 1.0524,
    p_perm: 0.0004,
    p_perm_worse: 0.0004,
    p_mw: 0.0006,
    n_target: 34,
    n_reference: 105,
    higher_is_better: false,
    significant: true,
    direction: "peor",
    ...over,
  };
}

describe("parseYears", () => {
  const allowed = [2023, 2024, 2025, 2026];
  it("admite una lista separada por comas, la ordena y deduplica", () => {
    expect(parseYears("2025,2023,2025", allowed)).toEqual([2023, 2025]);
  });
  it("admite parámetros repetidos y comas dentro de ellos", () => {
    expect(parseYears(["2024", "2023,2026", "2024"], allowed)).toEqual([2023, 2024, 2026]);
  });
  it("ignora basura y temporadas fuera de las permitidas", () => {
    expect(parseYears("abc,2019, 2024 ,20245,2024.5,-2023,", allowed)).toEqual([2024]);
  });
  it("sin valor devuelve una lista vacía", () => {
    expect(parseYears(undefined, allowed)).toEqual([]);
    expect(parseYears("", allowed)).toEqual([]);
    expect(parseYears([], allowed)).toEqual([]);
  });
});

describe("defaultReference", () => {
  it("toma hasta las tres temporadas anteriores a la objetivo", () => {
    expect(defaultReference([2021, 2022, 2023, 2024, 2025, 2026], 2026)).toEqual([2023, 2024, 2025]);
    expect(defaultReference([2026, 2024, 2025], 2026)).toEqual([2024, 2025]);
  });
  it("sin anteriores toma las posteriores (hasta tres)", () => {
    expect(defaultReference([2020, 2021, 2022, 2023, 2024], 2020)).toEqual([2021, 2022, 2023]);
  });
  it("con una sola temporada no hay referencia posible", () => {
    expect(defaultReference([2026], 2026)).toEqual([]);
  });
});

describe("signed", () => {
  it("usa coma, el signo menos tipográfico y nunca da signo al cero", () => {
    expect(signed(0.655)).toBe("+0,66");
    expect(signed(-1.3512)).toBe("−1,35");
    expect(signed(-0.0009)).toBe("0,00");
    expect(signed(null)).toBe("—");
  });
});

describe("readingOf", () => {
  it("lee una métrica peor con su intervalo", () => {
    expect(readingOf(metric())).toBe("peor: +0,66 goles por partido en contra (IC95 +0,27 a +1,05)");
  });
  it("lee una métrica mejor donde más es mejor", () => {
    const m = metric({ name: "points", label: "Puntos", diff: 0.5, ci_low: 0.1, ci_high: 0.9, higher_is_better: true, direction: "mejor" });
    expect(readingOf(m)).toBe("mejor: +0,50 puntos por partido (IC95 +0,10 a +0,90)");
  });
  it("si el intervalo cruza el cero lo dice", () => {
    const m = metric({ name: "gd", label: "Diferencia de gol", diff: -0.5187, ci_low: -1.2523, ci_high: 0.259, higher_is_better: true, direction: "sin diferencia", significant: false });
    expect(readingOf(m)).toBe("sin diferencia: −0,52 goles por partido de diferencia (IC95 −1,25 a +0,26, cruza el cero)");
  });
  it("la portería a cero se lee en puntos porcentuales", () => {
    const m = metric({ name: "clean_sheet", label: "Portería a cero", diff: -0.1787, ci_low: -0.3348, ci_high: -0.0124, higher_is_better: true, direction: "peor" });
    expect(readingOf(m)).toBe("peor: −17,9 pp de partidos con portería a cero (IC95 −33,5 a −1,2)");
  });
  it("una métrica descriptiva no se juzga", () => {
    const m = metric({ name: "points_minus_xpts", label: "Puntos − xPts", diff: 0.03, ci_low: -0.4, ci_high: 0.44, higher_is_better: null, direction: "sin diferencia" });
    expect(readingOf(m)).toBe("descriptiva: +0,03 puntos por partido sobre los esperados (IC95 −0,40 a +0,44, cruza el cero)");
  });
  it("sin diferencia calculable no inventa cifras", () => {
    expect(readingOf(metric({ diff: null, ci_low: null, ci_high: null }))).toBe("sin datos suficientes para comparar");
  });
  it("sin intervalo da solo la diferencia", () => {
    expect(readingOf(metric({ ci_low: null, ci_high: null }))).toBe("peor: +0,66 goles por partido en contra (sin intervalo)");
  });
  it("una métrica desconocida usa su etiqueta", () => {
    expect(readingOf(metric({ name: "otra", label: "Otra cosa", diff: 1, ci_low: 0.5, ci_high: 1.5, direction: "mejor", higher_is_better: true }))).toBe("mejor: +1,00 en Otra cosa (IC95 +0,50 a +1,50)");
  });
});

describe("metricCells", () => {
  it("formatea promedios, diferencia e intervalo con coma", () => {
    expect(metricCells(metric())).toEqual({ target: "1,26", reference: "0,61", diff: "+0,66", ci: "+0,27 a +1,05" });
  });
  it("la portería a cero va en porcentaje", () => {
    const m = metric({ name: "clean_sheet", target_mean: 0.2647, reference_mean: 0.4434, diff: -0.1787, ci_low: -0.3348, ci_high: -0.0124 });
    expect(metricCells(m)).toEqual({ target: "26,5 %", reference: "44,3 %", diff: "−17,9 pp", ci: "−33,5 a −1,2 pp" });
  });
  it("con nulos pone guiones", () => {
    expect(metricCells(metric({ target_mean: null, reference_mean: null, diff: null, ci_low: null, ci_high: null }))).toEqual({ target: "—", reference: "—", diff: "—", ci: "—" });
  });
  it("los promedios negativos llevan el menos tipográfico", () => {
    expect(metricCells(metric({ name: "gd", target_mean: -0.5 })).target).toBe("−0,50");
  });
});

describe("METRIC_ORDER", () => {
  it("sigue el orden pedido", () => {
    expect(METRIC_ORDER).toEqual(["points", "gd", "gf", "ga", "xg", "xga", "xgd", "clean_sheet", "xpts"]);
  });
});

describe("shortfall", () => {
  it("nada que marcar si la métrica cubre todos los partidos", () => {
    expect(shortfall(metric(), 34, 105)).toBeNull();
  });
  it("marca el grupo al que le faltan partidos", () => {
    expect(shortfall(metric({ n_reference: 103 }), 34, 104)).toBe("con dato en 103 de 104 partidos de la referencia");
    expect(shortfall(metric({ n_target: 30, n_reference: 100 }), 34, 104)).toBe("con dato en 30 de 34 partidos del objetivo y 100 de 104 de la referencia");
  });
});

describe("verdictTone", () => {
  it("cada veredicto lleva su texto y una clase con borde y tinta", () => {
    expect(verdictTone("SÍ, peor", "firme")).toEqual({ label: "SÍ, peor", className: expect.stringContaining("text-loss") });
    expect(verdictTone("NO, mejor", "firme").className).toContain("text-win");
    expect(verdictTone("EN PARTE", "firme").className).toContain("var(--warn)");
    expect(verdictTone("sin diferencia distinguible", "firme").className).toContain("text-muted");
  });
  it("la frontera usa borde discontinuo y lo dice en la etiqueta", () => {
    const tone = verdictTone("SÍ, peor", "frontera");
    expect(tone.className).toContain("border-dashed");
    expect(tone.label).toBe("SÍ, peor (en la frontera)");
  });
});

type Decomposition = SeasonCompare["ga_decomposition"];
const base: Decomposition = { n_target: 34, n_reference: 105, gap: 0.6552, penalties: 0.1782, npxga: 0.2493, finishing: 0.2277, shares: { penales: 0.2719, xga_sin_penales: 0.3806, finalizacion: 0.3475 } };

describe("gaSegments", () => {
  it("reparte la brecha en tres partes con su porcentaje y ancho", () => {
    const result = gaSegments(base);
    expect(result.split).toBe(true);
    expect(result.mixedSigns).toBe(false);
    expect(result.parts.map((p) => [p.key, p.goals, p.share, Math.round(p.width)])).toEqual([
      ["penales", "+0,18", "27,2 %", 27],
      ["xga_sin_penales", "+0,25", "38,1 %", 38],
      ["finalizacion", "+0,23", "34,8 %", 35],
    ]);
  });
  it("con shares vacío solo da los goles", () => {
    const result = gaSegments({ ...base, gap: -0.032, penalties: -0.0188, npxga: -0.0097, finishing: -0.0034, shares: {} });
    expect(result.split).toBe(false);
    expect(result.parts.map((p) => [p.goals, p.share])).toEqual([["−0,02", null], ["−0,01", null], ["0,00", null]]);
  });
  it("con partes de signo opuesto el ancho sale del tamaño y lo avisa", () => {
    const result = gaSegments({ ...base, gap: 0.5, penalties: -0.1, npxga: 0.4, finishing: 0.2, shares: { penales: -0.2, xga_sin_penales: 0.8, finalizacion: 0.4 } });
    expect(result.mixedSigns).toBe(true);
    expect(result.parts.map((p) => p.share)).toEqual(["−20,0 %", "80,0 %", "40,0 %"]);
    expect(result.parts.reduce((sum, p) => sum + p.width, 0)).toBeCloseTo(100);
    expect(result.parts[0].width).toBeCloseTo((0.2 / 1.4) * 100);
  });
  it("con partes nulas no rompe", () => {
    const result = gaSegments({ ...base, gap: null, penalties: null, npxga: null, finishing: null, shares: {} });
    expect(result.split).toBe(false);
    expect(result.parts.map((p) => p.goals)).toEqual(["—", "—", "—"]);
  });
});

describe("compareHref", () => {
  it("conserva los parámetros y repite la referencia", () => {
    expect(compareHref("/equipos/2305-universitario", { season: "2026", torneo: "Apertura" }, 2026, [2023, 2024])).toBe(
      "/equipos/2305-universitario?season=2026&torneo=Apertura&objetivo=2026&referencia=2023&referencia=2024",
    );
  });
  it("ignora parámetros vacíos y quita el objetivo de la referencia", () => {
    expect(compareHref("/x", { season: undefined, objetivo: "2020" }, 2025, [2025, 2024])).toBe("/x?objetivo=2025&referencia=2024");
  });
});

describe("compareSelection", () => {
  const league = [2022, 2023, 2024, 2025, 2026];

  it("un club recién ascendido compara solo con las temporadas que jugó", () => {
    const pick = compareSelection({ clubSeasons: [2024, 2025, 2026], leagueSeasons: league, pageSeason: 2026 });
    expect(pick.target).toBe(2026);
    expect(pick.reference).toEqual([2024, 2025]); // no 2023, que el club no jugó
    expect(pick.options).toEqual([2024, 2025, 2026]);
    expect(pick.usedDefault).toBe(true);
  });

  it("un club con una sola temporada no tiene con qué comparar", () => {
    const pick = compareSelection({ clubSeasons: [2026], leagueSeasons: league, pageSeason: 2026 });
    expect(pick.reference).toEqual([]);
  });

  it("sin historial del club usa las temporadas de la liga", () => {
    const pick = compareSelection({ clubSeasons: [], leagueSeasons: league, pageSeason: 2026 });
    expect(pick.options).toEqual(league);
    expect(pick.reference).toEqual([2023, 2024, 2025]);
  });

  it("respeta lo elegido y saca el objetivo de la referencia", () => {
    const pick = compareSelection({ clubSeasons: league, leagueSeasons: league, pageSeason: 2026, objetivo: "2025", referencia: ["2025", "2024"] });
    expect(pick.target).toBe(2025);
    expect(pick.reference).toEqual([2024]);
    expect(pick.usedDefault).toBe(false);
  });

  it("si la referencia elegida queda vacía usa la de por omisión y lo dice", () => {
    const pick = compareSelection({ clubSeasons: league, leagueSeasons: league, pageSeason: 2026, objetivo: "2025", referencia: "2025" });
    expect(pick.reference).toEqual([2022, 2023, 2024]);
    expect(pick.usedDefault).toBe(true);
    expect(pick.emptiedByTarget).toBe(true);
  });

  it("ignora basura y años que el club no jugó", () => {
    const pick = compareSelection({ clubSeasons: [2024, 2025, 2026], leagueSeasons: league, pageSeason: 2026, objetivo: "abc", referencia: "2023,xyz,2024" });
    expect(pick.target).toBe(2026);
    expect(pick.reference).toEqual([2024]);
  });

  it("si la temporada de la ficha no está entre las del club, el objetivo es la última del club", () => {
    expect(compareSelection({ clubSeasons: [2024, 2025], leagueSeasons: league, pageSeason: 2026 }).target).toBe(2025);
  });
});
