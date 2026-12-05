import { MAX_COMPARED, radarPoint, radarPolygon, radarSeries, clubOption, clubParams, contextLabel, crossSeason, duelTitle, metricText, otherSeason, parseClubRef, perSideLeague, parseClubView, sideName, swapNote, parsePlayerCompare, playerCompareHref, playerCompareParams, sideShare, winner, type ClubView } from "./compare";

const view = (over: Partial<ClubView> = {}): ClubView => ({ season: 2026, seasonB: over.season ?? 2026, a: 7, b: 9, tournament: "Acumulada", side: "favor", condA: "general", condB: "general", altA: "todas", altB: "todas", ...over });

describe("parseClubView", () => {
  it("sin parámetros usa la temporada dada, toda la temporada, general en los dos clubes, todas las sedes y a favor", () => {
    expect(parseClubView({}, 2026)).toEqual({ season: 2026, seasonB: 2026, a: null, b: null, tournament: "Acumulada", side: "favor", condA: "general", condB: "general", altA: "todas", altB: "todas" });
  });
  it("cond y altura valen para los dos clubes (los enlaces antiguos siguen funcionando)", () => {
    expect(parseClubView({ season: "2025", a: "7", b: "9", torneo: "Clausura", cond: "local", lado: "contra", altura: "llano" }, 2026)).toEqual(
      view({ season: 2025, tournament: "Clausura", side: "contra", condA: "local", condB: "local", altA: "llano", altB: "llano" }),
    );
  });
  it("cond_a, cond_b, altura_a y altura_b anulan lo compartido, cada uno en su club", () => {
    expect(parseClubView({ a: "7", b: "9", cond: "local", cond_b: "visita", altura_b: "llano" }, 2026)).toEqual(view({ condA: "local", condB: "visita", altB: "llano" }));
    expect(parseClubView({ a: "7", b: "9", altura: "altura", altura_a: "todas" }, 2026)).toEqual(view({ altA: "todas", altB: "altura" }));
  });
  it("un valor inválido vuelve al valor por defecto", () => {
    expect(parseClubView({ season: "x", a: "-3", b: "uno", torneo: "Verano", cond: "neutral", lado: "ambos", cond_a: "x", altura: "cielo", altura_b: "?" }, 2026)).toEqual(parseClubView({}, 2026));
  });
});

describe("clubParams", () => {
  it("omite los valores por defecto pero conserva la temporada y los clubes", () => {
    expect(clubParams(view())).toEqual({ season: 2026, a: 7, b: 9 });
  });
  it("conserva lo que no es el valor por defecto y usa la forma corta cuando los dos clubes coinciden", () => {
    expect(clubParams(view({ tournament: "Clausura", side: "contra", condA: "visita", condB: "visita", altA: "llano", altB: "llano" }))).toEqual({ season: 2026, a: 7, b: 9, torneo: "Clausura", cond: "visita", altura: "llano", lado: "contra" });
  });
  it("usa los parámetros de cada club cuando los contextos difieren", () => {
    expect(clubParams(view({ condA: "local", condB: "visita", altB: "llano" }))).toEqual({ season: 2026, a: 7, b: 9, cond_a: "local", cond_b: "visita", altura_b: "llano" });
  });
  it("lo que se escribe se lee igual: ida y vuelta en todas las combinaciones de contexto", () => {
    const conditions = ["general", "local", "visita"];
    const heights = ["todas", "llano", "altura"];
    for (const condA of conditions) for (const condB of conditions) for (const altA of heights) for (const altB of heights) {
      const original = view({ condA, condB, altA, altB, tournament: "Clausura", side: "contra" });
      const params = Object.fromEntries(Object.entries(clubParams(original)).map(([key, value]) => [key, String(value)]));
      expect(parseClubView(params, 2026)).toEqual(original);
    }
  });
});

describe("contextLabel", () => {
  it("dice la condición y la altura de las sedes, y sin filtros dice todos los partidos", () => {
    expect(contextLabel("general", "todas")).toBe("Todos sus partidos");
    expect(contextLabel("local", "todas")).toBe("De local");
    expect(contextLabel("visita", "llano")).toBe("De visita · sedes de llano");
    expect(contextLabel("general", "altura")).toBe("Sedes de altura");
  });
});

