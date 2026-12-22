import { DRAFT_NOTICE, NO_DATA, RATING_SCALE, aggregateLabel, clubHref, clubPens, clubTitle, compMatchesParams, competitionHref, defaultPhase, gapCategoryLabel, gapKindLabel, getOptional, hasResults, isLiga, labelWithPens, latestSeason, matchHref, matchPens, matchTitle, matchesHref, minutesLabel, parseCompMatchesView, pendingLabel, pensLabel, pensSpoken, ratingLabel, scrub, todayLima } from "./competitions";
import type { CompGroup, CompMatchRow, CompPhase, SeriesAggregate } from "./competitionTypes";

describe("isLiga", () => {
  it("solo acepta liga-2 y liga-3", () => {
    expect(isLiga("liga-2")).toBe(true);
    expect(isLiga("liga-3")).toBe(true);
    expect(isLiga("liga-1")).toBe(false);
    expect(isLiga("liga-4")).toBe(false);
    expect(isLiga(undefined)).toBe(false);
  });
});

describe("constructores de URL", () => {
  it("usan siempre la URL pública", () => {
    expect(competitionHref("liga-2", 2025)).toBe("/liga-2/2025");
    expect(competitionHref("liga-3", 2026, "fase-regional")).toBe("/liga-3/2026?fase=fase-regional");
    expect(matchesHref("liga-2", 2025)).toBe("/liga-2/2025/partidos");
    expect(matchesHref("liga-2", 2025, { fase: "fase-grupos", pag: 2 })).toBe("/liga-2/2025/partidos?fase=fase-grupos&pag=2");
    expect(matchHref("liga-2", 2025, "2025-05-10-juan-aurich-pirata-fc")).toBe("/liga-2/2025/partidos/2025-05-10-juan-aurich-pirata-fc");
    expect(clubHref("liga-3", 2025, "deportivo-moquegua")).toBe("/liga-3/2025/clubes/deportivo-moquegua");
  });
  it("codifica lo que lo necesita", () => {
    expect(clubHref("liga-2", 2025, "a b")).toBe("/liga-2/2025/clubes/a%20b");
  });
});

describe("parseCompMatchesView", () => {
  it("sin parámetros, todo vacío y página 1", () => {
    expect(parseCompMatchesView({})).toEqual({ fase: "", grupo: "", club: "", desde: "", hasta: "", pag: 1 });
  });
  it("lee los filtros y toma el primer valor de una lista", () => {
    expect(parseCompMatchesView({ fase: "fase-grupos", grupo: "grupo-a", club: ["x", "y"], desde: "2025-03-01", hasta: "2025-04-01", pag: "3" })).toEqual({
      fase: "fase-grupos",
      grupo: "grupo-a",
      club: "x",
      desde: "2025-03-01",
      hasta: "2025-04-01",
      pag: 3,
    });
  });
  it("grupo sin fase se descarta", () => {
    expect(parseCompMatchesView({ grupo: "grupo-a" }).grupo).toBe("");
  });
  it("fechas imposibles o mal escritas y página inválida vuelven al valor por defecto", () => {
    const view = parseCompMatchesView({ desde: "2025-02-30", hasta: "ayer", pag: "0" });
    expect(view.desde).toBe("");
    expect(view.hasta).toBe("");
    expect(view.pag).toBe(1);
    expect(parseCompMatchesView({ pag: "x" }).pag).toBe(1);
    expect(parseCompMatchesView({ pag: "2.5" }).pag).toBe(1);
  });
  it("desde posterior a hasta descarta el límite superior (la API lo rechazaría)", () => {
    const view = parseCompMatchesView({ desde: "2025-05-01", hasta: "2025-04-01" });
    expect(view.desde).toBe("2025-05-01");
    expect(view.hasta).toBe("");
  });
  it("recorta los textos y limita su largo", () => {
    expect(parseCompMatchesView({ fase: "  fase-grupos  " }).fase).toBe("fase-grupos");
    expect(parseCompMatchesView({ club: "x".repeat(200) }).club.length).toBe(80);
  });
});

describe("compMatchesParams", () => {
  it("omite los valores por defecto", () => {
    expect(compMatchesParams({ fase: "", grupo: "", club: "", desde: "", hasta: "", pag: 1 })).toEqual({});
  });
  it("incluye lo elegido, con los nombres en español", () => {
    expect(compMatchesParams({ fase: "f", grupo: "g", club: "c", desde: "2025-01-01", hasta: "2025-02-01", pag: 4 })).toEqual({
      fase: "f",
      grupo: "g",
      club: "c",
      desde: "2025-01-01",
      hasta: "2025-02-01",
      pag: 4,
    });
  });
});

