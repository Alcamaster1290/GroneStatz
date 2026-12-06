import {
  ciText,
  contextFacts,
  contrastText,
  coverageSummary,
  distinguishSummary,
  emptyText,
  linesParams,
  linkSeason,
  metricText,
  pairName,
  pairRows,
  parseLinesView,
  rowTags,
  scopeLabel,
  seasonsText,
  signedDiff,
  surname,
} from "./lines";
import type { LineRow } from "./linesTypes";

const SEASONS = [2026, 2025, 2024, 2023, 2022];

function row(over: Partial<LineRow> = {}): LineRow {
  return {
    season: 0,
    line: "centrales",
    rank: 1,
    matches: 23,
    seasons: "2022,2023",
    metric: "ga_pg",
    value: 0.652173913,
    ga_pg: 0.652173913,
    gf_pg: 1.2173913043,
    gd_pg: 0.565,
    points_pg: 1.6,
    win_share: 0.4347826087,
    clean_sheet_share: 0.5217391304,
    xg_pg: 1.4786661559,
    xga_pg: 0.806,
    xg_matches: 23,
    n_without: 39,
    without_value: 0.9487179487,
    without_ga_pg: 0.9487179487,
    without_gf_pg: 1.69,
    without_points_pg: 2.12,
    diff: -0.2965440357,
    diff_low: -0.7703455964,
    diff_high: 0.1594760312,
    ci_low: 0.347826087,
    ci_high: 1.0,
    league_mean: 1.33,
    shrunk: 0.79,
    sample: "corta",
    distinguishable: false,
    team: { team_id: 2308, name: "Melgar", color: "#cc0000", crest: "/assets/teams/2308.png" },
    players: [
      { player_id: 122618, name: "Leonel Galeano", short_name: "L. Galeano", photo: "/assets/players/122618.png" },
      { player_id: 923740, name: "Alec Deneumostier", short_name: "A. Deneumostier", photo: null },
    ],
    ...over,
  };
}

describe("parseLinesView", () => {
  it("por omisión, centrales y la carrera", () => {
    expect(parseLinesView({}, SEASONS)).toEqual({ line: "centrales", season: 0, min: null });
  });
  it("lee la línea y una temporada que existe", () => {
    expect(parseLinesView({ linea: "delanteros", season: "2024" }, SEASONS)).toEqual({ line: "delanteros", season: 2024, min: null });
    expect(parseLinesView({ linea: "DELANTEROS" }, SEASONS).line).toBe("delanteros");
  });
  it("la basura cae al valor por omisión, sin lanzar", () => {
    expect(parseLinesView({ linea: "medios", season: "abc" }, SEASONS)).toEqual({ line: "centrales", season: 0, min: null });
    expect(parseLinesView({ linea: ["delanteros", "x"], season: "1999" }, SEASONS)).toEqual({ line: "delanteros", season: 0, min: null });
    expect(parseLinesView({ season: "2024.5" }, SEASONS).season).toBe(0);
    expect(parseLinesView({ season: "-1" }, SEASONS).season).toBe(0);
    expect(parseLinesView({ season: "" }, SEASONS).season).toBe(0);
    expect(parseLinesView({ season: "0" }, SEASONS).season).toBe(0);
  });
});

describe("linesParams", () => {
  it("omite los valores por omisión", () => {
    expect(linesParams({ line: "centrales", season: 0, min: null })).toEqual({ linea: undefined, season: undefined, min: undefined });
    expect(linesParams({ line: "delanteros", season: 2025, min: null })).toEqual({ linea: "delanteros", season: 2025, min: undefined });
  });
  it("conserva el mínimo elegido", () => {
    expect(linesParams({ line: "centrales", season: 0, min: 20 })).toEqual({ linea: undefined, season: undefined, min: 20 });
  });
});

describe("mínimo de partidos de la URL", () => {
  it("solo acepta los valores que la página ofrece y si no, el de por omisión (null)", () => {
    expect(parseLinesView({ min: "15" }, SEASONS).min).toBe(15);
    expect(parseLinesView({ min: "20" }, SEASONS).min).toBe(20);
    expect(parseLinesView({ min: "30" }, SEASONS).min).toBe(30);
    expect(parseLinesView({ min: "8" }, SEASONS).min).toBeNull(); // 8 es el mínimo de la tabla: no es un filtro
    for (const raw of ["abc", "", "-5", "1000", "12.5", "0", "7"]) expect(parseLinesView({ min: raw }, SEASONS).min).toBeNull();
    expect(parseLinesView({ min: ["20", "30"] }, SEASONS).min).toBe(20);
  });
});

describe("scopeLabel y seasonsText", () => {
  it("la carrera nombra sus extremos", () => {
    expect(scopeLabel(0, SEASONS)).toBe("Carrera 2022-2026");
    expect(scopeLabel(2024, SEASONS)).toBe("2024");
  });
  it("une temporadas seguidas y separa las sueltas", () => {
    expect(seasonsText("2022,2023")).toBe("2022-2023");
    expect(seasonsText("2023,2024,2025,2026")).toBe("2023-2026");
    expect(seasonsText("2024")).toBe("2024");
    expect(seasonsText("2022,2024,2025")).toBe("2022, 2024-2025");
    expect(seasonsText("")).toBe("");
  });
});

