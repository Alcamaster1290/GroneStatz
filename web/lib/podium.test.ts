import { podiumCompetition, podiumLiga1, tieGlobal } from "./podium";
import type { CompClub, CompSeasonView, SeriesGroup } from "./competitionTypes";
import { GROUP_KEYS, type MovementItem, type MovementsData } from "./movements";
import type { FinalLeg, FinalStageData, FinalTie, Team } from "./types";

// ---------- Liga 1 ----------
// Los equipos, los puntos de la acumulada y las dos finales de ida y vuelta son los de `/v1/seasons/2026/final-stage` (la final se decidió por penales).

const team = (team_id: number, name: string): Team => ({ team_id, name, full_name: null, color: null, level: null, stadium: null, department: null, region: null, crest: `/assets/teams/${team_id}.png` });
const ALIANZA = team(1, "Alianza Lima");
const U = team(2, "Universitario");
const MELGAR = team(3, "Melgar");
const GARCILASO = team(4, "Deportivo Garcilaso");
const CRISTAL = team(5, "Sporting Cristal");
const HUANCAYO = team(6, "Sport Huancayo");

const leg = (number: number, home: Team, away: Team, h: number | null, a: number | null, pens: FinalLeg["pens"] = null): FinalLeg => ({
  number, match_id: number, date: "2026-12-08", status: "finished", home, away, score: h === null || a === null ? null : { home: h, away: a }, pens, source: "real", pickable: false, odds: null,
});
const tie = (id: string, a: Team, b: Team, winner: Team | null, legs: FinalLeg[], purpose: FinalTie["purpose"] = "title", reason: string | null = null): FinalTie => ({
  id, stage: id, purpose, a, b, a_from: null, b_from: null, legs, winner, reason, advance: [],
});
const FINAL_2026 = tie("final", ALIANZA, U, ALIANZA, [leg(3, U, ALIANZA, 0, 1), leg(4, ALIANZA, U, 0, 1, { home: 6, away: 5 })], "title", "penales");
const AGGREGATE_2026 = [
  { team: ALIANZA, pos: 1, pts: 72 }, { team: U, pos: 2, pts: 61 }, { team: MELGAR, pos: 3, pts: 58 },
  { team: GARCILASO, pos: 4, pts: 56 }, { team: CRISTAL, pos: 5, pts: 54 }, { team: HUANCAYO, pos: 6, pts: 53 },
];
function stage(over: Partial<FinalStageData> = {}): FinalStageData {
  return {
    release_id: "r", season: 2026, status: "ok", state: "complete", outcome: "playoffs", rules: { winner_top: 7, runner_up_playoff: true, note: "" },
    finished: { Apertura: true, Clausura: true }, aggregate: AGGREGATE_2026, qualified: [], champion: ALIANZA,
    ties: [tie("semi1", U, HUANCAYO, U, [leg(1, HUANCAYO, U, 0, 0), leg(2, U, HUANCAYO, 3, 1)], "title", "goles"), FINAL_2026],
    teams: [], ...over,
  };
}