function table(group: string): CompGroup {
  return { group, name: group, kind: "tabla", legs: 2, n_expected: 2, n_matches: 2, gaps: 0, table: [] };
}
function serie(group: string): CompGroup {
  return { group, name: group, kind: "serie", legs: 2, n_expected: 2, n_matches: 2, gaps: 0, clubs: [], matches: [], aggregate: [], complete: true, leader: null, definition: null };
}
const phase = (key: string, ordinal: number, groups: CompGroup[]): CompPhase => ({ phase: key, name: key, ordinal, groups });

describe("defaultPhase", () => {
  it("es la última fase con un grupo de tabla", () => {
    const phases = [phase("a", 1, [table("g")]), phase("b", 2, [table("g")]), phase("c", 3, [serie("s")])];
    expect(defaultPhase(phases)).toBe("b");
  });
  it("sin tablas, la última fase; sin fases, vacío", () => {
    expect(defaultPhase([phase("a", 1, [serie("s")]), phase("b", 2, [serie("s")])])).toBe("b");
    expect(defaultPhase([])).toBe("");
  });
});

const club = (key: string) => ({ key, name: key.toUpperCase(), color: "#111111", crest: null });

describe("hasResults", () => {
  const row = (home_score: number | null, away_score: number | null) => ({ home_score, away_score }) as CompMatchRow;
  it("una serie sin partidos no tiene resultados: no hay global que mostrar (sería un 0 – 0 inventado)", () => {
    expect(hasResults({ matches: [] })).toBe(false);
  });
  it("partidos sin marcador tampoco cuentan", () => {
    expect(hasResults({ matches: [row(null, null), row(null, 1)] })).toBe(false);
  });
  it("con un partido con marcador, aunque sea 0 – 0, hay resultado", () => {
    expect(hasResults({ matches: [row(null, null), row(0, 0)] })).toBe(true);
  });
});

describe("pendingLabel y todayLima", () => {
  it("un partido programado cuya fecha ya pasó no se llama «por jugar»: no se sabe si se jugó", () => {
    expect(pendingLabel("2026-12-06T15:30:00", "2026-12-18")).toBe("sin resultado");
  });
  it("el mismo día o después sigue «por jugar»", () => {
    expect(pendingLabel("2026-12-18T15:30:00", "2026-12-18")).toBe("por jugar");
    expect(pendingLabel("2026-12-20T15:30:00", "2026-12-18")).toBe("por jugar");
  });
  it("sin fecha, «por jugar»", () => {
    expect(pendingLabel(null, "2026-12-18")).toBe("por jugar");
    expect(pendingLabel("fecha rara", "2026-12-18")).toBe("por jugar");
  });
  it("hoy se cuenta en Lima (UTC−5): las 03:00 UTC del 18 todavía son el 17", () => {
    expect(todayLima(new Date("2026-12-18T03:00:00Z"))).toBe("2026-12-17");
    expect(todayLima(new Date("2026-12-18T05:00:00Z"))).toBe("2026-12-18");
  });
});

