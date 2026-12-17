import { ODDS_VIEW, favouriteAt, fixtureOutcome, nextFixture, indexAt, initialTab, legendAt, markedRound, nearestIndex, nearestLine, roundLabel, oddsAxis, oddsLine, oddsX, oddsY, tabDescription } from "./odds";
import type { OddsFixture, OddsTeam, OddsTournament, TitleOddsData } from "./types";

const team = (id: number, name: string, p: number[], points: number[]): OddsTeam => ({ team: { team_id: id, name, color: null, crest: null }, p, points });
const tournament = (teams: OddsTeam[], rounds = [0, 1, 2]): OddsTournament => ({ tournament: "Clausura", rounds, last_round: 2, complete: true, split: null, teams });

describe("oddsAxis", () => {
  it("llega al mayor valor redondeado a la décima, con un mínimo de 20 %", () => {
    expect(oddsAxis([team(1, "A", [0.05, 0.31], [0, 3])]).yMax).toBeCloseTo(0.4);
    expect(oddsAxis([team(1, "A", [0.01, 0.05], [0, 1])]).yMax).toBeCloseTo(0.2);
  });
  it("un valor justo en la décima no sube de más y 100 % es el techo", () => {
    expect(oddsAxis([team(1, "A", [0.3], [1])]).yMax).toBeCloseTo(0.3);
    expect(oddsAxis([team(1, "A", [1], [9])]).yMax).toBe(1);
  });
  it("marcas cada 10 puntos hasta 50 % y cada 20 después", () => {
    expect(oddsAxis([team(1, "A", [0.4], [1])]).ticks).toEqual([0, 0.1, 0.2, 0.3, 0.4]);
    expect(oddsAxis([team(1, "A", [1], [1])]).ticks).toEqual([0, 0.2, 0.4, 0.6, 0.8, 1]);
  });
  it("sin equipos no se rompe", () => {
    expect(oddsAxis([]).yMax).toBeCloseTo(0.2);
  });
});

describe("oddsX y oddsY", () => {
  it("la primera fecha cae en el borde izquierdo del área y la última en el derecho", () => {
    expect(oddsX(0, [0, 1, 2])).toBe(ODDS_VIEW.left);
    expect(oddsX(2, [0, 1, 2])).toBe(ODDS_VIEW.width - ODDS_VIEW.right);
  });
  it("una serie de una sola fecha no divide por cero", () => {
    expect(Number.isFinite(oddsX(0, [0]))).toBe(true);
  });
  it("0 % abajo y el techo del eje arriba", () => {
    expect(oddsY(0, 0.4)).toBe(ODDS_VIEW.height - ODDS_VIEW.bottom);
    expect(oddsY(0.4, 0.4)).toBe(ODDS_VIEW.top);
  });
});

describe("oddsLine", () => {
  it("un punto por fecha, con el mismo orden de la serie", () => {
    const points = oddsLine(team(1, "A", [0, 0.2, 0.4], [0, 1, 2]), [0, 1, 2], 0.4).split(" ");
    expect(points).toHaveLength(3);
    const ys = points.map((point) => Number(point.split(",")[1]));
    expect(ys[0]).toBeGreaterThan(ys[1]);
    expect(ys[1]).toBeGreaterThan(ys[2]);
  });
});

describe("indexAt", () => {
  it("la fecha pedida, la anterior más cercana si no existe y la última sin pedido", () => {
    expect(indexAt([0, 1, 2, 3], 2)).toBe(2);
    expect(indexAt([0, 2, 4], 3)).toBe(1);
    expect(indexAt([1, 2], 0)).toBe(0);
    expect(indexAt([0, 1, 2], undefined)).toBe(2);
    expect(indexAt([], 3)).toBe(0);
  });
});

