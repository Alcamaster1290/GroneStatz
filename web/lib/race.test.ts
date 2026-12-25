import { barWidth, frameLabel, gainText, leaderAt, moveText, nextFrame, summarize } from "./race";
import type { PointsRaceData, RaceTeam } from "./types";

const game = (over: Partial<NonNullable<RaceTeam["games"][number]>> = {}) => ({ m: 10, o: 2, h: true, gf: 2, gc: 1, pts: 3, adj: 0, ...over });

const data: PointsRaceData = {
  release_id: "x",
  season: 2026,
  tournament: "Acumulada",
  frames: 3,
  phase_split: 2,
  note: "",
  teams: [
    { team_id: 1, name: "Alfa", color: null, crest: null, points: [3, 4, 7], pos: [1, 2, 1], games: [game(), game({ pts: 1, gf: 0, gc: 0, o: 3 }), game({ o: 2, h: false })] },
    { team_id: 2, name: "Beta", color: null, crest: null, points: [0, 3, 3], pos: [2, 1, 2], games: [game({ pts: 0, gf: 1, gc: 2, o: 1, h: false }), game({ o: 1 }), null] },
  ],
};

describe("frameLabel", () => {
  it("en un torneo es la jornada de N", () => {
    expect(frameLabel(7, 17, null, "Clausura")).toBe("Jornada 7 de 17");
  });
  it("en la acumulada dice a qué torneo pertenece el partido", () => {
    expect(frameLabel(2, 34, 17, "Acumulada")).toBe("Jornada 2 de 34 · Apertura, partido 2");
    expect(frameLabel(20, 34, 17, "Acumulada")).toBe("Jornada 20 de 34 · Clausura, partido 3");
  });
});

describe("gainText", () => {
  it("muestra los puntos del partido", () => {
    expect(gainText(game())).toBe("+3");
    expect(gainText(game({ pts: 1 }))).toBe("+1");
    expect(gainText(game({ pts: 0 }))).toBe("0");
  });
  it("añade la sanción aplicada en ese partido", () => {
    expect(gainText(game({ pts: 3, adj: -3 }))).toBe("+3 · sanción −3");
  });
  it("sin partido no hay texto", () => {
    expect(gainText(null)).toBe("");
  });
});

describe("moveText", () => {
  it("sube, baja o se mantiene respecto de la jornada anterior", () => {
    expect(moveText(data.teams[0], 3)).toEqual({ text: "▲1", kind: "up" }); // pasó del 2.º al 1.º
    expect(moveText(data.teams[0], 2)).toEqual({ text: "▼1", kind: "down" });
    expect(moveText(data.teams[0], 1)).toEqual({ text: "", kind: "same" });
  });
});

describe("leaderAt", () => {
  it("es el equipo en el puesto 1 de ese cuadro", () => {
    expect(leaderAt(data, 1)?.name).toBe("Alfa");
    expect(leaderAt(data, 2)?.name).toBe("Beta");
  });
});

describe("barWidth", () => {
  it("es la parte del máximo, entre 0 y 100", () => {
    expect(barWidth(50, 100)).toBe(50);
    expect(barWidth(0, 100)).toBe(0);
    expect(barWidth(120, 100)).toBe(100);
    expect(barWidth(5, 0)).toBe(0);
  });
});

describe("nextFrame", () => {
  it("avanza de a uno y se detiene en el último", () => {
    expect(nextFrame(3, 10)).toEqual({ frame: 4, done: false });
    expect(nextFrame(10, 10)).toEqual({ frame: 10, done: true });
    expect(nextFrame(9, 10)).toEqual({ frame: 10, done: true });
  });
});

describe("summarize", () => {
  it("cuenta el partido, los puntos y el puesto", () => {
    expect(summarize(data, data.teams[0], 3)).toBe("Alfa ganó 2–1 a Beta de visita: +3 → 7 pts, puesto 1.");
    expect(summarize(data, data.teams[1], 1)).toBe("Beta perdió 1–2 ante Alfa de visita: 0 → 0 pts, puesto 2.");
  });
  it("un empate con un rival que no está en la carrera dice «su rival»", () => {
    expect(summarize(data, data.teams[0], 2)).toBe("Alfa empató 0–0 con su rival de local: +1 → 4 pts, puesto 2.");
  });
  it("si el equipo aún no jugó ese partido, lo dice y conserva sus puntos", () => {
    expect(summarize(data, data.teams[1], 3)).toBe("Beta no jugó su partido 3: sigue con 3 pts, puesto 2.");
  });
});