describe("parsePlayerCompare", () => {
  it("lee los ids y la búsqueda", () => {
    expect(parsePlayerCompare({ season: "2025", ids: "3,9", q: " garcia " }, 2026)).toEqual({ season: 2025, ids: [3, 9], q: "garcia" });
  });
  it("descarta ids inválidos y repetidos y se queda con los primeros cuatro", () => {
    expect(parsePlayerCompare({ ids: "3,x,3,9,10,11,12,13" }, 2026).ids).toEqual([3, 9, 10, 11]);
    expect(MAX_COMPARED).toBe(4);
  });
  it("sin parámetros no hay jugadores", () => {
    expect(parsePlayerCompare({}, 2026)).toEqual({ season: 2026, ids: [], q: "" });
  });
});

describe("playerCompareParams y playerCompareHref", () => {
  it("la URL lleva temporada, ids y búsqueda", () => {
    expect(playerCompareParams({ season: 2026, ids: [3, 9], q: "gar" })).toEqual({ season: 2026, ids: "3,9", q: "gar" });
    expect(playerCompareHref([3, 9], 2026)).toBe("/comparador/jugadores?season=2026&ids=3%2C9");
  });
  it("sin ids ni búsqueda solo lleva la temporada", () => {
    expect(playerCompareHref([], 2026)).toBe("/comparador/jugadores?season=2026");
  });
});

describe("sideShare", () => {
  it("es la parte del primero sobre la suma de los dos", () => {
    expect(sideShare(60, 40)).toBeCloseTo(0.6);
    expect(sideShare(1, 3)).toBeCloseTo(0.25);
  });
  it("con los dos en cero reparte mitad y mitad", () => {
    expect(sideShare(0, 0)).toBe(0.5);
  });
  it("sin uno de los dos no hay barra", () => {
    expect(sideShare(null, 40)).toBeNull();
    expect(sideShare(60, null)).toBeNull();
  });
});

describe("winner", () => {
  it("gana el mayor, o el menor donde menos es mejor", () => {
    expect(winner(60, 40, false, 1)).toBe("a");
    expect(winner(60, 40, true, 1)).toBe("b");
  });
  it("un empate al redondear no tiene ganador", () => {
    expect(winner(50.01, 50.04, false, 1)).toBeNull();
  });
  it("sin dato en alguno no hay ganador", () => {
    expect(winner(null, 40, false, 1)).toBeNull();
  });
});

describe("metricText", () => {
  it("los porcentajes llevan un decimal y el símbolo, el resto los decimales de la métrica", () => {
    expect(metricText(55.764, "%", 2)).toBe("55,8 %");
    expect(metricText(15.789, "por partido", 1)).toBe("15,8");
    expect(metricText(1.5712, "por partido", 2)).toBe("1,57");
  });
  it("sin dato, un guion", () => {
    expect(metricText(null, "%", 1)).toBe("—");
  });
});

const axis = (key: string, available = true, average: number | null = 50) => ({ key, label: key, metrics: [], available, average: available ? average : null });
const radar = {
  axes: [axis("tiro"), axis("pase"), axis("regate"), axis("defensa", false), axis("intensidad")],
  players: [
    { player_id: 1, values: { tiro: 80, pase: 60, regate: 40, defensa: null, intensidad: 20 } },
    { player_id: 2, values: { tiro: null, pase: null, regate: null, defensa: null, intensidad: null } },
    { player_id: 3, values: { tiro: 10, pase: null, regate: 30, defensa: null, intensidad: 50 } },
  ],
  average_label: "Promedio de delanteros",
};

