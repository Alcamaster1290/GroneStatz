import { MAX_GOALS, apiPath, clearScenario, deltaPoints, deltaText, groupByRound, goalsOf, parseGoals, hypothesesParam, parseSimView, pickOf, realText, roundLabel, simHref, simParams } from "./simulator";
import type { SimFixture } from "./types";

describe("parseSimView", () => {
  it("sin parámetros usa la temporada y el torneo por omisión, sin fecha ni hipótesis", () => {
    expect(parseSimView({}, 2026, "Clausura")).toEqual({ season: 2026, tournament: "Clausura", round: null, real: false, picks: {} });
  });
  it("lee temporada, torneo, fecha, base real y las hipótesis m<partido>", () => {
    const view = parseSimView({ season: "2025", torneo: "Apertura", fecha: "7", real: "1", m15362077: "L", m15362080: "V", m5: "E" }, 2026, "Clausura");
    expect(view).toEqual({ season: 2025, tournament: "Apertura", round: 7, real: true, picks: { 15362077: "L", 15362080: "V", 5: "E" } });
  });
  it("la fecha 0 es válida (antes del torneo)", () => {
    expect(parseSimView({ fecha: "0" }, 2026, "Clausura").round).toBe(0);
  });
  it("un valor inválido vuelve al valor por defecto: la página no se rompe por un enlace viejo", () => {
    const view = parseSimView({ season: "abc", torneo: "Acumulada", fecha: "-3", real: "si", m1: "X", m2: "", mabc: "L", m3: ["V", "L"] }, 2026, "Clausura");
    expect(view).toEqual({ season: 2026, tournament: "Clausura", round: null, real: false, picks: { 3: "V" } });
  });
  it("la fecha decimal no vale", () => {
    expect(parseSimView({ fecha: "3.5" }, 2026, "Clausura").round).toBeNull();
  });
});

describe("hypothesesParam y apiPath", () => {
  it("cada opción es un marcador mínimo, en orden de partido", () => {
    expect(hypothesesParam({ 20: "V", 3: "L", 11: "E" })).toBe("3:1-0,11:0-0,20:0-1");
    expect(hypothesesParam({})).toBe("");
  });
  it("la ruta de la API lleva solo lo que se aparta del valor por defecto", () => {
    expect(apiPath({ season: 2026, tournament: "Clausura", round: null, real: false, picks: {} })).toBe("/v1/seasons/2026/simulator?tournament=Clausura");
    expect(apiPath({ season: 2025, tournament: "Apertura", round: 0, real: true, picks: { 9: "L" } })).toBe("/v1/seasons/2025/simulator?tournament=Apertura&round=0&real=true&h=9%3A1-0");
  });
});

describe("simParams y simHref", () => {
  it("la URL de la pantalla conserva el escenario y se puede volver a leer igual", () => {
    const view = { season: 2026, tournament: "Clausura", round: 13, real: true, picks: { 17488787: "V" as const } };
    const url = simHref(view);
    expect(url).toBe("/simulador?season=2026&torneo=Clausura&fecha=13&real=1&m17488787=V");
    const query = Object.fromEntries(new URL(url, "http://x").searchParams.entries());
    expect(parseSimView(query, 1, "Apertura")).toEqual(view);
  });
  it("sin fecha ni base real no las escribe", () => {
    expect(simParams({ season: 2026, tournament: "Apertura", round: null, real: false, picks: {} })).toEqual({ season: 2026, torneo: "Apertura", fecha: undefined, real: undefined });
  });
  it("borrar el escenario quita hipótesis y base real pero conserva el torneo y la fecha", () => {
    expect(clearScenario({ season: 2026, tournament: "Clausura", round: 13, real: true, picks: { 1: "L" } })).toEqual({ season: 2026, tournament: "Clausura", round: 13, real: false, picks: {} });
  });
});

const fixture = (fixed: SimFixture["fixed"], real: SimFixture["real"] = null): Pick<SimFixture, "fixed" | "real"> => ({ fixed, real });

describe("pickOf", () => {
  it("una hipótesis es una opción; la base (Elo o resultado real) no", () => {
    expect(pickOf(fixture({ home: 1, away: 0, source: "hipotesis" }))).toBe("L");
    expect(pickOf(fixture({ home: 0, away: 0, source: "hipotesis" }))).toBe("E");
    expect(pickOf(fixture({ home: 0, away: 1, source: "hipotesis" }))).toBe("V");
    expect(pickOf(fixture({ home: 3, away: 0, source: "real" }))).toBeNull();
    expect(pickOf(fixture(null))).toBeNull();
  });
});