describe("surname y pairName", () => {
  it("usa el apellido del nombre corto, con varias iniciales", () => {
    expect(surname({ name: "Leonel Galeano", short_name: "L. Galeano" })).toBe("Galeano");
    expect(surname({ name: "José Miguel Manzaneda", short_name: "J. M. Manzaneda" })).toBe("Manzaneda");
    expect(surname({ name: "Ignácio", short_name: "Ignácio" })).toBe("Ignácio");
  });
  it("sin nombre corto, el último token del nombre", () => {
    expect(surname({ name: "Alec Deneumostier", short_name: null })).toBe("Deneumostier");
    expect(surname({ name: "Alec Deneumostier", short_name: "" })).toBe("Deneumostier");
    expect(surname({ name: "Alec Deneumostier", short_name: "A." })).toBe("Deneumostier");
  });
  it("no rompe las tildes y recupera la que perdió el nombre corto", () => {
    expect(surname({ name: "Irven Ávila", short_name: "I. Ávila" })).toBe("Ávila");
    expect(surname({ name: "Renzo Garcés", short_name: "R. Garces" })).toBe("Garcés");
    expect(surname({ name: "Nicolás Ortíz", short_name: "N. Ortíz" })).toBe("Ortíz");
  });
  it("«Apellido & Apellido» solo para duplas", () => {
    expect(pairName(row().players)).toBe("Galeano & Deneumostier");
    expect(pairName(row().players.slice(0, 1))).toBeNull();
    expect(pairName([...row().players, { player_id: 1, name: "Otro Más", short_name: null, photo: null }])).toBeNull();
    expect(pairName([])).toBeNull();
  });
  it("pairRows descarta lo que no es dupla", () => {
    const trio = row({ players: [...row().players, { player_id: 1, name: "Otro", short_name: null, photo: null }] });
    expect(pairRows([row(), trio, row({ rank: 2 })]).map((item) => item.rank)).toEqual([1, 2]);
    expect(pairRows([])).toEqual([]);
  });
});

describe("metricText, ciText y signedDiff", () => {
  it("coma decimal con dos cifras", () => {
    expect(metricText(0.652173913)).toBe("0,65");
    expect(metricText(null)).toBe("—");
  });
  it("el intervalo, o nada si falta un extremo", () => {
    expect(ciText(0.347826087, 1)).toBe("IC 0,35 a 1,00");
    expect(ciText(null, 1)).toBeNull();
    expect(ciText(0.3, null)).toBeNull();
  });
  it("signo menos tipográfico; el cero sin signo", () => {
    expect(signedDiff(-0.2965)).toBe("−0,30");
    expect(signedDiff(0.101)).toBe("+0,10");
    expect(signedDiff(-0.001)).toBe("0,00");
    expect(signedDiff(null)).toBe("—");
  });
});

describe("contextFacts", () => {
  it("centrales: PJ juntos, sin recibir gol y victorias", () => {
    expect(contextFacts(row())).toEqual(["23 PJ juntos", "52 % sin recibir gol", "43 % victorias"]);
  });
  it("delanteros: xG por partido y victorias; avisa si el xG cubre menos partidos", () => {
    const forwards = row({ line: "delanteros", metric: "gf_pg", matches: 18, xg_pg: 1.8477, xg_matches: 18, win_share: 0.6111 });
    expect(contextFacts(forwards)).toEqual(["18 PJ juntos", "xG 1,85 por partido", "61 % victorias"]);
    expect(contextFacts({ ...forwards, xg_matches: 12 })[1]).toBe("xG 1,85 por partido (en 12 PJ)");
  });
  it("sin dato, guion y no un cero", () => {
    expect(contextFacts(row({ clean_sheet_share: null, win_share: null }))).toEqual(["23 PJ juntos", "— sin recibir gol", "— victorias"]);
    expect(contextFacts(row({ line: "delanteros", xg_pg: null, xg_matches: null }))[1]).toBe("xG — por partido");
  });
});

describe("contrastText", () => {
  it("con y sin, n y diferencia con su intervalo", () => {
    expect(contrastText(row())).toBe("Sin ellos: 0,95 (n=39) · diferencia −0,30 (IC −0,77 a +0,16)");
  });
  it("sin intervalo de la diferencia, solo la diferencia", () => {
    expect(contrastText(row({ diff_low: null, diff_high: null }))).toBe("Sin ellos: 0,95 (n=39) · diferencia −0,30");
  });
  it("sin partidos sin ellos, lo dice", () => {
    expect(contrastText(row({ without_value: null, n_without: 0, diff: null, diff_low: null, diff_high: null }))).toBe("Sin ellos: no hay partidos para comparar");
  });
  it("pocos partidos sin ellos, sigue dando la cifra con su n", () => {
    expect(contrastText(row({ n_without: 1, without_value: 2, diff: -1.35, diff_low: null, diff_high: null }))).toBe("Sin ellos: 2,00 (n=1) · diferencia −1,35");
  });
});

