import { bestTeams, perMatchRows, rankingColumn, shownDigits, worstTeams, type ColumnSpec } from "./leagueBest";
import type { LeagueRow } from "./types";

const row = (team_id: number, values: Partial<LeagueRow>): LeagueRow =>
  ({ pos: team_id, team_id, name: `Club ${team_id}`, color: null, crest: null, level: null, pj: 10, pts: 0, eff: null, gf: 0, gc: 0, dg: 0, xg: null, xga: null, possession: null, shots: null, shots_on_target: null, corners: null, saves: null, fouls: null, yellow: null, red: null, n_stats: 10, ...values }) as LeagueRow;

const goals: ColumnSpec = { key: "gf", kind: "goals", digits: [2, 0], better: "max" };
const conceded: ColumnSpec = { key: "gc", kind: "goals", digits: [2, 0], better: "min" };
const ids = (set: Set<number>) => [...set].sort((a, b) => a - b);

describe("bestTeams", () => {
  it("marks the highest value when more is better and the lowest when less is better", () => {
    const rows = [row(1, { gf: 1.5, gc: 1.2 }), row(2, { gf: 2.1, gc: 0.9 }), row(3, { gf: 1.8, gc: 1.4 })];
    expect(ids(bestTeams(rows, goals, "promedio"))).toEqual([2]);
    expect(ids(bestTeams(rows, conceded, "promedio"))).toEqual([2]);
    expect(ids(bestTeams([row(1, { gc: 1 }), row(2, { gc: 3 })], conceded, "total"))).toEqual([1]);
  });

  it("marks every club tied at the best once rounded to the decimals shown", () => {
    // 1,84 y 1,81 se muestran como 1,8 con un decimal: empatan
    const column: ColumnSpec = { key: "xg", kind: "decimal", digits: [1, 1], better: "max" };
    expect(ids(bestTeams([row(1, { xg: 1.84 }), row(2, { xg: 1.81 }), row(3, { xg: 1.2 })], column, "promedio"))).toEqual([1, 2]);
    expect(ids(bestTeams([row(1, { xg: 1.84 }), row(2, { xg: 1.86 })], column, "promedio"))).toEqual([2]);
  });

  it("uses the decimals of the view: averages and totals round differently", () => {
    const rows = [row(1, { gf: 1.6 }), row(2, { gf: 1.4 })];
    expect(shownDigits(goals, "promedio")).toBe(2);
    expect(shownDigits(goals, "total")).toBe(0);
    // como totales se muestran 2 y 1 si llegaran con decimales: 1,6 → 2 gana a 1,4 → 1
    expect(ids(bestTeams(rows, goals, "total"))).toEqual([1]);
  });

  it("possession is always an average, whatever the view", () => {
    const column: ColumnSpec = { key: "possession", kind: "decimal", digits: [1, 1], better: "max" };
    expect(shownDigits(column, "total")).toBe(1);
  });

  it("compares percentages at the decimal shown in percent", () => {
    const column: ColumnSpec = { key: "eff", kind: "percent", better: "max" };
    expect(shownDigits(column, "promedio")).toBe(1);
    expect(ids(bestTeams([row(1, { eff: 0.7239 }), row(2, { eff: 0.7251 }), row(3, { eff: 0.5 })], column, "promedio"))).toEqual([2]);
    expect(bestTeams([row(1, { eff: 0.72501 }), row(2, { eff: 0.72504 })], column, "promedio").size).toBe(0); // los dos se muestran 72,5 %: no hay un mejor
  });

  it("marks nothing when a column cannot be compared, has fewer than two values or all are equal", () => {
    expect(bestTeams([row(1, { pj: 10 }), row(2, { pj: 12 })], { key: "pj", kind: "count", better: null }, "promedio").size).toBe(0);
    expect(bestTeams([row(1, { xg: 1.5 }), row(2, { xg: null })], { key: "xg", kind: "decimal", digits: [2, 1], better: "max" }, "promedio").size).toBe(0);
    expect(bestTeams([row(1, { red: 0 }), row(2, { red: 0 }), row(3, { red: 0 })], { key: "red", kind: "decimal", digits: [2, 0], better: "min" }, "promedio").size).toBe(0);
    expect(bestTeams([], goals, "promedio").size).toBe(0);
  });

  it("ignores missing values without breaking the rest of the column", () => {
    const column: ColumnSpec = { key: "shots", kind: "decimal", digits: [1, 0], better: "max" };
    expect(ids(bestTeams([row(1, { shots: null }), row(2, { shots: 12.5 }), row(3, { shots: 14.2 })], column, "promedio"))).toEqual([3]);
  });

  it("shows signed goal difference and counts without decimals", () => {
    expect(shownDigits({ key: "dg", kind: "signed", better: "max" }, "promedio")).toBe(0);
    expect(ids(bestTeams([row(1, { dg: -3 }), row(2, { dg: 12 }), row(3, { dg: 12 })], { key: "dg", kind: "signed", better: "max" }, "total"))).toEqual([2, 3]);
  });
});

