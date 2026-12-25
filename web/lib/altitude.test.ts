import { ALTITUDES, altitudeParam, effectText, parseAltitude, pctText, recordText, roundPct } from "./altitude";

describe("parseAltitude", () => {
  it("lee llano y altura y, sin nada, todas", () => {
    expect(parseAltitude("llano")).toBe("llano");
    expect(parseAltitude("altura")).toBe("altura");
    expect(parseAltitude(undefined)).toBe("todas");
  });
  it("un valor inválido vuelve a todas y de una lista toma el primero", () => {
    expect(parseAltitude("cielo")).toBe("todas");
    expect(parseAltitude("")).toBe("todas");
    expect(parseAltitude(["altura", "llano"])).toBe("altura");
  });
  it("ofrece las tres opciones, todas primero", () => {
    expect(ALTITUDES.map(([key]) => key)).toEqual(["todas", "llano", "altura"]);
  });
});

describe("altitudeParam", () => {
  it("omite el valor por defecto y conserva los otros", () => {
    expect(altitudeParam("todas")).toBeUndefined();
    expect(altitudeParam("llano")).toBe("llano");
  });
});

describe("pctText y roundPct", () => {
  it("redondea al entero con las mitades hacia arriba", () => {
    expect(roundPct(3 / 24)).toBe(13);
    expect(pctText(10 / 24)).toBe("42 %");
    expect(pctText(1 / 24)).toBe("4 %");
    expect(pctText(0)).toBe("0 %");
  });
  it("sin dato, un guion", () => {
    expect(pctText(null)).toBe("—");
    expect(pctText(undefined)).toBe("—");
  });
});

describe("effectText", () => {
  it("dice los puntos porcentuales con su signo", () => {
    expect(effectText(0.25)).toBe("+25 pp");
    expect(effectText(-0.134)).toBe("−13 pp");
    expect(effectText(0.001)).toBe("0 pp");
    expect(effectText(null)).toBe("—");
  });
});

describe("recordText", () => {
  it("es ganados, empatados y perdidos", () => {
    expect(recordText({ wins: 2, draws: 4, losses: 2 })).toBe("2G-4E-2D");
  });
});
