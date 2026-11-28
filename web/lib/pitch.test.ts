import { HALF, OPTA, averagePositionToPitch, heatCell, shotToHalfPitch } from "./pitch";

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
