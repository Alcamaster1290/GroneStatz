import { signedNumber, signTone } from "./format";
import { ALL_SEASONS, isAllSeasons, profileSeasonQuery, seasonPills } from "./playerSeason";

describe("signTone y signedNumber", () => {
  it("el signo manda: positivo gana, negativo pierde, cero queda en medio", () => {
    expect(signTone(0.4)).toBe("win");
    expect(signTone(-0.4)).toBe("loss");
    expect(signTone(0)).toBe("even");
  });
  it("un valor que se muestra «0,00» cuenta como cero, incluido -0 y los redondeos", () => {
    expect(signTone(-0)).toBe("even");
    expect(signTone(0.004)).toBe("even");
    expect(signTone(-0.004)).toBe("even");
    expect(signTone(0.006)).toBe("win");
    expect(signTone(-0.006)).toBe("loss");
    expect(signTone(0.04, 1)).toBe("even");
  });
  it("sin dato no hay color", () => {
    expect(signTone(null)).toBeNull();
    expect(signTone(undefined)).toBeNull();
    expect(signTone(Number.NaN)).toBeNull();
  });
  it("el texto lleva + si es positivo y nunca «+0,00» ni «-0,00»", () => {
    expect(signedNumber(1.234, 2)).toBe("+1,23");
    expect(signedNumber(-1.234, 2)).toBe("-1,23");
    expect(signedNumber(0, 2)).toBe("0,00");
    expect(signedNumber(-0.001, 2)).toBe("0,00");
    expect(signedNumber(0.001, 2)).toBe("0,00");
    expect(signedNumber(null, 2)).toBe("—");
  });
});

describe("temporada «Todas» de la ficha", () => {
  it("reconoce ?season=todas sin importar mayúsculas", () => {
    expect(ALL_SEASONS).toBe("todas");
    expect(isAllSeasons("todas")).toBe(true);
    expect(isAllSeasons("Todas")).toBe(true);
    expect(isAllSeasons("2026")).toBe(false);
    expect(isAllSeasons(undefined)).toBe(false);
  });
  it("arma la consulta a la API: sin season si no hay, y el valor codificado si lo hay", () => {
    expect(profileSeasonQuery(undefined)).toBe("");
    expect(profileSeasonQuery("2025")).toBe("?season=2025");
    expect(profileSeasonQuery("todas")).toBe("?season=todas");
    expect(profileSeasonQuery("a&b")).toBe("?season=a%26b");
  });
  it("las pastillas llevan cada temporada y al final «Todas», con la activa marcada", () => {
    const base = "/jugadores/11-uno";
    const one = seasonPills([2026, 2025], base, 2026, false);
    expect(one.map((item) => item.label)).toEqual(["2026", "2025", "Todas"]);
    expect(one.map((item) => item.active)).toEqual([true, false, false]);
    expect(one[2].href).toBe("/jugadores/11-uno?season=todas");
    const all = seasonPills([2026, 2025], base, null, true);
    expect(all.map((item) => item.active)).toEqual([false, false, true]);
  });
  it("con una sola temporada no hay nada que sumar: sin «Todas»", () => {
    expect(seasonPills([2026], "/x", 2026, false).map((item) => item.label)).toEqual(["2026"]);
  });
});