describe("legendAt y favouriteAt", () => {
  const data = tournament([team(1, "Alfa", [0.1, 0.2, 0.7], [0, 3, 6]), team(2, "Beta", [0.3, 0.5, 0.1], [0, 3, 3]), team(3, "Gama", [0.6, 0.3, 0.2], [0, 0, 3])]);

  it("ordena por probabilidad en la fecha elegida", () => {
    expect(legendAt(data, 1).map((row) => row.team.name)).toEqual(["Beta", "Gama", "Alfa"]);
    expect(legendAt(data, 2).map((row) => [row.team.name, row.p, row.points])).toEqual([["Alfa", 0.7, 6], ["Gama", 0.2, 3], ["Beta", 0.1, 3]]);
  });
  it("sin fecha usa la última y a igualdad desempatan los puntos y el nombre", () => {
    expect(legendAt(data, undefined)[0].team.name).toBe("Alfa");
    const tied = tournament([team(1, "Zeta", [0.5], [4]), team(2, "Alfa", [0.5], [4]), team(3, "Mu", [0.5], [6])], [0]);
    expect(legendAt(tied, 0).map((row) => row.team.name)).toEqual(["Mu", "Alfa", "Zeta"]);
  });
  it("el favorito es el primero de la leyenda; sin equipos, nadie", () => {
    expect(favouriteAt(data, 0)).toBe(3);
    expect(favouriteAt(tournament([]), 0)).toBeNull();
  });
});

describe("markedRound, initialTab y tabDescription", () => {
  it("la fecha de la tabla solo marca la pestaña del torneo visto, y nunca la acumulada", () => {
    expect(markedRound("Clausura", "Clausura", 9)).toBe(9);
    expect(markedRound("Apertura", "Clausura", 9)).toBeUndefined();
    expect(markedRound("Acumulada", "Acumulada", 9)).toBeUndefined();
  });
  it("la pestaña inicial es el torneo visto si existe y si no la primera", () => {
    const list = [tournament([]), { ...tournament([]), tournament: "Acumulada" }];
    expect(initialTab(list, "Acumulada")).toBe("Acumulada");
    expect(initialTab(list, "Apertura")).toBe("Clausura");
  });
  it("la acumulada se explica distinto", () => {
    expect(tabDescription("Acumulada")).toContain("acumulada");
    expect(tabDescription("Clausura")).toContain("Clausura");
  });
});

describe("nearestIndex y nearestLine", () => {
  const rounds = [0, 1, 2];
  const teams = [team(1, "A", [0.1, 0.2, 0.6], [0, 3, 6]), team(2, "B", [0.1, 0.1, 0.1], [0, 1, 2])];

  it("elige la fecha más cercana en horizontal", () => {
    expect(nearestIndex(rounds, oddsX(0, rounds) - 30)).toBe(0);
    expect(nearestIndex(rounds, oddsX(1, rounds) + 5)).toBe(1);
    expect(nearestIndex(rounds, oddsX(2, rounds) + 40)).toBe(2);
  });

  it("elige el equipo cuya línea queda más cerca del cursor en esa fecha", () => {
    expect(nearestLine(teams, rounds, 0.6, oddsX(2, rounds), oddsY(0.58, 0.6))).toEqual({ teamId: 1, index: 2 });
    expect(nearestLine(teams, rounds, 0.6, oddsX(2, rounds), oddsY(0.12, 0.6))).toEqual({ teamId: 2, index: 2 });
  });

  it("sin línea cerca no devuelve nada", () => {
    expect(nearestLine(teams, rounds, 0.6, oddsX(2, rounds), oddsY(0.35, 0.6))).toBeNull();
    expect(nearestLine(teams, [], 0.6, 100, 100)).toBeNull();
  });
});

describe("roundLabel", () => {
  it("nombra la fecha y, en la acumulada, el torneo al que pertenece", () => {
    expect(roundLabel(tournament([]), 0)).toBe("inicio");
    expect(roundLabel(tournament([]), 5)).toBe("fecha 5");
    const accumulated = { ...tournament([]), tournament: "Acumulada", split: 17 };
    expect(roundLabel(accumulated, 17)).toBe("Apertura, fecha 17");
    expect(roundLabel(accumulated, 20)).toBe("Clausura, fecha 3");
  });
});

