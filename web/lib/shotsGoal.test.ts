import { GOAL, GOAL_VIEW, countGoalMouth, goalMouthNote, goalPlacementLabel, goalPoint, goalZoneLabel, isInsideGoal } from "./shotsGoal";

describe("escala de la portería", () => {
  it("el arco mide 7,32 m × 2,44 m y la ventana lo contiene", () => {
    expect(GOAL.widthM).toBeCloseTo(7.32);
    expect(GOAL.heightM).toBeCloseTo(2.44);
    expect(GOAL_VIEW.halfWidthM).toBeGreaterThan(GOAL.widthM / 2);
    expect(GOAL_VIEW.heightM).toBeGreaterThan(GOAL.heightM);
  });
});

describe("goalPoint", () => {
  it("y = 50 cae en el centro y z = 0 en el piso", () => {
    expect(goalPoint(50, 0)).toMatchObject({ h: 0, v: 0, inside: true });
  });
  it("los postes están a ±3,66 m y el travesaño a 2,44 m", () => {
    expect(goalPoint(54.6, 35.5)).toMatchObject({ inside: true });
    expect(goalPoint(54.6, 35.5)!.v).toBeCloseTo(2.44);
    expect(Math.abs(goalPoint(54.6, 10)!.h)).toBeCloseTo(3.66);
    expect(Math.abs(goalPoint(45.4, 10)!.h)).toBeCloseTo(3.66);
  });
  it("vista de frente, la y mayor queda a la izquierda (h negativa) y la menor a la derecha", () => {
    expect(goalPoint(54, 10)!.h).toBeLessThan(0);
    expect(goalPoint(46, 10)!.h).toBeGreaterThan(0);
  });
  it("un tiro pegado al palo por fuera se dibuja pero no cuenta como dentro", () => {
    expect(goalPoint(55.7, 20)).toMatchObject({ inside: false });
    expect(goalPoint(50, 41.8)).toMatchObject({ inside: false });
  });
  it("nulos, NaN y valores fuera de la ventana no se dibujan", () => {
    expect(goalPoint(null, 10)).toBeNull();
    expect(goalPoint(50, undefined)).toBeNull();
    expect(goalPoint(Number.NaN, 10)).toBeNull();
    expect(goalPoint(100, 10)).toBeNull();
    expect(goalPoint(50, 100)).toBeNull();
    expect(goalPoint(50, -3)).toBeNull();
  });
});

describe("isInsideGoal", () => {
  it("incluye los bordes y excluye lo de afuera", () => {
    expect(isInsideGoal(45.4, 0)).toBe(true);
    expect(isInsideGoal(54.6, 35.5)).toBe(true);
    expect(isInsideGoal(54.7, 10)).toBe(false);
    expect(isInsideGoal(50, 35.6)).toBe(false);
  });
});

describe("goalPlacementLabel", () => {
  it("dentro del arco: alto/bajo y tercio, desde la vista de frente", () => {
    expect(goalPlacementLabel(54, 5)).toBe("Abajo a la izquierda");
    expect(goalPlacementLabel(46, 30)).toBe("Arriba a la derecha");
    expect(goalPlacementLabel(50, 5)).toBe("Abajo al centro");
  });
  it("fuera del arco dice por dónde se fue", () => {
    expect(goalPlacementLabel(58, 10)).toBe("Desviado por la izquierda");
    expect(goalPlacementLabel(42, 10)).toBe("Desviado por la derecha");
    expect(goalPlacementLabel(50, 40)).toBe("Por encima del travesaño");
    expect(goalPlacementLabel(58, 40)).toBe("Por encima y por la izquierda");
  });
  it("un palo manda sobre la geometría", () => {
    expect(goalPlacementLabel(55.2, 20, "post")).toBe("Palo o travesaño");
  });
  it("sin coordenadas usa la zona de texto, o nada", () => {
    expect(goalPlacementLabel(null, null, "save", "high-left")).toBe("Arriba a la izquierda");
    expect(goalPlacementLabel(null, null, "save", null)).toBeNull();
    expect(goalPlacementLabel(null, null, "block", "blocked")).toBe("Bloqueado");
  });
});

describe("goalZoneLabel", () => {
  it("traduce las zonas conocidas y deja pasar las raras sin inventar", () => {
    expect(goalZoneLabel("low-centre")).toBe("Abajo al centro");
    expect(goalZoneLabel("close-high")).toBe("Rozando el travesaño");
    expect(goalZoneLabel("raro")).toBe("raro");
    expect(goalZoneLabel(null)).toBeNull();
  });
});

describe("countGoalMouth y goalMouthNote", () => {
  const shots = [
    { shot_type: "goal", goal_mouth_y: 52, goal_mouth_z: 5 }, // dibujado
    { shot_type: "miss", goal_mouth_y: 58, goal_mouth_z: 10 }, // dibujado, fuera del arco
    { shot_type: "miss", goal_mouth_y: 80, goal_mouth_z: 10 }, // coordenada fuera de la ventana
    { shot_type: "block", goal_mouth_y: null, goal_mouth_z: null, goal_mouth_zone: "blocked" },
    { shot_type: "block" },
    { shot_type: "save" }, // sin dato
    { shot_type: "save", goal_mouth_y: null, goal_mouth_z: 4 }, // dato a medias
  ];
  it("separa dibujados, bloqueados, sin dato y lejos del arco", () => {
    expect(countGoalMouth(shots)).toEqual({ total: 7, drawn: 2, blocked: 2, noData: 2, outOfView: 1 });
  });
  it("la nota cuenta los tiros sin ubicación y menciona los lejanos", () => {
    expect(goalMouthNote(countGoalMouth(shots))).toBe("4 tiros sin ubicación en la portería: bloqueados o sin dato. 1 tiro pasó lejos del arco, fuera del recuadro.");
  });
  it("singular, plural y sin nada que decir", () => {
    expect(goalMouthNote({ total: 3, drawn: 2, blocked: 1, noData: 0, outOfView: 0 })).toBe("1 tiro sin ubicación en la portería: bloqueado o sin dato.");
    expect(goalMouthNote({ total: 2, drawn: 2, blocked: 0, noData: 0, outOfView: 0 })).toBeNull();
    expect(goalMouthNote({ total: 0, drawn: 0, blocked: 0, noData: 0, outOfView: 0 })).toBeNull();
  });
  it("sin ningún dibujado, la nota lo dice claro", () => {
    expect(goalMouthNote({ total: 2, drawn: 0, blocked: 0, noData: 2, outOfView: 0 })).toBe("2 tiros sin ubicación en la portería: bloqueados o sin dato.");
  });
});
