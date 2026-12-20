import {
  comboName,
  comboRows,
  emptyText,
  improveText,
  lineStats,
  linesParams,
  linkSeason,
  methodTexts,
  parseCvDetail,
  parseLinesView,
  scoreText,
  scopeLabel,
  seasonsText,
  improveShown,
  lineNotice,
  rankText,
  signedDiff,
  supportVariables,
  surname,
  weightRows,
} from "./lines";
import * as lines from "./lines";
import type { LineModel, LineRow, LineWeight } from "./linesTypes";

const SEASONS = [2026, 2025, 2024, 2023, 2022];
/** Lo que Alvaro pidió quitar: ninguna etiqueta de evidencia por fila ni en las notas. */
const FORBIDDEN = /muestra corta|falta evidencia|distingu|tendencia|suficiente/i;

/** Una fila real de la API (Míguez & Vílchez, centrales, carrera), recortada. */
function row(over: Partial<LineRow> = {}): LineRow {
  return {
    season: 0,
    line: "centrales",
    rank: 1,
    matches: 13,
    seasons: "2022,2023",
    team: { team_id: 2302, name: "Universitario", color: "#cc0000", crest: "/assets/teams/2302.png" },
    players: [
      { player_id: 249305, name: "Pablo Míguez", short_name: "P. Míguez", photo: "/assets/players/249305.png" },
      { player_id: 883406, name: "Yordi Vílchez", short_name: "Y. Vílchez", photo: null },
    ],
    score: 0.1835618349,
    score_shrunk: 0.0881912935,
    shrink_k: 14.06,
    p_improves: 0.8486575704,
    ga_pg: 0.3076923077,
    gf_pg: 1.8461538462,
    points_pg: 2.6153846154,
    clean_sheets: 10,
    clean_sheet_share: 0.7692307692,
    without_ga_pg: 0.5853658537,
    without_gf_pg: 1.5365853659,
    without_points_pg: 2.1219512195,
    without_clean_sheet_share: 0.5609756098,
    on_ga90: 0.3185840708,
    off_ga90: 0.5708245243,
    on_gf90: 1.9115044248,
    off_gf90: 1.4984143763,
    on_xga90: 0.6594545068,
    off_xga90: 0.8689825846,
    on_xgf90: 1.5800674658,
    off_xgf90: 1.4391955617,
    on_xgd90: 0.920612959,
    off_xgd90: 0.5702129771,
    on_sf90: 13.3805309735,
    on_sa90: 11.3097345133,
    off_sf90: 12.4154334038,
    off_sa90: 11.3689217759,
    member_goals: 2,
    member_assists: 3,
    member_shots: 13,
    member_xg: 1.6587121528,
    member_goals90: 0.1592920354,
    member_assists90: 0.2389380531,
    member_shots90: 1.0353982301,
    member_xg90: 0.1321098175,
    member_goal_share: 0.0833333333,
    member_assist_share: 0.125,
    member_shot_share: 0.0773809524,
    member_xg_share: 0.0836102384,
    fair_share: 0.2,
    pct_ga_pg: 97.9166666667,
    pct_gf_pg: 82.7083333333,
    pct_points_pg: 96.6666666667,
    pct_clean_sheet_share: 97.9166666667,
    pct_ga90: 97.5,
    pct_xga90: 95.4166666667,
    pct_sa90: 69.5833333333,
    pct_gf90: 83.75,
    pct_xgf90: 77.5,
    pct_sf90: 58.75,
    pct_xgd90: 92.9166666667,
    pct_member_goals90: 75.4166666667,
    pct_member_assists90: 92.0833333333,
    pct_member_shots90: 46.6666666667,
    pct_member_xg90: 70.8333333333,
    ...over,
  };
}

const W = (variable: string, weight: number, is_baseline = false, higher_is_better = true, is_current_metric = false): LineWeight => ({
  variable,
  weight,
  prior_weight: weight,
  baseline_weight: weight,
  is_baseline,
  is_current_metric,
  higher_is_better,
});

