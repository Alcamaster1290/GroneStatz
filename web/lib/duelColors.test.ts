import { assignColors, colorDistance, NEUTRAL_COLOR } from "./duelColors";

describe("colorDistance", () => {
  it("is zero for the same color and large for very different ones", () => {
    expect(colorDistance("#e6e879", "#e6e879")).toBe(0);
    expect(colorDistance("#112548", "#e6e879")).toBeGreaterThan(80);
  });
  it("sees the reds of Huancayo, Alianza Universidad and Melgar as close, and Universitario and Cristal as far", () => {
    expect(colorDistance("#f02d2d", "#e51c1c")).toBeLessThan(25);
    expect(colorDistance("#cc0000", "#e51c1c")).toBeLessThan(25);
    expect(colorDistance("#e6e879", "#87e2eb")).toBeGreaterThan(25);
  });
});

describe("assignColors", () => {
  it("keeps the color of the Excel for every club when they are told apart", () => {
    expect(assignColors(["#e6e879", "#87e2eb"])).toEqual([
      { color: "#e6e879", swapped: false },
      { color: "#87e2eb", swapped: false },
    ]);
  });

  it("keeps the first and swaps the second to the fixed orange when two clubs look the same (Cienciano against Huancayo)", () => {
    expect(assignColors(["#ff0000", "#f02d2d"])).toEqual([
      { color: "#ff0000", swapped: false },
      { color: "var(--cmp-2)", swapped: true },
    ]);
  });

  it("skips a fallback that is itself too close to a color already taken (Ayacucho against Chankas)", () => {
    const [first, second] = assignColors(["#ff8200", "#ed7d31"]);
    expect(first).toEqual({ color: "#ff8200", swapped: false });
    expect(second).toEqual({ color: "var(--cmp-1)", swapped: true }); // el naranja fijo queda a menos de 25 de Ayacucho
  });

  it("gives each swapped club a different fallback among up to four", () => {
    expect(assignColors(["#ff0000", "#f02d2d", "#e51c1c", "#cc0000"]).map((item) => item.color)).toEqual(["#ff0000", "var(--cmp-2)", "var(--cmp-1)", "var(--cmp-3)"]);
  });

  it("paints a club without a color in the neutral gray, and swaps when two clubs have none", () => {
    expect(assignColors([null, "#2a5f91"])[0]).toEqual({ color: NEUTRAL_COLOR, swapped: false });
    expect(assignColors([undefined, null])).toEqual([
      { color: NEUTRAL_COLOR, swapped: false },
      { color: "var(--cmp-2)", swapped: true },
    ]);
  });

  it("treats a value that is not a hex color as missing and accepts upper case", () => {
    expect(assignColors(["rojo", "#E6E879"])).toEqual([
      { color: NEUTRAL_COLOR, swapped: false },
      { color: "#e6e879", swapped: false },
    ]);
  });

  it("gives the same club in two seasons its own color on side A and a theme-aware fallback on side B", () => {
    const [left, right] = assignColors(["#e6e879", "#e6e879"]);
    expect(left).toEqual({ color: "#e6e879", swapped: false });
    expect(right.swapped).toBe(true);
    expect(right.color).toMatch(/^var\(--cmp-\d\)$/);
  });

  it("returns one entry per input, in order", () => {
    expect(assignColors([])).toEqual([]);
    expect(assignColors(["#112548"])).toHaveLength(1);
  });
});
