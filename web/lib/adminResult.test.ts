import { ADMIN_FOOTNOTE, ADMIN_SPOKEN, ADMIN_SUMMARY_HINT, adminMarkTitle, hasAdminResult, labelWithAdmin, officialOutcome } from "./adminResult";
import type { ResultOverride } from "./resultOverride";

const CHANGED: ResultOverride = { field: { home: 1, away: 1 }, official: { home: 0, away: 3 } };
const SAME: ResultOverride = { field: { home: 2, away: 0 }, official: { home: 2, away: 0 } };
const MALFORMED = { field: { home: 1 }, official: { home: 0, away: 3 } } as unknown as ResultOverride;

describe("ADMIN_FOOTNOTE", () => {
  it("es el pie exacto que explica el asterisco", () => {
    expect(ADMIN_FOOTNOTE).toBe("(*) El resultado cambió administrativamente: aquí se muestra el que se jugó; en la tabla cuenta el oficial.");
  });
});

describe("hasAdminResult", () => {
  it("es verdadero si alguna fila tiene un resultado cambiado, aunque las demás no", () => {
    expect(hasAdminResult([{ result_override: null }, { result_override: CHANGED }, {}])).toBe(true);
    expect(hasAdminResult([{ result_override: CHANGED }])).toBe(true);
  });

  it("es falso sin filas, con una API anterior (sin el campo) o con todas en null", () => {
    expect(hasAdminResult([])).toBe(false);
    expect(hasAdminResult([{}, {}])).toBe(false);
    expect(hasAdminResult([{ result_override: null }, { result_override: undefined }])).toBe(false);
  });

  it("no cuenta un cambio malformado ni uno con los dos marcadores iguales: no hay nada que marcar", () => {
    expect(hasAdminResult([{ result_override: MALFORMED }])).toBe(false);
    expect(hasAdminResult([{ result_override: SAME }])).toBe(false);
    expect(hasAdminResult([{ result_override: SAME }, { result_override: MALFORMED }, { result_override: CHANGED }])).toBe(true);
  });
});

describe("adminMarkTitle", () => {
  it("dice el marcador oficial, local primero, con el rótulo", () => {
    expect(adminMarkTitle(CHANGED)).toBe("Resultado oficial 0 – 3");
  });

  it("en la fila de un club que jugó de visita lo da en el orden de esa fila (club primero): el marcador visible y el del tooltip no se contradicen", () => {
    expect(adminMarkTitle(CHANGED, "home")).toBe("Resultado oficial 0 – 3");
    expect(adminMarkTitle(CHANGED, "away")).toBe("Resultado oficial 3 – 0");
    expect(adminMarkTitle({ field: { home: 2, away: 0 }, official: { home: 0, away: 3 } }, "away")).toBe("Resultado oficial 3 – 0");
  });

  it("es null si no hay cambio válido", () => {
    expect(adminMarkTitle(null)).toBeNull();
    expect(adminMarkTitle(CHANGED, "away")).not.toBeNull();
    expect(adminMarkTitle(SAME, "away")).toBeNull();
    expect(adminMarkTitle(undefined)).toBeNull();
    expect(adminMarkTitle(SAME)).toBeNull();
    expect(adminMarkTitle(MALFORMED)).toBeNull();
  });
});

describe("labelWithAdmin", () => {
  it("añade al final que el resultado cambió, para el lector de pantalla del enlace (su aria-label tapa el texto de dentro)", () => {
    expect(labelWithAdmin("Ver el partido", CHANGED)).toBe(`Ver el partido, ${ADMIN_SPOKEN}`);
    expect(ADMIN_SPOKEN).toBe("resultado cambiado administrativamente");
  });

  it("deja la etiqueta como estaba sin cambio válido", () => {
    expect(labelWithAdmin("Ver el partido", null)).toBe("Ver el partido");
    expect(labelWithAdmin("Ver el partido", undefined)).toBe("Ver el partido");
    expect(labelWithAdmin("Ver el partido", SAME)).toBe("Ver el partido");
    expect(labelWithAdmin("Ver el partido", MALFORMED)).toBe("Ver el partido");
  });
});

describe("officialOutcome", () => {
  const row = (is_home: boolean, goals_for: number, goals_against: number, result: "G" | "E" | "P", result_override?: ResultOverride | null) => ({ is_home, goals_for, goals_against, result, result_override });

  it("sin cambio devuelve la fila tal cual (los agregados no se mueven)", () => {
    expect(officialOutcome(row(true, 2, 1, "G"))).toEqual({ goalsFor: 2, goalsAgainst: 1, result: "G" });
    expect(officialOutcome(row(false, 0, 0, "E", null))).toEqual({ goalsFor: 0, goalsAgainst: 0, result: "E" });
  });

  it("el club local que ganó 1-0 en cancha pierde 0-3 de oficio: cuenta una derrota y los goles oficiales", () => {
    const override: ResultOverride = { field: { home: 1, away: 0 }, official: { home: 0, away: 3 } };
    expect(officialOutcome(row(true, 1, 0, "G", override))).toEqual({ goalsFor: 0, goalsAgainst: 3, result: "P" });
  });

  it("el rival (de visita) de ese partido gana 3-0: se orienta desde el club, no desde el partido", () => {
    const override: ResultOverride = { field: { home: 1, away: 0 }, official: { home: 0, away: 3 } };
    expect(officialOutcome(row(false, 0, 1, "P", override))).toEqual({ goalsFor: 3, goalsAgainst: 0, result: "G" });
  });

  it("un empate en cancha que el oficial convierte en empate no existe: el G/E/P sale de comparar los goles oficiales", () => {
    const override: ResultOverride = { field: { home: 2, away: 0 }, official: { home: 1, away: 1 } };
    expect(officialOutcome(row(true, 2, 0, "G", override)).result).toBe("E");
  });

  it("un cambio malformado o con marcadores iguales se ignora", () => {
    expect(officialOutcome(row(true, 2, 1, "G", SAME))).toEqual({ goalsFor: 2, goalsAgainst: 1, result: "G" });
    expect(officialOutcome(row(true, 2, 1, "G", MALFORMED))).toEqual({ goalsFor: 2, goalsAgainst: 1, result: "G" });
  });
});

describe("ADMIN_SUMMARY_HINT", () => {
  it("es la frase que dice que la tarjeta cuenta el resultado oficial", () => {
    expect(ADMIN_SUMMARY_HINT).toBe("cuenta el resultado oficial");
  });
});
