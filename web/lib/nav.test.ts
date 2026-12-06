import { competitionNavItems, contextSeason, ligaOf, navItems, sectionOf } from "./nav";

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
  it("menú reducido: Tabla, Partidos y Estado, con la temporada que se mira", () => {
    const items = competitionNavItems("/liga-2/2025", index)!;
    expect(items.map((i) => [i.label, i.href, i.active])).toEqual([
      ["Tabla", "/liga-2/2025", true],
      ["Partidos", "/liga-2/2025/partidos", false],
      ["Estado de los datos", "/estado", false],
    ]);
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
