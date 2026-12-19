import { COLOR_OUTLINE, cellDetail, colorOutline, isDarkFill, cellText, dominanceText, duelShare, duelWinner, forecastOddsText, inkOn, keepersOf, lastMatchTitleBefore, momentumLayout, penaltiesText, simulateFromMatchHref, strategyText, titleBeforeAfter, titleChangeText, tvMetrics } from "./matchView";
import { parseSimView } from "./simulator";
import type { MatchForecast, MatchPlayer, MatchStatMetric, StripMatch } from "./types";

const metric = (patch: Partial<MatchStatMetric> & { key: string }): MatchStatMetric => ({
  label: patch.key,
  unit: "",
  digits: 1,
  lower_is_better: false,
  home: null,
  away: null,
  ...patch,
});
const cell = (value: number, made: number | null = null, of: number | null = null) => ({ value, made, of });

describe("tvMetrics", () => {
  it("toma las estadísticas de la transmisión en su orden, aunque estén en grupos distintos", () => {
    const groups = [
      { group: "Resumen", metrics: [metric({ key: "fouls" }), metric({ key: "ballPossession" }), metric({ key: "passes" })] },
      { group: "Tiros", metrics: [metric({ key: "shotsOnGoal" })] },
    ];
    expect(tvMetrics(groups).map((item) => item.key)).toEqual(["ballPossession", "shotsOnGoal", "fouls"]);
  });
  it("un partido sin atajadas ni tiros al arco no las inventa", () => {
    expect(tvMetrics([{ group: "Resumen", metrics: [metric({ key: "cornerKicks" })] }]).map((item) => item.key)).toEqual(["cornerKicks"]);
    expect(tvMetrics([])).toEqual([]);
  });
});

describe("cellText y cellDetail", () => {
  it("un porcentaje lleva coma y su porcentaje, un conteo sus decimales y sin dato va un guion", () => {
    expect(cellText(cell(60), { unit: "%", digits: 1 })).toBe("60,0 %");
    expect(cellText(cell(0.4), { unit: "", digits: 2 })).toBe("0,40");
    expect(cellText(cell(11), { unit: "", digits: 1 })).toBe("11,0");
    expect(cellText(null, { unit: "", digits: 1 })).toBe("—");
  });
  it("«aciertos/intentos» solo si el dato los trae", () => {
    expect(cellDetail(cell(27.27, 6, 22))).toBe("6/22");
    expect(cellDetail(cell(60))).toBe("");
    expect(cellDetail(null)).toBe("");
  });
});

describe("duelShare y duelWinner", () => {
  it("la barra reparte el total entre los dos y no existe si falta un lado", () => {
    expect(duelShare({ home: cell(60), away: cell(40) })).toBeCloseTo(0.6);
    expect(duelShare({ home: cell(0), away: cell(0) })).toBe(0.5);
    expect(duelShare({ home: cell(5), away: null })).toBeNull();
  });
  it("gana quien tiene más, o menos si menos es mejor, y un empate no tiene ganador", () => {
    expect(duelWinner(metric({ key: "cornerKicks", home: cell(5), away: cell(2) }))).toBe("home");
    expect(duelWinner(metric({ key: "fouls", lower_is_better: true, home: cell(11), away: cell(12) }))).toBe("home");
    expect(duelWinner(metric({ key: "fouls", lower_is_better: true, home: cell(13), away: cell(12) }))).toBe("away");
    expect(duelWinner(metric({ key: "cornerKicks", home: cell(4), away: cell(4) }))).toBeNull();
    expect(duelWinner(metric({ key: "cornerKicks", home: cell(4), away: null }))).toBeNull();
  });
  it("dos porcentajes iguales al decimal que se muestra empatan", () => {
    expect(duelWinner(metric({ key: "ballPossession", unit: "%", home: cell(50.02), away: cell(49.98) }))).toBeNull();
  });
});

