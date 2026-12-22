import { defaultStage, keepFinalStage, LAST_STAGE, stageOptions } from "./stage";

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

describe("stageOptions", () => {
  const finals = { value: "Llaves", label: "Llaves finales" };
  it("lists each tournament and, when the season has the final stage, the final stage once", () => {
    expect(stageOptions(["Apertura", "Clausura"], finals)).toEqual([
      { value: "Apertura", label: "Apertura" },
      { value: "Clausura", label: "Clausura" },
      finals,
    ]);
  });
  it("has no final stage option when the season does not have it", () => {
    expect(stageOptions(["Clausura"], null)).toEqual([{ value: "Clausura", label: "Clausura" }]);
    expect(stageOptions([], null)).toEqual([]);
  });
  it("never repeats a value or a label and has no separate «last stage» entry: it opened the same thing as the final stage or the last tournament", () => {
    for (const options of [stageOptions(["Apertura", "Clausura"], finals), stageOptions(["Apertura"], null)]) {
      expect(new Set(options.map((option) => option.value)).size).toBe(options.length);
      expect(new Set(options.map((option) => option.label)).size).toBe(options.length);
      expect(options.map((option) => option.value)).not.toContain(LAST_STAGE);
      expect(options.map((option) => option.label)).not.toContain("Última etapa");
    }
  });
});