describe("deltaText", () => {
  it("lleva flecha y signo, con coma decimal", () => {
    expect(deltaText(7.04)).toBe("▲ +7,0 pp");
    expect(deltaText(-23.64)).toBe("▼ −23,6 pp");
  });
  it("menos de una décima es sin cambio", () => {
    expect(deltaText(0.04)).toBe("sin cambio");
    expect(deltaText(-0.04)).toBe("sin cambio");
    expect(deltaText(0)).toBe("sin cambio");
  });
  it("el cambio se mide en puntos porcentuales", () => {
    expect(deltaPoints(0.19, 0.426)).toBeCloseTo(-23.6);
  });
});

describe("textos y agrupación", () => {
  it("la fecha 0 es antes del torneo", () => {
    expect(roundLabel(0)).toBe("Antes del torneo");
    expect(roundLabel(13)).toBe("Tras la fecha 13");
  });
  it("el resultado real solo si ya se jugó", () => {
    expect(realText(fixture(null, { home: 2, away: 1 }))).toBe("2–1");
    expect(realText(fixture(null, null))).toBe("");
  });
  it("agrupa por fecha en orden y deja al final lo que no tiene fecha", () => {
    const groups = groupByRound([{ round: 15, id: "a" }, { round: null, id: "z" }, { round: 14, id: "b" }, { round: 15, id: "c" }]);
    expect(groups.map((group) => [group.round, group.fixtures.map((item) => item.id)])).toEqual([[14, ["b"]], [15, ["a", "c"]], [null, ["z"]]]);
  });
});

describe("marcador en goles", () => {
  it("dos campos con valor fijan el marcador y mandan sobre el botón", () => {
    const view = parseSimView({ m7: "V", m7h: "2", m7a: "1", m9h: "0", m9a: "0" }, 2026, "Clausura");
    expect(view.picks).toEqual({ 7: "2-1", 9: "0-0" });
  });
  it("ignora campos vacíos, a medias, negativos, decimales o enormes", () => {
    const view = parseSimView({ m1h: "", m1a: "", m2h: "3", m3h: "-1", m3a: "0", m4h: "1.5", m4a: "1", m5h: "99", m5a: "0", m6h: "x", m6a: "1", m8: "L", m8h: "", m8a: "2" }, 2026, "Clausura");
    expect(view.picks).toEqual({ 8: "L" });
  });
  it("la API recibe el marcador tal cual", () => {
    expect(hypothesesParam({ 3: "L", 11: "2-1", 20: "0-3" })).toBe("3:1-0,11:2-1,20:0-3");
  });
  it("el enlace conserva el marcador y se vuelve a leer igual", () => {
    const view = { season: 2026, tournament: "Clausura", round: null, real: false, picks: { 5: "3-2", 8: "V" } } as ReturnType<typeof parseSimView>;
    const params = simParams(view);
    expect(params).toMatchObject({ m5h: 3, m5a: 2, m8: "V" });
    expect(params).not.toHaveProperty("m5");
    const query = Object.fromEntries(new URL(simHref(view), "http://x").searchParams.entries());
    expect(parseSimView(query, 1, "Apertura")).toEqual(view);
  });
  it("el botón activo solo es 1, X o 2 con marcadores mínimos; otro marcador se enseña en los campos", () => {
    const fixed = (home: number, away: number) => ({ fixed: { home, away, source: "hipotesis" as const } });
    expect(pickOf(fixed(1, 0))).toBe("L");
    expect(pickOf(fixed(0, 0))).toBe("E");
    expect(pickOf(fixed(0, 1))).toBe("V");
    expect(pickOf(fixed(2, 1))).toBeNull();
    expect(goalsOf(fixed(2, 1))).toEqual({ home: 2, away: 1 });
    expect(goalsOf(fixed(1, 0))).toBeNull();
  });
});

describe("parseGoals limit", () => {
  it("accepts up to the same maximum the API does (15), so a score the page lets you type is never an error page", () => {
    expect(MAX_GOALS).toBe(15);
    expect(parseGoals("15")).toBe(15);
    expect(parseGoals("16")).toBeNull();
  });
});