describe("aggregateLabel", () => {
  const base: SeriesAggregate = { aggregate: [{ club: club("a"), goals: 3 }, { club: club("b"), goals: 1 }], complete: true, leader: club("a"), definition: null };
  it("serie completa con líder: global y ganador", () => {
    expect(aggregateLabel(base)).toBe("A 3 – 1 B · pasa A");
  });
  it("serie completa empatada: no inventa ganador", () => {
    expect(aggregateLabel({ ...base, aggregate: [{ club: club("a"), goals: 2 }, { club: club("b"), goals: 2 }], leader: null, definition: "definición no registrada en el origen" })).toBe(
      "A 2 – 2 B · definición no registrada en el origen",
    );
  });
  it("serie incompleta: global parcial y aviso", () => {
    expect(aggregateLabel({ ...base, complete: false, leader: null })).toBe("A 3 – 1 B · serie incompleta");
  });
  it("serie completa empatada sin definición registrada: lo dice, no dice «incompleta»", () => {
    expect(aggregateLabel({ ...base, aggregate: [{ club: club("a"), goals: 2 }, { club: club("b"), goals: 2 }], leader: null, definition: null })).toBe("A 2 – 2 B · definición no registrada en el origen");
  });
  it("serie incompleta: dice «serie incompleta» aunque la API traiga una definición", () => {
    expect(aggregateLabel({ ...base, complete: false, leader: null, definition: "definición no registrada en el origen" })).toBe("A 3 – 1 B · serie incompleta");
  });
  it("un club sin dato no imprime «undefined»", () => {
    const label = aggregateLabel({ ...base, aggregate: [{ club: null, goals: 3 }, { club: club("b"), goals: 1 }], leader: null, definition: null });
    expect(label).not.toContain("undefined");
    expect(label).toContain(NO_DATA);
  });
  it("sin clubes, sin dato", () => {
    expect(aggregateLabel({ aggregate: [], complete: false, leader: null, definition: null })).toBe(NO_DATA);
  });
  it("empate en el global decidido por penales: dice quién pasa y la tanda, sin repetir «penales»", () => {
    const tied = { ...base, aggregate: [{ club: club("a"), goals: 6 }, { club: club("b"), goals: 6 }], leader: club("x"), definition: "por penales (3–1)" };
    expect(aggregateLabel(tied)).toBe("A 6 – 6 B · pasa X por penales (3–1)");
    expect(aggregateLabel(tied).match(/penales/g)).toHaveLength(1);
  });
  it("líder por goles sin definición: igual que siempre (la tanda no aparece)", () => {
    expect(aggregateLabel({ ...base, leader: club("a"), definition: null })).toBe("A 3 – 1 B · pasa A");
  });
  it("sin líder y con definición (serie completa): se usa la definición tal cual", () => {
    expect(aggregateLabel({ ...base, aggregate: [{ club: club("a"), goals: 2 }, { club: club("b"), goals: 2 }], leader: null, definition: "por sorteo" })).toBe("A 2 – 2 B · por sorteo");
  });
  it("serie incompleta sin líder: «serie incompleta», aunque haya tanda en la definición", () => {
    expect(aggregateLabel({ ...base, complete: false, leader: null, definition: "por penales (3–1)" })).toBe("A 3 – 1 B · serie incompleta");
  });
});

describe("pensLabel y pensSpoken", () => {
  it("con los dos números: «3–1 pen.» (local–visita, guion largo, sin espacios) y «penales 3 a 1» para leer", () => {
    expect(pensLabel(3, 1)).toBe("3–1 pen.");
    expect(pensSpoken(3, 1)).toBe("penales 3 a 1");
  });
  it("el cero es un número: una tanda 0–3 se muestra", () => {
    expect(pensLabel(0, 3)).toBe("0–3 pen.");
    expect(pensSpoken(0, 3)).toBe("penales 0 a 3");
  });
  it("si falta alguno (null o undefined de una respuesta antigua) no hay tanda", () => {
    expect(pensLabel(null, null)).toBeNull();
    expect(pensLabel(undefined, undefined)).toBeNull();
    expect(pensLabel(3, null)).toBeNull();
    expect(pensLabel(null, 1)).toBeNull();
    expect(pensLabel(3, undefined)).toBeNull();
    expect(pensSpoken(null, null)).toBeNull();
    expect(pensSpoken(undefined, 1)).toBeNull();
  });
  it("un valor no numérico (NaN) tampoco cuenta", () => {
    expect(pensLabel(Number.NaN, 1)).toBeNull();
  });
});

describe("labelWithPens", () => {
  it("sin tanda deja el texto como estaba", () => {
    expect(labelWithPens("Ver el partido", null, null)).toBe("Ver el partido");
    expect(labelWithPens("Marcador 2 a 2", undefined, undefined)).toBe("Marcador 2 a 2");
  });
  it("con tanda la añade al final, una sola vez", () => {
    expect(labelWithPens("Marcador 2 a 2", 3, 1)).toBe("Marcador 2 a 2, penales 3 a 1");
    expect(labelWithPens("Ver el partido", 4, 5)).toBe("Ver el partido, penales 4 a 5");
  });
});

describe("matchPens", () => {
  it("toma la tanda de la ficha: la API la entrega arriba, junto a home y away", () => {
    expect(matchPens({ home_pens: 3, away_pens: 1 })).toEqual({ home: 3, away: 1 });
  });
  it("sin tanda, con un solo lado o con una respuesta antigua (sin los campos): null", () => {
    expect(matchPens({ home_pens: null, away_pens: null })).toBeNull();
    expect(matchPens({ home_pens: 4, away_pens: null })).toBeNull();
    expect(matchPens({})).toBeNull();
  });
});

