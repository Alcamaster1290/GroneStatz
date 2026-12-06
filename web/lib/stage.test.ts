import { defaultStage, keepFinalStage, LAST_STAGE } from "./stage";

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

describe("keepFinalStage", () => {
  it("keeps the final stage by default only once it exists, so a Clausura in play opens the tournament and not an empty page", () => {
    expect(keepFinalStage(undefined, "ok")).toBe(true);
    expect(keepFinalStage(LAST_STAGE, "ok")).toBe(true);
    expect(keepFinalStage(undefined, "pending")).toBe(false);
    expect(keepFinalStage(LAST_STAGE, "no_rule")).toBe(false);
  });
  it("an explicit request for the final stage is always honored, even if it is not armed yet", () => {
    expect(keepFinalStage("Llaves", "pending")).toBe(true);
  });
});
