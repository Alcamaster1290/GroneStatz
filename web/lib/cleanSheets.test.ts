import { cleanSheetsText, shareText, showsCleanSheets, SMALL_WITHOUT, withoutHint } from "./cleanSheets";

const block = (matches: number, clean_sheets: number) => ({ matches, clean_sheets, goals_against: 0, share: matches ? clean_sheets / matches : null, goals_against_per_match: null });

describe("showsCleanSheets", () => {
  it("is for goalkeepers, defenders and midfielders only", () => {
    expect(["G", "D", "M"].map(showsCleanSheets)).toEqual([true, true, true]);
    expect([showsCleanSheets("F"), showsCleanSheets(null), showsCleanSheets(undefined), showsCleanSheets("")]).toEqual([false, false, false, false]);
  });
});

describe("cleanSheetsText and shareText", () => {
  it("writes 'x de n' and a dash when there are no matches", () => {
    expect(cleanSheetsText(block(31, 14))).toBe("14 de 31");
    expect(cleanSheetsText(block(0, 0))).toBe("—");
  });

  it("rounds the share half up and gives a dash without matches", () => {
    expect(shareText(block(31, 14))).toBe("45 %");
    expect(shareText(block(8, 1))).toBe("13 %"); // 12,5 → 13, como en las tablas de altura
    expect(shareText(block(0, 0))).toBe("—");
  });
});

describe("withoutHint", () => {
  it("shows n and warns below the small-sample limit", () => {
    expect(withoutHint(block(2, 0))).toBe("0 % · n=2 · muestra chica");
    expect(withoutHint(block(SMALL_WITHOUT, 2))).toBe("40 % · n=5");
  });
});