describe("etiquetas de dato", () => {
  it("la nota lleva coma decimal y sin dato dice sin dato en origen", () => {
    expect(ratingLabel(14.5)).toBe("14,5");
    expect(ratingLabel(0)).toBe("0,0");
    expect(ratingLabel(null)).toBe(NO_DATA);
  });
  it("los minutos son enteros; el cero es liso y el nulo, sin dato", () => {
    expect(minutesLabel(90)).toBe("90");
    expect(minutesLabel(0)).toBe("0");
    expect(minutesLabel(null)).toBe(NO_DATA);
  });
  it("categorías de hueco en español", () => {
    expect(gapCategoryLabel("retiro")).toBe("Retiro");
    expect(gapCategoryLabel("sin_explicar")).toBe("Sin explicar");
    expect(gapCategoryLabel("por_jugar")).toBe("Por jugar");
    expect(gapCategoryLabel(null)).toBe("Sin explicar");
    expect(gapCategoryLabel("rara")).toBe("rara");
  });
  it("la nota se rotula «Nota (0-20)» y ninguna cadena de la web nombra una fuente", () => {
    expect(RATING_SCALE).toBe("Nota (0-20)");
    const categories = ["retiro", "descalificacion", "no_disponible_en_origen", "sin_descargar", "por_jugar", "sin_explicar"];
    for (const text of [RATING_SCALE, NO_DATA, DRAFT_NOTICE, ...categories.map(gapCategoryLabel), gapKindLabel("hoja_faltante")]) {
      expect(text.toLowerCase()).not.toMatch(/dechalaca|sofascore/);
    }
  });
});

describe("getOptional", () => {
  const original = global.fetch;
  afterEach(() => {
    global.fetch = original;
  });
  it("devuelve los datos si la API responde", async () => {
    global.fetch = jest.fn().mockResolvedValue({ ok: true, status: 200, json: async () => ({ a: 1 }) }) as unknown as typeof fetch;
    expect(await getOptional("/v1/competiciones")).toEqual({ a: 1 });
  });
  it("devuelve null con la API apagada, un 404 o un 500 (la sección simplemente no aparece)", async () => {
    global.fetch = jest.fn().mockRejectedValue(new TypeError("fetch failed")) as unknown as typeof fetch;
    expect(await getOptional("/v1/competiciones")).toBeNull();
    global.fetch = jest.fn().mockResolvedValue({ ok: false, status: 404, json: async () => ({ detail: "competiciones no disponibles" }) }) as unknown as typeof fetch;
    expect(await getOptional("/v1/competiciones")).toBeNull();
    global.fetch = jest.fn().mockResolvedValue({ ok: false, status: 500, json: async () => ({}) }) as unknown as typeof fetch;
    expect(await getOptional("/v1/competiciones")).toBeNull();
  });
});

describe("scrub", () => {
  it("quita el nombre de la fuente de los textos de la API", () => {
    expect(scrub("la ficha de dechalaca no trae hoja")).toBe("la ficha de la fuente no trae hoja");
    expect(scrub("Ver https://DeChalaca.com/x")).not.toMatch(/dechalaca/i);
    expect(scrub(null)).toBe("");
    expect(scrub("FC San Marcos se retiró")).toBe("FC San Marcos se retiró");
  });
  it("tampoco nombra a Transfermarkt (referencia privada: nada suyo se publica ni se nombra)", () => {
    expect(scrub("valores de Transfermarkt y de transfermarkt.es")).not.toMatch(/transfermarkt/i);
  });
  it("tampoco nombra a SofaScore ni a sus archivos: los avisos del constructor llegan al aviso de borrador", () => {
    expect(scrub("Liga 2 2026: SofaScore 15942390 Sport Huancayo – Alianza Universidad: el marcador difiere (1-1 en DeChalaca, 0-3 en SofaScore)")).not.toMatch(/sofascore|dechalaca/i);
    expect(scrub("no tiene fase en sofascore_fases.csv")).toBe("no tiene fase en un archivo de apoyo");
    expect(scrub("lineups.jsonl de sofascore.com")).toBe("lineups.jsonl de la fuente de respaldo");
    expect(scrub("el marcador difiere (1-1 en DeChalaca, 0-3 en SofaScore); manda DeChalaca")).toBe("el marcador difiere (1-1 en la fuente, 0-3 en la fuente de respaldo); manda la fuente");   // la comparación debe seguir entendiéndose
    expect(scrub("el partido 15942390 sigue igual")).toBe("el partido 15942390 sigue igual");
  });
});

