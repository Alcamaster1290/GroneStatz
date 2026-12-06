import { MOMENTUM_WIDTH } from "./matchView";
import {
  labelMode,
  lineupChangeText,
  lineupDiff,
  minuteLabel,
  PLOT_LEFT_PCT,
  PLOT_WIDTH_PCT,
  reasonText,
  relativeText,
  stretchBox,
  STRETCH_TIE,
  stretchSides,
  stretchTone,
  toneMark,
} from "./matchStretches";
import type { MatchStretch, MatchStretches, StretchPlayer } from "./matchStretchesTypes";

const p = (player_id: number, short_name: string | null, name = `Nombre ${player_id}`): StretchPlayer => ({ player_id, name, short_name });

function stretch(partial: Partial<MatchStretch>): MatchStretch {
  return { stretch: 0, start: 0, end: 91, duration: 91, xi_size: 11, exact: true, team_momentum: 0, relative: 0, valid: true, reason: null, lineup: [], ...partial };
}

describe("geometría compartida con el impulso", () => {
  it("el área útil empieza a 30 unidades de 740 y mide MOMENTUM_WIDTH, como el viewBox de MomentumChart y StintsTimeline", () => {
    expect(PLOT_LEFT_PCT).toBeCloseTo((30 / (MOMENTUM_WIDTH + 40)) * 100, 10);
    expect(PLOT_WIDTH_PCT).toBeCloseTo((MOMENTUM_WIDTH / (MOMENTUM_WIDTH + 40)) * 100, 10);
  });
});

describe("stretchBox", () => {
  it("da izquierda y ancho en % del eje 0-91", () => {
    const box = stretchBox(0, 45.5, 91)!;
    expect(box.left).toBe(0);
    expect(box.width).toBeCloseTo(50, 10);
  });
  it("acota al eje: nada antes de 0 ni después de xMax", () => {
    const box = stretchBox(-5, 120, 91)!;
    expect(box.left).toBe(0);
    expect(box.width).toBeCloseTo(100, 10);
  });
  it("usa el xMax del impulso si es mayor que 91", () => {
    expect(stretchBox(0, 91, 182)!.width).toBeCloseTo(50, 10);
  });
  it("ignora tramos de duración 0 o negativa", () => {
    expect(stretchBox(30, 30, 91)).toBeNull();
    expect(stretchBox(40, 30, 91)).toBeNull();
    expect(stretchBox(95, 100, 91)).toBeNull();
  });
});

describe("relativeText", () => {
  it("lleva signo y coma decimal", () => {
    expect(relativeText(9.1134630053)).toBe("+9,1");
    expect(relativeText(-26.0597826087)).toBe("-26,1");
  });
  it("el cero no lleva signo, tampoco el que sale de redondear", () => {
    expect(relativeText(0)).toBe("0,0");
    expect(relativeText(-0.04)).toBe("0,0");
    expect(relativeText(0.04)).toBe("0,0");
  });
  it("sin dato, un guion", () => {
    expect(relativeText(null)).toBe("—");
  });
});

describe("stretchTone", () => {
  it(`por debajo de ${STRETCH_TIE} puntos en valor absoluto no hay diferencia clara`, () => {
    expect(stretchTone(2.9)).toBe("igual");
    expect(stretchTone(-2.9)).toBe("igual");
    expect(stretchTone(0)).toBe("igual");
  });
  it("desde el umbral, más o menos impulso que en el resto del partido", () => {
    expect(stretchTone(STRETCH_TIE)).toBe("mas");
    expect(stretchTone(9.1)).toBe("mas");
    expect(stretchTone(-STRETCH_TIE)).toBe("menos");
    expect(stretchTone(-17.2)).toBe("menos");
  });
  it("sin dato", () => {
    expect(stretchTone(null)).toBe("sin_dato");
  });
  it("cada tono tiene una marca de texto, no solo color", () => {
    expect(toneMark("mas")).toBe("▲");
    expect(toneMark("menos")).toBe("▼");
    expect(toneMark("igual")).toBe("=");
    expect(toneMark("sin_dato")).toBe("·");
  });
});

describe("reasonText", () => {
  it("traduce cada razón a español legible", () => {
    expect(reasonText("duracion")).toBe("descartado: tramo corto");
    expect(reasonText("expulsion")).toBe("descartado: hubo expulsión");
    expect(reasonText("gol_reciente")).toBe("descartado: gol reciente");
    expect(reasonText("minutos_no_exactos")).toBe("descartado: minutos no exactos");
    expect(reasonText("xi_incompleto")).toBe("descartado: once incompleto");
    expect(reasonText("sin_impulso")).toBe("descartado: sin datos de impulso");
  });
  it("una razón desconocida no se pierde, y sin razón no hay texto", () => {
    expect(reasonText("otra_cosa")).toBe("descartado");
    expect(reasonText(null)).toBeNull();
  });
});

