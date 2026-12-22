import { leadersCompetition, leadersLiga1, LEADERS_SIZE } from "./leaders";
import type { CompKeepers, CompScorers } from "./competitionTypes";
import type { LeaderCategory, LeaderRow, PlayerLeaders } from "./types";

// Las cinco filas de goles y de asistencias son las de `/v1/seasons/2026/player-leaders?limit=5` (Liga 1 2026).

const team = (team_id: number, name: string) => ({ team_id, name, color: "#112548", crest: `/assets/teams/${team_id}.png` });
const row = (player_id: number, name: string, value: number, club: ReturnType<typeof team> | null): LeaderRow => ({
  player_id, name, short_name: null, photo: null, team: club, value, matches: 30, minutes: 2400,
});
const category = (key: string, rows: LeaderRow[]): LeaderCategory => ({
  key, label: key === "goals" ? "Goles" : "Asistencias", group: "ataque", kind: "total", min_minutes: null, role: null, rows,
});
const leaders = (...categories: LeaderCategory[]): PlayerLeaders => ({ release_id: "r", season: 2026, categories });

const ALIANZA = team(2311, "Alianza Lima");
const CUSCO = team(63760, "Cusco FC");
const CIENCIANO_FC = team(2301, "Cienciano");
const U = team(2305, "Universitario");
const CAJAMARCA = team(1082002, "FC Cajamarca");
const CRISTAL = team(2302, "Sporting Cristal");
const MELGAR = team(2308, "Melgar");

const GOALS = [
  row(338957, "Eryc Castillo", 23, ALIANZA), row(325609, "Facundo Callejo", 19, CUSCO), row(906002, "Carlos Garcés", 18, CIENCIANO_FC),
  row(1016972, "Álex Valera", 18, U), row(31175, "Hernán Barcos", 16, CAJAMARCA),
];
const ASSISTS = [
  row(46988, "Yoshimar Yotún", 13, CRISTAL), row(1009556, "Nicolás Quagliata", 12, MELGAR), row(937859, "Santiago González", 9, CRISTAL),
  row(924783, "Jairo Concha", 9, U), row(542636, "Jairo Vélez", 9, ALIANZA),
];