describe("podiumLiga1", () => {
  it("con la final jugada: campeón, quien la perdió y el mejor de la acumulada que queda", () => {
    const podium = podiumLiga1(stage())!;
    expect(podium.liga).toBe("liga-1");
    expect(podium.places.map((p) => [p.place, p.clubName, p.label, p.points])).toEqual([[1, "Alianza Lima", "Campeón", 72], [2, "Universitario", "Subcampeón", 61], [3, "Melgar", "Tercero", 58]]);
    expect(podium.places[1].detail).toBe("Perdió la final");
    expect(podium.places[2].detail).toBe("3.º de la acumulada");
    expect(podium.pointsNote).toBe("en la acumulada");
    expect(podium.criterion).toBe("Lo decidió la final a ida y vuelta.");
    expect(podium.places[0].href).toBe("/equipos/1-alianza-lima?season=2026");
    expect(podium.places[0].crest).toBe("/assets/teams/1.png");
  });
  it("el global se cuenta por equipo (en la vuelta cambia el local), con el campeón primero y la tanda de penales", () => {
    expect(podiumLiga1(stage())!.facts).toEqual([{ term: "Final", detail: "Alianza Lima 1–1 Universitario (global) · por penales (6–5)" }]);
  });
  it("temporada en curso, pendiente, sin regla o sin campeón: no hay podio", () => {
    expect(podiumLiga1(stage({ state: "in_progress" }))).toBeNull();
    expect(podiumLiga1(stage({ state: "not_started" }))).toBeNull();
    expect(podiumLiga1(stage({ state: undefined }))).toBeNull();
    expect(podiumLiga1(stage({ status: "pending" }))).toBeNull();
    expect(podiumLiga1(stage({ status: "no_rule" }))).toBeNull();
    expect(podiumLiga1(stage({ champion: null }))).toBeNull();
    expect(podiumLiga1(stage({ champion: undefined }))).toBeNull();
    expect(podiumLiga1(null)).toBeNull();
    expect(podiumLiga1(undefined)).toBeNull();
  });
  it("datos contradictorios (el ganador de la final no es el campeón) o sin la final: no inventa", () => {
    expect(podiumLiga1(stage({ champion: U }))).toBeNull();
    expect(podiumLiga1(stage({ ties: [] }))).toBeNull();
    expect(podiumLiga1(stage({ ties: [tie("final", ALIANZA, U, null, [])] }))).toBeNull();
  });
  it("mismo ganador de los dos torneos con llave por el subcampeonato: la gana el segundo, la pierde el tercero", () => {
    const decider = tie("fase2", MELGAR, U, MELGAR, [leg(1, MELGAR, U, 1, 0), leg(2, U, MELGAR, 0, 0)], "runner_up", "goles");
    const podium = podiumLiga1(stage({ outcome: "same_winner", ties: [tie("fase1", CRISTAL, HUANCAYO, CRISTAL, [], "runner_up"), decider] }))!;
    expect(podium.places.map((p) => [p.clubName, p.label, p.detail])).toEqual([
      ["Alianza Lima", "Campeón", "Ganó el Apertura y el Clausura"],
      ["Melgar", "Subcampeón", "Ganó la llave por el subcampeonato"],
      ["Universitario", "Tercero", "Perdió la llave por el subcampeonato"],
    ]);
    expect(podium.criterion).toBe("Ganó el Apertura y el Clausura: campeón sin jugar la final.");
    expect(podium.facts).toEqual([{ term: "Llave por el subcampeonato", detail: "Melgar 1–0 Universitario (global)" }]);
  });
  it("sin saber cómo se definió el título, o con la llave por el subcampeonato sin decidir o contraria al campeón: no hay podio", () => {
    expect(podiumLiga1(stage({ outcome: undefined }))).toBeNull();
    const open = tie("fase2", MELGAR, U, null, [], "runner_up");
    expect(podiumLiga1(stage({ outcome: "same_winner", ties: [open] }))).toBeNull();
    const champion = tie("fase2", ALIANZA, U, ALIANZA, [leg(1, ALIANZA, U, 1, 0)], "runner_up");
    expect(podiumLiga1(stage({ outcome: "same_winner", ties: [champion] }))).toBeNull();
  });
  it("mismo ganador sin llaves (reglas de 2022 a 2024): segundo y tercero por la acumulada", () => {
    const podium = podiumLiga1(stage({ outcome: "same_winner", ties: [] }))!;
    expect(podium.places.map((p) => [p.clubName, p.detail])).toEqual([["Alianza Lima", "Ganó el Apertura y el Clausura"], ["Universitario", "2.º de la acumulada"], ["Melgar", "3.º de la acumulada"]]);
    expect(podium.facts).toEqual([]);
  });
  it("empate en puntos: manda la posición de la API, no los puntos", () => {
    const aggregate = [{ team: ALIANZA, pos: 1, pts: 72 }, { team: U, pos: 2, pts: 61 }, { team: CRISTAL, pos: 4, pts: 61 }, { team: HUANCAYO, pos: 3, pts: 61 }];
    expect(podiumLiga1(stage({ aggregate }))!.places[2].clubName).toBe("Sport Huancayo"); // 3.º por posición, aunque Sporting Cristal venga antes con los mismos puntos
  });
  it("el tercero se salta a los dos primeros aunque no sean los dos primeros de la acumulada", () => {
    const aggregate = [{ team: MELGAR, pos: 1, pts: 70 }, { team: ALIANZA, pos: 2, pts: 66 }, { team: U, pos: 3, pts: 60 }, { team: CRISTAL, pos: 4, pts: 59 }];
    const podium = podiumLiga1(stage({ aggregate }))!;
    expect(podium.places.map((p) => [p.place, p.clubName, p.detail])).toEqual([[1, "Alianza Lima", "Ganó la final"], [2, "Universitario", "Perdió la final"], [3, "Melgar", "1.º de la acumulada"]]);
  });
  it("sin datos para el tercero, el podio sale con dos puestos; sin acumulada ni puntos, sin cifra", () => {
    expect(podiumLiga1(stage({ aggregate: [{ team: ALIANZA, pos: 1, pts: 72 }, { team: U, pos: 2, pts: 61 }] }))!.places).toHaveLength(2);
    const bare = podiumLiga1(stage({ aggregate: undefined }))!;
    expect(bare.places.map((p) => [p.clubName, p.points])).toEqual([["Alianza Lima", null], ["Universitario", null]]);
  });
  it("si la acumulada no trae los puntos de un finalista, salen de los clasificados", () => {
    const qualified = [{ team: U, reason: "2.º de la acumulada", rank: 2, points: 61 }];
    const podium = podiumLiga1(stage({ aggregate: [{ team: ALIANZA, pos: 1, pts: 72 }, { team: MELGAR, pos: 3, pts: 58 }], qualified }))!;
    expect(podium.places.map((p) => [p.clubName, p.points])).toEqual([["Alianza Lima", 72], ["Universitario", 61], ["Melgar", 58]]);
  });
});

