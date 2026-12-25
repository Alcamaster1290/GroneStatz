import { cardsOf, changeText, markersFrom, moveParts, stackMarkers, stintSpan, stintText, stintTitle } from "./stints";
import type { MatchStintsData, Shot, StintPlayer } from "./types";

const player = (over: Partial<StintPlayer> = {}): StintPlayer => ({
  player_id: 1, name: "Álex Valera", short_name: "A. Valera", photo: null, team_id: 10, shirt_number: 9, is_starter: true, minute_in: 0, minute_out: null, minutes: 90, exit_reason: null,
  source: "dechalaca", review: false, yellows: 0, reds: 0, position: "F", rating: 7.1, ...over,
});

describe("stintSpan", () => {
  it("is the time on the pitch: a starter who plays it all goes to the end of the match", () => {
    expect(stintSpan(player(), 94)).toEqual({ from: 0, to: 94 });
  });
  it("ends where the player left", () => {
    expect(stintSpan(player({ minute_out: 67, minutes: 67 }), 94)).toEqual({ from: 0, to: 67 });
  });
  it("starts where a substitute came in", () => {
    expect(stintSpan(player({ is_starter: false, minute_in: 70, minutes: 20 }), 94)).toEqual({ from: 70, to: 94 });
  });
  it("has no span when it is not known when the player came in", () => {
    expect(stintSpan(player({ is_starter: null, minute_in: null, minutes: 20 }), 94)).toBeNull();
  });
});

describe("stintText", () => {
  it("says only the minutes for a starter who played the whole match", () => {
    expect(stintText(player())).toEqual({ move: "", minutes: "90 min", approx: false });
  });
  it("says when a starter left", () => {
    expect(stintText(player({ minute_out: 67, minutes: 67, exit_reason: "cambio" }))).toEqual({ move: "▼ 67'", minutes: "67 min", approx: false });
  });
  it("says when a substitute came in, and both if he also left", () => {
    expect(stintText(player({ is_starter: false, minute_in: 46, minutes: 44 })).move).toBe("▲ 46'");
    expect(stintText(player({ is_starter: false, minute_in: 45, minute_out: 75, minutes: 30, exit_reason: "cambio" })).move).toBe("▲ 45' ▼ 75'");
  });
  it("shows a red card as an exit that is not a change", () => {
    expect(stintText(player({ minute_out: 88, minutes: 88, exit_reason: "expulsion" })).move).toBe("■ 88'");
  });
  it("marks an estimate with ≈ and never invents a minute that is not known", () => {
    expect(stintText(player({ is_starter: false, minute_in: 70, minutes: 20, source: "estimado" }))).toEqual({ move: "≈ ▲ 70'", minutes: "20 min", approx: true });
    expect(stintText(player({ is_starter: null, minute_in: null, minute_out: null, minutes: 20, source: "estimado" }))).toEqual({ move: "", minutes: "20 min", approx: true });
  });
  it("has a dash when even the minutes are missing", () => {
    expect(stintText(player({ minutes: null })).minutes).toBe("—");
  });
});

describe("stintTitle", () => {
  it("says it in words: role, exits, minutes and where the minutes come from", () => {
    expect(stintTitle(player({ minute_out: 67, minutes: 67, exit_reason: "cambio" }))).toBe("Álex Valera · titular · salió al 67' · 67 min");
    expect(stintTitle(player({ is_starter: false, minute_in: 70, minutes: 20, source: "estimado" }))).toBe("Álex Valera · suplente · entró hacia el 70' · 20 min · minutos estimados");
  });
  it("warns when the sheet does not add up with SofaScore", () => {
    expect(stintTitle(player({ review: true }))).toContain("la ficha no cuadra con la otra fuente de datos");
    expect(stintTitle(player({ review: true }))).not.toMatch(/sofascore|dechalaca/i); // lo que llega al usuario no nombra las fuentes
  });
  it("says it was a red card", () => {
    expect(stintTitle(player({ minute_out: 88, minutes: 88, exit_reason: "expulsion" }))).toContain("expulsado al 88'");
  });
});

describe("stints with the sofascore source", () => {
  it("is exact: no ≈, no «hacia»", () => {
    const sub = player({ is_starter: false, minute_in: 53, minutes: 37, source: "sofascore" });
    expect(stintText(sub)).toEqual({ move: "▲ 53'", minutes: "37 min", approx: false });
    expect(stintTitle(sub)).toBe("Álex Valera · suplente · entró al 53' · 37 min");
  });
  it("says the incidents do not add up when it must be checked", () => {
    expect(stintTitle(player({ source: "sofascore", review: true }))).toContain("los incidentes no cuadran");
  });
});

describe("changeText", () => {
  const names = new Map([[11, "Uno"], [12, "Dos"]]);
  it("names who goes out and who comes in", () => {
    expect(changeText({ minute: 70, side: "home", approx: false, in: [12], out: [11] }, names)).toBe("70' · sale Uno, entra Dos");
  });
  it("copes with an entry whose exit the source does not say, and marks an estimate", () => {
    expect(changeText({ minute: 70, side: "home", approx: true, in: [12], out: [] }, names)).toBe("≈ 70' · entra Dos");
  });
});

