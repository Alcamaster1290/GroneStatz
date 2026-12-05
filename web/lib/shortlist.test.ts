import { MAX_SHORTLIST } from "./players";
import { parseIds, toggleId } from "./shortlist";

describe("parseIds", () => {
  it("lee una lista de ids guardada como JSON", () => {
    expect(parseIds("[3, 9, 27]")).toEqual([3, 9, 27]);
  });
  it("también lee ids separados por coma, como vienen en la URL", () => {
    expect(parseIds("3,9, 27")).toEqual([3, 9, 27]);
  });
  it("descarta lo que no es un id y los repetidos", () => {
    expect(parseIds('[3, "x", -1, 0, 2.5, 3, null, 9]')).toEqual([3, 9]);
    expect(parseIds("3,a,,9,3")).toEqual([3, 9]);
  });
  it("un valor vacío o roto da una lista vacía", () => {
    expect(parseIds(null)).toEqual([]);
    expect(parseIds(undefined)).toEqual([]);
    expect(parseIds("")).toEqual([]);
    expect(parseIds("{no es json")).toEqual([]);
  });
  it("no pasa del máximo", () => {
    const many = Array.from({ length: MAX_SHORTLIST + 10 }, (_, index) => index + 1).join(",");
    expect(parseIds(many)).toHaveLength(MAX_SHORTLIST);
  });
});

describe("toggleId", () => {
  it("agrega un jugador al final y lo quita si ya estaba", () => {
    expect(toggleId([3], 9)).toEqual([3, 9]);
    expect(toggleId([3, 9], 3)).toEqual([9]);
  });
  it("con la lista llena no agrega, pero sí deja quitar", () => {
    const full = Array.from({ length: MAX_SHORTLIST }, (_, index) => index + 1);
    expect(toggleId(full, 999)).toEqual(full);
    expect(toggleId(full, 1)).toHaveLength(MAX_SHORTLIST - 1);
  });
});
