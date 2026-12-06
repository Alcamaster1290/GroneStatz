import {
  ciText,
  comboName,
  comboRows,
  contextFacts,
  contrastText,
  coverageSummary,
  emptyText,
  evidenceTag,
  linesParams,
  linkSeason,
  metricText,
  minutesText,
  parseLinesView,
  pValueText,
  rowTags,
  scopeLabel,
  seasonsText,
  shortListNote,
  signedDiff,
  summaryTexts,
  summaryVerdict,
  surname,
} from "./lines";
import type { LineRow, LineSummary } from "./linesTypes";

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
    z: -1.31,
    p_better: 0.909,
    minutes_together: 1130,
    off_minutes: 3784,
    on_gf: 24,
    on_ga: 4,
    on_xgf: 19.83,
    on_xga: 8.28,
    off_gf: 63,
    off_ga: 24,
    off_xgf: 60.51,
    off_xga: 36.54,
    on_gd90: 1.5929,
    off_gd90: 0.9276,
    on_xgd90: 0.9201916806,
    off_xgd90: 0.570082051,
    diff_gd90: 0.6653,
    diff_gd90_low: -0.2302,
    diff_gd90_high: 1.645,
    diff_xgd90: 0.3501096296,
    diff_xgd90_low: -0.3688836142,
    diff_xgd90_high: 1.1949918922,
    on_yellows_own: 24,
    on_reds_own: 2,
    on_yellows_rival: 36,
    on_reds_rival: 4,
    off_yellows_own: 131,
    off_reds_own: 7,
    off_yellows_rival: 115,
    off_reds_rival: 11,
    p_better_min: 0.814,
    distinguishable_min: false,
    minutes_ok: true,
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
  it("lee cada una de las 5 líneas", () => {
    for (const line of ["centrales", "medios", "trios", "cuartetos", "delanteros"] as const) expect(parseLinesView({ linea: line }, SEASONS).line).toBe(line);
    expect(parseLinesView({ linea: "Trios" }, SEASONS).line).toBe("trios");
  });
  it("la basura cae al valor por omisión, sin lanzar", () => {
    expect(parseLinesView({ linea: "volantes", season: "abc" }, SEASONS)).toEqual({ line: "centrales", season: 0, min: null });
    expect(parseLinesView({ linea: "tríos" }, SEASONS).line).toBe("centrales");
    expect(parseLinesView({ linea: "" }, SEASONS).line).toBe("centrales");
    expect(parseLinesView({ linea: ["delanteros", "x"], season: "1999" }, SEASONS)).toEqual({ line: "delanteros", season: 0, min: null });
    expect(parseLinesView({ season: "2024.5" }, SEASONS).season).toBe(0);
    expect(parseLinesView({ season: "-1" }, SEASONS).season).toBe(0);
    expect(parseLinesView({ season: "" }, SEASONS).season).toBe(0);
    expect(parseLinesView({ season: "0" }, SEASONS).season).toBe(0);
  });
});

describe("alias ?line=", () => {
  it("acepta `line` además de `linea` (y `linea` manda)", () => {
    expect(parseLinesView({ line: "medios" }, SEASONS).line).toBe("medios");
    expect(parseLinesView({ line: "medios", linea: "trios" }, SEASONS).line).toBe("trios");
    expect(parseLinesView({ line: "basura" }, SEASONS).line).toBe("centrales");
  });
});