describe("markersFrom", () => {
  const stints = {
    changes: [{ minute: 70, side: "home", approx: false, in: [12], out: [11] }],
    reds: [{ minute: 88, side: "away", player_id: 21 }],
    players: { home: [player({ player_id: 11, name: "Uno" }), player({ player_id: 12, name: "Dos" })], away: [player({ player_id: 21, name: "Beto" })] },
  } as unknown as MatchStintsData;
  const shot = (over: Partial<Shot>): Shot => ({ shot_id: 1, player_id: 5, player_name: "Goleador", team_id: 10, is_home: true, minute: 30, x: 0, y: 0, xg: 0.3, is_goal: true, situation: null, body_part: null, shot_type: null, ...over });

  it("turns changes, red cards and goals into markers on a side and a minute", () => {
    const markers = markersFrom(stints, [shot({}), shot({ shot_id: 2, minute: 55, is_home: false })]);
    expect(markers.map((m) => [m.kind, m.side, m.minute])).toEqual([["goal", "home", 30], ["goal", "away", 55], ["change", "home", 70], ["red", "away", 88]]);
    expect(markers.find((m) => m.kind === "change")?.label).toBe("70' · sale Uno, entra Dos");
    expect(markers.find((m) => m.kind === "red")?.label).toBe("Roja 88' · Beto");
  });
  it("leaves out the shots that are not goals or have no minute, and works without minutes data", () => {
    expect(markersFrom(null, [shot({ is_goal: false }), shot({ minute: null })])).toEqual([]);
    expect(markersFrom(null, [shot({})]).map((m) => m.kind)).toEqual(["goal"]);
  });
});

describe("stackMarkers", () => {
  const marker = (minute: number, side: "home" | "away" = "home") => ({ kind: "goal" as const, side, minute, label: "" });
  it("puts a marker that would touch a neighbour of the same side one row further", () => {
    const placed = stackMarkers([marker(30), marker(31), marker(60), marker(30, "away")], (minute) => minute * 8, 10);
    expect(placed.map((item) => item.row)).toEqual([0, 1, 0, 0]); // 30' y 31' están a 8 unidades: no caben en la misma fila
  });
  it("keeps the order and gives the x position of each", () => {
    expect(stackMarkers([marker(10)], (minute) => minute * 2, 10)[0]).toMatchObject({ minute: 10, x: 20, row: 0 });
  });
});

describe("moveParts", () => {
  it("separates each entry, exit and red so each one can be painted: green in, red out, red card", () => {
    expect(moveParts("▲ 46' ▼ 75'")).toEqual([
      { kind: "in", text: "▲ 46'" },
      { kind: "text", text: " " },
      { kind: "out", text: "▼ 75'" },
    ]);
    expect(moveParts("■ 88'")).toEqual([{ kind: "red", text: "■ 88'" }]);
  });
  it("keeps the approximate sign as plain text and returns nothing for an empty move", () => {
    expect(moveParts("≈ ▼ 67'")).toEqual([
      { kind: "text", text: "≈ " },
      { kind: "out", text: "▼ 67'" },
    ]);
    expect(moveParts("")).toEqual([]);
  });
});

describe("cardsOf", () => {
  it("counts the yellow cards of the sheet and flags the red one (the exit by expulsion)", () => {
    expect(cardsOf(player({ yellows: 1 }))).toEqual({ yellows: 1, red: false }); // el caso más común: una amarilla y nada más
    expect(cardsOf(player({ yellows: 2 }))).toEqual({ yellows: 2, red: false });
    expect(cardsOf(player({ yellows: 1, exit_reason: "expulsion", minute_out: 80 }))).toEqual({ yellows: 1, red: true });
  });
  it("is null when there is nothing to show: no cards, or no sheet to say (unknown is not zero, but there is nothing to draw)", () => {
    expect(cardsOf(player({ yellows: 0 }))).toBeNull();
    expect(cardsOf(player({ yellows: null }))).toBeNull();
  });
  it("shows the red card of a player who was substituted but was shown a red anyway (unknown minute): reds counts, the exit stays a change", () => {
    expect(cardsOf(player({ yellows: 0, reds: 1, exit_reason: "cambio", minute_out: 59 }))).toEqual({ yellows: 0, red: true });
    expect(cardsOf(player({ yellows: 1, reds: 1, exit_reason: "cambio", minute_out: 76 }))).toEqual({ yellows: 1, red: true });
    expect(cardsOf(player({ yellows: 0, reds: null, exit_reason: "cambio" }))).toBeNull(); // sin dato de rojas y sin expulsión: nada que dibujar
  });
  it("still shows a red card when the yellow count is unknown", () => {
    expect(cardsOf(player({ yellows: null, exit_reason: "expulsion", minute_out: 55 }))).toEqual({ yellows: 0, red: true });
  });
});
