import { NOTHING_OFF, countBy, isShown, shotDistance, shotKeys, situationLabel, summarize } from "./shots";

const goal = { is_goal: true, xg: 0.4, shot_type: "goal", body_part: "head", situation: "corner" };
const saved = { is_goal: false, xg: 0.1, shot_type: "save", body_part: "right-foot", situation: "assisted" };
const penalty = { is_goal: false, xg: 0.78, shot_type: "post", body_part: "left-foot", situation: "penalty" };

describe("shotKeys", () => {
  it("traduce resultado, parte del cuerpo y origen", () => {
    expect(shotKeys(goal)).toEqual({ result: "goal", part: "head", group: "set" });
    expect(shotKeys(saved)).toEqual({ result: "save", part: "right", group: "open" });
    expect(shotKeys(penalty)).toEqual({ result: "post", part: "left", group: "penalty" });
  });
  it("un gol manda sobre el tipo de tiro", () => {
    expect(shotKeys({ is_goal: true, shot_type: "save" }).result).toBe("goal");
  });
  it("lo que la fuente no trae queda como «sin dato», no como otro valor", () => {
    expect(shotKeys({ is_goal: false })).toEqual({ result: "unknown", part: "unknown", group: "unknown" });
    expect(shotKeys({ is_goal: false, shot_type: "raro", body_part: "raro", situation: "raro" }).result).toBe("unknown");
  });
});

describe("isShown", () => {
  it("con nada apagado se ve todo", () => {
    expect([goal, saved, penalty].every((shot) => isShown(shot, NOTHING_OFF))).toBe(true);
  });
  it("apagar un valor oculta solo esos tiros, y los filtros de distintas dimensiones se suman", () => {
    expect(isShown(goal, { ...NOTHING_OFF, group: ["set"] })).toBe(false);
    expect(isShown(saved, { ...NOTHING_OFF, group: ["set"] })).toBe(true);
    expect(isShown(saved, { result: ["save"], part: [], group: [] })).toBe(false);
    expect(isShown(penalty, { result: [], part: ["head"], group: ["set"] })).toBe(true);
  });
});

describe("countBy y summarize", () => {
  it("cuenta por dimensión", () => {
    const counts = countBy([goal, saved, penalty, saved], "result");
    expect(counts.get("save")).toBe(2);
    expect(counts.get("goal")).toBe(1);
    expect(counts.get("block")).toBeUndefined();
  });
  it("suma tiros, goles y xG; un xG faltante suma cero", () => {
    const total = summarize([goal, saved, { is_goal: false, xg: null }]);
    expect(total.count).toBe(3);
    expect(total.goals).toBe(1);
    expect(total.xg).toBeCloseTo(0.5);
    expect(summarize([])).toEqual({ count: 0, goals: 0, xg: 0 });
  });
});

describe("shotDistance", () => {
  it("un tiro sobre la línea de gol, al centro, está a cero metros", () => {
    expect(shotDistance(0, 50)).toBe(0);
  });
  it("el punto de penal queda a unos 12 m y el ancho cuenta", () => {
    expect(shotDistance(11.5, 50)).toBeCloseTo(12.08, 1);
    expect(shotDistance(11.5, 70)).toBeGreaterThan(shotDistance(11.5, 50));
    expect(shotDistance(11.5, 30)).toBeCloseTo(shotDistance(11.5, 70));
  });
});

describe("situationLabel", () => {
  it("traduce lo conocido y deja pasar lo nuevo", () => {
    expect(situationLabel("fast-break")).toBe("contraataque");
    expect(situationLabel("algo-nuevo")).toBe("algo-nuevo");
    expect(situationLabel(null)).toBeNull();
  });
});