describe("linesParams", () => {
  it("omite los valores por omisión", () => {
    expect(linesParams({ line: "centrales", season: 0, min: null })).toEqual({ linea: undefined, season: undefined, min: undefined });
    expect(linesParams({ line: "delanteros", season: 2025, min: null })).toEqual({ linea: "delanteros", season: 2025, min: undefined });
    expect(linesParams({ line: "cuartetos", season: 0, min: null })).toEqual({ linea: "cuartetos", season: undefined, min: undefined });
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
    for (const raw of ["abc", "", "-5", "1000", "12.5", "0", "7", "5"]) expect(parseLinesView({ min: raw }, SEASONS).min).toBeNull();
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

describe("surname y comboName", () => {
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
  it("«Apellido & Apellido» para duplas", () => {
    expect(comboName(row().players)).toBe("Galeano & Deneumostier");
  });
  it("tríos y cuartetos: «A, B y C» y «A, B, C y D»", () => {
    const extra = [
      { player_id: 1, name: "Jesús Castillo", short_name: "J. Castillo", photo: null },
      { player_id: 2, name: "Renzo Garcés", short_name: "R. Garces", photo: null },
    ];
    expect(comboName([...row().players, extra[0]])).toBe("Galeano, Deneumostier y Castillo");
    expect(comboName([...row().players, ...extra])).toBe("Galeano, Deneumostier, Castillo y Garcés");
  });
  it("con 0, 1 o más de 4 jugadores, null", () => {
    const one = { player_id: 1, name: "Otro Más", short_name: null, photo: null };
    expect(comboName([])).toBeNull();
    expect(comboName(row().players.slice(0, 1))).toBeNull();
    expect(comboName([...row().players, one, one, one])).toBeNull();
  });
  it("comboRows deja las filas con el número de jugadores de la línea", () => {
    const other = { player_id: 1, name: "Otro", short_name: null, photo: null };
    const trio = row({ rank: 3, line: "trios", players: [...row().players, other] });
    const quartet = row({ rank: 4, line: "cuartetos", players: [...row().players, other, other] });
    expect(comboRows([row(), trio, row({ rank: 2 })], "centrales").map((item) => item.rank)).toEqual([1, 2]);
    expect(comboRows([row(), trio], "trios").map((item) => item.rank)).toEqual([3]);
    expect(comboRows([quartet, trio], "cuartetos").map((item) => item.rank)).toEqual([4]);
    expect(comboRows([row({ line: "medios" })], "medios")).toHaveLength(1);
    expect(comboRows([], "delanteros")).toEqual([]);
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
  it("medios, tríos y cuartetos: victorias y goles a favor y en contra por partido", () => {
    const mids = row({ line: "trios", metric: "points_pg", matches: 11, win_share: 0.818, gf_pg: 1.909, ga_pg: 0.636 });
    expect(contextFacts(mids)).toEqual(["11 PJ juntos", "82 % victorias", "1,91 goles a favor y 0,64 en contra por partido"]);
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

describe("evidenceTag", () => {
  it("tendencia favorable desde 0,80", () => {
    expect(evidenceTag(row({ p_better: 0.909 }))).toEqual({ key: "tendencia-favorable", text: "tendencia favorable (sale mejor que su equipo sin ellos en el 91 % de los remuestreos; por azar, 1 de cada 5 llega al 80 %)", tone: "win" });
    expect(evidenceTag(row({ p_better: 0.8 }))?.key).toBe("tendencia-favorable");
  });
  it("tendencia desfavorable hasta 0,20", () => {
    expect(evidenceTag(row({ p_better: 0.2 }))).toEqual({ key: "tendencia-desfavorable", text: "tendencia desfavorable (sale mejor que su equipo sin ellos en el 20 % de los remuestreos)", tone: "loss" });
    expect(evidenceTag(row({ p_better: 0.05 }))?.key).toBe("tendencia-desfavorable");
  });
  it("entre medias, sin tendencia clara", () => {
    expect(evidenceTag(row({ p_better: 0.799 }))).toEqual({ key: "sin-tendencia", text: "sin tendencia clara (sale mejor que su equipo sin ellos en el 80 % de los remuestreos)", tone: "neutral" });
    expect(evidenceTag(row({ p_better: 0.21 }))?.key).toBe("sin-tendencia");
  });
  it("los extremos no se redondean a 100 % ni a 0 %", () => {
    expect(evidenceTag(row({ p_better: 0.999 }))?.text).toBe("tendencia favorable (sale mejor que su equipo sin ellos en más del 99 % de los remuestreos; por azar, 1 de cada 5 llega al 80 %)");
    expect(evidenceTag(row({ p_better: 1 }))?.text).toBe("tendencia favorable (sale mejor que su equipo sin ellos en más del 99 % de los remuestreos; por azar, 1 de cada 5 llega al 80 %)");
    expect(evidenceTag(row({ p_better: 0.001 }))?.text).toBe("tendencia desfavorable (sale mejor que su equipo sin ellos en menos del 1 % de los remuestreos)");
  });
  it("sin probabilidad, sin etiqueta", () => {
    expect(evidenceTag(row({ p_better: null }))).toBeNull();
    expect(evidenceTag(row({ p_better: undefined }))).toBeNull();
    expect(evidenceTag(row({ p_better: Number.NaN }))).toBeNull();
  });
});

describe("rowTags", () => {
  it("tendencia y muestra corta; ya no dice «no se distingue»", () => {
    expect(rowTags(row()).map((tag) => tag.text)).toEqual(["tendencia favorable (sale mejor que su equipo sin ellos en el 91 % de los remuestreos; por azar, 1 de cada 5 llega al 80 %)", "muestra corta"]);
  });
  it("se distingue, con su tendencia, y muestra suficiente", () => {
    expect(rowTags(row({ distinguishable: true, sample: "suficiente", p_better: 0.99 })).map((tag) => tag.key)).toEqual(["distingue", "tendencia-favorable"]);
  });
  it("sin partidos sin ellos, no se puede comparar ni hay tendencia", () => {
    expect(rowTags(row({ without_value: null, n_without: 0, sample: "suficiente", p_better: null })).map((tag) => tag.text)).toEqual(["sin partidos sin ellos para comparar"]);
    expect(rowTags(row({ without_value: null, n_without: 0, sample: "suficiente", p_better: 0.9 })).map((tag) => tag.key)).toEqual(["sin-contraste"]);
  });
  it("pocos partidos sin ellos se marca", () => {
    expect(rowTags(row({ n_without: 6, sample: "suficiente", p_better: 0.5 })).map((tag) => tag.text)).toEqual(["sin tendencia clara (sale mejor que su equipo sin ellos en el 50 % de los remuestreos)", "solo 6 partidos sin ellos"]);
    expect(rowTags(row({ n_without: 1, sample: "suficiente" })).map((tag) => tag.text)).toContain("solo 1 partido sin ellos");
  });
  it("sin probabilidad, solo lo demás", () => {
    expect(rowTags(row({ p_better: null })).map((tag) => tag.key)).toEqual(["corta"]);
  });
});

describe("minutesText", () => {
  it("minutos juntos, xGD por 90 con y sin ellos, diferencia con IC, goles y tarjetas", () => {
    expect(minutesText(row())).toBe(
      "Juntos 1.130 min · xGD/90 +0,92 con ellos, +0,57 sin ellos (diferencia +0,35, IC −0,37 a +1,19) · goles a favor 24 y en contra 4 en esos minutos · tarjetas del equipo: 24 amarillas y 2 rojas",
    );
  });
  it("redondea los minutos, miles con punto, signos y singulares", () => {
    expect(
      minutesText(row({ minutes_together: 3663.5, on_xgd90: 0.12, off_xgd90: -0.05, diff_xgd90: 0.17, diff_xgd90_low: -0.03, diff_xgd90_high: 0.38, on_gf: 48, on_ga: 47, on_yellows_own: 1, on_reds_own: 1 })),
    ).toBe("Juntos 3.664 min · xGD/90 +0,12 con ellos, −0,05 sin ellos (diferencia +0,17, IC −0,03 a +0,38) · goles a favor 48 y en contra 47 en esos minutos · tarjetas del equipo: 1 amarilla y 1 roja");
  });
  it("sin IC, solo la diferencia; sin goles o tarjetas, se omiten", () => {
    expect(minutesText(row({ diff_xgd90_low: null, diff_xgd90_high: null, on_gf: null, on_ga: null, on_yellows_own: null, on_reds_own: null }))).toBe(
      "Juntos 1.130 min · xGD/90 +0,92 con ellos, +0,57 sin ellos (diferencia +0,35)",
    );
  });
  it("cero tarjetas es un dato y se dice", () => {
    expect(minutesText(row({ on_yellows_own: 3, on_reds_own: 0 }))).toContain("tarjetas del equipo: 3 amarillas y 0 rojas");
  });
  it("sin minutes_ok, sin minutos o sin xGD, nada (nunca un 0)", () => {
    expect(minutesText(row({ minutes_ok: false }))).toBeNull();
    expect(minutesText(row({ minutes_ok: null }))).toBeNull();
    expect(minutesText(row({ minutes_together: null }))).toBeNull();
    expect(minutesText(row({ minutes_together: 0 }))).toBeNull();
    expect(minutesText(row({ on_xgd90: null }))).toBeNull();
    expect(minutesText(row({ off_xgd90: null }))).toBeNull();
    expect(minutesText(row({ diff_xgd90: null }))).toBeNull();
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
  it("medios: motivos del bloque de mediocampo y el integrante según la línea", () => {
    expect(
      coverageSummary(
        [
          { reason: "entra", team_matches: 1567 },
          { reason: "5 o más mediocampistas titulares", team_matches: 1463 },
          { reason: "menos de 3 mediocampistas titulares", team_matches: 77 },
          { reason: "integrante con menos de 45 min", team_matches: 25 },
        ],
        "trios",
      ),
    ).toBe("Entran 1.567 de 3.132 equipo-partido; quedan fuera 1.463 con 5 o más mediocampistas titulares, 77 con menos de 3 mediocampistas titulares y 25 en que un titular del trío jugó menos de 45 minutos.");
    expect(
      coverageSummary(
        [
          { reason: "entra", team_matches: 5 },
          { reason: "menos de 4 mediocampistas titulares", team_matches: 2 },
          { reason: "integrante con menos de 45 min", team_matches: 1 },
        ],
        "cuartetos",
      ),
    ).toBe("Entran 5 de 8 equipo-partido; quedan fuera 2 con menos de 4 mediocampistas titulares y 1 en que un titular del cuarteto jugó menos de 45 minutos.");
  });
  it("todo entra, o nada que contar", () => {
    expect(coverageSummary([{ reason: "entra", team_matches: 10 }])).toBe("Entran los 10 equipo-partido.");
    expect(coverageSummary([])).toBeNull();
  });
  it("un solo motivo de exclusión, sin «y»", () => {
    expect(coverageSummary([{ reason: "entra", team_matches: 5 }, { reason: "defensa de 3", team_matches: 1 }])).toBe("Entran 5 de 6 equipo-partido; queda fuera 1 con defensa de 3.");
  });
});

const SUMMARY: LineSummary = {
  n_combos: 79,
  n_compared: 79,
  n_favorable: 53,
  share_favorable: 0.6708860759,
  mean_diff: -0.1215973534,
  mean_z: -0.3445468817,
  n_trend_favorable: 24,
  n_trend_unfavorable: 9,
  share_trend_favorable: 0.3037974684,
  expected_trend_by_chance: 0.2,
  p_value_favorable: 0.0015915053,
  p_value_perm: 0.001,
  n_distinguishable: 4,
  n_combos_min: 79,
  share_favorable_min: 0.6202531646,
  mean_diff_xgd90: 0.133183078,
  mean_diff_gd90: 0.1679389733,
  n_trend_favorable_min: 24,
  share_trend_favorable_min: 0.3037974684,
  p_value_favorable_min: 0.021082722,
  n_distinguishable_min: 4,
};

describe("pValueText", () => {
  it("tres cifras bajo 0,01, dos por encima y «< 0,001» en el extremo", () => {
    expect(pValueText(0.0015915053)).toBe("p = 0,002");
    expect(pValueText(0.1509978066)).toBe("p = 0,15");
    expect(pValueText(0.021082722)).toBe("p = 0,02");
    expect(pValueText(0.0000406975)).toBe("p < 0,001");
    expect(pValueText(null)).toBeNull();
  });
});

describe("summaryVerdict", () => {
  it("hay señal: p < 0,05 y más de la mitad favorable", () => {
    expect(summaryVerdict(SUMMARY)).toEqual({ key: "senal", text: "Hay señal en conjunto" });
  });
  it("sin señal: p alto, o p bajo pero sin mayoría favorable", () => {
    expect(summaryVerdict({ ...SUMMARY, n_compared: 46, share_favorable: 0.587, p_value_favorable: 0.151, p_value_perm: 0.14 })?.key).toBe("sin-senal");
    expect(summaryVerdict({ ...SUMMARY, share_favorable: 0.3, p_value_perm: 0.01 })?.text).toBe("Sin señal clara en conjunto");
    expect(summaryVerdict({ ...SUMMARY, share_favorable: 0.5, p_value_perm: 0.01 })?.key).toBe("sin-senal");
    expect(summaryVerdict({ ...SUMMARY, p_value_perm: 0.07 })?.key).toBe("sin-senal");
    expect(summaryVerdict({ ...SUMMARY, p_value_favorable: null, p_value_perm: null })?.key).toBe("sin-senal");
  });
  it("la señal por partidos no basta si el contraste por minutos no la acompaña (cuartetos: 72 % por partido, 50 % por minutos)", () => {
    const quartets = { ...SUMMARY, n_compared: 32, share_favorable: 0.72, p_value_perm: 0.01, share_favorable_min: 0.5, p_value_favorable_min: 0.61 };
    expect(summaryVerdict(quartets)?.key).toBe("sin-senal");
    expect(summaryVerdict({ ...quartets, p_value_favorable_min: 0.04, share_favorable_min: 0.6 })?.key).toBe("senal");
    expect(summaryVerdict({ ...quartets, share_favorable_min: 0.45, p_value_favorable_min: 0.04 })?.key).toBe("sin-senal"); // la mayoría de los minutos va en contra
  });
  it("decide la permutación, no la binomial (optimista con combinaciones que comparten jugadores): medios 2026 binomial 0,015 contra permutación 0,05", () => {
    const medios2026 = { ...SUMMARY, n_compared: 60, share_favorable: 0.62, p_value_favorable: 0.015, p_value_perm: 0.052, share_favorable_min: 0.6, p_value_favorable_min: 0.02 };
    expect(summaryVerdict(medios2026)?.key).toBe("borde"); // la binomial diría «señal» (0,015); la permutación la deja en el borde
    expect(summaryVerdict({ ...medios2026, p_value_perm: 0.03 })?.key).toBe("senal");
    expect(summaryVerdict({ ...medios2026, p_value_perm: 0.08 })?.key).toBe("sin-senal");
  });
  it("el texto dice qué prueba se usó: permutación, o binomial si no hay permutación", () => {
    expect(summaryTexts(SUMMARY, "centrales", 8)?.favorable).toContain("(prueba por permutación: p = 0,001)");
    expect(summaryTexts({ ...SUMMARY, p_value_perm: null }, "centrales", 8)?.favorable).toContain("(prueba binomial: p = 0,002)");
  });
  it("p entre 0,04 y 0,06 es «en el borde»: dentro del error de Monte Carlo de la permutación no se afirma ni se niega", () => {
    const base = { ...SUMMARY, n_compared: 60, share_favorable: 0.62, share_favorable_min: 0.6, p_value_favorable_min: 0.02 };
    expect(summaryVerdict({ ...base, p_value_perm: 0.0499 })).toEqual({ key: "borde", text: "Señal en el borde (p cerca de 0,05)" });
    expect(summaryVerdict({ ...base, p_value_perm: 0.052 })?.key).toBe("borde");
    expect(summaryVerdict({ ...base, p_value_perm: 0.039 })?.key).toBe("senal");
    expect(summaryVerdict({ ...base, p_value_perm: 0.061 })?.key).toBe("sin-senal");
    expect(summaryVerdict({ ...base, p_value_perm: 0.05, share_favorable: 0.45 })?.key).toBe("sin-senal"); // el borde exige que la mayoría vaya a favor
  });
  it("sin permutación (valor nulo), cae a la binomial", () => {
    expect(summaryVerdict({ ...SUMMARY, p_value_perm: null })?.key).toBe("senal");
    expect(summaryVerdict({ ...SUMMARY, p_value_perm: null, p_value_favorable: 0.2 })?.key).toBe("sin-senal");
  });
  it("sin dato por minutos, decide solo el contraste por partidos", () => {
    expect(summaryVerdict({ ...SUMMARY, p_value_favorable_min: null, share_favorable_min: null })?.key).toBe("senal");
  });
  it("menos de 20 comparadas: pocas para concluir, aunque el p sea bajo", () => {
    expect(summaryVerdict({ ...SUMMARY, n_compared: 19, p_value_perm: 0.001 })).toEqual({ key: "pocas", text: "Pocas combinaciones para concluir" });
    expect(summaryVerdict({ ...SUMMARY, n_compared: 20 })?.key).toBe("senal");
    expect(summaryVerdict({ ...SUMMARY, n_compared: 0 })?.key).toBe("pocas");
  });
  it("sin resumen, nada", () => {
    expect(summaryVerdict(null)).toBeNull();
  });
});

describe("summaryTexts", () => {
  it("centrales: concedieron menos, tendencia contra el azar y minutos", () => {
    expect(summaryTexts(SUMMARY, "centrales", 8)).toEqual({
      favorable:
        "De 79 duplas con al menos 8 partidos juntos, el 67 % concedieron menos goles que su equipo sin ellas; sin ningún efecto serían alrededor del 50 % (prueba por permutación: p = 0,001).",
      trend:
        "24 duplas (30 %) salen mejores que su equipo sin ellas en al menos el 80 % de los remuestreos; por puro azar se esperaría alrededor del 20 %. En sentido contrario (20 % o menos) hay 9.",
      minutes: "Mirando solo los minutos en que estuvieron juntos en cancha (79 duplas): 62 % favorables, xGD por 90 mejor en +0,13 (prueba binomial: p = 0,02).",
    });
  });
  it("tríos y cuartetos en masculino y con puntos", () => {
    const texts = summaryTexts(
      { ...SUMMARY, n_compared: 89, share_favorable: 0.7303, p_value_perm: 0.0004, n_trend_favorable: 28, n_trend_unfavorable: 3, share_trend_favorable: 0.3146 },
      "trios",
      8,
    );
    expect(texts?.favorable).toBe(
      "De 89 tríos con al menos 8 partidos juntos, el 73 % sumaron más puntos que su equipo sin ellos; sin ningún efecto serían alrededor del 50 % (prueba por permutación: p < 0,001).",
    );
    expect(texts?.trend).toBe(
      "28 tríos (31 %) salen mejores que su equipo sin ellos en al menos el 80 % de los remuestreos; por puro azar se esperaría alrededor del 20 %. En sentido contrario (20 % o menos) hay 3.",
    );
    expect(summaryTexts(SUMMARY, "cuartetos", 5)?.favorable).toContain("De 79 cuartetos con al menos 5 partidos juntos");
  });
  it("delanteros marcaron más goles; medios son duplas", () => {
    expect(summaryTexts(SUMMARY, "delanteros", 8)?.favorable).toContain("marcaron más goles que su equipo sin ellas");
    expect(summaryTexts(SUMMARY, "medios", 8)?.favorable).toContain("De 79 duplas con al menos 8 partidos juntos, el 67 % sumaron más puntos");
  });
  it("singulares en la tendencia", () => {
    expect(summaryTexts({ ...SUMMARY, n_trend_favorable: 1, share_trend_favorable: 0.03, n_trend_unfavorable: 1 }, "trios", 8)?.trend).toBe(
      "1 trío (3 %) sale mejor que su equipo sin él en al menos el 80 % de los remuestreos; por puro azar se esperaría alrededor del 20 %. En sentido contrario (20 % o menos) hay 1.",
    );
    expect(summaryTexts({ ...SUMMARY, n_trend_favorable: 1, share_trend_favorable: 0.03, n_trend_unfavorable: 0 }, "centrales", 8)?.trend).toBe(
      "1 dupla (3 %) sale mejor que su equipo sin ella en al menos el 80 % de los remuestreos; por puro azar se esperaría alrededor del 20 %. En sentido contrario (20 % o menos) no hay ninguna.",
    );
  });
  it("minutos: peor con el menos tipográfico; sin datos por minutos, null", () => {
    expect(summaryTexts({ ...SUMMARY, mean_diff_xgd90: -0.051 }, "centrales", 8)?.minutes).toContain("xGD por 90 peor en −0,05");
    expect(summaryTexts({ ...SUMMARY, n_combos_min: 0 }, "centrales", 8)?.minutes).toBeNull();
    expect(summaryTexts({ ...SUMMARY, n_combos_min: null, share_favorable_min: null, mean_diff_xgd90: null }, "centrales", 8)?.minutes).toBeNull();
    expect(summaryTexts({ ...SUMMARY, p_value_favorable_min: null }, "centrales", 8)?.minutes).toBe(
      "Mirando solo los minutos en que estuvieron juntos en cancha (79 duplas): 62 % favorables, xGD por 90 mejor en +0,13.",
    );
    expect(summaryTexts({ ...SUMMARY, n_combos_min: 12 }, "cuartetos", 5)?.minutes).toContain("(12 cuartetos)");
  });
  it("sin comparadas o sin resumen, nada que decir", () => {
    expect(summaryTexts(null, "centrales", 8)).toBeNull();
    expect(summaryTexts({ ...SUMMARY, n_compared: 0 }, "centrales", 8)).toBeNull();
  });
  it("datos faltantes: se omite la frase o la prueba", () => {
    expect(summaryTexts({ ...SUMMARY, n_trend_favorable: null, share_trend_favorable: null }, "centrales", 8)?.trend).toBeNull();
    expect(summaryTexts({ ...SUMMARY, p_value_favorable: null, p_value_perm: null }, "centrales", 8)?.favorable).toBe(
      "De 79 duplas con al menos 8 partidos juntos, el 67 % concedieron menos goles que su equipo sin ellas; sin ningún efecto serían alrededor del 50 %.",
    );
  });
});

describe("shortListNote", () => {
  it("avisa cuando toda la lista es de muestra corta", () => {
    expect(shortListNote([row(), row()], "cuartetos")).toBe("Todos los cuartetos de la lista son de muestra corta (menos de 15 partidos juntos): léelos por su intervalo.");
    expect(shortListNote([row()], "centrales")).toBe("Todas las duplas de la lista son de muestra corta (menos de 15 partidos juntos): léelas por su intervalo.");
  });
  it("con alguna suficiente o sin filas, nada", () => {
    expect(shortListNote([row(), row({ sample: "suficiente" })], "cuartetos")).toBeNull();
    expect(shortListNote([], "cuartetos")).toBeNull();
  });
});

describe("emptyText y linkSeason", () => {
  it("el estado vacío nombra la combinación, el mínimo y el alcance", () => {
    expect(emptyText(15, "2023", "centrales")).toBe("Ninguna dupla alcanza los 15 partidos juntos como titulares en 2023.");
    expect(emptyText(20, "Carrera 2022-2026", "delanteros")).toBe("Ninguna dupla alcanza los 20 partidos juntos como titulares en la carrera 2022-2026.");
    expect(emptyText(30, "2026", "trios")).toBe("Ningún trío alcanza los 30 partidos juntos como titulares en 2026.");
    expect(emptyText(15, "2025", "cuartetos")).toBe("Ningún cuarteto alcanza los 15 partidos juntos como titulares en 2025.");
  });
  it("la ficha del jugador abre en la última temporada de la combinación, o en la del alcance", () => {
    expect(linkSeason(row({ seasons: "2022,2023" }), 0)).toBe(2023);
    expect(linkSeason(row({ seasons: "" }), 0)).toBeNull();
    expect(linkSeason(row({ seasons: "2022,2023" }), 2022)).toBe(2022);
  });
});