describe("radarPoint", () => {
  it("el primer eje apunta arriba y el valor 100 llega al radio", () => {
    const top = radarPoint(0, 6, 100, 100, 100, 80);
    expect(top.x).toBeCloseTo(100);
    expect(top.y).toBeCloseTo(20);
  });
  it("va en el sentido del reloj: con cuatro ejes el segundo queda a la derecha", () => {
    const right = radarPoint(1, 4, 50, 100, 100, 80);
    expect(right.x).toBeCloseTo(140);
    expect(right.y).toBeCloseTo(100);
  });
  it("el valor 0 es el centro y fuera de 0-100 se recorta", () => {
    expect(radarPoint(2, 6, 0, 50, 60, 40)).toEqual({ x: 50, y: 60 });
    expect(radarPoint(0, 6, 250, 100, 100, 80).y).toBeCloseTo(20);
  });
});

describe("radarPolygon", () => {
  it("une los puntos con coma y espacio", () => {
    expect(radarPolygon([100, 100, 100], 0, 0, 10).split(" ")).toHaveLength(3);
  });
});

describe("radarSeries", () => {
  it("deja fuera los ejes sin datos y conserva el orden de los demás", () => {
    expect(radarSeries(radar).axes.map((item) => item.key)).toEqual(["tiro", "pase", "regate", "intensidad"]);
  });
  it("dibuja solo a quien tiene valor en todos los ejes visibles; el resto se avisa y no se rellena con ceros", () => {
    const result = radarSeries(radar);
    expect(result.series.map((item) => item.player_id)).toEqual([1]);
    expect(result.series[0].values).toEqual([80, 60, 40, 20]);
    expect(result.skipped).toEqual([2, 3]);
  });
  it("el promedio de la posición sigue el orden de los ejes visibles", () => {
    expect(radarSeries(radar).average).toEqual([50, 50, 50, 50]);
  });
  it("con menos de tres ejes con datos no hay radar", () => {
    expect(radarSeries({ ...radar, axes: [axis("tiro"), axis("pase"), axis("regate", false)] }).axes).toEqual([]);
  });
  it("sin el campo (respuesta antigua) no hay radar", () => {
    expect(radarSeries(undefined)).toEqual({ axes: [], series: [], skipped: [], average: [], averageLabel: "" });
  });
});

/* --- un club contra sí mismo en dos temporadas: club@temporada ------------------------------------------------------------ */

describe("parseClubRef", () => {
  it("lee club@temporada y el club solo", () => {
    expect(parseClubRef("2305@2024")).toEqual({ id: 2305, season: 2024 });
    expect(parseClubRef("2305")).toEqual({ id: 2305, season: null });
    expect(parseClubRef(" 2305 @ 2024 ")).toEqual({ id: 2305, season: 2024 });
  });
  it("una temporada inválida se ignora; un club inválido anula todo", () => {
    expect(parseClubRef("2305@x")).toEqual({ id: 2305, season: null });
    expect(parseClubRef("2305@")).toEqual({ id: 2305, season: null });
    expect(parseClubRef("x@2024")).toEqual({ id: null, season: null });
    expect(parseClubRef("-3@2024")).toEqual({ id: null, season: null });
    expect(parseClubRef("1@2@3")).toEqual({ id: null, season: null });
    expect(parseClubRef(undefined)).toEqual({ id: null, season: null });
    expect(parseClubRef("")).toEqual({ id: null, season: null });
  });
});

describe("parseClubView entre temporadas", () => {
  it("a=2305@2024&b=2305@2026: el mismo club, cada lado con su temporada", () => {
    expect(parseClubView({ a: "2305@2024", b: "2305@2026" }, 2026)).toEqual(view({ season: 2024, seasonB: 2026, a: 2305, b: 2305 }));
  });
  it("la URL antigua sigue igual: los dos lados en la temporada de season", () => {
    expect(parseClubView({ a: "2305", b: "2312", season: "2025" }, 2026)).toEqual(view({ season: 2025, seasonB: 2025, a: 2305, b: 2312 }));
  });
  it("un lado sin @ usa season (o la temporada por defecto)", () => {
    expect(parseClubView({ season: "2026", a: "7", b: "7@2024" }, 2026)).toEqual(view({ season: 2026, seasonB: 2024, a: 7, b: 7 }));
    expect(parseClubView({ a: "7@2024", b: "9" }, 2026)).toEqual(view({ season: 2024, seasonB: 2026 }));
  });
  it("la temporada del @ manda sobre season", () => {
    expect(parseClubView({ season: "2025", a: "7@2024", b: "9@2024" }, 2026)).toEqual(view({ season: 2024, seasonB: 2024 }));
  });
});

