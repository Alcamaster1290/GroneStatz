import { cellText, historyRows, pool } from "./history";
import type { AltitudeSplit, ContextRow, TeamHistorySeason } from "./types";

const split = (wins: number, draws: number, losses: number, goals = 0): AltitudeSplit => {
  const played = wins + draws + losses;
  return { played, wins, draws, losses, points: 3 * wins + draws, pct: played ? (3 * wins + draws) / (3 * played) : null, goals_for: goals, goals_against: goals };
};
const level = (key: string, record: AltitudeSplit): ContextRow => ({ key, ...record });
const season = (year: number, over: Partial<TeamHistorySeason> = {}): TeamHistorySeason => ({
  season: year,
  base_altitude_m: 100,
  altitude: { llano: split(0, 0, 0), altura: split(0, 0, 0), unknown: 0 },
  rival_level: [],
  importance: [],
  unknown_level: 0,
  unknown_importance: 0,
  ...over,
});

describe("pool", () => {
  it("adds up every season and recomputes the share of points from the sum, not from the shares", () => {
    const total = pool([split(1, 0, 3), split(3, 0, 0), null]);
    expect(total).toMatchObject({ played: 7, wins: 4, draws: 0, losses: 3, points: 12 });
    expect(total.pct).toBeCloseTo(12 / 21); // no el promedio de 25 % y 100 %
  });

  it("has no share without matches", () => {
    expect(pool([])).toMatchObject({ played: 0, pct: null });
    expect(pool([null, split(0, 0, 0)]).pct).toBeNull();
  });

  it("adds goals too", () => {
    expect(pool([split(1, 0, 0, 2), split(0, 1, 0, 3)])).toMatchObject({ goals_for: 5, goals_against: 5 });
  });
});

describe("cellText", () => {
  it("is a dash when there were no matches and otherwise the share with the matches behind it", () => {
    expect(cellText(split(0, 0, 0))).toEqual({ main: "—", sub: "" });
    expect(cellText(null)).toEqual({ main: "—", sub: "" });
    expect(cellText(split(1, 1, 0))).toEqual({ main: "67 %", sub: "2 PJ" });
  });
});

describe("historyRows", () => {
  it("builds altitude rows, one per band, with a cell per season and the pooled total", () => {
    const rows = historyRows("altitud", [
      season(2025, { altitude: { llano: split(1, 0, 1), altura: split(2, 0, 0), unknown: 0 } }),
      season(2026, { altitude: { llano: split(0, 0, 2), altura: split(1, 1, 0), unknown: 0 } }),
    ]);
    expect(rows.map((row) => row.key)).toEqual(["llano", "altura"]);
    expect(rows[0].label).toBe("En el llano");
    expect(rows[0].cells.map((cell) => cell.season)).toEqual([2025, 2026]);
    expect(rows[0].total).toMatchObject({ played: 4, wins: 1, losses: 3, points: 3 });
    expect(rows[1].total).toMatchObject({ played: 4, points: 10 });
  });

  it("keeps the rival levels in their order and lists a level from the seasons that have it", () => {
    const rows = historyRows("rival", [
      season(2025, { rival_level: [level("Candidato", split(1, 0, 0)), level("Descenso", split(0, 0, 0))] }),
      season(2026, { rival_level: [level("Candidato", split(0, 1, 0)), level("Descenso", split(2, 0, 0))] }),
    ]);
    expect(rows.map((row) => row.key)).toEqual(["Candidato", "Descenso"]);
    expect(rows[1].cells.map((cell) => cell.record?.played)).toEqual([0, 2]);
    expect(rows[1].total.played).toBe(2);
  });

  it("orders the importance bands as the bands go and leaves a season without that band as an empty cell", () => {
    const rows = historyRows("importancia", [
      season(2025, { importance: [level("Crítica", split(1, 0, 0)), level("Baja", split(0, 0, 1))] }),
      season(2026, { importance: [level("Media", split(0, 1, 0))] }),
    ]);
    expect(rows.map((row) => row.key)).toEqual(["Baja", "Media", "Crítica"]);
    expect(rows[1].cells.map((cell) => cell.record)).toEqual([null, expect.objectContaining({ played: 1 })]);
  });

  it("has no rows without seasons", () => {
    expect(historyRows("altitud", []).every((row) => row.total.played === 0)).toBe(true);
    expect(historyRows("rival", [])).toEqual([]);
  });
});
