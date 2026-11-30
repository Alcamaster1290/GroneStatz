import { SPOTS, SPOT_ORDER, positionsSentence, spotRadius } from "./positions";

describe("SPOTS", () => {
  it("el lateral derecho queda a la derecha del dibujo y el izquierdo a la izquierda, con el ataque hacia arriba", () => {
    expect(SPOTS.LD.fx).toBeGreaterThan(0.5);
    expect(SPOTS.LI.fx).toBeLessThan(0.5);
    expect(SPOTS.ED.fx).toBeGreaterThan(0.5);
    expect(SPOTS.EI.fx).toBeLessThan(0.5);
    expect(SPOTS.MD.fx).toBeGreaterThan(0.5);
    expect(SPOTS.MI.fx).toBeLessThan(0.5);
  });
  it("de arriba (ataque) a abajo (arco propio): delantero, mediocentros, defensas y portero", () => {
    expect(SPOTS.DC.fy).toBeLessThan(SPOTS.MCO.fy);
    expect(SPOTS.MCO.fy).toBeLessThan(SPOTS.MC.fy);
    expect(SPOTS.MC.fy).toBeLessThan(SPOTS.MCD.fy);
    expect(SPOTS.MCD.fy).toBeLessThan(SPOTS.DFC.fy);
    expect(SPOTS.DFC.fy).toBeLessThan(SPOTS.POR.fy);
  });
  it("las doce posiciones tienen lugar y orden de dibujo", () => {
    expect(Object.keys(SPOTS).sort()).toEqual([...SPOT_ORDER].sort());
    expect(SPOT_ORDER).toHaveLength(12);
  });
  it("dos puntos grandes de posiciones vecinas no se tapan entre sí", () => {
    const keys = Object.keys(SPOTS);
    for (const a of keys) {
      for (const b of keys) {
        if (a >= b) continue;
        const dx = (SPOTS[a].fx - SPOTS[b].fx) * 136;
        const dy = (SPOTS[a].fy - SPOTS[b].fy) * 210;
        expect(Math.hypot(dx, dy)).toBeGreaterThan(spotRadius(0.3) * 2); // con 30 % de los partidos cada uno
      }
    }
  });
});

describe("spotRadius", () => {
  it("crece con la parte de los partidos y queda entre 8 y 15", () => {
    expect(spotRadius(0)).toBe(8);
    expect(spotRadius(1)).toBe(15);
    expect(spotRadius(0.25)).toBeLessThan(spotRadius(0.5));
    expect(spotRadius(5)).toBe(15);
    expect(spotRadius(-1)).toBe(8);
  });
});

describe("positionsSentence", () => {
  it("lo más usado primero, con el nombre completo solo en el primero", () => {
    expect(positionsSentence([{ code: "DFC", matches: 30 }, { code: "LI", matches: 20 }])).toBe("30 partidos como DFC · 20 como LI");
  });
  it("singular y tope de posiciones", () => {
    expect(positionsSentence([{ code: "DC", matches: 1 }])).toBe("1 partido como DC");
    expect(positionsSentence([{ code: "A", matches: 4 }, { code: "B", matches: 3 }, { code: "C", matches: 2 }, { code: "D", matches: 1 }])).toBe("4 partidos como A · 3 como B · 2 como C");
    expect(positionsSentence([])).toBe("");
  });
});
