import { contextSeason, navItems, sectionOf } from "./nav";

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
