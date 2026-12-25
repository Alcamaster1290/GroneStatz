import { rankBand, rankText } from "./rankings";

describe("rankText", () => {
  it("escribe «7 de 67»", () => {
    expect(rankText(7, 67)).toBe("7 de 67");
  });
  it("sin puesto o sin grupo, un guion", () => {
    expect(rankText(null, 67)).toBe("—");
    expect(rankText(7, null)).toBe("—");
    expect(rankText(0, 10)).toBe("—");
    expect(rankText(11, 10)).toBe("—"); // un puesto mayor que el grupo es un dato roto
  });
});

describe("rankBand", () => {
  it("reparte el grupo en tercios: arriba, medio y abajo", () => {
    expect(rankBand(1, 66)).toBe("top");
    expect(rankBand(22, 66)).toBe("top");
    expect(rankBand(23, 66)).toBe("mid");
    expect(rankBand(44, 66)).toBe("mid");
    expect(rankBand(45, 66)).toBe("low");
    expect(rankBand(66, 66)).toBe("low");
  });
  it("con la imagen de referencia (67 jugadores): 7 y 15 arriba, 25 y 44 en medio, 46 y 65 abajo", () => {
    expect([7, 13, 15].map((rank) => rankBand(rank, 67))).toEqual(["top", "top", "top"]);
    expect([25, 28, 44].map((rank) => rankBand(rank, 67))).toEqual(["mid", "mid", "mid"]);
    expect([46, 47, 59, 62, 65].map((rank) => rankBand(rank, 67))).toEqual(["low", "low", "low", "low", "low"]);
  });
  it("sin dato válido, null", () => {
    expect(rankBand(null, 10)).toBeNull();
    expect(rankBand(3, 0)).toBeNull();
  });
});
