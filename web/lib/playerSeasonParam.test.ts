import { isValidSeasonParam } from "./playerSeason";

describe("isValidSeasonParam", () => {
  it("acepta lo que la ficha entiende: nada, «todas» (en cualquier caja) o un año de cuatro cifras", () => {
    for (const raw of [undefined, "", "todas", "TODAS", " Todas ", "2026", ["2025"]]) expect(isValidSeasonParam(raw as string | string[] | undefined)).toBe(true);
  });
  it("rechaza el resto, para dar un 404 limpio en vez de un 500 cuando la API contesta 422", () => {
    for (const raw of ["abc", "2024.5", "20", "99999", "2026x", "-2026", ["abc"]]) expect(isValidSeasonParam(raw as string | string[] | undefined)).toBe(false);
  });
});
