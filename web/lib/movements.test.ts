import { badgeFor, badgesByClub, calendarNotice, clubHref, isLongGroup, isUnusual, pendingStatusLabel, showsStatusBesideResult, flattenMovements, noteForMatch, type CalendarStatusValue, type MovementItem, type MovementsData } from "./movements";

const item = (changes: Partial<MovementItem>): MovementItem => ({
  club_id: "3", name: "Gama", club_key: null, team_id: 3, liga: "liga-1", season: 2025, tipo: "descenso", momento: "fin_de_temporada", fecha: null,
  desde_liga: "liga-1", hacia_liga: "liga-2", motivo: "Último de la tabla acumulada", partidos_afectados: null, ...changes,
});
const data = (items: MovementItem[]): MovementsData => ({
  liga: "liga-1", season: 2025, count: items.length,
  groups: { ascendieron: [], descendieron: items, llegaron_por_ascenso: [], llegaron_por_descenso: [], salieron_en_torneo: [], repuestos: [] },
});

describe("movements", () => {
  it("cada tipo tiene un símbolo y un texto accesible", () => {
    expect(badgeFor("descenso")).toEqual({ symbol: "▼", label: "Descendió" });
    expect(badgeFor("retiro").symbol).toBe("✖");
    expect(badgeFor("reposicion").label).toBe("Repuesto");
  });

  it("si un club tiene varios movimientos, la insignia es el más grave", () => {
    const badges = badgesByClub(data([item({ tipo: "ascenso" }), item({ tipo: "retiro" })]));
    expect(badges["3"]).toBe("retiro");
    expect(badgesByClub(null)).toEqual({});
  });

  it("une un partido con su movimiento solo por la lista de partidos afectados", () => {
    const moves = data([item({ tipo: "retiro", fecha: "2025-07-14", motivo: "Se retiró del torneo", partidos_afectados: "a; b" })]);
    expect(noteForMatch(moves, "b")).toBe("Retiro: Gama (14 jul 2025). Se retiró del torneo"); // la fecha con el formato del resto de la web
    expect(noteForMatch(moves, "z")).toBeNull();
    expect(noteForMatch(null, "a")).toBeNull();
  });

  it("sin datos o sin movimientos no hay nada que listar ni que señalar", () => {
    expect(flattenMovements(null)).toEqual([]);
    expect(flattenMovements(data([]))).toEqual([]);
    expect(badgesByClub(data([]))).toEqual({});
    expect(noteForMatch(data([]), "a")).toBeNull();
  });

  it("recorre los grupos en el orden en que se muestran", () => {
    const all = data([]);
    all.groups.ascendieron = [item({ club_id: "1", tipo: "ascenso" })];
    all.groups.repuestos = [item({ club_id: "2", tipo: "reposicion" })];
    all.groups.descendieron = [item({ club_id: "3" })];
    expect(flattenMovements(all).map((entry) => entry.club_id)).toEqual(["1", "3", "2"]);
  });

  it("la nota de un partido no inventa el nombre ni la fecha que faltan", () => {
    const moves = data([item({ tipo: "descalificacion", name: null, fecha: null, motivo: "Alineación indebida", partidos_afectados: "x" })]);
    expect(noteForMatch(moves, "x")).toBe("Descalificación. Alineación indebida");
  });

  it("un partido anulado o aplazado lo dice con el motivo del movimiento, si lo hay", () => {
    expect(calendarNotice("annulled", "Retiro: Gama. Se retiró del torneo")).toBe("Partido anulado. Retiro: Gama. Se retiró del torneo");
    expect(calendarNotice("postponed", null)).toBe("Partido aplazado.");
    expect(calendarNotice("annulled", null)).toBe("Partido anulado.");
  });

  it("lo jugado y lo de oficio no llevan aviso propio (lo de oficio ya tiene su texto)", () => {
    expect(calendarNotice("played", "x")).toBeNull();
    expect(calendarNotice("awarded", "x")).toBeNull();
    expect(calendarNotice(undefined, "x")).toBeNull();
  });

  it("quien tiene su propio texto de oficio lo pasa y el aviso lo junta con el motivo; sin él, lo de oficio no lleva aviso", () => {
    const text = "Resultado de oficio, fijado por la federación.";
    expect(calendarNotice("awarded", null, text)).toBe(text);
    expect(calendarNotice("awarded", "Retiro: Gama. Se retiró", text)).toBe(`${text} Retiro: Gama. Se retiró`);
    expect(calendarNotice("played", "x", text)).toBeNull();
    expect(calendarNotice("annulled", null, text)).toBe("Partido anulado.");
  });

  it("solo lo de oficio, anulado o aplazado es fuera de lo normal", () => {
    expect(isUnusual(undefined)).toBe(false);
    expect(isUnusual("played")).toBe(false);
    expect(["awarded", "annulled", "postponed"].map((status) => isUnusual(status as CalendarStatusValue))).toEqual([true, true, true]);
  });

  it("en una lista de pendientes «aplazado» solo sale si la fuente lo dice, porque calendar_status llama aplazado a todo partido sin marcador", () => {
    expect(pendingStatusLabel("postponed", null)).toBeNull(); // un partido que aún no se juega
    expect(pendingStatusLabel("postponed", "postponed")).toBe("aplazado");
    expect(pendingStatusLabel("awarded", null)).toBe("de oficio");
    expect(pendingStatusLabel("annulled", "annulled")).toBe("anulado");
    expect(pendingStatusLabel("played", null)).toBeNull();
    expect(pendingStatusLabel(undefined, "postponed")).toBe("aplazado"); // sin calendar_status vale lo que ya decía la fuente
    expect(pendingStatusLabel(undefined, null)).toBeNull();
  });

  it("junto al resultado de un equipo el estado sale si hay marcador, si está anulado o si un movimiento lo explica", () => {
    expect(showsStatusBesideResult("awarded", true, false)).toBe(true);
    expect(showsStatusBesideResult("annulled", false, false)).toBe(true);
    expect(showsStatusBesideResult("postponed", false, true)).toBe(true);
    expect(showsStatusBesideResult("postponed", false, false)).toBe(false); // sin marcador, la celda ya dice «Aplazado» o «Cancelado»
    expect(showsStatusBesideResult("played", true, true)).toBe(false);
    expect(showsStatusBesideResult(undefined, true, true)).toBe(false);
  });

  it("enlaza a la ficha de Liga 1 o de la competición según la página", () => {
    expect(clubHref(item({}), "liga-1", 2025)).toBe("/equipos/3-gama?season=2025");
    expect(clubHref(item({ club_key: "gama", team_id: null }), "liga-2", 2025)).toBe("/liga-2/2025/clubes/gama"); // la URL pública: /competicion/... es interna y la barra de navegación no la reconoce
    expect(clubHref(item({ team_id: null, club_key: null }), "liga-1", 2025)).toBeNull();
  });

  it("un grupo largo se pliega: pasa de 8 clubes (Liga 3 2025 admitió a 33)", () => {
    expect(isLongGroup(8)).toBe(false);
    expect(isLongGroup(9)).toBe(true);
    expect(isLongGroup(33)).toBe(true);
  });

  it("la clave del club se codifica en el enlace como en el resto de la web", () => {
    expect(clubHref(item({ club_key: "ñandú fc", team_id: null }), "liga-3", 2026)).toBe("/liga-3/2026/clubes/%C3%B1and%C3%BA%20fc");
  });
});