/** El modelo de medios tal como lo publica la API (2026-12-20): el puntaje es la diferencia de xG por 90, que ordena mejor que los puntos por partido. */
const MEDIOS_MODEL: LineModel = {
  alpha: null,
  shrink_k: 9.7933205552,
  prior_sd_improve: 0.078,
  n_obs: 1446,
  n_combos: 723,
  train_seasons: "2022,2023,2024,2025,2026",
  baseline_variable: "points_pg",
  prior_variable: "xgd90",
  cv_spearman_model: 0.1773059574,
  cv_spearman_baseline: 0.1316115446,
  cv_spearman_xgd: 0.1761369676,
  cv_rmse_model: 0.7353778385,
  cv_rmse_baseline: 0.7457975942,
  cv_rmse_xgd: 0.7345556315,
  cv_rmse_null: 0.7497081958,
  signal: true,
  signal_score: true,
  signal_improves: false,
  improve_sigma: null,
  improve_pairs: 600,
  improve_tau2_z: null,
  single_variable: true,
  beats_current_metric: true,
  beats_null: true,
  alpha_infinite: true,
  cv_detail: "2022: modelo 0.401, base 0.378, xGD 0.397; 2023: modelo 0.271, base 0.204, xGD 0.271; 2024: modelo 0.075, base 0.037, xGD 0.073; 2025: modelo 0.150, base 0.071, xGD 0.150; 2026: modelo -0.010, base -0.032, xGD -0.010",
  fallback: false,
};
// `is_baseline` marca la variable que lleva el peso; `is_current_metric`, la métrica con que se ordenaba antes la línea (puntos por partido)
const MEDIOS_WEIGHTS = [W("points_pg", 0, false, true, true), W("gf90", 0), W("sf90", 0), W("member_assists90", 0), W("ga90", 0, false, false), W("xgd90", 0.1497563234, true)];

describe("parseLinesView", () => {
  it("por omisión, centrales y la carrera", () => {
    expect(parseLinesView({}, SEASONS)).toEqual({ line: "centrales", season: 0, min: null });
  });
  it("lee la línea (también con el alias `line`) y una temporada que existe", () => {
    expect(parseLinesView({ linea: "delanteros", season: "2024" }, SEASONS)).toEqual({ line: "delanteros", season: 2024, min: null });
    expect(parseLinesView({ line: "medios" }, SEASONS).line).toBe("medios");
    expect(parseLinesView({ line: "medios", linea: "trios" }, SEASONS).line).toBe("trios");
    expect(parseLinesView({ linea: "DELANTEROS" }, SEASONS).line).toBe("delanteros");
  });
  it("la basura cae al valor por omisión, sin lanzar", () => {
    expect(parseLinesView({ linea: "volantes", season: "abc" }, SEASONS)).toEqual({ line: "centrales", season: 0, min: null });
    expect(parseLinesView({ linea: ["delanteros", "x"], season: "1999" }, SEASONS)).toEqual({ line: "delanteros", season: 0, min: null });
    for (const season of ["2024.5", "-1", "", "0"]) expect(parseLinesView({ season }, SEASONS).season).toBe(0);
  });
  it("conserva `?min=` de los enlaces antiguos (solo los valores que se ofrecían)", () => {
    expect(parseLinesView({ min: "20" }, SEASONS).min).toBe(20);
    for (const raw of ["abc", "", "8", "3", "1000"]) expect(parseLinesView({ min: raw }, SEASONS).min).toBeNull();
  });
});

describe("linesParams", () => {
  it("omite los valores por omisión y conserva un mínimo antiguo", () => {
    expect(linesParams({ line: "centrales", season: 0, min: null })).toEqual({ linea: undefined, season: undefined, min: undefined });
    expect(linesParams({ line: "trios", season: 2025, min: 20 })).toEqual({ linea: "trios", season: 2025, min: 20 });
  });
});

describe("scopeLabel, seasonsText y linkSeason", () => {
  it("la carrera nombra sus extremos", () => {
    expect(scopeLabel(0, SEASONS)).toBe("Carrera 2022-2026");
    expect(scopeLabel(2024, SEASONS)).toBe("2024");
    expect(scopeLabel(0, [])).toBe("Carrera");
  });
  it("une temporadas seguidas", () => {
    expect(seasonsText("2022,2024,2025")).toBe("2022, 2024-2025");
    expect(seasonsText("")).toBe("");
  });
  it("la ficha abre en el alcance o en la última temporada juntos", () => {
    expect(linkSeason(row(), 0)).toBe(2023);
    expect(linkSeason(row(), 2025)).toBe(2025);
    expect(linkSeason(row({ seasons: "" }), 0)).toBeNull();
  });
});

