import { DRAFT_NOTICE, NO_DATA, RATING_SCALE, aggregateLabel, clubHref, compMatchesParams, competitionHref, defaultPhase, gapCategoryLabel, gapKindLabel, getOptional, isLiga, latestSeason, matchHref, matchesHref, minutesLabel, parseCompMatchesView, ratingLabel, scrub } from "./competitions";
import type { CompGroup, CompPhase, SeriesAggregate } from "./competitionTypes";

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
