import { PREVIEW_AS_OF, PREVIEW_SEASON, STATUS_LABEL, isPreviewLiga, previewFor, previousSeason } from "./previewSeason";

const LIGAS = ["liga-1", "liga-2", "liga-3"] as const;

describe("previewFor", () => {
  it("hay vista previa de las tres ligas solo para 2027", () => {
    for (const liga of LIGAS) {
      const preview = previewFor(liga, 2027);
      expect(preview?.liga).toBe(liga);
      expect(preview?.season).toBe(PREVIEW_SEASON);
    }
    expect(previewFor("liga-2", 2026)).toBeNull();
    expect(previewFor("liga-2", 2028)).toBeNull();
    expect(previewFor("liga-4", 2027)).toBeNull();
    expect(previewFor(undefined, 2027)).toBeNull();
  });
  it("la vista previa se retira sola cuando la API ya tiene datos de 2027", () => {
    for (const liga of LIGAS) {
      expect(previewFor(liga, 2027, [2025, 2026])?.liga).toBe(liga);
      expect(previewFor(liga, 2027, [2026, 2027])).toBeNull();
    }
    expect(previewFor("liga-2", 2027, [])?.liga).toBe("liga-2");
  });
  it("reconoce las ligas con vista previa", () => {
    expect(LIGAS.every((liga) => isPreviewLiga(liga))).toBe(true);
    expect(isPreviewLiga("liga-4")).toBe(false);
    expect(isPreviewLiga(null)).toBe(false);
  });
  it("la temporada anterior es 2026", () => {
    expect(previousSeason()).toBe(2026);
  });
});

describe("contenido de la vista previa", () => {
  const all = LIGAS.map((liga) => previewFor(liga, 2027)!);
  const texts = all.flatMap((preview) => [preview.intro, ...preview.pending, ...preview.notes, ...preview.rules.flatMap((rule) => [rule.label, rule.before, rule.after, rule.note ?? ""])]);

  it("cada regla tiene un estado conocido y sus dos columnas con texto", () => {
    for (const preview of all) {
      expect(preview.rules.length).toBeGreaterThan(0);
      for (const rule of preview.rules) {
        expect(Object.keys(STATUS_LABEL)).toContain(rule.status);
        expect(rule.label.trim()).not.toBe("");
        expect(rule.before.trim()).not.toBe("");
        expect(rule.after.trim()).not.toBe("");
      }
    }
  });
  it("lo que se dice «Sin publicar» está marcado como sin dato, y lo contrario no", () => {
    for (const rule of all.flatMap((preview) => preview.rules)) {
      expect(rule.after === "Sin publicar").toBe(rule.status === "sin_dato");
    }
  });
  it("las reglas de extranjeros y de juveniles de 2027 vienen del plan oficial: están confirmadas", () => {
    for (const preview of all) {
      const rules = preview.rules.filter((rule) => /extranjeros|juveniles|sub-23|sub-20|minutos/i.test(rule.label));
      expect(rules.length).toBeGreaterThan(0);
      expect(rules.every((rule) => rule.status === "confirmado")).toBe(true);
    }
  });
  it("nada que dependa de la prensa o de un reglamento que no existe puede figurar como confirmado", () => {
    for (const rule of all.flatMap((preview) => preview.rules)) {
      if (/clubes|formato|ascensos|descenso|fecha/i.test(rule.label)) expect(rule.status).not.toBe("confirmado");
    }
  });
  it("lo que viene de la prensa lleva su estado «anunciado» y dice qué falta confirmar", () => {
    const clubs = all.map((preview) => preview.rules.find((rule) => /^Clubes$/.test(rule.label))!);
    expect(clubs.every((rule) => rule.status === "anunciado" && (rule.note ?? "").length > 0)).toBe(true);
  });
  it("las cifras confirmadas se pueden comprobar: cada liga enlaza el PDF del plan oficial", () => {
    for (const preview of all) {
      expect(preview.sources.some((source) => /\.pdf$/i.test(source.href) && /Plan-de-Fortalecimiento/i.test(source.href))).toBe(true);
    }
  });
  it("la Liga 2 explica por qué salen cuatro clubes de los 18: suben dos, baja Binacional y se retiró San Marcos", () => {
    const note = previewFor("liga-2", 2027)!.rules.find((rule) => /^Clubes$/.test(rule.label))!.note ?? "";
    for (const name of ["Universidad San Martín", "Mannucci", "Binacional", "San Marcos"]) expect(note).toContain(name);
  });
  it("la bolsa de minutos de la Liga 1 da sus topes: 1.100 por torneo, 120 por partido y un 25 % más por sub-18", () => {
    const note = previewFor("liga-1", 2027)!.rules.find((rule) => /minutos/i.test(rule.label))!.note ?? "";
    expect(note).toMatch(/1\.100 en el Apertura y 1\.100 en el Clausura/);
    expect(note).toMatch(/120 minutos por partido/);
    expect(note).toMatch(/25 %/);
  });
  it("cada liga dice qué falta por publicar y cita sus fuentes con enlace seguro", () => {
    for (const preview of all) {
      expect(preview.pending.length).toBeGreaterThan(0);
      expect(preview.sources.length).toBeGreaterThan(0);
      expect(preview.sources.every((source) => source.href.startsWith("https://"))).toBe(true);
    }
  });
  it("no nombra a las fuentes de los datos (la web no las nombra)", () => {
    expect(texts.join(" ")).not.toMatch(/dechalaca|sofascore/i);
  });
  it("las cifras clave de 2027 son las del plan: 6 y 5 en la Liga 1, 4 y 3 en la Liga 2, 2 y 1 en la Liga 3", () => {
    const rule = (liga: (typeof LIGAS)[number], label: RegExp) => previewFor(liga, 2027)!.rules.find((item) => label.test(item.label))!;
    expect(rule("liga-1", /inscritos/).after).toBe("Hasta 6");
    expect(rule("liga-1", /en cancha/).after).toBe("Hasta 5");
    expect(rule("liga-2", /inscritos/).after).toBe("Hasta 4");
    expect(rule("liga-2", /en cancha/).after).toBe("Hasta 3");
    expect(rule("liga-3", /Extranjeros/).after).toMatch(/Hasta 2.*1 en cancha/);
    expect(rule("liga-1", /minutos/i).after).toMatch(/2\.200/);
    expect(rule("liga-2", /Juveniles/).after).toMatch(/4 sub-23.*1 sub-21/);
    expect(rule("liga-3", /Juveniles/).after).toMatch(/5 sub-20.*1 sub-17/);
  });
  it("la fecha de la investigación es la que se muestra", () => {
    expect(PREVIEW_AS_OF).toBe("18 de diciembre de 2026");
  });
});