describe("surname y comboName", () => {
  it("apellido del nombre corto, con tildes", () => {
    expect(surname({ name: "José Miguel Manzaneda", short_name: "J. M. Manzaneda" })).toBe("Manzaneda");
    expect(surname({ name: "Renzo Garcés", short_name: "R. Garces" })).toBe("Garcés");
    expect(surname({ name: "Alec Deneumostier", short_name: null })).toBe("Deneumostier");
  });
  it("«A & B» para duplas y «A, B y C» para tríos", () => {
    expect(comboName(row().players)).toBe("Míguez & Vílchez");
    expect(comboName([...row().players, { player_id: 1, name: "Jesús Castillo", short_name: "J. Castillo", photo: null }])).toBe("Míguez, Vílchez y Castillo");
    expect(comboName([])).toBeNull();
  });
});

describe("comboRows", () => {
  it("deja las filas con el número de jugadores de la línea", () => {
    const other = { player_id: 1, name: "Otro", short_name: null, photo: null };
    expect(comboRows([row(), row({ rank: 2, players: [...row().players, other] })], "centrales").map((item) => item.rank)).toEqual([1]);
    expect(comboRows([], "delanteros")).toEqual([]);
  });
  it("con `order` (posición única de la API), ordena por ella aunque los puestos empaten", () => {
    const sorted = comboRows([row({ rank: 2, order: 3 }), row({ rank: 1, order: 1 }), row({ rank: 2, order: 2 })], "centrales");
    expect(sorted.map((item) => [item.rank, item.order])).toEqual([
      [1, 1],
      [2, 2],
      [2, 3],
    ]);
  });
  it("sin puntaje (combinación sin minutos exactos) no rompe el orden: va al final de su puesto", () => {
    expect(comboRows([row({ rank: 1, score_shrunk: null }), row({ rank: 1, score_shrunk: 0.1 })], "centrales").map((item) => item.score_shrunk)).toEqual([0.1, null]);
  });
  it("`order` manda aunque el puesto sea nulo (combinación sin minutos exactos)", () => {
    expect(comboRows([row({ rank: null, order: 3 }), row({ rank: 2, order: 2 }), row({ rank: 1, order: 1 })], "centrales").map((item) => item.order)).toEqual([1, 2, 3]);
  });
  it("sin `order`, los puestos nulos van al final sin romper el orden (nunca NaN)", () => {
    const sorted = comboRows([row({ rank: null, score_shrunk: null }), row({ rank: 2, score_shrunk: 0.05 }), row({ rank: null, score_shrunk: null }), row({ rank: 1, score_shrunk: 0.2 })], "centrales");
    expect(sorted.map((item) => item.rank)).toEqual([1, 2, null, null]);
  });
  it("ordena por puesto y, a igual puesto, por puntaje (aunque la API las mande desordenadas)", () => {
    const sorted = comboRows([row({ rank: 3, score_shrunk: 0.01 }), row({ rank: 1, score_shrunk: 0.2 }), row({ rank: 2, score_shrunk: 0.05 }), row({ rank: 2, score_shrunk: 0.06 })], "centrales");
    expect(sorted.map((item) => [item.rank, item.score_shrunk])).toEqual([
      [1, 0.2],
      [2, 0.06],
      [2, 0.05],
      [3, 0.01],
    ]);
  });
});

describe("rankText", () => {
  it("el puesto como entero (la API lo manda en coma flotante) y un guion si es nulo", () => {
    expect(rankText(2)).toBe("2");
    expect(rankText(3.0)).toBe("3");
    expect(rankText(null)).toBe("—");
    expect(rankText(undefined)).toBe("—");
  });
});

describe("improveShown: el porcentaje de mejora por línea", () => {
  it("línea que lo publica (p. ej. medios): «Mejora a su equipo: NN %», sin etiquetas de evidencia", () => {
    expect(improveShown(row({ line: "medios", p_improves: 0.8486575704 }))).toBe("85 %");
    expect(improveShown(row({ p_improves: 0.999 }))).toBe("más de 99 %");
    expect(improveShown(row({ p_improves: 0.8 }))).not.toMatch(FORBIDDEN);
  });
  it("línea que no lo publica (null): nada, nunca un 50 % inventado", () => {
    expect(improveShown(row({ p_improves: null }))).toBeNull();
    expect(improveShown(row({ p_improves: undefined }))).toBeNull();
    expect(improveShown(row({ p_improves: Number.NaN }))).toBeNull();
  });
  it("la frase de «Cómo se calcula» depende del modelo de CADA línea", () => {
    const medios = methodTexts({ ...MEDIOS_MODEL, signal_improves: true }, MEDIOS_WEIGHTS).join(" ");
    const trios = methodTexts({ ...MEDIOS_MODEL, signal_improves: false }, MEDIOS_WEIGHTS).join(" ");
    expect(medios).not.toContain("No se publica un porcentaje de mejora");
    expect(trios).toContain("No se publica un porcentaje de mejora");
  });
});

