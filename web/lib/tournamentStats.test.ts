import { leadersCompetition } from "./leaders";
import { clubStatRows, excludedNote, STATS_SCORERS } from "./tournamentStats";
import type { CompClubStats, CompScorers } from "./competitionTypes";

const club = (key: string, name: string) => ({ key, name, color: "#123456", crest: null });

function stats(over: Partial<CompClubStats> = {}): CompClubStats {
  return { club: club("union-comercio", "Unión Comercio"), played: 25, gf: 35, ga: 22, clean_sheets: 13, clean_sheet_share: 0.52, gf_pg: 1.4, ga_pg: 0.88, ...over };
}

describe("clubStatRows", () => {
  it("formatea cada club con coma decimal y su puesto en el orden de la API", () => {
    const rows = clubStatRows([stats(), stats({ club: club("b", "Beta"), clean_sheets: 0, clean_sheet_share: 0, gf_pg: 1, ga_pg: 2.3333 })]);
    expect(rows[0]).toEqual({ pos: 1, key: "union-comercio", club: stats().club, played: "25", gf: "35", ga: "22", cleanSheets: "13", cleanShare: "52 %", gfPg: "1,40", gaPg: "0,88" });
    expect(rows[1]).toMatchObject({ pos: 2, cleanSheets: "0", cleanShare: "0 %", gfPg: "1,00", gaPg: "2,33" });
  });
  it("sin clubes, nada; un dato nulo es un guion y no un cero", () => {
    expect(clubStatRows([])).toEqual([]);
    expect(clubStatRows(null)).toEqual([]);
    expect(clubStatRows([stats({ clean_sheet_share: null as unknown as number })])[0].cleanShare).toBe("—");
  });
});

describe("excludedNote", () => {
  it("dice qué partidos quedan fuera, en singular o plural, y omite lo que es cero", () => {
    expect(excludedNote({ walkovers: 3, sin_marcador: 2 })).toBe("Solo cuentan los partidos jugados, de todas las fases: quedan fuera 3 partidos adjudicados de oficio y 2 sin marcador registrado.");
    expect(excludedNote({ walkovers: 1, sin_marcador: 0 })).toBe("Solo cuentan los partidos jugados, de todas las fases: queda fuera 1 partido adjudicado de oficio.");
    expect(excludedNote({ walkovers: 0, sin_marcador: 1 })).toBe("Solo cuentan los partidos jugados, de todas las fases: queda fuera 1 partido sin marcador registrado.");
    expect(excludedNote({ walkovers: 0, sin_marcador: 0 })).toBe("Solo cuentan los partidos jugados, de todas las fases.");
    expect(excludedNote(undefined)).toBe("Solo cuentan los partidos jugados, de todas las fases.");
  });
  it("no nombra ninguna fuente de datos", () => {
    expect(excludedNote({ walkovers: 3, sin_marcador: 2 })).not.toMatch(/dechalaca|sofascore/i);
  });
});

describe("goleadores de la pestaña (top 20)", () => {
  const scorers: CompScorers = {
    liga: "liga-2",
    season: 2026,
    rows: Array.from({ length: 25 }, (_, index) => ({ rank: index + 1, player: `Jugador ${index + 1}`, player_key: `j${index + 1}`, club: club("c", "Club"), goals: 30 - index })),
  };
  it("leadersCompetition admite un tamaño: la pestaña muestra 20 y el podio sigue en 5", () => {
    expect(STATS_SCORERS).toBe(20);
    expect(leadersCompetition(scorers, STATS_SCORERS)?.scorers).toHaveLength(20);
    expect(leadersCompetition(scorers)?.scorers).toHaveLength(5);
    expect(leadersCompetition({ ...scorers, rows: [] }, STATS_SCORERS)).toBeNull();
  });
});
