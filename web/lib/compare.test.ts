import { MAX_COMPARED, clubParams, metricText, parseClubView, parsePlayerCompare, playerCompareHref, playerCompareParams, sideShare, winner } from "./compare";

describe("parseClubView", () => {
  it("sin parámetros usa la temporada dada, toda la temporada, general y a favor", () => {
    expect(parseClubView({}, 2026)).toEqual({ season: 2026, a: null, b: null, tournament: "Acumulada", condition: "general", side: "favor" });
  });
  it("lee cada filtro válido", () => {
    expect(parseClubView({ season: "2025", a: "7", b: "9", torneo: "Clausura", cond: "local", lado: "contra" }, 2026)).toEqual({ season: 2025, a: 7, b: 9, tournament: "Clausura", condition: "local", side: "contra" });
  });
  it("un valor inválido vuelve al valor por defecto", () => {
    expect(parseClubView({ season: "x", a: "-3", b: "uno", torneo: "Verano", cond: "neutral", lado: "ambos" }, 2026)).toEqual(parseClubView({}, 2026));
  });
});

describe("clubParams", () => {
  it("omite los valores por defecto pero conserva la temporada y los clubes", () => {
    expect(clubParams({ season: 2026, a: 7, b: 9, tournament: "Acumulada", condition: "general", side: "favor" })).toEqual({ season: 2026, a: 7, b: 9 });
  });
  it("conserva lo que no es el valor por defecto", () => {
    expect(clubParams({ season: 2026, a: 7, b: 9, tournament: "Clausura", condition: "visita", side: "contra" })).toEqual({ season: 2026, a: 7, b: 9, torneo: "Clausura", cond: "visita", lado: "contra" });
  });
});

describe("parsePlayerCompare", () => {
  it("lee los ids y la búsqueda", () => {
    expect(parsePlayerCompare({ season: "2025", ids: "3,9", q: " garcia " }, 2026)).toEqual({ season: 2025, ids: [3, 9], q: "garcia" });
  });
  it("descarta ids inválidos y repetidos y se queda con los primeros cuatro", () => {
    expect(parsePlayerCompare({ ids: "3,x,3,9,10,11,12,13" }, 2026).ids).toEqual([3, 9, 10, 11]);
    expect(MAX_COMPARED).toBe(4);
  });
  it("sin parámetros no hay jugadores", () => {
    expect(parsePlayerCompare({}, 2026)).toEqual({ season: 2026, ids: [], q: "" });
  });
});

describe("playerCompareParams y playerCompareHref", () => {
  it("la URL lleva temporada, ids y búsqueda", () => {
    expect(playerCompareParams({ season: 2026, ids: [3, 9], q: "gar" })).toEqual({ season: 2026, ids: "3,9", q: "gar" });
    expect(playerCompareHref([3, 9], 2026)).toBe("/comparador/jugadores?season=2026&ids=3%2C9");
  });
  it("sin ids ni búsqueda solo lleva la temporada", () => {
    expect(playerCompareHref([], 2026)).toBe("/comparador/jugadores?season=2026");
  });
});

describe("sideShare", () => {
  it("es la parte del primero sobre la suma de los dos", () => {
    expect(sideShare(60, 40)).toBeCloseTo(0.6);
    expect(sideShare(1, 3)).toBeCloseTo(0.25);
  });
  it("con los dos en cero reparte mitad y mitad", () => {
    expect(sideShare(0, 0)).toBe(0.5);
  });
  it("sin uno de los dos no hay barra", () => {
    expect(sideShare(null, 40)).toBeNull();
    expect(sideShare(60, null)).toBeNull();
  });
});

describe("winner", () => {
  it("gana el mayor, o el menor donde menos es mejor", () => {
    expect(winner(60, 40, false, 1)).toBe("a");
    expect(winner(60, 40, true, 1)).toBe("b");
  });
  it("un empate al redondear no tiene ganador", () => {
    expect(winner(50.01, 50.04, false, 1)).toBeNull();
  });
  it("sin dato en alguno no hay ganador", () => {
    expect(winner(null, 40, false, 1)).toBeNull();
  });
});

describe("metricText", () => {
  it("los porcentajes llevan un decimal y el símbolo, el resto los decimales de la métrica", () => {
    expect(metricText(55.764, "%", 2)).toBe("55,8 %");
    expect(metricText(15.789, "por partido", 1)).toBe("15,8");
    expect(metricText(1.5712, "por partido", 2)).toBe("1,57");
  });
  it("sin dato, un guion", () => {
    expect(metricText(null, "%", 1)).toBe("—");
  });
});