describe("lineNotice", () => {
  it("el aviso de la línea es el `notice` de la API, o nada", () => {
    expect(lineNotice({ notice: "  En los tríos el puntaje no anticipa.  " })).toBe("En los tríos el puntaje no anticipa.");
    expect(lineNotice({ notice: null })).toBeNull();
    expect(lineNotice({ notice: "" })).toBeNull();
    expect(lineNotice({})).toBeNull();
  });
});

describe("scoreText, improveText y signedDiff", () => {
  it("el puntaje con signo, coma decimal y unidades", () => {
    expect(scoreText(0.2062735317)).toBe("+0,21");
    expect(scoreText(-0.0881912935)).toBe("−0,09");
    expect(scoreText(0.001)).toBe("0,00");
    expect(scoreText(null)).toBe("—");
    expect(scoreText(undefined)).toBe("—");
  });
  it("el % de mejora sin redondear los extremos a 100 % ni a 0 %", () => {
    expect(improveText(0.8486575704)).toBe("85 %");
    expect(improveText(0.9964460564)).toBe("más de 99 %");
    expect(improveText(0.003)).toBe("menos de 1 %");
    expect(improveText(0.5)).toBe("50 %");
    expect(improveText(undefined)).toBe("—");
    expect(improveText(null)).toBe("—");
    expect(improveText(Number.NaN)).toBe("—");
  });
  it("signedDiff usa el menos tipográfico", () => {
    expect(signedDiff(-0.2965)).toBe("−0,30");
    expect(signedDiff(0.101)).toBe("+0,10");
  });
});

describe("lineStats: las variables de cada línea con su valor y su percentil", () => {
  it("centrales: porterías imbatidas, goles recibidos, xG y tiros en contra, con y sin ellos", () => {
    const stats = lineStats(row(), "centrales");
    expect(stats.map((stat) => stat.key)).toEqual(["clean_sheet_share", "ga_pg", "xga90", "sa90"]);
    expect(stats[0]).toMatchObject({ label: "Porterías imbatidas", value: "10 de 13 (77 %)", detail: "sin ellos 56 %", pct: 98 });
    expect(stats[1]).toMatchObject({ label: "Goles recibidos por partido", value: "0,31", detail: "sin ellos 0,59", pct: 98 });
    expect(stats[2]).toMatchObject({ value: "0,66", detail: "sin ellos 0,87", pct: 95 });
    expect(stats[3]).toMatchObject({ value: "11,31", detail: "sin ellos 11,37", pct: 70 });
  });
  it("medios: oportunidades creadas (tiros y xG a favor), asistencias y puntos; suma la variable que sostiene el puntaje", () => {
    const stats = lineStats(row({ line: "medios" }), "medios", MEDIOS_WEIGHTS);
    expect(stats.map((stat) => stat.key)).toEqual(["sf90", "xgf90", "member_assists90", "points_pg", "xgd90"]);
    expect(stats[2]).toMatchObject({ label: "Asistencias de sus integrantes", value: "3 (0,24 por 90 min)", detail: "13 % de los goles del equipo con ellos", pct: 92 });
    expect(stats[4]).toMatchObject({ label: "Diferencia de xG por 90 min", value: "+0,92", detail: "sin ellos +0,57", pct: 93 });
  });
  it("delanteros: goles de los dos frente a la parte que les tocaría, tiros y xG por 90", () => {
    const stats = lineStats(row({ line: "delanteros" }), "delanteros");
    expect(stats.map((stat) => stat.key)).toEqual(["member_goals90", "member_shots90", "member_xg90", "gf_pg"]);
    expect(stats[0]).toMatchObject({ label: "Goles de sus integrantes", value: "2 (0,16 por 90 min)", detail: "8 % de los del equipo con ellos; les tocaría 20 %", pct: 75 });
    expect(stats[1]).toMatchObject({ value: "1,04", detail: "13 tiros, 8 % de los del equipo" });
    expect(stats[2]).toMatchObject({ value: "0,13", detail: "1,66 en total, 8 % del xG del equipo" });
  });
  it("una variable con peso que ya se muestra no se repite; sin dato, guion y percentil nulo (nunca un 0 inventado)", () => {
    expect(lineStats(row(), "centrales", [W("ga_pg", 0.09, true)]).map((stat) => stat.key)).toEqual(["clean_sheet_share", "ga_pg", "xga90", "sa90"]);
    const empty = lineStats(row({ on_xga90: null, off_xga90: null, pct_xga90: null }), "centrales")[2];
    expect(empty).toMatchObject({ value: "—", detail: null, pct: null });
    const noShare = lineStats(row({ member_goal_share: null, line: "delanteros" }), "delanteros")[0];
    expect(noShare.detail).toBe("les tocaría 20 % de los goles del equipo");
  });
  it("una variable desconocida en los pesos no rompe nada", () => {
    expect(lineStats(row(), "centrales", [W("inventada", 0.5)]).map((stat) => stat.key)).toEqual(["clean_sheet_share", "ga_pg", "xga90", "sa90"]);
  });
});