describe("momentumLayout", () => {
  const points = [
    { minute: 1, value: 40, smooth: 20 },
    { minute: 2, value: -20, smooth: 10 },
    { minute: 45.5, value: 10, smooth: 0 },
    { minute: 90.5, value: 0, smooth: -5 },
  ];

  it("el local queda sobre el eje y la visita bajo él, a escala del mayor impulso con el margen de Streamlit", () => {
    const layout = momentumLayout(points, 40, 700, 200);
    const [home, away] = layout.bars;
    expect(layout.yMax).toBeCloseTo(40 * 1.16);
    expect(home.y + home.height).toBeCloseTo(layout.mid); // sube desde el eje
    expect(away.y).toBeCloseTo(layout.mid); // baja desde el eje
    expect(home.height).toBeCloseTo((40 / layout.yMax) * 100);
    expect(away.height).toBeCloseTo((20 / layout.yMax) * 100);
  });
  it("con un impulso pequeño la escala no baja de 10", () => {
    expect(momentumLayout(points, 3, 700, 200).yMax).toBeCloseTo(10 * 1.16);
  });
  it("las barras no se solapan ni dejan huecos, también con los bloques de descuento", () => {
    const { bars } = momentumLayout(points, 40, 700, 200);
    for (let index = 1; index < bars.length; index += 1) {
      expect(bars[index].x).toBeCloseTo(bars[index - 1].x + bars[index - 1].width);
    }
    expect(bars.every((bar) => bar.width > 0)).toBe(true);
  });
  it("un impulso cero no dibuja altura y el eje x llega al descuento del segundo tiempo", () => {
    const layout = momentumLayout(points, 40, 700, 200);
    expect(layout.bars[3].height).toBe(0);
    expect(layout.xMax).toBeCloseTo(91);
    expect(layout.x(0)).toBe(0);
    expect(layout.x(layout.xMax)).toBeCloseTo(700);
  });
  it("la línea suavizada tiene un punto por minuto", () => {
    expect(momentumLayout(points, 40, 700, 200).line.split(" ")).toHaveLength(4);
  });
  it("un solo punto o ninguno no rompe la geometría", () => {
    expect(momentumLayout([{ minute: 1, value: 5, smooth: 5 }], 5, 700, 200).bars[0].width).toBeGreaterThan(0);
    expect(momentumLayout([], 0, 700, 200).bars).toEqual([]);
  });
});

describe("dominanceText", () => {
  it("dice quién llevó el impulso y en cuántos minutos", () => {
    expect(dominanceText({ home: 51, away: 40, neutral: 1 }, "Huancayo", "Universitario")).toBe("Dominó Huancayo: Huancayo llevó el impulso en 51 de 92 minutos y Universitario en 40.");
    expect(dominanceText({ home: 10, away: 30, neutral: 0 }, "A", "B")).toContain("Dominó B");
    expect(dominanceText({ home: 20, away: 20, neutral: 0 }, "A", "B")).toContain("repartido");
    expect(dominanceText(null, "A", "B")).toBe("Sin curva de impulso.");
  });
});

describe("keepersOf", () => {
  const player = (patch: Partial<MatchPlayer> & { player_id: number }): MatchPlayer => ({
    name: `J${patch.player_id}`,
    photo: null,
    team_id: 1,
    position: "G",
    minutesplayed: 90,
    goals: 0,
    assists: 0,
    saves: 3,
    rating: 6.5,
    ...patch,
  });

  it("solo los arqueros del equipo que jugaron, el de más minutos primero", () => {
    const players = [player({ player_id: 1, minutesplayed: 30 }), player({ player_id: 2, minutesplayed: 60, saves: null }), player({ player_id: 3, position: "D" }), player({ player_id: 4, team_id: 2 }), player({ player_id: 5, minutesplayed: 0 })];
    expect(keepersOf(players, 1)).toEqual([
      { player_id: 2, name: "J2", minutes: 60, saves: null },
      { player_id: 1, name: "J1", minutes: 30, saves: 3 },
    ]);
  });
  it("sin equipo no hay arqueros", () => {
    expect(keepersOf([player({ player_id: 1 })], undefined)).toEqual([]);
  });
});

describe("strategyText", () => {
  it("nombra cómo se eligió la alineación", () => {
    expect(strategyText("titulares")).toBe("los titulares");
    expect(strategyText("minutos")).toBe("los 11 con más minutos");
    expect(strategyText("todos")).toBe("los 11 con más toques");
    expect(strategyText("sin datos")).toBe("sin datos");
  });
});

describe("COLOR_OUTLINE", () => {
  it("mixes at least half of the ink, which keeps the border at 3:1 or more on both themes (30% gave 1.9:1 on light and 2.4:1 on dark)", () => {
    const share = Number(/var\(--ink\) (\d+)%/.exec(COLOR_OUTLINE)?.[1]);
    expect(share).toBeGreaterThanOrEqual(50);
  });
});

describe("isDarkFill y colorOutline", () => {
  it("un color que no llega a 3:1 contra el fondo oscuro (el azul de Alianza Lima) es oscuro y lleva borde blanco", () => {
    for (const color of ["#112548", "#000000", "#0b1f4d"]) {
      expect(isDarkFill(color)).toBe(true);
      expect(colorOutline(color)).toBe("#ffffff");
    }
  });
  it("los demás colores (claros, rojos, variables de respaldo) conservan el borde de siempre", () => {
    for (const color of ["#e6e879", "#cc0000", "#ff8200", "var(--cmp-1)", "no es un color"]) {
      expect(isDarkFill(color)).toBe(false);
      expect(colorOutline(color)).toBe(COLOR_OUTLINE);
    }
  });
});