describe("tieGlobal", () => {
  it("pone primero al que pasa, sea a o b, y no pone «global» con un solo partido", () => {
    const single = tie("final", ALIANZA, U, U, [leg(1, ALIANZA, U, 0, 2)]);
    expect(tieGlobal(single)).toBe("Universitario 2–0 Alianza Lima");
  });
  it("la tanda de penales se cuenta a favor de cada equipo según quién era el local de ese partido", () => {
    expect(tieGlobal(FINAL_2026)).toBe("Alianza Lima 1–1 Universitario (global) · por penales (6–5)");
    const awayWins = tie("final", ALIANZA, U, U, [leg(1, U, ALIANZA, 0, 0), leg(2, ALIANZA, U, 0, 0, { home: 3, away: 4 })], "title", "penales");
    expect(tieGlobal(awayWins)).toBe("Universitario 0–0 Alianza Lima (global) · por penales (4–3)");
    // la vuelta la juega en casa «b»: su tanda es la del local
    const bHostsAndWins = tie("final", ALIANZA, U, U, [leg(1, ALIANZA, U, 0, 0), leg(2, U, ALIANZA, 0, 0, { home: 5, away: 4 })], "title", "penales");
    expect(tieGlobal(bHostsAndWins)).toBe("Universitario 0–0 Alianza Lima (global) · por penales (5–4)");
    const bHostsAndLoses = tie("final", ALIANZA, U, ALIANZA, [leg(1, ALIANZA, U, 0, 0), leg(2, U, ALIANZA, 0, 0, { home: 3, away: 4 })], "title", "penales");
    expect(tieGlobal(bHostsAndLoses)).toBe("Alianza Lima 0–0 Universitario (global) · por penales (4–3)");
  });
  it("«por penales» sin el marcador de la tanda no inventa cifras", () => {
    expect(tieGlobal(tie("final", ALIANZA, U, ALIANZA, [leg(1, U, ALIANZA, 0, 0), leg(2, ALIANZA, U, 0, 0)], "title", "penales"))).toBe("Alianza Lima 0–0 Universitario (global) · por penales");
  });
  it("sin marcador en algún partido, sin equipo o sin partidos no hay global", () => {
    expect(tieGlobal(tie("final", ALIANZA, U, null, [leg(1, U, ALIANZA, 1, 1), leg(2, ALIANZA, U, null, null)]))).toBeNull();
    expect(tieGlobal(tie("final", ALIANZA, U, ALIANZA, []))).toBeNull();
    expect(tieGlobal({ ...tie("final", ALIANZA, U, ALIANZA, [leg(1, U, ALIANZA, 1, 1)]), b: null })).toBeNull();
  });
});

