import {
  badgeFor, badgesByClub, badgesByClubKey, calendarMatchesLabel, calendarNotice, clubHref, flattenMovements, GROUP_KEYS, GROUP_LABELS, isLongGroup, isUnusual, LEGEND, noResultLabel, noteForMatch, pendingStatusLabel,
  presentGroups, seasonDetails, showsStatusBesideResult, toneForSymbol, trajectoryRows, TYPE_LABELS, type CalendarStatusValue, type ClubTrajectory, type MovementItem, type MovementsData, type MovementType, type TrajectoryRow,
} from "./movements";

const item = (changes: Partial<MovementItem>): MovementItem => ({
  club_id: "3", name: "Gama", club_key: null, team_id: 3, liga: "liga-1", season: 2025, tipo: "descenso", momento: "fin_de_temporada", fecha: null,
  desde_liga: "liga-1", hacia_liga: "liga-2", motivo: "Último de la tabla acumulada", partidos_afectados: null, ...changes,
});
const data = (items: MovementItem[]): MovementsData => ({
  liga: "liga-1", season: 2025, count: items.length,
  groups: { ascendieron: [], descendieron: items, llegaron_por_ascenso: [], llegaron_por_descenso: [], salieron_en_torneo: [], repuestos: [], suspendidos: [] },
});

