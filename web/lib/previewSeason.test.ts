import { PREVIEW_AS_OF, PREVIEW_SEASON, STATUS_LABEL, defaultSeason, isPreviewLiga, previewFor, previousSeason, seasonTabs } from "./previewSeason";

const LIGAS = ["liga-1", "liga-2", "liga-3"] as const;

describe("defaultSeason", () => {
  it("mientras hay vista previa, cada liga abre en 2027 aunque la API aún no lo liste", () => {
    for (const liga of LIGAS) {
      expect(defaultSeason(liga, [2026, 2025])).toBe(2027);
      expect(defaultSeason(liga, [])).toBe(2027);
    }
  });
  it("cuando la API ya lista 2027 es la última con datos (la vista previa se retiró sola)", () => {
    for (const liga of LIGAS) {
      expect(defaultSeason(liga, [2027, 2026])).toBe(2027);
      expect(defaultSeason(liga, [2028, 2027, 2026])).toBe(2028);
    }
  });
  it("una liga sin vista previa abre en su última temporada con datos, o en ninguna", () => {
    expect(defaultSeason("liga-4", [2025, 2026])).toBe(2026);
    expect(defaultSeason("liga-4", [])).toBeNull();
    expect(defaultSeason(undefined, [2024])).toBe(2024);
  });
});

describe("seasonTabs", () => {
  it("2027 es una pestaña más: la primera, marcada como vista previa, y las demás de mayor a menor", () => {
    expect(seasonTabs("liga-2", [2025, 2026])).toEqual([
      { season: 2027, preview: true },
      { season: 2026, preview: false },
      { season: 2025, preview: false },
    ]);
  });
  it("con 2027 en la API es una temporada real: sin marca de vista previa y sin duplicados", () => {
    expect(seasonTabs("liga-1", [2026, 2027, 2026])).toEqual([
      { season: 2027, preview: false },
      { season: 2026, preview: false },
    ]);
  });
  it("sin datos de la API la vista previa sigue siendo la única pestaña", () => {
    expect(seasonTabs("liga-3", [])).toEqual([{ season: 2027, preview: true }]);
  });
  it("una liga sin vista previa solo trae las de la API", () => {
    expect(seasonTabs("liga-4", [2025, 2026])).toEqual([
      { season: 2026, preview: false },
      { season: 2025, preview: false },
    ]);
  });
});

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
    expect(PREVIEW_AS_OF).toBe("19 de diciembre de 2026");
  });
  it("la Liga 1 confirma la suspensión por Fecha FIFA (10 días) y las reglas de la Copa de la Liga con documento oficial", () => {
    const rules = previewFor("liga-1", 2027)!.rules;
    const fifa = rules.find((rule) => /^Ventanas FIFA$/.test(rule.label))!;
    expect(fifa.status).toBe("confirmado");
    expect(fifa.after).toMatch(/10 días antes de una Fecha FIFA/);
    expect(fifa.note ?? "").toMatch(/obligatoria/);
    const cup = rules.find((rule) => /^Copa de la Liga$/.test(rule.label))!;
    expect(cup.status).toBe("confirmado");
    expect(cup.after).toMatch(/3 sub-23.*1 sub-20.*3 extranjeros/);
  });
  it("las licencias son de un reglamento oficial de la Liga: se confirman en Liga 1 y 2 y su PDF figura entre las fuentes; la Liga 3 dice que no figura", () => {
    for (const liga of ["liga-1", "liga-2"] as const) {
      const preview = previewFor(liga, 2027)!;
      expect(preview.rules.find((rule) => /^Licencias$/.test(rule.label))?.status).toBe("confirmado");
      expect(preview.sources.some((source) => /Nuevo-Reglamento-de-Licencias-2027\.pdf$/.test(source.href))).toBe(true);
    }
    const liga3 = previewFor("liga-3", 2027)!;
    expect(liga3.rules.some((rule) => /^Licencias$/.test(rule.label))).toBe(false);
    expect(liga3.pending.join(" ")).toMatch(/Liga 3 tendrá licencias/);
  });
  it("Sport Boys y Binacional: la nota de clubes dice que siguen en suspenso, sin presentarlo como hecho consumado, y no afirma que el reglamento prevea una reposición", () => {
    const note = previewFor("liga-1", 2027)!.rules.find((rule) => /^Clubes$/.test(rule.label))!.note ?? "";
    expect(note).toContain("Sport Boys");
    expect(note).toMatch(/suspenso/);
    expect(note).toContain("Binacional");
    expect(note).toMatch(/19 clubes/);
    expect(previewFor("liga-1", 2027)!.rules.find((rule) => /^Licencias$/.test(rule.label))!.note ?? "").toMatch(/no dice quién ocupa la plaza/);
  });
  it("cada liga enlaza también la página de la FPF del plan de competiciones y talento", () => {
    for (const preview of all) {
      expect(preview.sources.some((source) => /fpf\.org\.pe\/plan-de-competiciones-y-talento\/$/.test(source.href))).toBe(true);
    }
  });
});