describe("supportVariables y weightRows", () => {
  it("las variables con peso, de mayor a menor", () => {
    expect(supportVariables(MEDIOS_WEIGHTS)).toEqual(["xgd90"]);
    expect(supportVariables([W("a", 0.1), W("ga_pg", 0.3), W("b", 0)])).toEqual(["ga_pg", "a"]);
    expect(supportVariables(undefined)).toEqual([]);
  });
  it("la tabla de pesos: rótulo, sentido, peso y si era la métrica anterior", () => {
    const rows = weightRows(MEDIOS_WEIGHTS);
    expect(rows[0]).toEqual({ variable: "points_pg", label: "Puntos por partido", direction: "más es mejor", weight: "0", previous: true, active: false }); // `is_current_metric`
    expect(rows.filter((item) => item.previous)).toHaveLength(1);
    expect(rows.find((item) => item.variable === "ga90")?.direction).toBe("menos es mejor");
    expect(rows.find((item) => item.variable === "xgd90")).toMatchObject({ weight: "0,150", active: true, previous: false });
  });
});

describe("parseCvDetail", () => {
  it("lee la validación por temporada", () => {
    expect(parseCvDetail(MEDIOS_MODEL.cv_detail)[1]).toEqual({ season: 2023, model: 0.271, baseline: 0.204, xgd: 0.271 });
    expect(parseCvDetail(MEDIOS_MODEL.cv_detail)).toHaveLength(5);
  });
  it("sin texto o con un texto que no entiende, nada", () => {
    expect(parseCvDetail(null)).toEqual([]);
    expect(parseCvDetail("")).toEqual([]);
    expect(parseCvDetail("otra cosa")).toEqual([]);
  });
});

