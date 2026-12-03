import { HALF, LANES, OPTA, THIRDS, aheadOfRoleNote, averagePositionToPitch, behindDefenseNote, bandRange, convexHull, heatCell, heatColor, penaltyArc, shotToHalfPitch, zoneOf, zoneShares } from "./pitch";

describe("shotToHalfPitch", () => {
  it("pone el punto de penal en el centro del ancho y a 11,5 de la línea de gol", () => {
    const { cx, cy } = shotToHalfPitch(OPTA.spot, 50, 340, 262.5);
    expect(cx).toBeCloseTo(170);
    expect(cy).toBeCloseTo((11.5 / HALF) * 262.5);
  });
  it("un tiro pegado a la línea de gol queda arriba y uno lejano abajo", () => {
    expect(shotToHalfPitch(1, 50, 100, 100).cy).toBeLessThan(shotToHalfPitch(40, 50, 100, 100).cy);
  });
  it("no se sale del área dibujada", () => {
    const { cx, cy } = shotToHalfPitch(80, 120, 100, 100);
    expect(cx).toBeLessThanOrEqual(100);
    expect(cy).toBeLessThanOrEqual(100);
  });
});

describe("heatCell", () => {
  it("la columna 0 es el arco propio y la última el arco rival, de izquierda a derecha", () => {
    const first = heatCell(0, 0, 20, 20, 400, 200);
    const last = heatCell(19, 0, 20, 20, 400, 200);
    expect(first.x).toBe(0);
    expect(last.x + last.width).toBeCloseTo(400);
    expect(first.width).toBeCloseTo(20);
    expect(first.height).toBeCloseTo(10);
  });
  it("la fila 0 (y = 0 en Opta) queda abajo y la última arriba", () => {
    const bottom = heatCell(0, 0, 20, 20, 400, 200);
    const top = heatCell(0, 19, 20, 20, 400, 200);
    expect(bottom.y + bottom.height).toBeCloseTo(200);
    expect(top.y).toBe(0);
  });
});

/** Lo que dibuja Streamlit: `VerticalPitch(pitch_type="opta")` pone `x` hacia arriba y `y` hacia la izquierda (xlim = (104, −4)), y refleja a la visita con 100 − x y 100 − y. */
function streamlitVertical(side: "home" | "away", x: number, y: number): { right: number; up: number } {
  const [px, py] = side === "home" ? [x, y] : [100 - x, 100 - y];
  return { right: 100 - py, up: px };
}

describe("averagePositionToPitch", () => {
  const W = 525;
  const H = 340;

  it("es el dibujo vertical de Streamlit girado un cuarto de vuelta hacia la derecha, sin espejo", () => {
    for (const side of ["home", "away"] as const) {
      for (const [x, y] of [[9, 45], [26, 66], [58, 20], [66, 90], [50, 50]]) {
        const { right, up } = streamlitVertical(side, x, y);
        // giro horario de 90°: lo que iba hacia arriba va hacia la derecha y lo que iba a la derecha va hacia abajo
        const expected = { cx: (up / 100) * W, cy: (right / 100) * H };
        const got = averagePositionToPitch(side, x, y, W, H);
        expect(got.cx).toBeCloseTo(expected.cx);
        expect(got.cy).toBeCloseTo(expected.cy);
      }
    }
  });
  it("el local ataca hacia la derecha: su arquero queda junto al arco izquierdo y su delantero cerca del derecho", () => {
    expect(averagePositionToPitch("home", 9, 50, W, H).cx).toBeLessThan(averagePositionToPitch("home", 66, 50, W, H).cx);
    expect(averagePositionToPitch("home", 9, 50, W, H).cx).toBeLessThan(W / 4);
  });
  it("la visita ataca hacia la izquierda: su arquero queda junto al arco derecho", () => {
    expect(averagePositionToPitch("away", 9, 50, W, H).cx).toBeGreaterThan((3 * W) / 4);
    expect(averagePositionToPitch("away", 66, 50, W, H).cx).toBeLessThan(averagePositionToPitch("away", 9, 50, W, H).cx);
  });
  it("y = 0 queda abajo para el local; la visita, reflejada, lo deja arriba", () => {
    expect(averagePositionToPitch("home", 50, 0, W, H).cy).toBeCloseTo(H);
    expect(averagePositionToPitch("away", 50, 0, W, H).cy).toBeCloseTo(0);
  });
});

describe("penaltyArc", () => {
  it("la medialuna nace en el borde del área y se abre hacia el centro; la del otro arco es su espejo", () => {
    const left = penaltyArc("left", 525, 340);
    const right = penaltyArc("right", 525, 340);
    const edge = (OPTA.box.depth / 100) * 525;
    expect(left.startsWith(`M ${edge.toFixed(2).replace(/\.?0+$/, "")} `)).toBe(true);
    expect(left).toMatch(/A 45\.75 45\.75 0 0 1 /);
    expect(right).toMatch(/A 45\.75 45\.75 0 0 0 /);
    const [, leftX, leftTop] = left.match(/^M ([\d.]+) ([\d.]+)/) ?? [];
    const [, rightX, rightTop] = right.match(/^M ([\d.]+) ([\d.]+)/) ?? [];
    expect(Number(leftX) + Number(rightX)).toBeCloseTo(525);
    expect(leftTop).toBe(rightTop);
  });
});

