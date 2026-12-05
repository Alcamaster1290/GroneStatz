import { barWidth, isFragile, periodText, sortedCoaches } from "./coaches";
import type { TeamCoach } from "./types";

const coach = (over: Partial<TeamCoach> = {}): TeamCoach => ({
  coach_key: "a", name: "A", matches: 10, points_per_match: 1.5, gf_per_match: 1, ga_per_match: 1, xg_per_match: 1, xga_per_match: 1, clean_sheet_rate: 0.3,
  first_date: "2026-02-01T18:00:00", last_date: "2026-04-19T17:15:00", final_matches: 0, ...over,
});

describe("periodText", () => {
  it("escribe el periodo como día y mes sin año", () => {
    expect(periodText(coach())).toBe("1 feb a 19 abr");
  });
  it("con un solo partido (mismo día) no repite la fecha", () => {
    expect(periodText(coach({ first_date: "2026-05-02T20:00:00", last_date: "2026-05-02T20:00:00" }))).toBe("2 may");
  });
  it("sin fechas, un guion", () => {
    expect(periodText(coach({ first_date: "", last_date: "" }))).toBe("—");
  });
});

describe("isFragile", () => {
  it("menos de 3 partidos es frágil", () => {
    expect(isFragile(coach({ matches: 2 }))).toBe(true);
    expect(isFragile(coach({ matches: 3 }))).toBe(false);
  });
});

describe("barWidth", () => {
  it("escala 0-3 puntos a 0-100 % y acota", () => {
    expect(barWidth(0)).toBe(0);
    expect(barWidth(1.5)).toBe(50);
    expect(barWidth(3)).toBe(100);
    expect(barWidth(4)).toBe(100);
    expect(barWidth(-1)).toBe(0);
    expect(barWidth(Number.NaN)).toBe(0);
  });
});

describe("sortedCoaches", () => {
  it("ordena por el primer partido y no muta la entrada", () => {
    const input = [coach({ coach_key: "b", first_date: "2026-06-01T10:00:00" }), coach({ coach_key: "a", first_date: "2026-02-01T10:00:00" })];
    expect(sortedCoaches(input).map((c) => c.coach_key)).toEqual(["a", "b"]);
    expect(input[0].coach_key).toBe("b");
  });
  it("con la misma fecha desempata por nombre", () => {
    const same = "2026-02-01T10:00:00";
    expect(sortedCoaches([coach({ coach_key: "z", name: "Zeta", first_date: same }), coach({ coach_key: "a", name: "Alfa", first_date: same })]).map((c) => c.name)).toEqual(["Alfa", "Zeta"]);
  });
  it("lista vacía", () => {
    expect(sortedCoaches([])).toEqual([]);
  });
});
