import { defaultStage, LAST_STAGE } from "./stage";

describe("defaultStage", () => {
  it("opens the final stage when no stage is asked for and the season has both tournaments", () => {
    expect(defaultStage(undefined, true)).toBe("finals");
    expect(defaultStage("", true)).toBe("finals");
    expect(defaultStage(LAST_STAGE, true)).toBe("finals");
  });
  it("falls back to the latest tournament when the season has no final stage", () => {
    expect(defaultStage(undefined, false)).toBe("tournament");
    expect(defaultStage(LAST_STAGE, false)).toBe("tournament");
  });
  it("an explicit stage always wins", () => {
    expect(defaultStage("Llaves", true)).toBe("finals");
    expect(defaultStage("Clausura", true)).toBe("tournament");
    expect(defaultStage("Apertura", false)).toBe("tournament");
  });
  it("an unknown value is the default, not an error", () => {
    expect(defaultStage("Verano", true)).toBe("finals");
  });
});
