import { displayName, excludedText, isShortSample, penaltyText, savePctText, sortKeepers } from "./keepers";
import type { TeamKeeper } from "./types";

function keeper(over: Partial<TeamKeeper> = {}): TeamKeeper {
  return {
    player_id: 989232,
    name: "Diego Romero",
    matches: 24,
    minutes: 2160,
    full_matches: 24,
    excluded_matches: 0,
    shots_on_target_against: 108,
    goals_against: 29,
    saves: 79,
    save_pct: 0.7314814815,
    np_shots_on_target_against: 102,
    np_saves: 79,
    np_save_pct: 0.7745098039,
    pens_faced: 7,
    pens_saved: 0,
    pens_scored: 6,
    ...over,
  };
}

describe("isShortSample", () => {
  it("is false with 8 or more full matches and 20 or more shots on target", () => {
    expect(isShortSample(keeper())).toBe(false);
    expect(isShortSample(keeper({ full_matches: 8, shots_on_target_against: 20 }))).toBe(false);
  });

  it("is true with fewer than 8 full matches even with many shots", () => {
    expect(isShortSample(keeper({ full_matches: 7, shots_on_target_against: 27 }))).toBe(true);
  });

  it("is true with fewer than 20 shots even with many matches", () => {
    expect(isShortSample(keeper({ full_matches: 10, shots_on_target_against: 19 }))).toBe(true);
  });

  it("treats zero or unknown shots as a short sample", () => {
    expect(isShortSample(keeper({ shots_on_target_against: 0 }))).toBe(true);
    expect(isShortSample(keeper({ shots_on_target_against: null }))).toBe(true);
  });

  it("does not count unattributed matches as full matches", () => {
    expect(isShortSample(keeper({ matches: 9, full_matches: 3, excluded_matches: 6 }))).toBe(true);
  });
});

describe("penaltyText", () => {
  it("joins faced, saved and scored", () => {
    expect(penaltyText(keeper())).toBe("7 · 0 · 6");
    expect(penaltyText(keeper({ pens_faced: 3, pens_saved: 1, pens_scored: 2 }))).toBe("3 · 1 · 2");
  });

  it("says «sin penales» when none were faced or the count is unknown", () => {
    expect(penaltyText(keeper({ pens_faced: 0, pens_saved: 0, pens_scored: 0 }))).toBe("sin penales");
    expect(penaltyText(keeper({ pens_faced: null, pens_saved: null, pens_scored: null }))).toBe("sin penales");
  });

  it("shows a dash for an unknown part instead of inventing a zero", () => {
    expect(penaltyText(keeper({ pens_faced: 2, pens_saved: null, pens_scored: 2 }))).toBe("2 · — · 2");
  });
});

describe("displayName", () => {
  it("uses the name when there is one", () => {
    expect(displayName(keeper())).toBe("Diego Romero");
  });

  it("falls back to «Jugador {id}» when the name is null or blank", () => {
    expect(displayName(keeper({ name: null }))).toBe("Jugador 989232");
    expect(displayName(keeper({ name: "  " }))).toBe("Jugador 989232");
  });
});

describe("savePctText", () => {
  it("formats a 0-1 fraction as a percentage with a decimal comma", () => {
    expect(savePctText(0.7314814815)).toBe("73,1 %");
    expect(savePctText(0.6)).toBe("60,0 %");
    expect(savePctText(0)).toBe("0,0 %");
  });

  it("says «s/d» without data", () => {
    expect(savePctText(null)).toBe("s/d");
    expect(savePctText(undefined)).toBe("s/d");
    expect(savePctText(Number.NaN)).toBe("s/d");
  });
});

describe("excludedText", () => {
  it("is null when every match was attributable", () => {
    expect(excludedText(keeper())).toBeNull();
  });

  it("counts the unattributed matches", () => {
    expect(excludedText(keeper({ excluded_matches: 1 }))).toBe("+1 sin atribuir");
    expect(excludedText(keeper({ excluded_matches: 4 }))).toBe("+4 sin atribuir");
  });
});

describe("sortKeepers", () => {
  it("orders by minutes, most first, without mutating the input", () => {
    const input = [keeper({ player_id: 1, minutes: 900 }), keeper({ player_id: 2, minutes: 2160 }), keeper({ player_id: 3, minutes: 90 })];
    const sorted = sortKeepers(input);
    expect(sorted.map((k) => k.player_id)).toEqual([2, 1, 3]);
    expect(input.map((k) => k.player_id)).toEqual([1, 2, 3]);
  });

  it("keeps the incoming order on a tie in minutes", () => {
    const input = [keeper({ player_id: 5, minutes: 450 }), keeper({ player_id: 4, minutes: 450 }), keeper({ player_id: 6, minutes: 450 })];
    expect(sortKeepers(input).map((k) => k.player_id)).toEqual([5, 4, 6]);
  });

  it("handles a single keeper and an empty list", () => {
    expect(sortKeepers([keeper()]).map((k) => k.player_id)).toEqual([989232]);
    expect(sortKeepers([])).toEqual([]);
  });
});
