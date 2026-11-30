import { catalogHref, matchHref, matchParams, nextMatchDirection, parseMatchView, resultLabel, statusLabel } from "./matches";

describe("parseMatchView", () => {
  it("sin parámetros usa la temporada dada, todos los partidos y lo más reciente primero", () => {
    expect(parseMatchView({}, 2026)).toEqual({ season: 2026, tournament: null, round: null, team: null, rival: null, cond: "general", res: null, alt: "todas", state: "all", q: "", from: "", to: "", sort: "date", dir: "desc", page: 1 });
  });
  it("lee cada filtro válido de la URL", () => {
    const view = parseMatchView(
      { season: "2025", torneo: "Clausura", fecha: "7", equipo: "9", rival: "4", cond: "local", res: "ganado", altura: "llano", estado: "jugados", q: " huancayo ", desde: "2025-08-01", hasta: "2025-09-30", orden: "goles", dir: "asc", pag: "2" },
      2026,
    );
    expect(view).toEqual({ season: 2025, tournament: "Clausura", round: 7, team: 9, rival: 4, cond: "local", res: "win", alt: "llano", state: "played", q: "huancayo", from: "2025-08-01", to: "2025-09-30", sort: "goals", dir: "asc", page: 2 });
  });
  it("un valor inválido vuelve al valor por defecto", () => {
    expect(parseMatchView({ season: "x", torneo: "Verano", fecha: "0", equipo: "-1", rival: "a", cond: "neutral", res: "mal", altura: "cielo", estado: "quien sabe", desde: "ayer", hasta: "2025-13-40", orden: "magia", dir: "arriba", pag: "0" }, 2026)).toEqual(parseMatchView({}, 2026));
  });
  it("la condición, el resultado y el rival son de un equipo: sin equipo se descartan", () => {
    const view = parseMatchView({ cond: "local", res: "perdido", rival: "4" }, 2026);
    expect(view.cond).toBe("general");
    expect(view.res).toBeNull();
    expect(view.rival).toBeNull();
  });
  it("«Acumulada» no es un torneo del catálogo: son todos los partidos", () => {
    expect(parseMatchView({ torneo: "Acumulada" }, 2026).tournament).toBeNull();
  });
  it("la altura de la sede vale sin equipo elegido", () => {
    expect(parseMatchView({ altura: "altura" }, 2026).alt).toBe("altura");
  });
});

describe("matchParams", () => {
  it("omite los valores por defecto pero conserva la temporada", () => {
    expect(matchParams(parseMatchView({}, 2026))).toEqual({ season: 2026 });
  });
  it("traduce el resultado y el estado a la URL en español", () => {
    const view = parseMatchView({ equipo: "9", res: "empatado", estado: "pendientes", orden: "xg", dir: "asc", pag: "3" }, 2026);
    expect(matchParams(view)).toEqual({ season: 2026, equipo: 9, res: "empatado", estado: "pendientes", orden: "xg", dir: "asc", pag: 3 });
  });
  it("lleva la altura de la sede solo cuando no es «todas»", () => {
    expect(matchParams(parseMatchView({ altura: "llano" }, 2026))).toEqual({ season: 2026, altura: "llano" });
    expect(matchParams(parseMatchView({ altura: "todas" }, 2026))).toEqual({ season: 2026 });
  });
});

describe("catalogHref", () => {
  it("arma la dirección del catálogo", () => {
    expect(catalogHref({ season: 2026, torneo: "Clausura", fecha: 3 })).toBe("/partidos?season=2026&torneo=Clausura&fecha=3");
    expect(catalogHref({ season: 2026, equipo: 9, rival: 4 })).toBe("/partidos?season=2026&equipo=9&rival=4");
  });
});

describe("nextMatchDirection", () => {
  it("la fecha empieza por lo más reciente y la columna ya ordenada invierte el sentido", () => {
    expect(nextMatchDirection("goals", "date", "asc")).toBe("desc");
    expect(nextMatchDirection("date", "date", "desc")).toBe("asc");
    expect(nextMatchDirection("date", "goals", "desc")).toBe("desc");
  });
});

describe("etiquetas", () => {
  it("el resultado del equipo y el estado del partido", () => {
    expect(resultLabel("G")).toBe("Ganó");
    expect(resultLabel("E")).toBe("Empató");
    expect(resultLabel("P")).toBe("Perdió");
    expect(statusLabel("postponed")).toBe("Aplazado");
    expect(statusLabel("annulled")).toBe("Anulado");
    expect(statusLabel("awarded")).toBe("Adjudicado");
    expect(statusLabel(null)).toBeNull();
  });
});

describe("matchHref", () => {
  it("lleva la temporada del partido", () => {
    expect(matchHref(11771608, 2023)).toBe("/partidos/11771608?season=2023");
  });
});
