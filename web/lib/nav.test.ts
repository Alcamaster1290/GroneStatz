import { competitionNavItems, contextSeason, defaultLigaHref, ligaOf, navItems, sectionOf, statsNavItem } from "./nav";

const SEASONS = [
  { season: 2026, tournaments: ["Apertura", "Clausura"] },
  { season: 2025, tournaments: ["Apertura", "Clausura"] },
  { season: 2022, tournaments: ["Apertura"] },
];
const query = (text = "") => new URLSearchParams(text);

describe("sectionOf", () => {
  it("agrupa los equipos con la liga y las fichas con su lista", () => {
    expect(sectionOf("/liga/2025/Clausura")).toBe("liga");
    expect(sectionOf("/equipos/alianza-lima-1")).toBe("liga");
    expect(sectionOf("/partidos/123")).toBe("partidos");
    expect(sectionOf("/jugadores/lista")).toBe("jugadores");
    expect(sectionOf("/comparador/clubes")).toBe("comparador");
    expect(sectionOf("/simulador")).toBe("simulador");
    expect(sectionOf("/estado")).toBe("estado");
    expect(sectionOf("/")).toBeNull();
  });
});

describe("contextSeason", () => {
  it("toma la temporada de la ruta de la liga o del parámetro, y si no existe la última", () => {
    expect(contextSeason("/liga/2025/Apertura", query(), SEASONS)).toBe(2025);
    expect(contextSeason("/partidos", query("season=2022"), SEASONS)).toBe(2022);
    expect(contextSeason("/partidos", query("season=1999"), SEASONS)).toBe(2026);
    expect(contextSeason("/partidos/55", query(), SEASONS)).toBe(2026);
  });
});

describe("navItems", () => {
  it("lleva la temporada que se mira a las demás secciones", () => {
    const items = navItems("/partidos", query("season=2025"), SEASONS);
    expect(items.map((item) => item.href)).toEqual([
      "/liga/2025/Clausura",
      "/partidos?season=2025",
      "/jugadores?season=2025",
      "/comparador/clubes?season=2025",
      "/simulador?season=2025",
    ]);
  });

  it("en la última temporada el comparador queda sin parámetro", () => {
    expect(navItems("/", query(), SEASONS)[3].href).toBe("/comparador/clubes");
  });

  it("«Liga» conserva el torneo que se mira si la temporada lo tiene, y si no cae en el Clausura o el primero", () => {
    expect(navItems("/liga/2025/Apertura", query(), SEASONS)[0].href).toBe("/liga/2025/Apertura");
    expect(navItems("/liga/2025/Acumulada", query(), SEASONS)[0].href).toBe("/liga/2025/Acumulada");
    expect(navItems("/equipos/x", query("season=2025&torneo=Apertura"), SEASONS)[0].href).toBe("/liga/2025/Apertura");
    expect(navItems("/partidos", query("season=2022"), SEASONS)[0].href).toBe("/liga/2022/Apertura");
  });

  it("marca solo la sección activa", () => {
    const active = (path: string) => navItems(path, query(), SEASONS).filter((item) => item.active).map((item) => item.section);
    expect(active("/liga/2026/Clausura")).toEqual(["liga"]);
    expect(active("/equipos/x")).toEqual(["liga"]);
    expect(active("/jugadores/lista")).toEqual(["jugadores"]);
    expect(active("/estado")).toEqual([]);
  });
});

