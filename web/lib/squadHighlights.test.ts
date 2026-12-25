import { extremes } from "./squadHighlights";

describe("extremes", () => {
  it("marca al mejor y al peor cuando cada uno es de pocos", () => {
    expect(extremes([5, 3, 9, 1], "high")).toEqual({ best: [2], worst: [3] });
  });

  it("en una columna donde menos es mejor (tarjetas) se invierte", () => {
    expect(extremes([4, 0, 1, 2], "low")).toEqual({ best: [1], worst: [0] });
  });

  it("si el extremo lo comparten más de dos jugadores no se marca (diez con 0 goles no son «el peor»)", () => {
    const goals = [7, 0, 0, 0, 0, 0, 2];
    expect(extremes(goals, "high")).toEqual({ best: [0], worst: [] });
    expect(extremes([0, 0, 0, 0, 1], "low")).toEqual({ best: [], worst: [4] });
  });

  it("con dos empatados en el extremo se marcan los dos", () => {
    expect(extremes([9, 9, 4, 1], "high")).toEqual({ best: [0, 1], worst: [3] });
  });

  it("si todos tienen lo mismo no hay mejor ni peor, y los datos que faltan no cuentan", () => {
    expect(extremes([2, 2, 2], "high")).toEqual({ best: [], worst: [] });
    expect(extremes([null, 5, null, 1], "high")).toEqual({ best: [1], worst: [3] });
    expect(extremes([null, null], "high")).toEqual({ best: [], worst: [] });
  });
});
