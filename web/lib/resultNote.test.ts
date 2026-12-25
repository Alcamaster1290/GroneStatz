import { RESULT_NOTE_LABEL, resultNoteLine } from "./resultNote";

describe("resultNoteLine", () => {
  it("el rótulo es «Motivo» en todos los casos: el aviso de arriba ya dice si es anulado o de oficio y no se repite", () => {
    expect(RESULT_NOTE_LABEL).toBe("Motivo");
    expect(resultNoteLine("Se retiró. Fuente: Wikipedia.")?.label).toBe("Motivo");
    expect(resultNoteLine("Anulado por la FPF. Fuente: ESPN.")?.label).toBe("Motivo");
  });
  it("sin nota no hay línea: la página queda igual (también con una API anterior que no la trae)", () => {
    expect(resultNoteLine(null)).toBeNull();
    expect(resultNoteLine(undefined)).toBeNull();
    expect(resultNoteLine("   ")).toBeNull();
  });
  it("con nota trae el texto sin espacios sobrantes", () => {
    expect(resultNoteLine("  Se retiró. Fuente: Wikipedia.  ")).toEqual({ label: "Motivo", text: "Se retiró. Fuente: Wikipedia." });
  });
});