describe("2027 por defecto (vista previa)", () => {
  const WITH_2027 = [{ season: 2027, tournaments: ["Apertura", "Clausura"] }, ...SEASONS];

  it("defaultLigaHref abre la vista previa de 2027 mientras la API no lo liste", () => {
    expect(defaultLigaHref(SEASONS)).toBe("/liga/2027/Acumulada");
  });
  it("defaultLigaHref, con 2027 en la API, vuelve a la última temporada y su Clausura (o el primer torneo)", () => {
    expect(defaultLigaHref(WITH_2027)).toBe("/liga/2027/Clausura");
    expect(defaultLigaHref([{ season: 2027, tournaments: ["Apertura"] }, ...SEASONS])).toBe("/liga/2027/Apertura");
  });
  it("«Liga» sin temporada elegida lleva a 2027; con una temporada elegida respeta la que se mira", () => {
    expect(navItems("/estado", query(), SEASONS)[0].href).toBe("/liga/2027/Acumulada");
    expect(navItems("/partidos/55", query(), SEASONS)[0].href).toBe("/liga/2027/Acumulada");
    expect(navItems("/partidos", query("season=2025"), SEASONS)[0].href).toBe("/liga/2025/Clausura");
    expect(navItems("/liga/2026/Clausura", query(), SEASONS)[0].href).toBe("/liga/2026/Clausura");
  });
  it("mirando 2027, «Liga» queda activa en 2027 y las demás secciones siguen en la última temporada con datos", () => {
    const items = navItems("/liga/2027/Acumulada", query(), SEASONS);
    expect(items.map((item) => item.href)).toEqual(["/liga/2027/Acumulada", "/partidos?season=2026", "/jugadores?season=2026", "/comparador/clubes", "/simulador?season=2026"]);
    expect(items.filter((item) => item.active).map((item) => item.section)).toEqual(["liga"]);
  });
  it("con 2027 en la API todo vuelve a lo de siempre", () => {
    expect(navItems("/estado", query(), WITH_2027)[0].href).toBe("/liga/2027/Clausura");
    expect(navItems("/liga/2026/Clausura", query(), WITH_2027)[0].href).toBe("/liga/2026/Clausura");
  });

  const info = (season: number) => ({ season, n_matches: 1, n_clubs: 1, n_with_sheet: 1, n_expected: 1, data_as_of: null, phases: [] });
  const index = (...seasons: number[]) => ({
    release_id: "r",
    schema_version: "1.0.0",
    draft: false,
    data_as_of: null,
    fuente: { nombre: "x", url: "https://example.org" },
    ligas: [{ liga: "liga-2" as const, nombre: "Liga 2", temporadas: seasons.map(info) }],
  });
  it("en /liga-2/2027 «Tabla» lleva a 2027 y queda activa; «Partidos» sigue en la última temporada con datos", () => {
    const items = competitionNavItems("/liga-2/2027", index(2026, 2025))!;
    expect(items.map((item) => [item.label, item.href, item.active])).toEqual([
      ["Tabla", "/liga-2/2027", true],
      ["Partidos", "/liga-2/2026/partidos", false],
      ["Estadísticas de Torneo", "/liga-2/2026/estadisticas", false],
      ["Estado de los datos", "/estado", false],
    ]);
  });
  it("con 2027 en el índice es una temporada como cualquiera", () => {
    const items = competitionNavItems("/liga-2/2027", index(2027, 2026))!;
    expect(items[0]).toMatchObject({ href: "/liga-2/2027", active: true });
    expect(items[1].href).toBe("/liga-2/2027/partidos");
  });
  it("otras temporadas inexistentes siguen cayendo a la última con datos", () => {
    expect(competitionNavItems("/liga-2/2028", index(2026, 2025))![0].href).toBe("/liga-2/2026");
  });
});

describe("competiciones: sectionOf y ligaOf", () => {
  it("sectionOf da null en las rutas de Liga 2 y Liga 3 (públicas y reescritas)", () => {
    expect(sectionOf("/liga-2/2025")).toBeNull();
    expect(sectionOf("/liga-3/2025/partidos")).toBeNull();
    expect(sectionOf("/competicion/liga-2/2025")).toBeNull();
  });
  it("ligaOf reconoce la ruta pública y la reescrita, y nada más", () => {
    expect(ligaOf("/liga-2")).toBe("liga-2");
    expect(ligaOf("/liga-2/2025")).toBe("liga-2");
    expect(ligaOf("/liga-3/2025/partidos/2025-05-10-a-b")).toBe("liga-3");
    expect(ligaOf("/competicion/liga-3/2025/clubes/x")).toBe("liga-3");
    expect(ligaOf("/liga/2025/Clausura")).toBeNull();
    expect(ligaOf("/liga-4/2025")).toBeNull();
    expect(ligaOf("/liga-22/2025")).toBeNull();
    expect(ligaOf("/estado")).toBeNull();
    expect(ligaOf("/")).toBeNull();
  });
});

