import { canonicalName, formatDate, formatKickoff, idFromSlug, meters, pct, shownPercentile, signedMeters, slug } from "./format";

describe("shownPercentile", () => {
  it("redondea al entero y no muestra 0 ni 100", () => {
    expect(shownPercentile(87.5)).toBe(88);
    expect(shownPercentile(99.7)).toBe(99);
    expect(shownPercentile(0.2)).toBe(1);
  });
});

describe("pct", () => {
  it("usa coma decimal y un espacio antes del %", () => {
    expect(pct(0.18367, 1)).toBe("18,4 %");
    expect(pct(0.5, 0)).toBe("50 %");
  });
  it("devuelve un guion cuando no hay dato", () => {
    expect(pct(null)).toBe("—");
    expect(pct(undefined)).toBe("—");
  });
});

describe("formatDate", () => {
  it("muestra la fecha y la hora tal como vienen, que ya son hora de Lima", () => {
    expect(formatDate("2026-01-30T20:15:00")).toBe("30 ene 2026 · 20:15");
  });
  it("tolera la fecha sin dato", () => {
    expect(formatDate(null)).toBe("sin fecha");
  });
});

describe("slug e idFromSlug", () => {
  it("arma el slug sin tildes y recupera el id", () => {
    expect(slug(2307, "Alianza Atlético")).toBe("2307-alianza-atletico");
    expect(idFromSlug("2307-alianza-atletico")).toBe(2307);
  });
  it("acepta un id solo y rechaza lo que no empieza por número", () => {
    expect(idFromSlug("2311")).toBe(2311);
    expect(idFromSlug("alianza")).toBeNull();
  });
});

describe("meters", () => {
  it("separa miles con punto", () => {
    expect(meters(3254)).toBe("3.254 m");
    expect(meters(144)).toBe("144 m");
    expect(meters(null)).toBe("—");
  });
  it("signedMeters marca el signo con el menos tipográfico", () => {
    expect(signedMeters(3110)).toBe("+3.110 m");
    expect(signedMeters(-88)).toBe("−88 m");
    expect(signedMeters(0)).toBe("0 m");
  });
});

describe("formatKickoff", () => {
  it("da día de la semana, fecha y hora de Lima tal como llega de la API", () => {
    expect(formatKickoff("2026-12-04T20:00:00-05:00")).toBe("vie 4 dic 2026 · 20:00");
    expect(formatKickoff("2026-12-13T15:30:00-05:00")).toBe("dom 13 dic 2026 · 15:30");
  });
  it("sin dato o con un texto que no es fecha, dice que no hay fecha", () => {
    expect(formatKickoff(null)).toBeNull();
    expect(formatKickoff("mañana")).toBeNull();
  });
});

describe("formatKickoff con la hora sin confirmar", () => {
  it("muestra solo el día cuando la hora es provisional", () => {
    expect(formatKickoff("2026-12-13T15:00:00-05:00", false)).toBe("dom 13 dic 2026 · hora por confirmar");
    expect(formatKickoff("2026-12-13T15:00:00-05:00", true)).toBe("dom 13 dic 2026 · 15:00");
    expect(formatKickoff("2026-12-13T15:00:00-05:00")).toBe("dom 13 dic 2026 · 15:00");
  });
});

describe("canonicalName", () => {
  const options = ["Apertura", "Clausura", "Acumulada"];
  it("devuelve el nombre del catálogo sin importar mayúsculas, minúsculas ni la codificación de la URL", () => {
    expect(canonicalName("acumulada", options)).toBe("Acumulada");
    expect(canonicalName("CLAUSURA", options)).toBe("Clausura");
    expect(canonicalName("Apertura", options)).toBe("Apertura");
  });
  it("devuelve null si no está en el catálogo", () => {
    expect(canonicalName("final", options)).toBeNull();
    expect(canonicalName("", options)).toBeNull();
  });
});