describe("convexHull", () => {
  it("deja fuera los puntos interiores", () => {
    const hull = convexHull([
      { x: 0, y: 0 },
      { x: 10, y: 0 },
      { x: 10, y: 10 },
      { x: 0, y: 10 },
      { x: 5, y: 5 },
    ]);
    expect(hull).toHaveLength(4);
    expect(hull.some((point) => point.x === 5 && point.y === 5)).toBe(false);
  });

  it("con menos de tres puntos devuelve los que hay", () => {
    expect(convexHull([{ x: 1, y: 1 }])).toHaveLength(1);
    expect(convexHull([])).toEqual([]);
  });

  it("puntos en línea recta no forman polígono con área", () => {
    expect(convexHull([{ x: 0, y: 0 }, { x: 1, y: 1 }, { x: 2, y: 2 }]).length).toBeLessThan(3);
  });
});

describe("heatColor", () => {
  it("sin toques es transparente y con el máximo es rojo casi opaco", () => {
    expect(heatColor(0).alpha).toBe(0);
    expect(heatColor(1)).toEqual({ color: "rgb(229, 56, 59)", alpha: 0.95 });
  });

  it("la opacidad nunca baja al subir la intensidad y los valores fuera de rango se recortan", () => {
    const alphas = [0, 0.1, 0.25, 0.4, 0.5, 0.7, 0.9, 1].map((t) => heatColor(t).alpha);
    expect([...alphas].sort((a, b) => a - b)).toEqual(alphas);
    expect(heatColor(-3)).toEqual(heatColor(0));
    expect(heatColor(5)).toEqual(heatColor(1));
  });
});

describe("zoneOf y zoneShares", () => {
  it("reparte la cuadrícula en tres tercios (de defensa a ataque) y tres carriles (de derecha a izquierda)", () => {
    expect(zoneOf(0, 0, 20, 14)).toEqual({ third: 0, lane: 0 });
    expect(zoneOf(19, 13, 20, 14)).toEqual({ third: 2, lane: 2 });
    expect(zoneOf(10, 7, 20, 14)).toEqual({ third: 1, lane: 1 });
    expect(THIRDS).toHaveLength(3);
    expect(LANES[0]).toBe("Carril derecho");
  });

  it("las partes suman 1 y sin toques quedan en cero", () => {
    const shares = zoneShares([{ ix: 0, iy: 0, n: 3 }, { ix: 19, iy: 13, n: 1 }], 20, 14);
    expect(shares.thirds).toEqual([0.75, 0, 0.25]);
    expect(shares.lanes).toEqual([0.75, 0, 0.25]);
    expect(zoneShares([], 20, 14).thirds).toEqual([0, 0, 0]);
  });
});

describe("bandRange", () => {
  it("las tres franjas cubren toda la cuadrícula, parejas en los extremos y sin huecos", () => {
    expect([0, 1, 2].map((band) => bandRange(band, 20))).toEqual([{ start: 0, end: 7 }, { start: 7, end: 13 }, { start: 13, end: 20 }]);
    expect([0, 1, 2].map((band) => bandRange(band, 14))).toEqual([{ start: 0, end: 5 }, { start: 5, end: 9 }, { start: 9, end: 14 }]);
  });

  it("coincide con la franja que zoneOf asigna a cada celda", () => {
    for (let ix = 0; ix < 20; ix += 1) {
      const { start, end } = bandRange(zoneOf(ix, 0, 20, 14).third, 20);
      expect(ix >= start && ix < end).toBe(true);
    }
  });
});

describe("aheadOfRoleNote", () => {
  it("explica al defensa que fue el punto más adelantado de su equipo", () => {
    expect(aheadOfRoleNote({ position: "D", ahead_of_role: true })).toBe("Defensa declarado que fue el punto más adelantado de su equipo: jugó de atacante como mínimo");
  });
  it("no dice nada de quien no está marcado", () => {
    expect(aheadOfRoleNote({ position: "D", ahead_of_role: false })).toBeNull();
    expect(aheadOfRoleNote({ position: "F", ahead_of_role: false })).toBeNull();
  });
});

describe("behindDefenseNote", () => {
  it("explica al delantero declarado que jugó por detrás de su línea de defensas sin afirmar un rol", () => {
    expect(behindDefenseNote({ behind_defense: true })).toBe("Delantero declarado que jugó por detrás de su línea de defensas: falso 9, mediocentro ofensivo o posición declarada dudosa");
  });
  it("no dice nada de quien no está marcado", () => {
    expect(behindDefenseNote({ behind_defense: false })).toBeNull();
  });
});