describe("competitionNavItems", () => {
  const info = (season: number) => ({ season, n_matches: 1, n_clubs: 1, n_with_sheet: 1, n_expected: 1, data_as_of: null, phases: [] });
  const index = {
    release_id: "r",
    schema_version: "1.0.0",
    draft: false,
    data_as_of: null,
    fuente: { nombre: "DeChalaca", url: "https://dechalaca.com" },
    ligas: [
      { liga: "liga-2" as const, nombre: "Liga 2", temporadas: [info(2026), info(2025)] },
      { liga: "liga-3" as const, nombre: "Liga 3", temporadas: [info(2026)] },
    ],
  };
  it("fuera de Liga 2 y 3 no hay menú reducido", () => {
    expect(competitionNavItems("/liga/2025/Clausura", index)).toBeNull();
    expect(competitionNavItems("/estado", index)).toBeNull();
  });
  it("menú reducido: Tabla, Partidos, Estadísticas de Torneo y Estado, con la temporada que se mira", () => {
    const items = competitionNavItems("/liga-2/2025", index)!;
    expect(items.map((i) => [i.label, i.href, i.active])).toEqual([
      ["Tabla", "/liga-2/2025", true],
      ["Partidos", "/liga-2/2025/partidos", false],
      ["Estadísticas de Torneo", "/liga-2/2025/estadisticas", false],
      ["Estado de los datos", "/estado", false],
    ]);
  });
  it("las Estadísticas de Torneo marcan solo su pestaña, en la ruta pública y en la reescrita", () => {
    expect(competitionNavItems("/liga-3/2026/estadisticas", index)!.filter((i) => i.active).map((i) => i.label)).toEqual(["Estadísticas de Torneo"]);
    expect(competitionNavItems("/competicion/liga-2/2025/estadisticas", index)!.filter((i) => i.active).map((i) => [i.label, i.href])).toEqual([["Estadísticas de Torneo", "/liga-2/2025/estadisticas"]]);
  });
  it("la ficha de un partido y la lista marcan Partidos; el club marca Tabla", () => {
    expect(competitionNavItems("/liga-2/2025/partidos", index)!.find((i) => i.active)!.label).toBe("Partidos");
    expect(competitionNavItems("/competicion/liga-2/2025/partidos/2025-05-10-a-b", index)!.find((i) => i.active)!.label).toBe("Partidos");
    expect(competitionNavItems("/liga-2/2025/clubes/x", index)!.find((i) => i.active)!.label).toBe("Tabla");
  });
  it("una temporada que no existe cae a la última de esa liga", () => {
    expect(competitionNavItems("/liga-3/1999", index)![0].href).toBe("/liga-3/2026");
  });
  it("sin la liga en el índice, sin menú", () => {
    expect(competitionNavItems("/liga-2/2025", { ...index, ligas: [index.ligas[1]] })).toBeNull();
  });
});

describe("statsNavItem (Liga 1)", () => {
  it("«Estadísticas de Torneo» lleva a /estadisticas y queda activa ahí y en la ruta antigua /lineas", () => {
    expect(statsNavItem("/estadisticas")).toEqual({ label: "Estadísticas de Torneo", href: "/estadisticas", active: true });
    expect(statsNavItem("/lineas").active).toBe(true);
    expect(statsNavItem("/liga/2026/Clausura").active).toBe(false);
    expect(statsNavItem("/estadisticas-x").active).toBe(false);
  });
});
