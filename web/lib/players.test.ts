import { DEFAULT_MIN_MINUTES, PLAYER_SORTS, nextPlayerDirection, parsePlayerView, playerParams, shortlistHref } from "./players";

describe("parsePlayerView", () => {
  it("sin parámetros usa la temporada dada y los valores por defecto", () => {
    expect(parsePlayerView({}, 2026)).toEqual({ season: 2026, q: "", team: null, role: null, min: DEFAULT_MIN_MINUTES, ageMin: null, ageMax: null, values: "totales", sort: "goals", dir: "desc", page: 1 });
  });
  it("lee cada filtro válido de la URL", () => {
    const view = parsePlayerView({ season: "2025", q: " alvaro ", equipo: "7", rol: "D", min: "900", edad_min: "20", edad_max: "25.5", valores: "por90", orden: "tackles", dir: "asc", pag: "3" }, 2026);
    expect(view).toEqual({ season: 2025, q: "alvaro", team: 7, role: "D", min: 900, ageMin: 20, ageMax: 25.5, values: "por90", sort: "tackles", dir: "asc", page: 3 });
  });
  it("un valor inválido vuelve al valor por defecto en vez de romper la página", () => {
    const view = parsePlayerView({ season: "abc", equipo: "-1", rol: "X", min: "-5", edad_min: "3", edad_max: "x", valores: "mucho", orden: "magia", dir: "arriba", pag: "0" }, 2026);
    expect(view).toEqual(parsePlayerView({}, 2026));
  });
  it("un enlace viejo con orden=rating (la nota de SofaScore ya no se ordena) cae al orden por defecto sin error", () => {
    expect(PLAYER_SORTS).not.toContain("rating");
    const view = parsePlayerView({ orden: "rating", dir: "asc" }, 2026);
    expect(view.sort).toBe("goals");
    expect(playerParams(view).orden).toBeUndefined();
  });
  it("toma el primer valor cuando un parámetro se repite", () => {
    expect(parsePlayerView({ rol: ["F", "D"] }, 2026).role).toBe("F");
  });
  it("acota la búsqueda a 80 caracteres", () => {
    expect(parsePlayerView({ q: "a".repeat(200) }, 2026).q).toHaveLength(80);
  });
});

describe("playerParams", () => {
  it("omite los valores por defecto para que la URL quede limpia, pero conserva la temporada", () => {
    expect(playerParams(parsePlayerView({}, 2026))).toEqual({ season: 2026 });
  });
  it("conserva lo que no es el valor por defecto", () => {
    const view = parsePlayerView({ q: "gar", equipo: "7", rol: "M", min: "0", valores: "por90", orden: "xg", dir: "asc", pag: "2", edad_max: "23" }, 2026);
    expect(playerParams(view)).toEqual({ season: 2026, q: "gar", equipo: 7, rol: "M", min: 0, edad_max: 23, valores: "por90", orden: "xg", dir: "asc", pag: 2 });
  });
});

describe("nextPlayerDirection", () => {
  it("el nombre se ordena primero de la A a la Z y las cifras de mayor a menor", () => {
    expect(nextPlayerDirection("goals", "name", "desc")).toBe("asc");
    expect(nextPlayerDirection("goals", "xg", "desc")).toBe("desc");
  });
  it("al pulsar la columna ya ordenada invierte el sentido", () => {
    expect(nextPlayerDirection("name", "name", "asc")).toBe("desc");
    expect(nextPlayerDirection("xg", "xg", "desc")).toBe("asc");
  });
});

describe("shortlistHref", () => {
  it("lleva los ids y la temporada", () => {
    expect(shortlistHref([3, 9], 2026)).toBe("/jugadores/lista?ids=3%2C9&season=2026");
  });
  it("sin jugadores apunta a la lista vacía", () => {
    expect(shortlistHref([], 2026)).toBe("/jugadores/lista?season=2026");
  });
});