describe("leadersLiga1", () => {
  it("toma cinco goleadores y cinco asistentes, con posición, club, cifra y la ficha del jugador en esa temporada", () => {
    const result = leadersLiga1(leaders(category("goals", GOALS), category("assists", ASSISTS)))!;
    expect(result.scorers).toHaveLength(5);
    expect(result.scorers[0]).toEqual({
      rank: 1, name: "Eryc Castillo", clubName: "Alianza Lima", clubCrest: "/assets/teams/2311.png", value: 23, href: "/jugadores/338957-eryc-castillo?season=2026",
    });
    expect(result.scorers.map((item) => item.rank)).toEqual([1, 2, 3, 4, 5]);
    expect(result.scorers[3].href).toBe("/jugadores/1016972-alex-valera?season=2026"); // sin tildes en la ruta
    expect(result.assists!.map((item) => [item.name, item.value])).toEqual([["Yoshimar Yotún", 13], ["Nicolás Quagliata", 12], ["Santiago González", 9], ["Jairo Concha", 9], ["Jairo Vélez", 9]]);
  });

  it("respeta el orden de la API (no reordena) y no pasa de cinco aunque lleguen más", () => {
    const many = Array.from({ length: 8 }, (_, index) => row(index + 1, `Jugador ${index + 1}`, 20 - index, ALIANZA));
    const result = leadersLiga1(leaders(category("goals", many), category("assists", ASSISTS)))!;
    expect(result.scorers.map((item) => item.name)).toEqual(["Jugador 1", "Jugador 2", "Jugador 3", "Jugador 4", "Jugador 5"]);
    expect(LEADERS_SIZE).toBe(5);
  });

  it("descarta las filas sin valor o con valor 0 y numera las que quedan", () => {
    const dirty = [row(1, "Con goles", 4, ALIANZA), row(2, "Sin valor", null as unknown as number, ALIANZA), row(3, "Cero", 0, ALIANZA), row(4, "Uno", 1, ALIANZA), row(5, "No es número", Number.NaN, ALIANZA)];
    const result = leadersLiga1(leaders(category("goals", dirty), category("assists", ASSISTS)))!;
    expect(result.scorers.map((item) => [item.rank, item.name])).toEqual([[1, "Con goles"], [2, "Uno"]]);
  });

  it("si una lista queda vacía y la otra no, la vacía es [] (hay datos de Liga 1: no es «no se registran»)", () => {
    const onlyGoals = leadersLiga1(leaders(category("goals", GOALS)))!;
    expect(onlyGoals.assists).toEqual([]);
    const onlyAssists = leadersLiga1(leaders(category("goals", [row(1, "Cero", 0, ALIANZA)]), category("assists", ASSISTS)))!;
    expect(onlyAssists.scorers).toEqual([]);
    expect(onlyAssists.assists).toHaveLength(5);
  });

  it("sin ninguna fila (o sin datos), devuelve null", () => {
    expect(leadersLiga1(null)).toBeNull();
    expect(leadersLiga1(undefined)).toBeNull();
    expect(leadersLiga1(leaders())).toBeNull();
    expect(leadersLiga1(leaders(category("goals", []), category("assists", [])))).toBeNull();
    expect(leadersLiga1(leaders(category("goals", [row(1, "Cero", 0, ALIANZA)]), category("assists", [])))).toBeNull();
    expect(leadersLiga1(leaders(category("xg", GOALS)))).toBeNull(); // otras categorías no cuentan
  });

  it("un jugador sin club conserva la fila, con el club vacío y sin escudo", () => {
    const result = leadersLiga1(leaders(category("goals", [row(7, "Sin club", 3, null)]), category("assists", [])))!;
    expect(result.scorers[0]).toMatchObject({ clubName: "", clubCrest: null, value: 3 });
  });
});

describe("leadersCompetition", () => {
  const club = (key: string, name: string, crest: string | null = null) => ({ key, name, color: "#1d4ed8", crest });
  const response = (rows: CompScorers["rows"]): CompScorers => ({ liga: "liga-2", season: 2026, rows });

  it("arma los goleadores sin ficha de jugador (href null) y marca las asistencias como no registradas (null)", () => {
    const result = leadersCompetition(response([
      { rank: 1, player: "Elena Soto", player_key: "elena soto", club: club("zeta-fc", "Zeta FC", "/assets/teams/1.png"), goals: 12 },
      { rank: 2, player: "Bruno Díaz", player_key: "bruno diaz", club: club("beta-fc", "Beta FC"), goals: 11 },
    ]))!;
    expect(result.assists).toBeNull();
    expect(result.scorers).toEqual([
      { rank: 1, name: "Elena Soto", clubName: "Zeta FC", clubCrest: "/assets/teams/1.png", value: 12, href: null },
      { rank: 2, name: "Bruno Díaz", clubName: "Beta FC", clubCrest: null, value: 11, href: null },
    ]);
  });

  it("no pasa de cinco, descarta goles 0 y numera de 1 a 5", () => {
    const rows = Array.from({ length: 7 }, (_, index) => ({ rank: index + 1, player: `P${index + 1}`, player_key: `p${index + 1}`, club: club("a", "A"), goals: 9 - index }));
    expect(leadersCompetition(response(rows))!.scorers.map((item) => item.rank)).toEqual([1, 2, 3, 4, 5]);
    const withZero = leadersCompetition(response([{ ...rows[0] }, { ...rows[1], goals: 0 }]))!;
    expect(withZero.scorers).toHaveLength(1);
  });

  it("sin filas o sin respuesta, null", () => {
    expect(leadersCompetition(response([]))).toBeNull();
    expect(leadersCompetition(null)).toBeNull();
    expect(leadersCompetition(undefined)).toBeNull();
    expect(leadersCompetition(response([{ rank: 1, player: "Cero", player_key: "cero", club: club("a", "A"), goals: 0 }]))).toBeNull();
  });
});