describe("clubParams entre temporadas", () => {
  it("con la misma temporada escribe la forma antigua (sin @)", () => {
    expect(clubParams(view({ season: 2025 }))).toEqual({ season: 2025, a: 7, b: 9 });
  });
  it("con temporadas distintas escribe club@temporada en cada lado", () => {
    expect(clubParams(view({ season: 2024, seasonB: 2026, a: 2305, b: 2305 }))).toEqual({ season: 2024, a: "2305@2024", b: "2305@2026" });
  });
  it("ida y vuelta entre temporadas, también con un lado vacío", () => {
    for (const original of [view({ season: 2024, seasonB: 2026, a: 2305, b: 2305 }), view({ season: 2026, seasonB: 2024, a: null, b: 9, condB: "visita" }), view({ season: 2025, seasonB: 2026, side: "contra" })]) {
      const params = Object.fromEntries(Object.entries(clubParams(original)).filter(([, value]) => value !== undefined).map(([key, value]) => [key, String(value)]));
      expect(parseClubView(params, 2026)).toEqual(original);
    }
  });
});

describe("crossSeason y clubOption", () => {
  it("dice si los lados están en temporadas distintas", () => {
    expect(crossSeason(view())).toBe(false);
    expect(crossSeason(view({ seasonB: 2024 }))).toBe(true);
  });
  it("el valor de la opción del selector lleva la temporada solo entre temporadas", () => {
    expect(clubOption(2305, 2024, false)).toBe("2305");
    expect(clubOption(2305, 2024, true)).toBe("2305@2024");
  });
});

describe("sideName, duelTitle y swapNote", () => {
  it("entre temporadas el nombre lleva la temporada; en una sola, no", () => {
    expect(sideName("Universitario", 2024, true)).toBe("Universitario 2024");
    expect(sideName("Universitario", 2024, false)).toBe("Universitario");
  });
  it("el título distingue los dos lados del mismo club", () => {
    expect(duelTitle("Universitario", 2024, "Universitario", 2026)).toBe("Universitario 2024 vs Universitario 2026");
    expect(duelTitle("Universitario", 2026, "Alianza Lima", 2026)).toBe("Universitario vs Alianza Lima");
    expect(duelTitle("Universitario", 2025, "Alianza Lima", 2026)).toBe("Universitario 2025 vs Alianza Lima 2026");
  });
  it("la nota del color cambiado explica por qué según sea el mismo club o un rival", () => {
    expect(swapNote(true)).toBe("Color distinto al de su club para distinguir las dos temporadas");
    expect(swapNote(false)).toBe("Color distinto al de su club para no confundirlo con el rival");
  });
});

describe("otherSeason", () => {
  it("propone la temporada anterior más cercana y, si no hay, la siguiente", () => {
    expect(otherSeason([2026, 2025, 2024], 2026)).toBe(2025);
    expect(otherSeason([2026, 2025, 2024], 2024)).toBe(2025);
    expect(otherSeason([2024, 2026, 2025], 2026)).toBe(2025);
  });
  it("sin otra temporada no hay propuesta", () => {
    expect(otherSeason([2026], 2026)).toBeNull();
    expect(otherSeason([], 2026)).toBeNull();
  });
});

describe("perSideLeague", () => {
  const general = { condition: "general" as const, altitude: "todas" as const };
  const base = { contexts: { a: general, b: general } };
  it("con el mismo contexto y la misma temporada hay un solo promedio de liga", () => {
    expect(perSideLeague(base)).toBe(false);
  });
  it("con contextos distintos, o entre temporadas, cada lado tiene el suyo", () => {
    expect(perSideLeague({ contexts: { a: general, b: { ...general, condition: "local" as const } } })).toBe(true);
    expect(perSideLeague({ ...base, seasons: { a: 2024, b: 2026 } })).toBe(true);
  });
});