describe("rowTags", () => {
  it("no se distingue y muestra corta", () => {
    expect(rowTags(row()).map((tag) => tag.text)).toEqual(["no se distingue de su equipo sin ellos", "muestra corta"]);
  });
  it("se distingue y muestra suficiente", () => {
    expect(rowTags(row({ distinguishable: true, sample: "suficiente" }))).toEqual([{ key: "distingue", text: "se distingue de su equipo sin ellos", tone: "win" }]);
  });
  it("sin partidos sin ellos, no se puede comparar", () => {
    expect(rowTags(row({ without_value: null, n_without: 0, sample: "suficiente" })).map((tag) => tag.text)).toEqual(["sin partidos sin ellos para comparar"]);
  });
  it("pocos partidos sin ellos se marca", () => {
    expect(rowTags(row({ n_without: 6, sample: "suficiente" })).map((tag) => tag.text)).toEqual(["no se distingue de su equipo sin ellos", "solo 6 partidos sin ellos"]);
    expect(rowTags(row({ n_without: 1, sample: "suficiente" })).map((tag) => tag.text)).toContain("solo 1 partido sin ellos");
  });
});

describe("coverageSummary", () => {
  const centrales = [
    { reason: "entra", team_matches: 2299 },
    { reason: "defensa de 3", team_matches: 450 },
    { reason: "defensa de 5", team_matches: 304 },
    { reason: "sin titulares", team_matches: 92 },
    { reason: "integrante con menos de 45 min", team_matches: 69 },
    { reason: "administrativo", team_matches: 12 },
    { reason: "sin average_y", team_matches: 7 },
    { reason: "menos de 2 defensas", team_matches: 3 },
  ];
  it("arma la frase en español con miles con punto", () => {
    expect(coverageSummary(centrales)).toBe(
      "Entran 2.299 de 3.236 equipo-partido; quedan fuera 450 con defensa de 3, 304 con defensa de 5, 92 sin alineación titular, 69 en que un titular de la dupla jugó menos de 45 minutos, 12 con resultado administrativo, 7 sin posiciones medias para reconocer a los centrales y 3 con menos de 2 defensas.",
    );
  });
  it("delanteros y motivos desconocidos tal cual", () => {
    expect(coverageSummary([{ reason: "no exactamente 2 delanteros", team_matches: 1770 }, { reason: "entra", team_matches: 1322 }, { reason: "raro", team_matches: 1 }])).toBe(
      "Entran 1.322 de 3.093 equipo-partido; quedan fuera 1.770 sin exactamente 2 delanteros titulares y 1 raro.",
    );
  });
  it("todo entra, o nada que contar", () => {
    expect(coverageSummary([{ reason: "entra", team_matches: 10 }])).toBe("Entran los 10 equipo-partido.");
    expect(coverageSummary([])).toBeNull();
  });
  it("un solo motivo de exclusión, sin «y»", () => {
    expect(coverageSummary([{ reason: "entra", team_matches: 5 }, { reason: "defensa de 3", team_matches: 1 }])).toBe("Entran 5 de 6 equipo-partido; queda fuera 1 con defensa de 3.");
  });
});

describe("distinguishSummary", () => {
  it("cuenta las que se distinguen", () => {
    const rows = [row({ distinguishable: true }), ...Array.from({ length: 14 }, () => row())];
    expect(distinguishSummary(rows)).toBe("Solo 1 de 15 duplas se distingue de su equipo sin ella.");
    expect(distinguishSummary([row(), row(), row()])).toBe("Ninguna de las 3 duplas se distingue de su equipo sin ella.");
    expect(distinguishSummary([row({ distinguishable: true }), row({ distinguishable: true }), row()])).toBe("2 de 3 duplas se distinguen de su equipo sin ellas.");
    expect(distinguishSummary([row({ distinguishable: true }), row({ distinguishable: true })])).toBe("Las 2 duplas se distinguen de su equipo sin ellas.");
    expect(distinguishSummary([row({ distinguishable: true })])).toBe("La única dupla se distingue de su equipo sin ella.");
    expect(distinguishSummary([row()])).toBe("La única dupla no se distingue de su equipo sin ella.");
  });
  it("lista vacía: nada que decir", () => {
    expect(distinguishSummary([])).toBeNull();
  });
});

describe("emptyText y linkSeason", () => {
  it("el estado vacío nombra el mínimo y el alcance", () => {
    expect(emptyText(15, "2023")).toBe("Ninguna dupla alcanza los 15 partidos juntos como titulares en 2023.");
    expect(emptyText(20, "Carrera 2022-2026")).toBe("Ninguna dupla alcanza los 20 partidos juntos como titulares en la carrera 2022-2026.");
  });
  it("la ficha del jugador abre en la última temporada de la dupla, o en la del alcance", () => {
    expect(linkSeason(row({ seasons: "2022,2023" }), 0)).toBe(2023);
    expect(linkSeason(row({ seasons: "" }), 0)).toBeNull();
    expect(linkSeason(row({ seasons: "2022,2023" }), 2022)).toBe(2022);
  });
});