const fixture = (round: number, extra: Partial<OddsFixture> = {}): OddsFixture => ({ match_id: 100 + round, round, date: "2026-03-01T15:00:00", rival: "Rival", home: true, goals_for: null, goals_against: null, status: null, ...extra });
const schedule: NonNullable<TitleOddsData["schedule"]> = {
  Apertura: { "7": [fixture(1, { goals_for: 2, goals_against: 0 }), fixture(2), fixture(4)] },
  Clausura: { "7": [fixture(1), fixture(2)] },
};
const apertura = { ...tournament([]), tournament: "Apertura" };
const accumulated = { ...tournament([]), tournament: "Acumulada", rounds: [0, 1, 2, 3, 4, 5, 6], split: 4 };

describe("nextFixture", () => {
  it("es el partido de la fecha siguiente al corte", () => {
    expect(nextFixture(schedule, apertura, 7, 0)?.fixture.round).toBe(1);
    expect(nextFixture(schedule, apertura, 7, 1)?.fixture.round).toBe(2);
  });
  it("si el equipo descansó la fecha siguiente, es el próximo que le toca", () => {
    expect(nextFixture(schedule, apertura, 7, 2)).toMatchObject({ cut: 4, fixture: { round: 4 } });
  });
  it("tras su último partido de un torneo no hay siguiente", () => {
    expect(nextFixture(schedule, apertura, 7, 4)).toBeNull();
  });
  it("en la acumulada, tras el Apertura sigue el Clausura con las fechas contadas desde el final del Apertura", () => {
    expect(nextFixture(schedule, accumulated, 7, 4)).toMatchObject({ cut: 5, fixture: { round: 1 } });
    expect(nextFixture(schedule, accumulated, 7, 5)).toMatchObject({ cut: 6 });
    expect(nextFixture(schedule, accumulated, 7, 6)).toBeNull();
  });
  it("sin calendario o sin ese equipo no inventa nada", () => {
    expect(nextFixture(undefined, apertura, 7, 0)).toBeNull();
    expect(nextFixture(schedule, apertura, 99, 0)).toBeNull();
  });
});

describe("fixtureOutcome", () => {
  it("dice el resultado del equipo si se jugó y el estado si no", () => {
    expect(fixtureOutcome(fixture(1, { goals_for: 3, goals_against: 1 }))).toEqual({ text: "G 3–1", result: "G" });
    expect(fixtureOutcome(fixture(1, { goals_for: 0, goals_against: 0 }))).toEqual({ text: "E 0–0", result: "E" });
    expect(fixtureOutcome(fixture(1))).toEqual({ text: "por jugar", result: null });
    expect(fixtureOutcome(fixture(1, { status: "postponed" }))).toEqual({ text: "aplazado", result: null });
  });
  it("añade «de oficio» al resultado adjudicado y dice «anulado» también por calendar_status", () => {
    expect(fixtureOutcome(fixture(1, { goals_for: 3, goals_against: 0, calendar_status: "awarded" }))).toEqual({ text: "G 3–0 · de oficio", result: "G" });
    expect(fixtureOutcome(fixture(1, { calendar_status: "annulled" }))).toEqual({ text: "anulado", result: null });
    expect(fixtureOutcome(fixture(1, { goals_for: 2, goals_against: 1, calendar_status: "played" }))).toEqual({ text: "G 2–1", result: "G" });
  });
  it("«aplazado» sale solo con postponed; un partido sin marcador que es «pending» sigue «por jugar»", () => {
    expect(fixtureOutcome(fixture(1, { calendar_status: "postponed" }))).toEqual({ text: "aplazado", result: null });
    expect(fixtureOutcome(fixture(1, { calendar_status: "pending" }))).toEqual({ text: "por jugar", result: null });
    expect(fixtureOutcome(fixture(1, { calendar_status: "pending", status: "postponed" }))).toEqual({ text: "por jugar", result: null });
  });
});