describe("worstTeams", () => {
  it("is the opposite end of the column: the lowest when more is better and the highest when less is better", () => {
    const rows = [row(1, { gf: 1.5, gc: 1.2 }), row(2, { gf: 2.1, gc: 0.9 }), row(3, { gf: 1.8, gc: 1.4 })];
    expect(ids(worstTeams(rows, goals, "promedio"))).toEqual([1]);
    expect(ids(worstTeams(rows, conceded, "promedio"))).toEqual([3]);
  });

  it("marks every club tied at the worst once rounded to what is shown", () => {
    const column: ColumnSpec = { key: "red", kind: "decimal", digits: [2, 0], better: "min" };
    expect(ids(worstTeams([row(1, { red: 0.47 }), row(2, { red: 0.471 }), row(3, { red: 0.06 })], column, "promedio"))).toEqual([1, 2]);
  });

  it("is never the same club as the best, and nothing is marked when all are equal", () => {
    const rows = [row(1, { gf: 1 }), row(2, { gf: 2 }), row(3, { gf: 3 })];
    const best = bestTeams(rows, goals, "total");
    const worst = worstTeams(rows, goals, "total");
    expect([...best].some((id) => worst.has(id))).toBe(false);
    expect(worstTeams([row(1, { gf: 2 }), row(2, { gf: 2 })], goals, "total").size).toBe(0);
  });

  it("marks nothing in a column that cannot be compared or with fewer than two values", () => {
    expect(worstTeams([row(1, { pj: 10 }), row(2, { pj: 12 })], { key: "pj", kind: "count", better: null }, "promedio").size).toBe(0);
    expect(worstTeams([row(1, { xg: 1.5 }), row(2, { xg: null })], { key: "xg", kind: "decimal", digits: [2, 1], better: "max" }, "promedio").size).toBe(0);
  });
});

describe("perMatchRows", () => {
  it("turns the points and the goal difference, which are totals in every view, into values per match", () => {
    const [a, b] = perMatchRows([row(1, { pj: 10, pts: 20, dg: 5 }), row(2, { pj: 4, pts: 9, dg: -2 })]);
    expect([a.pts, a.dg]).toEqual([2, 0.5]);
    expect([b.pts, b.dg]).toEqual([2.25, -0.5]);
  });

  it("leaves every other column as it comes and has no value without matches", () => {
    const [a, b] = perMatchRows([row(1, { pj: 10, pts: 20, gf: 1.5, eff: 0.67 }), row(2, { pj: 0, pts: 0, dg: 0 })]);
    expect([a.gf, a.eff, a.pj]).toEqual([1.5, 0.67, 10]);
    expect(Number.isNaN(b.pts)).toBe(true);
  });
});

describe("the colors are decided per match played", () => {
  it("a club with fewer matches is not the worst in points just for having played less", () => {
    const rows = perMatchRows([row(1, { pj: 14, pts: 37 }), row(2, { pj: 4, pts: 6 }), row(3, { pj: 5, pts: 5 })]);
    const points = rankingColumn({ key: "pts", kind: "count", better: "max" });
    expect(ids(bestTeams(rows, points, "total"))).toEqual([1]); // 2,64 por partido
    expect(ids(worstTeams(rows, points, "total"))).toEqual([3]); // 1,00 por partido: no el 2, que tiene menos puntos pero 1,50 por partido
  });

  it("compares points and goal difference with two decimals and leaves the other columns as they are", () => {
    expect(shownDigits(rankingColumn({ key: "pts", kind: "count", better: "max" }), "total")).toBe(2);
    expect(shownDigits(rankingColumn({ key: "dg", kind: "signed", better: "max" }), "promedio")).toBe(2);
    expect(rankingColumn(goals)).toBe(goals);
  });
});
