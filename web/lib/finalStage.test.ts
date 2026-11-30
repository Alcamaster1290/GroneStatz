import { aggregateGoals, finalApiPath, finalHref, finalHypotheses, legPick, parseFinalPicks, reasonText, stateText } from "./finalStage";
import type { FinalLeg, FinalTie, Team } from "./types";

const team = (id: number, name: string): Team => ({ team_id: id, name, full_name: null, color: null, level: null, stadium: null, department: null, region: null, crest: null });
const A = team(1, "Alfa");
const B = team(2, "Beta");
const leg = (number: number, home: Team, away: Team, score: [number, number] | null, extra: Partial<FinalLeg> = {}): FinalLeg => ({
  number,
  match_id: null,
  date: null,
  status: null,
  home,
  away,
  score: score ? { home: score[0], away: score[1] } : null,
  pens: null,
  source: score ? "real" : null,
  pickable: true,
  odds: null,
  ...extra,
});
const tie = (legs: FinalLeg[], extra: Partial<FinalTie> = {}): FinalTie => ({ id: "final", stage: "Final", purpose: "title", a: A, b: B, a_from: null, b_from: null, legs, winner: null, reason: null, advance: [], ...extra });

describe("parseFinalPicks", () => {
  it("lee k_<llave>_<partido> con L, E o V", () => {
    expect(parseFinalPicks({ k_semi1_2: "L", k_final_1: "V", k_fase2_2: "E", season: "2026", torneo: "Llaves" })).toEqual({ "semi1.2": "L", "final.1": "V", "fase2.2": "E" });
  });
  it("ignora lo inválido: otro partido, otro valor o varios valores", () => {
    expect(parseFinalPicks({ k_semi1_3: "L", k_semi1_1: "X", k_final_2: ["V", "L"], k_FINAL_1: "L", m5: "L" })).toEqual({ "final.2": "V" });
  });
});

describe("hipótesis, ruta y enlace", () => {
  it("cada opción es un marcador mínimo, en orden", () => {
    expect(finalHypotheses({ "semi1.2": "V", "final.1": "L", "semi1.1": "E" })).toBe("final.1:1-0,semi1.1:0-0,semi1.2:0-1");
    expect(finalHypotheses({})).toBe("");
  });
  it("la API recibe solo lo elegido", () => {
    expect(finalApiPath(2026, {})).toBe("/v1/seasons/2026/final-stage");
    expect(finalApiPath(2026, { "semi1.2": "L" })).toBe("/v1/seasons/2026/final-stage?h=semi1.2%3A1-0");
  });
  it("el enlace de la pantalla se puede volver a leer igual", () => {
    const url = finalHref(2026, { "semi1.2": "L", "final.1": "V" });
    expect(url).toBe("/simulador?season=2026&torneo=Llaves&k_semi1_2=L&k_final_1=V");
    expect(parseFinalPicks(Object.fromEntries(new URL(url, "http://x").searchParams.entries()))).toEqual({ "semi1.2": "L", "final.1": "V" });
  });
});

describe("legPick", () => {
  it("solo una hipótesis es una opción: lo real o lo simulado es la base", () => {
    expect(legPick(leg(1, A, B, [2, 0]))).toBeNull();
    expect(legPick(leg(1, A, B, [1, 0], { source: "hipotesis" }))).toBe("L");
    expect(legPick(leg(1, A, B, [0, 0], { source: "hipotesis" }))).toBe("E");
    expect(legPick(leg(1, A, B, [0, 1], { source: "hipotesis" }))).toBe("V");
    expect(legPick(leg(1, A, B, null))).toBeNull();
  });
});

describe("aggregateGoals", () => {
  it("suma los goles de cada equipo sin importar quién fue local", () => {
    expect(aggregateGoals(tie([leg(1, B, A, [1, 0]), leg(2, A, B, [2, 0])]))).toEqual({ a: 2, b: 1 });
  });
  it("sin los dos marcadores o sin los dos equipos no hay global", () => {
    expect(aggregateGoals(tie([leg(1, B, A, [1, 0]), leg(2, A, B, null)]))).toBeNull();
    expect(aggregateGoals(tie([leg(1, B, A, [1, 0]), leg(2, A, B, [2, 0])], { b: null }))).toBeNull();
  });
});

describe("reasonText y stateText", () => {
  it("los penales llevan la tanda", () => {
    expect(reasonText(tie([leg(1, A, B, [1, 1]), leg(2, B, A, [3, 3], { pens: { home: 4, away: 5 } })], { reason: "penales" }))).toBe("penales (4–5)");
    expect(reasonText(tie([], { reason: "diferencia de gol" }))).toBe("diferencia de gol");
  });
  it("dice dónde está la fase final", () => {
    const base = { season: 2026, ties: [] as FinalTie[] };
    expect(stateText({ ...base, status: "pending" })).toContain("todavía no terminan");
    expect(stateText({ ...base, status: "ok", state: "not_started", outcome: "playoffs" })).toContain("todavía no empieza");
    expect(stateText({ ...base, status: "ok", state: "in_progress", outcome: "playoffs" })).toContain("en juego");
    expect(stateText({ ...base, status: "ok", state: "complete", outcome: "same_winner" })).toContain("campeón sin jugar llaves");
    expect(stateText({ ...base, ties: [tie([])], status: "ok", state: "complete", outcome: "same_winner" })).toContain("subcampeonato");
  });
});