// ---------- Liga 2 y Liga 3 ----------
// Los nombres de los grupos son los de `competiciones_estructura.csv` y de `/v1/competiciones/{liga}/{temporada}`; el orden de `aggregate` no es el del ganador primero.

const club = (key: string, name: string): CompClub => ({ key, name, color: null, crest: `/assets/teams/${key}.png` });
const USM = club("universidad-san-martin", "Universidad San Martín");
const ADA = club("ada-jaen", "ADA Jaén");
const MANNUCCI = club("carlos-a-mannucci", "Carlos A. Mannucci");
const COMERCIO = club("union-comercio", "Unión Comercio");
const ALB = club("alianza-lima-b", "Alianza Lima B");
const ECOSEM = club("ecosem-pasco", "Ecosem Pasco");
const SCB = club("sporting-cristal-b", "Sporting Cristal B");
const VALLE = club("valle-sagrado-fc", "Valle Sagrado FC");

function series(name: string, a: CompClub, b: CompClub, goals: [number, number], leader: CompClub | null, opts: Partial<SeriesGroup> = {}): SeriesGroup {
  return {
    group: name.toLowerCase().replace(/\s+/g, "-"), name, kind: "serie", legs: 2, n_expected: 2, n_matches: 2, gaps: 0,
    aggregate: [{ club: a, goals: goals[0] }, { club: b, goals: goals[1] }], complete: true, leader, definition: null, clubs: [a, b], matches: [], ...opts,
  };
}
const view = (liga: "liga-2" | "liga-3", groups: SeriesGroup[], season = 2026): CompSeasonView => ({
  liga, season, name: "", data_as_of: null, note: "", phases: [{ phase: "definiciones", name: "Definiciones", ordinal: 3, groups }],
});
function moves(liga: string, keys: string[], season = 2026): MovementsData {
  const groups = Object.fromEntries(GROUP_KEYS.map((key) => [key, []])) as unknown as MovementsData["groups"];
  groups.ascendieron = keys.map((key): MovementItem => ({
    club_id: key, name: key, club_key: key, team_id: null, liga, season, tipo: "ascenso", momento: "fin_de_temporada", fecha: null, desde_liga: liga, hacia_liga: "x", motivo: "", partidos_afectados: null,
  }));
  return { liga, season, count: keys.length, groups };
}
const thirds = (podium: NonNullable<ReturnType<typeof podiumCompetition>>) => podium.places.filter((p) => p.place === 3).map((p) => p.clubName);

