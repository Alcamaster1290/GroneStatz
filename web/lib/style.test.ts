import { blockLabel, deltaText, valueText } from "./style";

describe("valueText", () => {
  it("writes numbers with a decimal comma and a dash when there is no data", () => {
    expect(valueText(1.4, 2)).toBe("1,40");
    expect(valueText(50, 1)).toBe("50,0");
    expect(valueText(null, 1)).toBe("—");
    expect(valueText(undefined, 1)).toBe("—");
  });
});

describe("deltaText", () => {
  it("shows the signed difference against the tournament, and a dash without a reference", () => {
    expect(deltaText(2.4, 1.9, 2)).toBe("+0,50");
    expect(deltaText(1.2, 1.9, 2)).toBe("−0,70");
    expect(deltaText(50, 50.04, 1)).toBe("=");
    expect(deltaText(null, 1.9, 2)).toBe("");
    expect(deltaText(2, null, 2)).toBe("");
  });
});

describe("blockLabel", () => {
  it("names the block by its rounds, with the tournament only when it crosses over", () => {
    expect(blockLabel({ first_round: 1, last_round: 5, tournament: "Apertura", complete: true, index: 1 })).toBe("Fechas 1–5");
    expect(blockLabel({ first_round: 16, last_round: 17, tournament: "Clausura", complete: false, index: 4 })).toBe("Fechas 16–17");
    expect(blockLabel({ first_round: 17, last_round: 17, tournament: "Clausura", complete: false, index: 2 })).toBe("Fecha 17");
    expect(blockLabel({ first_round: 15, last_round: 3, tournament: null, complete: true, index: 3 })).toBe("Bloque 3");
  });
});