describe("leadersCompetition con los arqueros (porterías a cero en lugar de las asistencias que no se registran)", () => {
  const club = (key: string, name: string, crest: string | null = null) => ({ key, name, color: "#1d4ed8", crest });
  const scorers: CompScorers = { liga: "liga-2", season: 2026, rows: [{ rank: 1, player: "Elena Soto", player_key: "elena soto", club: club("zeta-fc", "Zeta FC"), goals: 12 }] };
  const keepers = (rows: CompKeepers["rows"]): CompKeepers => ({ liga: "liga-2", season: 2026, rows });
  const keeper = (rank: number, name: string, cleanSheets: number, matches = 20) => ({ rank, player: name, player_key: name.toLowerCase(), club: club("alfa-fc", "Alfa FC", "/assets/teams/2.png"), clean_sheets: cleanSheets, matches });

  it("arma las porterías a cero con el club y la cifra, sin ficha de jugador, en el orden de la API", () => {
    const result = leadersCompetition(scorers, LEADERS_SIZE, keepers([keeper(1, "Emile Franco", 12), keeper(2, "Marcos Díaz", 11)]))!;
    expect(result.cleanSheets).toEqual([
      { rank: 1, name: "Emile Franco", clubName: "Alfa FC", clubCrest: "/assets/teams/2.png", value: 12, href: null },
      { rank: 2, name: "Marcos Díaz", clubName: "Alfa FC", clubCrest: "/assets/teams/2.png", value: 11, href: null },
    ]);
    expect(result.assists).toBeNull(); // las asistencias siguen sin registrarse: lo de los arqueros es otra tabla
  });

  it("no pasa de cinco, descarta las de 0 y numera de 1 a 5", () => {
    const rows = Array.from({ length: 7 }, (_, index) => keeper(index + 1, `Arquero ${index + 1}`, 9 - index));
    expect(leadersCompetition(scorers, LEADERS_SIZE, keepers(rows))!.cleanSheets!.map((item) => item.rank)).toEqual([1, 2, 3, 4, 5]);
    expect(leadersCompetition(scorers, LEADERS_SIZE, keepers([keeper(1, "A", 3), keeper(2, "B", 0)]))!.cleanSheets).toHaveLength(1);
  });

  it("sin respuesta de arqueros (API anterior o petición fallida) no hay cleanSheets: la página sigue con su nota de siempre", () => {
    expect(leadersCompetition(scorers)!.cleanSheets).toBeNull();
    expect(leadersCompetition(scorers, LEADERS_SIZE, null)!.cleanSheets).toBeNull();
    expect(leadersCompetition(scorers, LEADERS_SIZE, undefined)!.cleanSheets).toBeNull();
  });

  it("con respuesta pero sin filas es [] (hay datos: aún no hay porterías a cero, que no es «no disponible»)", () => {
    expect(leadersCompetition(scorers, LEADERS_SIZE, keepers([]))!.cleanSheets).toEqual([]);
    expect(leadersCompetition(scorers, LEADERS_SIZE, keepers([keeper(1, "Cero", 0)]))!.cleanSheets).toEqual([]);
  });

  it("los goleadores no cambian y sin goleadores sigue siendo null aunque haya arqueros", () => {
    expect(leadersCompetition(scorers, LEADERS_SIZE, keepers([keeper(1, "Emile Franco", 12)]))!.scorers).toEqual(leadersCompetition(scorers)!.scorers);
    expect(leadersCompetition({ ...scorers, rows: [] }, LEADERS_SIZE, keepers([keeper(1, "Emile Franco", 12)]))).toBeNull();
  });
});