describe("podiumCompetition", () => {
  const liga2 = view("liga-2", [
    series("Semifinal 1", ADA, MANNUCCI, [1, 0], ADA),
    series("Semifinal 2", COMERCIO, USM, [1, 2], USM),
    series("Final", ADA, USM, [2, 4], USM),
    series("Repechaje", COMERCIO, MANNUCCI, [6, 6], MANNUCCI, { definition: "por penales (3–1)" }),
    series("Final por el segundo ascenso", ADA, MANNUCCI, [0, 2], MANNUCCI, { legs: 1, n_expected: 1, n_matches: 1 }),
  ]);
  it("Liga 2 2026: campeón, ascendido por la final del segundo ascenso y su perdedor tercero", () => {
    const podium = podiumCompetition(liga2, moves("liga-2", [USM.key, MANNUCCI.key]))!;
    expect(podium.places.map((p) => [p.place, p.clubName, p.label, p.promoted, p.shared])).toEqual([
      [1, "Universidad San Martín", "Campeón", true, false], [2, "Carlos A. Mannucci", "Ascendido", true, false], [3, "ADA Jaén", "Tercero", false, false],
    ]);
    expect(podium.places[1].detail).toBe("Ganó la final por el segundo ascenso; sube a la Liga 1");
    expect(podium.places[2].detail).toBe("Perdió la final por el segundo ascenso");
    expect(podium.criterion).toBe("Lo decidió la final a ida y vuelta; el segundo puesto, la final por el segundo ascenso.");
    expect(podium.pointsNote).toBeNull();
    expect(podium.places.every((p) => p.points === null)).toBe(true);
  });
  it("los hechos ponen primero al que pasa (aunque «aggregate» venga en otro orden) y «global» solo si hay dos partidos", () => {
    expect(podiumCompetition(liga2, null)!.facts).toEqual([
      { term: "Final", detail: "Universidad San Martín 4–2 ADA Jaén (global)" },
      { term: "Final por el segundo ascenso", detail: "Carlos A. Mannucci 2–0 ADA Jaén" },
    ]);
  });
  it("sin el movimiento de ascenso, el segundo es «Subcampeón» y no promete que sube", () => {
    const podium = podiumCompetition(liga2, null)!;
    expect(podium.places[1].label).toBe("Subcampeón");
    expect(podium.places[1].promoted).toBe(false);
    expect(podium.places[1].detail).toBe("Ganó la final por el segundo ascenso");
  });
  it("un ascenso de otra temporada o de otra liga no cuenta", () => {
    expect(podiumCompetition(liga2, moves("liga-2", [USM.key], 2025))!.places[0].promoted).toBe(false);
    expect(podiumCompetition(liga2, moves("liga-3", [USM.key]))!.places[0].promoted).toBe(false);
  });
  it("Liga 2 2025: el partido por el segundo ascenso se llama «Segundo ascenso» y el tercero es quien lo pierde", () => {
    const view2025 = view("liga-2", [
      series("Final", club("deportivo-moquegua", "Deportivo Moquegua"), club("fc-cajamarca", "FC Cajamarca"), [2, 3], club("fc-cajamarca", "FC Cajamarca")),
      series("Tercer puesto", COMERCIO, club("universidad-cesar-vallejo", "Universidad César Vallejo"), [2, 4], club("universidad-cesar-vallejo", "Universidad César Vallejo")),
      series("Segundo ascenso", club("deportivo-moquegua", "Deportivo Moquegua"), club("universidad-cesar-vallejo", "Universidad César Vallejo"), [4, 2], club("deportivo-moquegua", "Deportivo Moquegua")),
    ], 2025);
    const podium = podiumCompetition(view2025, moves("liga-2", ["fc-cajamarca", "deportivo-moquegua"], 2025))!;
    expect(podium.places.map((p) => [p.place, p.clubName, p.label])).toEqual([[1, "FC Cajamarca", "Campeón"], [2, "Deportivo Moquegua", "Ascendido"], [3, "Universidad César Vallejo", "Tercero"]]);
    expect(podium.places[1].detail).toBe("Ganó la serie por el segundo ascenso; sube a la Liga 1"); // en 2025 fue a ida y vuelta: no es «el partido»
    expect(podium.places[2].detail).toBe("Perdió la serie por el segundo ascenso");
    expect(podium.criterion).toBe("Lo decidió la final a ida y vuelta; el segundo puesto, la serie por el segundo ascenso.");
  });
  it("si el segundo puesto se jugó a partido único se dice «el partido por el segundo ascenso»", () => {
    const single = view("liga-2", [
      series("Final", USM, ADA, [4, 2], USM),
      series("Segundo ascenso", ADA, MANNUCCI, [0, 2], MANNUCCI, { legs: 1 }),
    ], 2025);
    expect(podiumCompetition(single, null)!.places[1].detail).toBe("Ganó el partido por el segundo ascenso");
  });
  it("la «Final» del reducido (Liga 2 2023 y 2024) decide el otro ascenso, no el título: sin podio (el campeón sale de la tabla y daría un campeón falso)", () => {
    // forma real de Liga 2 2023: la «Final» del reducido la ganó Los Chankas por penales a Alianza Universidad; el campeón fue Comerciantes Unidos, por la tabla
    const reducido: CompSeasonView = {
      ...view("liga-2", [], 2023),
      phases: [{ phase: "reducido", name: "Reducido", ordinal: 2, groups: [series("Final", USM, MANNUCCI, [4, 4], MANNUCCI, { definition: "por penales (3–2)" })] }],
    };
    expect(podiumCompetition(reducido, null)).toBeNull();
    for (const phase of ["reducido", "regular", "general", "fase-final", "promocion"]) {
      expect(podiumCompetition({ ...reducido, phases: [{ ...reducido.phases[0], phase }] }, null)).toBeNull();
    }
    expect(podiumCompetition({ ...reducido, phases: [{ ...reducido.phases[0], phase: "definiciones" }] }, null)!.places[0].clubName).toBe("Carlos A. Mannucci"); // la misma serie en la fase del título sí
  });
  it("una final por penales lleva la tanda en el hecho; sin serie por el segundo puesto el segundo es el finalista y los semifinalistas comparten el tercero", () => {
    const penalties = view("liga-2", [
      series("Semifinal 1", COMERCIO, MANNUCCI, [1, 4], MANNUCCI), series("Semifinal 2", ADA, USM, [3, 6], USM),
      series("Final", USM, MANNUCCI, [4, 4], MANNUCCI, { definition: "por penales (3–2)" }),
    ], 2025);
    const podium = podiumCompetition(penalties, null)!;
    expect(podium.facts).toEqual([{ term: "Final", detail: "Carlos A. Mannucci 4–4 Universidad San Martín (global) · por penales (3–2)" }]);
    expect(podium.places.map((p) => [p.place, p.clubName, p.label])).toEqual([
      [1, "Carlos A. Mannucci", "Campeón"], [2, "Universidad San Martín", "Subcampeón"], [3, "Unión Comercio", "Semifinalista"], [3, "ADA Jaén", "Semifinalista"],
    ]);
  });

  const liga3 = view("liga-3", [series("Semifinal 1", SCB, ALB, [0, 2], ALB), series("Semifinal 2", VALLE, ECOSEM, [1, 3], ECOSEM), series("Final", ECOSEM, ALB, [3, 4], ALB)]);
  it("Liga 3 2026: sin partido por el tercer puesto, el tercero es compartido", () => {
    const podium = podiumCompetition(liga3, moves("liga-3", [ALB.key]))!;
    expect(podium.liga).toBe("liga-3");
    expect(podium.places.map((p) => [p.place, p.clubName, p.label, p.shared])).toEqual([
      [1, "Alianza Lima B", "Campeón", false], [2, "Ecosem Pasco", "Subcampeón", false], [3, "Sporting Cristal B", "Semifinalista", true], [3, "Valle Sagrado FC", "Semifinalista", true],
    ]);
    expect(podium.places[2].detail).toBe("Perdió la semifinal; no hubo partido por el tercer puesto");
    expect(podium.places[0].promoted).toBe(true);
    expect(podium.places[1].promoted).toBe(false);
    expect(podium.places[0].crest).toBe("/assets/teams/alianza-lima-b.png"); // el escudo tal como lo da la API (la filial ya trae el del club principal)
    expect(podium.places[0].href).toBe("/liga-3/2026/clubes/alianza-lima-b");
    expect(podium.facts).toEqual([{ term: "Final", detail: "Alianza Lima B 4–3 Ecosem Pasco (global)" }]);
    expect(podium.criterion).toBe("Lo decidió la final a ida y vuelta.");
  });
  it("con partido por el tercer puesto, un solo tercero (no compartido)", () => {
    const withThird = view("liga-3", [...(liga3.phases[0].groups as SeriesGroup[]), series("Tercer puesto", SCB, VALLE, [1, 0], SCB, { legs: 1 })]);
    const podium = podiumCompetition(withThird, null)!;
    expect(thirds(podium)).toEqual(["Sporting Cristal B"]);
    expect(podium.places[2]).toMatchObject({ label: "Tercero", shared: false, detail: "Ganó el partido por el tercer puesto" });
  });
  it("final incompleta, sin definición, ausente o duplicada: no hay podio", () => {
    expect(podiumCompetition(view("liga-3", [series("Final", ALB, ECOSEM, [1, 1], null, { complete: false })]), null)).toBeNull();
    expect(podiumCompetition(view("liga-3", [series("Final", ALB, ECOSEM, [3, 3], null, { definition: "definición no registrada en el origen" })]), null)).toBeNull();
    expect(podiumCompetition(view("liga-3", []), null)).toBeNull();
    expect(podiumCompetition(view("liga-3", [series("Final", ALB, ECOSEM, [1, 0], ALB), series("Final", SCB, VALLE, [1, 0], SCB)]), null)).toBeNull();
    expect(podiumCompetition(null, null)).toBeNull();
    expect(podiumCompetition(undefined, null)).toBeNull();
  });
  it("con la serie por el segundo puesto sin decidir, o con dos, la temporada no ha terminado o el formato no se conoce: no hay podio", () => {
    const final = series("Final", ADA, USM, [2, 4], USM);
    expect(podiumCompetition(view("liga-2", [final, series("Final por el segundo ascenso", ADA, MANNUCCI, [0, 0], null, { legs: 1, complete: false })]), null)).toBeNull();
    expect(podiumCompetition(view("liga-2", [final, series("Segundo ascenso", ADA, MANNUCCI, [0, 2], MANNUCCI), series("Final por el segundo ascenso", ADA, MANNUCCI, [0, 2], MANNUCCI)]), null)).toBeNull();
  });
  it("«Final por el segundo ascenso» sola no es la final del campeonato", () => {
    expect(podiumCompetition(view("liga-2", [series("Final por el segundo ascenso", ADA, MANNUCCI, [0, 2], MANNUCCI, { legs: 1 })]), null)).toBeNull();
  });
  it("datos contradictorios (el campeón ganó también la serie por el segundo puesto): no inventa", () => {
    const contradictory = view("liga-2", [series("Final", ADA, USM, [2, 4], USM), series("Final por el segundo ascenso", ADA, USM, [0, 2], USM, { legs: 1 })]);
    expect(podiumCompetition(contradictory, null)).toBeNull();
  });
  it("una semifinal sin decidir: sin tercero (el podio sale con dos puestos)", () => {
    const partial = view("liga-3", [series("Semifinal 1", SCB, ALB, [0, 2], ALB), series("Semifinal 2", VALLE, ECOSEM, [1, 1], null, { complete: false }), series("Final", ECOSEM, ALB, [3, 4], ALB)]);
    expect(podiumCompetition(partial, null)!.places.map((p) => p.place)).toEqual([1, 2]);
  });
  it("sin semifinales (o con una sola) no hay tercero, y las tablas no cuentan como series", () => {
    const final = series("Final", ECOSEM, ALB, [3, 4], ALB);
    expect(podiumCompetition(view("liga-3", [final]), null)!.places.map((p) => p.place)).toEqual([1, 2]);
    expect(podiumCompetition(view("liga-3", [series("Semifinal 1", SCB, ALB, [0, 2], ALB), final]), null)!.places.map((p) => p.place)).toEqual([1, 2]);
    const withTable: CompSeasonView = { ...view("liga-3", [final]), phases: [{ phase: "definiciones", name: "Definiciones", ordinal: 1, groups: [{ group: "final", name: "Final", kind: "tabla", legs: null, n_expected: null, n_matches: null, gaps: 0, table: [] }, final] }] };
    expect(podiumCompetition(withTable, null)!.places[0].clubName).toBe("Alianza Lima B");
  });
  it("el nombre del grupo no distingue mayúsculas, tildes ni espacios de más", () => {
    const loose = view("liga-2", [series("  FINAL ", ADA, USM, [2, 4], USM), series("Final  por el Segundo  Ascenso", ADA, MANNUCCI, [0, 2], MANNUCCI, { legs: 1 })]);
    expect(podiumCompetition(loose, null)!.places.map((p) => p.clubName)).toEqual(["Universidad San Martín", "Carlos A. Mannucci", "ADA Jaén"]);
  });
  it("un club con clave rara lleva su ficha codificada", () => {
    const odd = club("a/b c", "Club Raro");
    const podium = podiumCompetition(view("liga-3", [series("Final", odd, ALB, [2, 1], odd)]), null)!;
    expect(podium.places[0].href).toBe("/liga-3/2026/clubes/a%2Fb%20c");
  });
});
