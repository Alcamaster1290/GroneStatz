import { ALTITUDES, altitudeParam, parseAltitude } from "./altitude";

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