describe("inkOn", () => {
  it("is dark on a light club color (Universitario) and white on a dark one (Alianza Lima)", () => {
    expect(inkOn("#e6e879")).toBe("#111827");
    expect(inkOn("#112548")).toBe("#ffffff");
  });
  it("picks whichever of dark or white has the better contrast, so mid tones get the dark ink (Ayacucho, Alianza Atlético, Sport Boys, ADT)", () => {
    for (const color of ["#ff8200", "#599bfd", "#ff65b4", "#87a0eb", "#ed7d31", "#eb8282"]) expect(inkOn(color)).toBe("#111827");
    for (const color of ["#cc0000", "#112548", "#008700", "#913c6e", "#000000", "#e51c1c"]) expect(inkOn(color)).toBe("#ffffff");
  });
  it("uses the ink token of a fallback variable, whose tone changes with the theme (light tones in dark mode need dark ink)", () => {
    for (const n of [1, 2, 3, 4]) expect(inkOn(`var(--cmp-${n})`)).toBe(`var(--cmp-${n}-ink)`);
    expect(inkOn("#8a8f98")).toBe("#111827"); // el gris neutro es un hex como cualquiera
  });
});

describe("penaltiesText", () => {
  it("says who won the shootout of a match that ended level", () => {
    expect(penaltiesText({ home: 4, away: 5 })).toBe("Penales 4–5");
  });
  it("says nothing when there was no shootout", () => {
    expect(penaltiesText(undefined)).toBeNull();
    expect(penaltiesText(null)).toBeNull();
  });
});

describe("la predicción previa del partido", () => {
  const forecast: MatchForecast = {
    p_home: 0.4865, p_draw: 0.2967, p_away: 0.2168, p_title_home_before: 0.62, p_title_away_before: 0.05, p_title_home_after: 1, p_title_away_after: 0,
    as_of: "2026-11-22T15:00:00", as_of_estimated: false, model_version: "elo-asof-1",
  };
  it("el 1X2 se rotula como lo de antes del partido; sin predicción (o con una API anterior) no hay texto", () => {
    expect(forecastOddsText(forecast)).toBe("Antes del partido: 1 49 % · X 30 % · 2 22 %");
    expect(forecastOddsText(null)).toBeNull();
    expect(forecastOddsText(undefined)).toBeNull();
  });
  it("la probabilidad de título de cada lado, antes y después, y el texto de su recorrido", () => {
    expect(titleBeforeAfter(forecast, "home")).toEqual({ before: 0.62, after: 1 });
    expect(titleBeforeAfter(forecast, "away")).toEqual({ before: 0.05, after: 0 });
    expect(titleBeforeAfter(null, "home")).toBeNull();
    expect(titleChangeText({ before: 0.62, after: 1 })).toBe("62,0 % → 100,0 %");
    expect(titleChangeText({ before: 0.62, after: null })).toBe("62,0 % antes del partido"); // aún no se juega: no hay después
  });
  it("simular desde un partido parte de la fecha anterior SIN fijar los resultados reales (con ellos el torneo ya está decidido)", () => {
    const url = simulateFromMatchHref({ season: 2026, tournament: "Clausura", round_number: 17 });
    expect(url).toBe("/simulador?season=2026&torneo=Clausura&fecha=16");
    const view = parseSimView(Object.fromEntries(new URL(url!, "http://x").searchParams.entries()), 2026, "Apertura");
    expect(view).toEqual({ season: 2026, tournament: "Clausura", round: 16, real: false, picks: {} });
    expect(simulateFromMatchHref({ season: 2026, tournament: "Clausura", round_number: 1 })).toBe("/simulador?season=2026&torneo=Clausura&fecha=0");
    expect(simulateFromMatchHref({ season: 2026, tournament: "Clausura", round_number: null })).toBeNull();
    expect(simulateFromMatchHref({ season: 2026, tournament: "Clausura", round_number: 0 })).toBeNull();
  });
  it("la ficha del equipo saca la probabilidad de antes de su último partido jugado (sin anulados), en orden de fecha", () => {
    const game = (match_id: number, date: string, result: StripMatch["result"], p_title_before: number | null, status: string | null = null) => ({ match_id, date, result, p_title_before, status }) as StripMatch;
    const games = [game(3, "2026-11-22T15:00:00", "G", 0.62), game(2, "2026-11-30T15:00:00", null, 0.7), game(1, "2026-11-15T15:00:00", "E", 0.4), game(4, "2026-11-25T15:00:00", "P", 0.9, "annulled")];
    expect(lastMatchTitleBefore(games)).toBe(0.62);
    expect(lastMatchTitleBefore([])).toBeNull();
    expect(lastMatchTitleBefore([game(1, "2026-11-15T15:00:00", "E", null)])).toBeNull();
  });
});
