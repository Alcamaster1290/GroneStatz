import { bandHint, isSmall, SMALL_CONTEXT, unknownNote } from "./contexts";

describe("bandHint", () => {
  it("gives the legend of each importance band and null for an unknown one", () => {
    expect(bandHint("Crítica")).toBe("no puede perder");
    expect(bandHint("Baja")).toBe("puede perder 3 o más");
    expect(bandHint("Inventada")).toBeNull();
  });
});

describe("isSmall", () => {
  it("is for groups with some matches but fewer than the limit", () => {
    expect([0, 1, SMALL_CONTEXT - 1, SMALL_CONTEXT, 12].map(isSmall)).toEqual([false, true, true, false, false]);
  });
});

describe("unknownNote", () => {
  it("is silent when nothing is missing and agrees in number", () => {
    expect(unknownNote(0, "nivel del rival")).toBeNull();
    expect(unknownNote(1, "nivel del rival")).toBe("1 partido jugado no tiene nivel del rival y no entra en ningún grupo.");
    expect(unknownNote(3, "banda de importancia")).toBe("3 partidos jugados no tienen banda de importancia y no entran en ningún grupo.");
  });
});