describe("movements", () => {
  it("cada tipo tiene un símbolo y un texto accesible", () => {
    expect(badgeFor("descenso")).toEqual({ symbol: "▼", label: "Descendió" });
    expect(badgeFor("retiro").symbol).toBe("✖");
    expect(badgeFor("reposicion").label).toBe("Repuesto");
  });

  it("la subida es positiva, la bajada y la salida del torneo son negativas, y la reposición no es ni una ni otra", () => {
    expect(toneForSymbol("▲")).toBe("up");
    expect(toneForSymbol("▼")).toBe("down");
    expect(toneForSymbol("✖")).toBe("down");
    expect(toneForSymbol("↺")).toBe("neutral");
    expect(toneForSymbol("?")).toBe("neutral");
  });

  it("el tono de cada tipo sigue a su símbolo: ascenso sube, descensos y salidas bajan, reposición e ingreso son neutros", () => {
    const tones = (types: MovementType[]) => types.map((tipo) => toneForSymbol(badgeFor(tipo).symbol));
    expect(tones(["ascenso"])).toEqual(["up"]);
    expect(tones(["descenso", "descenso_administrativo", "retiro", "expulsion", "descalificacion", "licencia_revocada"])).toEqual(Array(6).fill("down"));
    expect(tones(["reposicion", "ingreso"])).toEqual(["neutral", "neutral"]);
    expect(LEGEND.map((entry) => toneForSymbol(entry.symbol))).toEqual(["up", "down", "down", "neutral", "neutral"]);   // la leyenda se pinta igual que las insignias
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

  it("«pending» (sin marcador y sin que la fuente diga aplazado) no es nada fuera de lo normal: no pinta ningún texto", () => {
    expect(isUnusual("pending")).toBe(false);
    expect(calendarNotice("pending", "x")).toBeNull();
    expect(calendarNotice("pending", "x", "Resultado de oficio.")).toBeNull();
    expect(pendingStatusLabel("pending")).toBeNull();
    expect(pendingStatusLabel("pending", "postponed")).toBeNull(); // si llegan juntos manda calendar_status
    expect(showsStatusBesideResult("pending", false, true)).toBe(false);
    expect(showsStatusBesideResult("pending", true, true)).toBe(false);
  });

  it("«aplazado» sale solo con postponed, que ahora es solo lo que la fuente marca", () => {
    expect(pendingStatusLabel("postponed")).toBe("aplazado");
    expect(pendingStatusLabel("awarded")).toBe("de oficio");
    expect(pendingStatusLabel("annulled")).toBe("anulado");
    expect(pendingStatusLabel("played")).toBeNull();
    expect(pendingStatusLabel(undefined, "postponed")).toBe("aplazado"); // sin calendar_status (API anterior) vale lo que ya decía la fuente
    expect(pendingStatusLabel(undefined, null)).toBeNull();
  });

  it("sin marcador, la celda del equipo dice «Aplazado» solo con postponed, «Cancelado» si la fuente lo dice y si no «Sin marcador»", () => {
    expect(noResultLabel("postponed", "postponed")).toBe("Aplazado");
    expect(noResultLabel("postponed", "canceled")).toBe("Aplazado"); // manda la API
    expect(noResultLabel("pending", "postponed")).toBe("Sin marcador");
    expect(noResultLabel("pending", "canceled")).toBe("Cancelado");
    expect(noResultLabel("pending", null)).toBe("Sin marcador");
    expect(noResultLabel(undefined, "postponed")).toBe("Aplazado"); // API anterior
    expect(noResultLabel(undefined, null)).toBe("Sin marcador");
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

  it("los títulos de grupo son cortos y dicen que salir puede ser antes del torneo", () => {
    expect(GROUP_LABELS).toEqual({
      ascendieron: "Ascendieron",
      descendieron: "Descendieron",
      llegaron_por_ascenso: "Llegaron por ascenso",
      llegaron_por_descenso: "Llegaron por descenso",
      salieron_en_torneo: "Salieron antes o durante el torneo",
      repuestos: "Repuestos o admitidos",
      suspendidos: "Suspendidos: su plaza está en disputa",
    });
    expect(GROUP_KEYS.every((key) => GROUP_LABELS[key].length > 0)).toBe(true);
  });

  it("con un grupo que falta en la respuesta no cae: recorre solo los que hay", () => {
    const partial = { liga: "liga-2", season: 2025, count: 1, groups: { descendieron: [item({ club_id: "5" })] } } as unknown as MovementsData;
    expect(flattenMovements(partial).map((entry) => entry.club_id)).toEqual(["5"]);
    expect(badgesByClub(partial)).toEqual({ "5": "descenso" });
    expect(presentGroups(partial).map((group) => group.key)).toEqual(["descendieron"]);
    expect(presentGroups(partial)[0].rows).toHaveLength(1);
    const noGroups = { liga: "liga-2", season: 2025, count: 0 } as unknown as MovementsData;
    expect(flattenMovements(noGroups)).toEqual([]);
    expect(presentGroups(noGroups)).toEqual([]);
    expect(presentGroups(null)).toEqual([]);
  });

  it("presentGroups deja fuera los grupos vacíos y respeta el orden en que se muestran", () => {
    const all = data([]);
    all.groups.repuestos = [item({ club_id: "2", tipo: "reposicion" })];
    all.groups.ascendieron = [item({ club_id: "1", tipo: "ascenso" })];
    expect(presentGroups(all).map((group) => group.key)).toEqual(["ascendieron", "repuestos"]);
  });

  it("un club expulsado y repuesto en el mismo torneo sale con ↺, no con ✖ (Sporting Company)", () => {
    const sporting = [
      item({ club_id: "9", club_key: "sporting-company", tipo: "expulsion", momento: "a_mitad_de_torneo" }),
      item({ club_id: "9", club_key: "sporting-company", tipo: "reposicion", momento: "a_mitad_de_torneo" }),
    ];
    expect(badgesByClub(data(sporting))["9"]).toBe("reposicion");
    expect(badgesByClubKey(data(sporting))["sporting-company"]).toBe("reposicion");
  });

  it("repuesto antes del torneo y expulsado a mitad sigue con ✖ (Binacional)", () => {
    const binacional = [
      item({ club_id: "8", club_key: "binacional", tipo: "reposicion", momento: "antes_del_torneo" }),
      item({ club_id: "8", club_key: "binacional", tipo: "expulsion", momento: "a_mitad_de_torneo" }),
    ];
    expect(badgesByClub(data(binacional))["8"]).toBe("expulsion");
    expect(badgesByClubKey(data(binacional))["binacional"]).toBe("expulsion");
  });

  it("la reposición a mitad de torneo anula las cuatro salidas, pero no un descenso ni a otro club", () => {
    for (const tipo of ["retiro", "expulsion", "descalificacion", "licencia_revocada"] as const) {
      const moves = [item({ tipo, momento: "a_mitad_de_torneo" }), item({ tipo: "reposicion", momento: "a_mitad_de_torneo" })];
      expect(badgesByClub(data(moves))["3"]).toBe("reposicion");
    }
    const descended = [item({ tipo: "descenso" }), item({ tipo: "reposicion", momento: "a_mitad_de_torneo" })];
    expect(badgesByClub(data(descended))["3"]).toBe("descenso");
    const other = [item({ club_id: "4", tipo: "retiro", momento: "a_mitad_de_torneo" }), item({ club_id: "3", tipo: "reposicion", momento: "a_mitad_de_torneo" })];
    expect(badgesByClub(data(other))).toEqual({ "4": "retiro", "3": "reposicion" });
  });

  describe("la salida de otra edición no marca al club en la tabla a la que llega", () => {
    // los datos reales de /v1/movimientos: la página de una liga trae también lo que le pasó al club en la edición anterior
    const club = (changes: Partial<MovementItem>) => item({ club_id: "275839", club_key: "deportivo-binacional", team_id: 275839, name: "Deportivo Binacional", ...changes });
    const edition = (liga: string, season: number, groups: Partial<MovementsData["groups"]>): MovementsData => ({
      liga, season, count: 0, groups: { ascendieron: [], descendieron: [], llegaron_por_ascenso: [], llegaron_por_descenso: [], salieron_en_torneo: [], repuestos: [], suspendidos: [], ...groups } as MovementsData["groups"],
    });

    it("Binacional en Liga 2 2026: su expulsión de Liga 1 2025 no cuenta; queda con el descenso de esa temporada", () => {
      const liga2 = edition("liga-2", 2026, {
        descendieron: [club({ tipo: "descenso", liga: "liga-2", season: 2026, momento: "fin_de_temporada", desde_liga: "liga-2", hacia_liga: "liga-3" })],
        llegaron_por_descenso: [club({ tipo: "expulsion", liga: "liga-1", season: 2025, momento: "a_mitad_de_torneo", desde_liga: "liga-1", hacia_liga: "liga-2" })],
        repuestos: [club({ tipo: "reposicion", liga: "liga-2", season: 2026, momento: "antes_del_torneo", desde_liga: "liga-2", hacia_liga: "liga-2" })],
      });
      expect(badgesByClubKey(liga2)).toEqual({ "deportivo-binacional": "descenso" });
      expect(badgesByClub(liga2)).toEqual({ "275839": "descenso" });
    });

    it("Municipal en Liga 3 2025: su licencia revocada de Liga 2 2024 no cuenta; sin insignia", () => {
      const municipal = club({ club_id: "9", club_key: "deportivo-municipal", team_id: null, name: "Deportivo Municipal", tipo: "licencia_revocada", liga: "liga-2", season: 2024, momento: "a_mitad_de_torneo", desde_liga: "liga-2", hacia_liga: "liga-3" });
      const liga3 = edition("liga-3", 2025, { llegaron_por_descenso: [municipal] });
      expect(badgesByClubKey(liga3)).toEqual({});
      expect(badgesByClub(liga3)).toEqual({});
    });

    it("las cuatro salidas de otra edición se ignoran, también si es otra temporada de la misma liga", () => {
      for (const tipo of ["retiro", "expulsion", "descalificacion", "licencia_revocada"] as const) {
        expect(badgesByClubKey(edition("liga-2", 2026, { llegaron_por_descenso: [club({ tipo, liga: "liga-2", season: 2025 })] }))).toEqual({});
        expect(badgesByClubKey(edition("liga-2", 2026, { llegaron_por_descenso: [club({ tipo, liga: "liga-1", season: 2026 })] }))).toEqual({});
      }
    });

    it("lo que ocurre en la edición de la página no cambia: Binacional en Liga 1 2025, Sporting Company, Defensor Arguedas y Corazón de León en Liga 3 2026", () => {
      const liga1 = edition("liga-1", 2025, {
        salieron_en_torneo: [club({ tipo: "expulsion", liga: "liga-1", season: 2025, momento: "a_mitad_de_torneo", desde_liga: "liga-1", hacia_liga: "liga-2" })],
        repuestos: [club({ tipo: "reposicion", liga: "liga-1", season: 2025, momento: "antes_del_torneo", desde_liga: "liga-1", hacia_liga: "liga-1" })],
      });
      expect(badgesByClub(liga1)).toEqual({ "275839": "expulsion" });
      const in2026 = (key: string, id: string, tipo: MovementItem["tipo"], momento = "a_mitad_de_torneo") =>
        item({ club_id: id, club_key: key, team_id: null, tipo, liga: "liga-3", season: 2026, momento, desde_liga: "liga-3", hacia_liga: tipo === "reposicion" ? "liga-3" : "fuera" });
      const liga3 = edition("liga-3", 2026, {
        salieron_en_torneo: [in2026("sporting-company", "1", "expulsion"), in2026("defensor-arguedas", "2", "expulsion"), in2026("corazon-de-leon", "3", "descalificacion")],
        repuestos: [in2026("sporting-company", "1", "reposicion")],
      });
      expect(badgesByClubKey(liga3)).toEqual({ "sporting-company": "reposicion", "defensor-arguedas": "expulsion", "corazon-de-leon": "descalificacion" });
    });

    it("una reposición a mitad de torneo de otra edición no anula la salida de esta", () => {
      const liga3 = edition("liga-3", 2026, {
        salieron_en_torneo: [club({ tipo: "expulsion", liga: "liga-3", season: 2026, momento: "a_mitad_de_torneo", desde_liga: "liga-3", hacia_liga: "fuera" })],
        repuestos: [club({ tipo: "reposicion", liga: "liga-3", season: 2025, momento: "a_mitad_de_torneo", desde_liga: "liga-3", hacia_liga: "liga-3" })],
      });
      expect(badgesByClubKey(liga3)).toEqual({ "deportivo-binacional": "expulsion" });
    });
  });

  it("badgesByClubKey usa la clave del club y se salta a quien no la tiene (sin fila ese año no hay tabla donde pintarla)", () => {
    const moves = [item({ club_id: "1", club_key: "gama", tipo: "ascenso" }), item({ club_id: "1", club_key: "gama", tipo: "retiro" }), item({ club_id: "2", club_key: null, tipo: "descenso" })];
    expect(badgesByClubKey(data(moves))).toEqual({ gama: "retiro" });
    expect(badgesByClubKey(null)).toEqual({});
  });

  it("la leyenda explica cada símbolo de las insignias, con texto visible", () => {
    const symbols = new Set((Object.keys(TYPE_LABELS) as (keyof typeof TYPE_LABELS)[]).map((tipo) => badgeFor(tipo).symbol));
    expect(new Set(LEGEND.map((entry) => entry.symbol))).toEqual(symbols);
    expect(LEGEND.map((entry) => `${entry.symbol} ${entry.text}`).join(" · ")).toBe("▲ ascendió · ▼ descendió · ✖ salió del torneo · ↺ repuesto o admitido · ⏸ suspendido: plaza en disputa");
  });

  it("los partidos de la trayectoria son los del calendario: cuentan anulados y de oficio", () => {
    expect(calendarMatchesLabel(23)).toBe("23 partidos en el calendario");
    expect(calendarMatchesLabel(1)).toBe("1 partido en el calendario");
    expect(calendarMatchesLabel(0)).toBe("0 partidos en el calendario");
  });

  it("un grupo largo se pliega: pasa de 8 clubes (Liga 3 2025 admitió a 33)", () => {
    expect(isLongGroup(8)).toBe(false);
    expect(isLongGroup(9)).toBe(true);
    expect(isLongGroup(33)).toBe(true);
  });

  describe("trajectoryRows", () => {
    const season = (liga: string, year: number, n = 20) => ({ liga, season: year, name: "Club", n_matches: n });
    const move = (changes: Partial<ClubTrajectory["movements"][number]>): ClubTrajectory["movements"][number] => ({
      liga: "liga-3", season: 2026, tipo: "descalificacion", momento: "antes_del_torneo", fecha: null, desde_liga: "liga-3", hacia_liga: "fuera", motivo: "No se inscribió", partidos_afectados: null, ...changes,
    });
    const trajectory = (seasons: ClubTrajectory["seasons"], movements: ClubTrajectory["movements"]): ClubTrajectory => ({ club_id: "7", name: "Club", seasons, movements });
    const shape = (data: ClubTrajectory | null) =>
      trajectoryRows(data).map((row) => (row.kind === "season" ? `${row.season} ${row.liga} [${row.moves.map((entry) => entry.tipo).join(",")}]` : `${row.season} ${row.liga} ${row.move.tipo} ${row.absence}`));

    it("un movimiento de un año que el club no jugó es una fila propia, «no jugó» (Municipal, descalificado de Liga 3 2026 antes del torneo)", () => {
      const municipal = trajectory([season("liga-3", 2025), season("liga-3", 2024, 18)], [move({})]);
      expect(shape(municipal)).toEqual(["2024 liga-3 []", "2025 liga-3 []", "2026 liga-3 descalificacion no_jugo"]);
      const row = trajectoryRows(municipal).at(-1);
      expect(row?.kind === "move" && row.move.motivo).toBe("No se inscribió");
    });

    it("un ascenso de un año sin fila de temporada (Cusco FC en Liga 2 2022) es una fila propia, sin decir que no jugó", () => {
      const cusco = trajectory([season("liga-1", 2023), season("liga-2", 2021)], [move({ liga: "liga-2", season: 2022, tipo: "ascenso", momento: "fin_de_temporada", desde_liga: "liga-2", hacia_liga: "liga-1" })]);
      expect(shape(cusco)).toEqual(["2021 liga-2 []", "2022 liga-2 ascenso sin_partidos", "2023 liga-1 []"]);
    });

    it("los movimientos de un año con fila cuelgan de su fila, por momento: antes, a mitad y al final", () => {
      const club = trajectory([season("liga-2", 2025)], [
        move({ liga: "liga-2", season: 2025, tipo: "descenso", momento: "fin_de_temporada", desde_liga: "liga-2", hacia_liga: "liga-3" }),
        move({ liga: "liga-2", season: 2025, tipo: "licencia_revocada", momento: "a_mitad_de_torneo", desde_liga: "liga-2", hacia_liga: "liga-2" }),
      ]);
      expect(shape(club)).toEqual(["2025 liga-2 [licencia_revocada,descenso]"]);
    });

    it("en un mismo año, lo de antes del torneo va antes de la temporada y lo del final después", () => {
      const club = trajectory([season("liga-2", 2025)], [
        move({ liga: "liga-3", season: 2025, tipo: "descenso", momento: "fin_de_temporada", desde_liga: "liga-3", hacia_liga: "fuera" }),
        move({ liga: "liga-3", season: 2025, tipo: "reposicion", momento: "antes_del_torneo", desde_liga: "fuera", hacia_liga: "liga-3" }),
      ]);
      expect(shape(club)).toEqual(["2025 liga-3 reposicion no_jugo", "2025 liga-2 []", "2025 liga-3 descenso sin_partidos"]);
    });

    it("un club que se llamaba distinto lo dice en esa fila: «entonces Alto Rendimiento» (Corazón de León) y «entonces UCV Moquegua»", () => {
      const named = (liga: string, year: number, name: string | null, n = 20) => ({ liga, season: year, name, n_matches: n });
      const corazon: ClubTrajectory = { club_id: "1106442", name: "Corazón de León", seasons: [named("liga-3", 2025, "Alto Rendimiento", 16), named("liga-3", 2026, "Corazón de León", 14)], movements: [] };
      const former = (data: ClubTrajectory) => trajectoryRows(data).map((row) => (row.kind === "season" ? row.formerName : "movimiento"));
      expect(former(corazon)).toEqual(["Alto Rendimiento", null]);
      const moquegua: ClubTrajectory = { club_id: "492848", name: "CD Moquegua", seasons: [named("liga-2", 2024, "UCV Moquegua"), named("liga-2", 2025, "Deportivo Moquegua"), named("liga-1", 2026, "CD Moquegua")], movements: [] };
      expect(former(moquegua)).toEqual(["UCV Moquegua", "Deportivo Moquegua", null]);
    });

    it("no cuenta como otro nombre lo que solo cambia en mayúsculas, tildes o puntuación, ni un año sin nombre", () => {
      const named = (name: string | null): ClubTrajectory => ({ club_id: "1", name: "Corazón de León", seasons: [{ liga: "liga-3", season: 2025, name, n_matches: 3 }], movements: [] });
      for (const name of ["Corazon de Leon", "CORAZÓN DE LEÓN", "Corazón  de León.", null, ""]) expect((trajectoryRows(named(name))[0] as Extract<TrajectoryRow, { kind: "season" }>).formerName).toBeNull();
    });

    it("el detalle de un año junta el nombre de entonces con los partidos del calendario", () => {
      const row = (formerName: string | null, n_matches: number): Extract<TrajectoryRow, { kind: "season" }> => ({ kind: "season", liga: "liga-3", season: 2025, name: formerName, n_matches, moves: [], formerName });
      expect(seasonDetails(row("Alto Rendimiento", 16))).toBe("entonces Alto Rendimiento · 16 partidos en el calendario");
      expect(seasonDetails(row(null, 1))).toBe("1 partido en el calendario");
    });

    it("sin trayectoria no hay filas", () => {
      expect(trajectoryRows(null)).toEqual([]);
      expect(trajectoryRows(trajectory([], []))).toEqual([]);
    });
  });

  it("la clave del club se codifica en el enlace como en el resto de la web", () => {
    expect(clubHref(item({ club_key: "ñandú fc", team_id: null }), "liga-3", 2026)).toBe("/liga-3/2026/clubes/%C3%B1and%C3%BA%20fc");
  });
});

describe("suspendidos y tipos que la web aún no conoce", () => {
  it("«suspendido» tiene etiqueta, insignia ⏸ de tono neutro, grupo propio al final y entrada en la leyenda", () => {
    expect(TYPE_LABELS.suspendido).toBe("Suspendido: plaza en disputa");
    expect(badgeFor("suspendido")).toEqual({ symbol: "⏸", label: "Suspendido: plaza en disputa" });
    // neutro: Binacional no apela una sanción, tiene una orden judicial y una licencia negada
    expect([GROUP_LABELS.suspendidos, TYPE_LABELS.suspendido, badgeFor("suspendido").label, ...LEGEND.map((entry) => entry.text)].some((text) => /apelaci/i.test(text))).toBe(false);
    expect(toneForSymbol(badgeFor("suspendido").symbol)).toBe("neutral");
    expect(GROUP_KEYS[GROUP_KEYS.length - 1]).toBe("suspendidos");
    expect(LEGEND.some((entry) => entry.symbol === "⏸")).toBe(true);
  });

  it("un tipo nuevo que la API sirve antes que la web no tumba la insignia: símbolo neutro y el tipo tal cual", () => {
    const unknown = "tipo_futuro" as MovementType;
    expect(() => badgeFor(unknown)).not.toThrow();
    expect(badgeFor(unknown)).toEqual({ symbol: "•", label: "tipo_futuro" });
    expect(toneForSymbol(badgeFor(unknown).symbol)).toBe("neutral");
  });

  it("la nota de un partido con un tipo desconocido no escribe «undefined»", () => {
    const moves = data([item({ tipo: "tipo_futuro" as MovementType, partidos_afectados: "x", motivo: "Algo pasó" })]);
    expect(noteForMatch(moves, "x")).toBe("tipo_futuro: Gama. Algo pasó");
  });

  it("un tipo desconocido no gana la insignia a uno conocido, y solo no deja al club sin insignia", () => {
    expect(badgesByClub(data([item({ tipo: "tipo_futuro" as MovementType }), item({ tipo: "descenso" })]))["3"]).toBe("descenso");
    expect(badgesByClub(data([item({ tipo: "tipo_futuro" as MovementType })]))["3"]).toBe("tipo_futuro");
  });

  it("el suspendido se lista en su grupo y la página lo recorre después de los demás", () => {
    const all = data([item({ club_id: "3" })]);
    all.groups.suspendidos = [item({ club_id: "2312", tipo: "suspendido", liga: "liga-1", season: 2027 })];
    expect(presentGroups(all).map((group) => group.key)).toEqual(["descendieron", "suspendidos"]);
  });
});
