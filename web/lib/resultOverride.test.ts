import { FIELD_CAPTION, OFFICIAL_LABEL, overrideNotice, overrideNoticeFor, overrideView } from "./resultOverride";

const OVERRIDE = { field: { home: 1, away: 1 }, official: { home: 0, away: 3 } };

describe("overrideView", () => {
  it("pone el resultado oficial primero y el de cancha aparte, con el rótulo y la frase fijos", () => {
    expect(overrideView(OVERRIDE)).toEqual({
      label: OFFICIAL_LABEL,
      official: "0 – 3",
      field: "1 – 1",
      caption: FIELD_CAPTION,
      spokenOfficial: "0 a 3",
      spokenField: "Resultado en cancha 1 a 1, anulado",
    });
    expect(OFFICIAL_LABEL).toBe("Resultado oficial");
    expect(FIELD_CAPTION).toBe("en cancha, anulado");
  });

  it("respeta el orden local–visitante de cada marcador (el de cancha puede tener otro ganador)", () => {
    expect(overrideView({ field: { home: 2, away: 0 }, official: { home: 0, away: 3 } })).toMatchObject({ official: "0 – 3", field: "2 – 0" });
    expect(overrideView({ field: { home: 3, away: 2 }, official: { home: 3, away: 0 } })).toMatchObject({ official: "3 – 0", field: "3 – 2" });
  });

  it("acepta el 0 en cualquier lado (0 no es «sin dato»)", () => {
    expect(overrideView({ field: { home: 0, away: 0 }, official: { home: 0, away: 3 } })).toMatchObject({ field: "0 – 0", official: "0 – 3" });
  });

  it.each([
    ["sin override", null],
    ["ausente (una API anterior)", undefined],
  ])("%s no cambia la página", (_name, value) => {
    expect(overrideView(value)).toBeNull();
  });

  it.each([
    ["el de cancha y el oficial son iguales: no hay nada que tachar", { field: { home: 1, away: 0 }, official: { home: 1, away: 0 } }],
    ["un marcador con decimales", { field: { home: 1.5, away: 0 }, official: { home: 0, away: 3 } }],
    ["un marcador negativo", { field: { home: -1, away: 0 }, official: { home: 0, away: 3 } }],
    ["un marcador nulo", { field: { home: null, away: 0 }, official: { home: 0, away: 3 } }],
    ["falta el oficial", { field: { home: 1, away: 1 } }],
    ["falta el de cancha", { official: { home: 0, away: 3 } }],
    ["un texto en vez de un número", { field: { home: "1", away: 1 }, official: { home: 0, away: 3 } }],
  ])("lo malformado se ignora, no se pinta a medias: %s", (_name, value) => {
    expect(overrideView(value as never)).toBeNull();
  });
});

describe("overrideNotice", () => {
  it("explica el cambio y dice que el resto de la hoja es del partido jugado, cuando hay hoja", () => {
    const text = overrideNotice(true);
    expect(text).toContain("resolución");
    expect(text).toContain("anulado");
    expect(text).toContain("partido que se jugó");
  });

  it("sin hoja no habla de goles ni alineaciones", () => {
    const text = overrideNotice(false);
    expect(text).toContain("anulado");
    expect(text).not.toMatch(/goles|alineaciones|tarjetas/);
  });
});

describe("overrideNoticeFor", () => {
  const view = overrideView(OVERRIDE);

  it("un partido jugado y cambiado en mesa lleva el aviso, con o sin hoja", () => {
    expect(overrideNoticeFor(view, false, true)).toBe(overrideNotice(true));
    expect(overrideNoticeFor(view, false, false)).toBe(overrideNotice(false));
  });

  it("un walkover no repite el aviso: ya tiene el suyo", () => {
    expect(overrideNoticeFor(view, true, true)).toBeNull();
    expect(overrideNoticeFor(view, true, false)).toBeNull();
  });

  it("sin resultado oficial no hay aviso", () => {
    expect(overrideNoticeFor(null, false, true)).toBeNull();
    expect(overrideNoticeFor(null, true, true)).toBeNull();
  });
});