describe("labelMode", () => {
  it("un tramo ancho lleva el valor, uno mediano solo la marca y uno corto nada", () => {
    expect(labelMode(20)).toBe("valor");
    expect(labelMode(12)).toBe("valor");
    expect(labelMode(6)).toBe("marca");
    expect(labelMode(2)).toBe("nada");
  });
});

describe("minuteLabel", () => {
  it("muestra los descuentos y el final", () => {
    expect(minuteLabel(0)).toBe("0'");
    expect(minuteLabel(57)).toBe("57'");
    expect(minuteLabel(45.5)).toBe("45+'");
    expect(minuteLabel(90.5)).toBe("90+'");
    expect(minuteLabel(91)).toBe("final");
  });
});

describe("lineupDiff y lineupChangeText", () => {
  const xi = [p(1, "A. Uno"), p(2, "B. Dos"), p(3, "C. Tres")];
  it("un cambio: entra uno y sale otro", () => {
    const next = [p(1, "A. Uno"), p(4, "D. Cuatro"), p(3, "C. Tres")];
    const diff = lineupDiff(xi, next);
    expect(diff.in.map((x) => x.player_id)).toEqual([4]);
    expect(diff.out.map((x) => x.player_id)).toEqual([2]);
    expect(lineupChangeText(xi, next)).toBe("Entra D. Cuatro, sale B. Dos");
  });
  it("una expulsión: solo sale", () => {
    expect(lineupChangeText(xi, [p(1, "A. Uno"), p(3, "C. Tres")])).toBe("Sale B. Dos");
  });
  it("varios a la vez, en plural", () => {
    expect(lineupChangeText(xi, [p(1, "A. Uno"), p(4, "D. Cuatro"), p(5, null, "Eva Cinco")])).toBe("Entran D. Cuatro y Eva Cinco, salen B. Dos y C. Tres");
  });
  it("sin cambio en este equipo (el corte lo puso el rival)", () => {
    expect(lineupChangeText(xi, [...xi].reverse())).toBe("Sin cambios en este equipo");
  });
  it("el primer tramo es el once inicial", () => {
    expect(lineupChangeText(null, xi)).toBe("Once inicial");
  });
});

describe("stretchSides", () => {
  const data: MatchStretches = {
    available: true,
    sides: [
      {
        team: null,
        side: "away",
        valid_minutes: 57,
        stretches: [
          stretch({ stretch: 1, start: 57, end: 91, duration: 34, relative: -17.2, valid: false, reason: "expulsion", lineup: [p(1, "A"), p(3, "C")] }),
          stretch({ stretch: 0, start: 0, end: 57, duration: 57, relative: 9.1, lineup: [p(1, "A"), p(2, "B")] }),
          stretch({ stretch: 2, start: 91, end: 91, duration: 0 }),
        ],
      },
      { team: null, side: "home", valid_minutes: 0, stretches: [stretch({ relative: null, valid: false, reason: "sin_impulso" })] },
    ],
  };
  const sides = stretchSides(data, 91);

  it("pone primero al local y ordena los tramos por inicio, sin los de duración 0", () => {
    expect(sides.map((s) => s.side)).toEqual(["home", "away"]);
    expect(sides[1].segments.map((s) => s.start)).toEqual([0, 57]);
  });
  it("los tramos quedan pegados, sin huecos, y suman todo el eje", () => {
    const [first, second] = sides[1].segments;
    expect(second.left).toBeCloseTo(first.left + first.width, 10);
    expect(first.width + second.width).toBeCloseTo(100, 10);
  });
  it("cada tramo trae texto, tono, razón y el cambio frente al anterior", () => {
    const [first, second] = sides[1].segments;
    expect(first).toMatchObject({ text: "+9,1", tone: "mas", reason: null, change: "Once inicial" });
    expect(second).toMatchObject({ text: "-17,2", tone: "menos", reason: "descartado: hubo expulsión", change: "Entra C, sale B" });
  });
  it("sabe si un equipo no tiene ningún tramo comparable", () => {
    expect(sides[0].anyValid).toBe(false);
    expect(sides[1].anyValid).toBe(true);
  });
  it("un tramo único (sin cambios) ocupa todo el eje y es el once inicial; relativo nulo da guion y tono sin dato", () => {
    expect(sides[0].segments).toHaveLength(1);
    expect(sides[0].segments[0]).toMatchObject({ left: 0, width: 100, text: "—", tone: "sin_dato", change: "Once inicial" });
  });
  it("sin datos disponibles no hay bandas", () => {
    expect(stretchSides({ available: false, sides: data.sides }, 91)).toEqual([]);
  });
});