describe("latestSeason", () => {
  const index = {
    release_id: "r", schema_version: "1.0.0", draft: false, data_as_of: null, fuente: { nombre: "", url: "" },
    ligas: [
      { liga: "liga-2", nombre: "Liga 2", temporadas: [{ season: 2024 }, { season: 2026 }, { season: 2025 }] },
      { liga: "liga-3", nombre: "Liga 3", temporadas: [] },
    ],
  } as never;
  it("es la temporada más reciente de la liga, venga en el orden que venga", () => {
    expect(latestSeason(index, "liga-2")).toBe(2026);
  });
  it("es null si la liga no tiene temporadas (o no está en el índice)", () => {
    expect(latestSeason(index, "liga-3")).toBeNull();
    expect(latestSeason({ ...(index as object), ligas: [] } as never, "liga-2")).toBeNull();
  });
});

describe("clubPens", () => {
  it("pone primero los penales del club: de local son los del local; de visita, los del visitante", () => {
    expect(clubPens({ condition: "local", home_pens: 3, away_pens: 1 })).toEqual({ club: 3, rival: 1 });
    expect(clubPens({ condition: "visita", home_pens: 3, away_pens: 1 })).toEqual({ club: 1, rival: 3 });
  });
  it("es null si no hubo tanda, si falta un lado o si la respuesta es antigua y no trae los campos", () => {
    expect(clubPens({ condition: "local", home_pens: null, away_pens: null })).toBeNull();
    expect(clubPens({ condition: "local", home_pens: 4, away_pens: null })).toBeNull();
    expect(clubPens({ condition: "visita" })).toBeNull();
  });
});

describe("matchTitle y clubTitle (título de la pestaña de las fichas de Liga 2 y 3)", () => {
  const side = (name: string | null, score: number | null) => ({ club: name === null ? null : { name }, score });

  it("con marcador: «Local 2–1 Visita · Liga 2 2026», como en la ficha de Liga 1", () => {
    expect(matchTitle({ home: side("Mannucci", 0), away: side("ADA Jaén", 2) }, "liga-2", 2026)).toBe("Mannucci 0–2 ADA Jaén · Liga 2 2026");
  });
  it("sin marcador (por jugar, anulado o sin datos): «Local contra Visita»", () => {
    expect(matchTitle({ home: side("Mannucci", null), away: side("ADA Jaén", null) }, "liga-3", 2025)).toBe("Mannucci contra ADA Jaén · Liga 3 2025");
  });
  it("con solo un lado de marcador tampoco inventa un resultado", () => {
    expect(matchTitle({ home: side("Mannucci", 1), away: side("ADA Jaén", null) }, "liga-2", 2026)).toBe("Mannucci contra ADA Jaén · Liga 2 2026");
  });
  it("un club que no está en los datos se llama «Local» o «Visita», como en el encabezado de la ficha", () => {
    expect(matchTitle({ home: side(null, null), away: side("ADA Jaén", null) }, "liga-2", 2026)).toBe("Local contra ADA Jaén · Liga 2 2026");
    expect(matchTitle({ home: side("Mannucci", null), away: side(null, null) }, "liga-2", 2026)).toBe("Mannucci contra Visita · Liga 2 2026");
  });
  it("un partido adjudicado lleva en el título el resultado OFICIAL, no el de cancha anulado (como la ficha)", () => {
    const match = { home: side("Mannucci", 2), away: side("ADA Jaén", 1), result_override: { field: { home: 2, away: 1 }, official: { home: 0, away: 3 } } };
    expect(matchTitle(match, "liga-2", 2026)).toBe("Mannucci 0–3 ADA Jaén · Liga 2 2026");
  });
  it("un resultado oficial mal formado no inventa nada: queda el marcador de cancha", () => {
    const match = { home: side("Mannucci", 2), away: side("ADA Jaén", 1), result_override: { field: { home: 2, away: 1 }, official: { home: null, away: 3 } } };
    expect(matchTitle(match as never, "liga-2", 2026)).toBe("Mannucci 2–1 ADA Jaén · Liga 2 2026");
  });
  it("clubTitle nombra al club, la liga y la temporada", () => {
    expect(clubTitle("ADA Jaén", "liga-2", 2026)).toBe("ADA Jaén · Liga 2 2026");
  });
});