describe("methodTexts: la validación en palabras, solo con lo que trae la API", () => {
  it("medios: una sola variable sostiene el puntaje y ordena mejor que la métrica anterior", () => {
    const texts = methodTexts(MEDIOS_MODEL, MEDIOS_WEIGHTS);
    expect(texts[0]).toBe(
      "En la prueba con temporadas no vistas, combinar más variables no predijo mejor que usar solo la diferencia de xG por 90 min; por eso el puntaje se apoya en esa variable y las demás variables se muestran como contexto.",
    );
    expect(texts.join(" ")).toContain("Antes esta línea se ordenaba por los puntos por partido");
    expect(texts.join(" ")).toContain("puntaje 0,18; puntos por partido 0,13; diferencia de xG por 90 min 0,18");
    expect(texts.join(" ")).toContain("puntaje 0,735; puntos por partido 0,746; diferencia de xG por 90 min 0,735; el promedio, sin ninguna variable, 0,750");
    expect(texts.join(" ")).toContain("con 10 partidos juntos queda a mitad de camino");
    expect(texts.join(" ")).toContain("1446 mitades de 723 combinaciones de 2022-2026");
  });
  it("centrales: la métrica anterior es la que sostiene el puntaje (sin la frase «antes se ordenaba»)", () => {
    const model = { ...MEDIOS_MODEL, baseline_variable: "ga_pg", prior_variable: "ga_pg", beats_current_metric: false };
    const texts = methodTexts(model, [W("ga_pg", 0.094, true, false, true), W("clean_sheet_share", 0)]);
    expect(texts[0]).toContain("usar solo los goles recibidos por partido; por eso el puntaje se apoya en esa variable");
    expect(texts.join(" ")).not.toContain("Antes esta línea");
  });
  it("sin señal (`beats_null` falso, tríos): lo dice con palabras, una sola vez", () => {
    const flat = { ...MEDIOS_MODEL, signal: false, signal_score: false, beats_null: false };
    const texts = methodTexts(flat, MEDIOS_WEIGHTS);
    const own = "En esta línea el puntaje no predijo los puntos de las temporadas no vistas mejor que el promedio: el orden describe lo que pasó, no anticipa lo que pasará.";
    expect(texts.filter((text) => text === own)).toHaveLength(1);
    expect(methodTexts(MEDIOS_MODEL, MEDIOS_WEIGHTS)).not.toContain(own);
  });
  it("sin los campos nuevos (API antigua), lo deduce del error frente al promedio", () => {
    const old = { ...MEDIOS_MODEL, signal: undefined, signal_score: undefined, beats_null: undefined, prior_variable: "points_pg", cv_rmse_model: 0.852, cv_rmse_null: 0.83 };
    expect(methodTexts(old, [W("points_pg", 0.01, true, true, true)]).join(" ")).toContain("no predijo los puntos de las temporadas no vistas mejor que el promedio");
  });
  it("sin porcentaje de mejora publicado (`signal_improves` falso): una frase que explica por qué; con él, nada", () => {
    const text = "No se publica un porcentaje de mejora por combinación: con temporadas no vistas, la diferencia entre jugar con ellos y sin ellos no se repitió de una mitad de los partidos a la otra.";
    expect(methodTexts(MEDIOS_MODEL, MEDIOS_WEIGHTS)).toContain(text);
    expect(methodTexts({ ...MEDIOS_MODEL, signal_improves: true }, MEDIOS_WEIGHTS)).not.toContain(text);
    expect(methodTexts({ ...MEDIOS_MODEL, signal_improves: undefined }, MEDIOS_WEIGHTS)).not.toContain(text);
  });
  it("varias variables con peso (si mañana el modelo las combina): las nombra todas", () => {
    const texts = methodTexts({ ...MEDIOS_MODEL, alpha: 3, alpha_infinite: false, single_variable: false }, [W("xgd90", 0.1, true), W("points_pg", 0.05, false, true, true)]);
    expect(texts[0]).toBe("El puntaje combina la diferencia de xG por 90 min y los puntos por partido con los pesos de la tabla: en la prueba con temporadas no vistas, esa combinación predijo mejor que una sola variable.");
  });
  it("pocos datos para ajustar: lo dice; sin modelo, una sola frase", () => {
    expect(methodTexts({ ...MEDIOS_MODEL, fallback: true }, MEDIOS_WEIGHTS)[0]).toContain("Hubo pocos datos para ajustar el modelo");
    expect(methodTexts(null, [])).toEqual(["La validación del puntaje no está disponible para esta línea."]);
  });
  it("ninguna frase usa las etiquetas que se quitaron", () => {
    expect(methodTexts(MEDIOS_MODEL, MEDIOS_WEIGHTS).join(" ")).not.toMatch(FORBIDDEN);
  });
});

describe("emptyText", () => {
  it("dice el mínimo y el alcance", () => {
    expect(emptyText(3, "2024", "trios")).toBe("Ningún trío alcanza los 3 partidos juntos como titulares en 2024.");
    expect(emptyText(3, "Carrera 2022-2026", "centrales")).toBe("Ninguna dupla alcanza los 3 partidos juntos como titulares en la carrera 2022-2026.");
  });
});

describe("sin etiquetas de evidencia", () => {
  it("el módulo ya no exporta las funciones de etiquetas ni de veredicto", () => {
    for (const gone of ["rowTags", "evidenceTag", "summaryVerdict", "summaryTexts", "contrastText", "ciText", "pValueText", "minutesText", "contextFacts"]) expect(gone in lines).toBe(false);
  });
  it("ningún texto de la fila ni rótulo usa las etiquetas que se quitaron", () => {
    for (const line of lines.LINE_KEYS) {
      const texts = lineStats(row({ line }), line, MEDIOS_WEIGHTS).flatMap((stat) => [stat.label, stat.value, stat.detail ?? ""]);
      expect([...texts, lines.LINE_TITLE[line], lines.LINE_LABEL[line]].join(" ")).not.toMatch(FORBIDDEN);
    }
  });
});
