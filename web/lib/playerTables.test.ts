import {
  ageText,
  anchorId,
  captionText,
  clubLinkHref,
  columnLabel,
  DEFAULT_ROWS,
  emptyText,
  extraText,
  hasPlayerTables,
  jumpsInPage,
  LESS_LABEL,
  minimumText,
  moreLabel,
  ordinal,
  type PlayerTable,
  type PlayerTablesData,
  playerHref,
  playerTablesSeason,
  playerTablesSubtitle,
  playerTablesView,
  publicText,
  rankText,
  roleView,
  showsAge,
  sortedRows,
  splitRows,
  type TableRow,
  tieText,
  valueText,
  visibleRows,
} from "./playerTables";

const club = (key = "club-falso", name = "Club Falso") => ({ key, name, color: "#123456", crest: null });

/** Una fila inventada: el jugador se llama «Jugador N» y su puesto es el que se pida. */
function row(order: number, over: Partial<TableRow> = {}): TableRow {
  return { rank: order, order, player: { key: String(100 + order), name: `Jugador ${order}`, role: "D", age: 20 + order }, club: club(), value: 1000 - order, extras: { matches: 30 - order }, ...over };
}

function table(over: Partial<PlayerTable> = {}, rows: TableRow[] = [row(1), row(2), row(3)]): PlayerTable {
  return {
    id: "minutos",
    title: "Más minutos jugados",
    kind: "player",
    metric: { key: "minutes", label: "Minutos", unit: "min", decimals: 0, higher_is_better: true },
    extras: [{ key: "matches", label: "PJ", decimals: 0 }],
    min_required: null,
    note: null,
    rows,
    ...over,
  };
}

function data(over: Partial<PlayerTablesData> = {}): PlayerTablesData {
  return { league: "liga-1", season: 2026, sections: [{ id: "minutos", title: "Minutos y partidos", tables: [table()] }], unavailable: [], notes: [], ...over };
}

const many = (n: number) => Array.from({ length: n }, (_, index) => row(index + 1));

describe("valueText", () => {
  it("usa la coma decimal y los decimales de la métrica", () => {
    expect(valueText({ decimals: 0, unit: "min" }, 2340)).toBe("2340");
    expect(valueText({ decimals: 1, unit: "años" }, 33.456)).toBe("33,5");
    expect(valueText({ decimals: 2, unit: "" }, 0.5)).toBe("0,50");
    expect(valueText({ decimals: 3, unit: "" }, 1)).toBe("1,000");
  });
  it("«%» se pega al número y el resto de unidades no se repite en cada valor", () => {
    expect(valueText({ decimals: 1, unit: "%" }, 62.5)).toBe("62,5 %");
    expect(valueText({ decimals: 0, unit: "min" }, 450)).toBe("450");
  });
  it("sin dato es un guion, no un cero; unos decimales raros no rompen nada", () => {
    expect(valueText({ decimals: 1, unit: "%" }, null)).toBe("—");
    expect(valueText({ decimals: 1, unit: "" }, undefined)).toBe("—");
    expect(valueText({ decimals: 1, unit: "" }, Number.NaN)).toBe("—");
    expect(valueText({ decimals: 1, unit: "" }, Number.POSITIVE_INFINITY)).toBe("—");
    expect(valueText({ decimals: undefined as unknown as number, unit: "" }, 3.7)).toBe("4");
    expect(valueText({ decimals: -2, unit: "" }, 3.7)).toBe("4");
    expect(valueText(null, 2)).toBe("2");
  });
});

describe("columnLabel y extraText", () => {
  it("el encabezado lleva la unidad entre paréntesis salvo que ya la diga o sea «%»", () => {
    expect(columnLabel({ label: "Minutos jugados", unit: "min" })).toBe("Minutos jugados (min)");
    expect(columnLabel({ label: "Edad", unit: "años" })).toBe("Edad (años)");
    expect(columnLabel({ label: "Partidos jugados", unit: "partidos" })).toBe("Partidos jugados");
    expect(columnLabel({ label: "Partidos", unit: "Partidos" })).toBe("Partidos");
    expect(columnLabel({ label: "Goles por 90", unit: "por 90" })).toBe("Goles por 90");
    expect(columnLabel({ label: "Goles por 90 minutos", unit: "por 90" })).toBe("Goles por 90 minutos");
    expect(columnLabel({ label: "Goles", unit: "por 90" })).toBe("Goles (por 90)");
    expect(columnLabel({ label: "Edad media", unit: "años" })).toBe("Edad media (años)");
    expect(columnLabel({ label: "Porterías a cero", unit: "" })).toBe("Porterías a cero");
    expect(columnLabel({ label: "Efectividad", unit: "%" })).toBe("Efectividad");
  });
  it("una columna secundaria usa sus propios decimales; si falta en la fila, un guion", () => {
    const r = row(1, { extras: { matches: 28, per90: 0.4567 } });
    expect(extraText({ key: "matches", decimals: 0 }, r)).toBe("28");
    expect(extraText({ key: "per90", decimals: 2 }, r)).toBe("0,46");
    expect(extraText({ key: "otra", decimals: 0 }, r)).toBe("—");
    expect(extraText({ key: "matches", decimals: 0 }, { extras: undefined as unknown as Record<string, number> })).toBe("—");
  });
});

describe("puestos y empates", () => {
  const rows = [1, 2, 2, 4].map((rank, index) => row(index + 1, { rank }));
  it("el ordinal y el puesto", () => {
    expect(ordinal(2)).toBe("2.º");
    expect(rankText(2)).toBe("2");
    expect(rankText(null)).toBe("—");
  });
  it("las filas empatadas lo dicen («2.º») y las que tienen puesto propio no", () => {
    expect(rows.map((item) => tieText(item, rows))).toEqual([null, "Empatado en el 2.º puesto", "Empatado en el 2.º puesto", null]);
  });
  it("cuenta los empatados que todavía no se ven (la fila 10 empata con la 11)", () => {
    const long = many(12).map((item, index) => ({ ...item, rank: index >= 9 ? 10 : index + 1 }));
    expect(tieText(long[9], long)).toBe("Empatado en el 10.º puesto");
    expect(tieText(long[11], long)).toBe("Empatado en el 10.º puesto");
    expect(tieText(long[0], long)).toBeNull();
  });
});

describe("filas a mostrar y «Ver más»", () => {
  it("se ven 10 de entrada y el resto queda tras «Ver más»", () => {
    const { shown, more } = splitRows(many(25));
    expect(DEFAULT_ROWS).toBe(10);
    expect(shown).toHaveLength(10);
    expect(more).toHaveLength(15);
    expect(shown[9].order).toBe(10);
    expect(more[0].order).toBe(11);
  });
  it("con 10 o menos no hay nada que desplegar", () => {
    expect(splitRows(many(10)).more).toEqual([]);
    expect(splitRows(many(3)).shown).toHaveLength(3);
    expect(splitRows([]).shown).toEqual([]);
  });
  it("el límite se puede cambiar y uno absurdo no rompe", () => {
    expect(splitRows(many(8), 5).more).toHaveLength(3);
    expect(splitRows(many(8), -3).shown).toEqual([]);
  });
  it("el botón dice cuántas filas faltan y cómo se vuelve a cerrar", () => {
    expect(moreLabel(15)).toBe("Ver 15 más");
    expect(moreLabel(1)).toBe("Ver 1 más");
    expect(LESS_LABEL).toBe("Ver menos");
  });
  it("las filas salen en el orden de la API (`order`) sin tocar la lista recibida", () => {
    const input = [row(3), row(1), row(2)];
    expect(sortedRows(input).map((item) => item.order)).toEqual([1, 2, 3]);
    expect(input.map((item) => item.order)).toEqual([3, 1, 2]);
    expect(sortedRows(null)).toEqual([]);
    expect(sortedRows(undefined)).toEqual([]);
    expect(sortedRows([null as unknown as TableRow, row(1)])).toHaveLength(1);
  });
});

describe("mínimo, nota de orden y tabla vacía", () => {
  it("el mínimo se dice como lo trae la API y, sin texto, con los minutos", () => {
    expect(minimumText({ minutes: 450, label: "mín. 450 minutos" })).toBe("mín. 450 minutos");
    expect(minimumText({ minutes: 900 })).toBe("mín. 900 minutos");
    expect(minimumText(null)).toBeNull();
    expect(minimumText({})).toBeNull();
  });
  it("la línea bajo el título junta el mínimo y avisa solo cuando menos es mejor", () => {
    expect(captionText(table())).toBeNull();
    expect(captionText(table({ min_required: { minutes: 450, label: "mín. 450 minutos" } }))).toBe("mín. 450 minutos");
    expect(captionText(table({ metric: { key: "ga", label: "Goles recibidos", unit: "", decimals: 2, higher_is_better: false }, min_required: { minutes: 450, label: "mín. 450 minutos" } }))).toBe("mín. 450 minutos · menos es mejor");
    expect(captionText(table({ metric: { key: "ga", label: "Goles recibidos", unit: "", decimals: 2, higher_is_better: false } }))).toBe("menos es mejor");
  });
  it("una tabla sin filas dice por qué", () => {
    expect(emptyText({ min_required: { minutes: 450, label: "mín. 450 minutos" } })).toBe("Aún sin filas: ninguno cumple mín. 450 minutos.");
    expect(emptyText({ min_required: null })).toBe("Aún sin filas en esta tabla.");
  });
});

describe("jugador: posición, edad y enlaces", () => {
  it("la posición abreviada y completa; una desconocida, nada", () => {
    expect(roleView("G")).toEqual({ short: "ARQ", label: "Arquero" });
    expect(roleView("F")).toEqual({ short: "DEL", label: "Delantero" });
    expect(roleView(null)).toBeNull();
    expect(roleView("X")).toBeNull();
  });
  it("la edad en años; sin edad (o 0), nada", () => {
    expect(ageText(34)).toBe("34 años");
    expect(ageText(null)).toBeNull();
    expect(ageText(0)).toBeNull();
  });
  it("la edad no se repite en una tabla que ya es de edad", () => {
    expect(showsAge(table())).toBe(true);
    expect(showsAge(table({ metric: { key: "age", label: "Edad", unit: "años", decimals: 1, higher_is_better: true } }))).toBe(false);
    expect(showsAge(table({ extras: [{ key: "edad", label: "Edad", decimals: 0 }] }))).toBe(false);
  });
  it("Liga 1 enlaza la ficha con el id numérico; la carrera abre «todas»", () => {
    expect(playerHref("liga-1", 2026, { key: "42", name: "Jugador Uno" })).toBe("/jugadores/42-jugador-uno?season=2026");
    expect(playerHref("liga-1", 0, { key: "42", name: "Jugador Uno" })).toBe("/jugadores/42-jugador-uno?season=todas");
  });
  it("sin ficha de jugador (Liga 2 y 3) o con una clave que no es un id, texto plano", () => {
    expect(playerHref("liga-2", 2026, { key: "42", name: "Jugador Uno" })).toBeNull();
    expect(playerHref("liga-3", 2026, { key: "jugador-uno", name: "Jugador Uno" })).toBeNull();
    expect(playerHref("liga-1", 2026, { key: "abc", name: "Jugador Uno" })).toBeNull();
    expect(playerHref("liga-1", 2026, null)).toBeNull();
  });
  it("el club: Liga 1 usa team_id o una clave numérica; Liga 2 y 3 su ficha de la temporada", () => {
    expect(clubLinkHref("liga-1", 2026, { key: "x", name: "Club Falso", team_id: 7 })).toBe("/equipos/7-club-falso?season=2026");
    expect(clubLinkHref("liga-1", 2026, { key: "7", name: "Club Falso" })).toBe("/equipos/7-club-falso?season=2026");
    expect(clubLinkHref("liga-1", 0, { key: "7", name: "Club Falso" })).toBe("/equipos/7-club-falso");
    expect(clubLinkHref("liga-1", 2026, { key: "club-falso", name: "Club Falso" })).toBeNull();
    expect(clubLinkHref("liga-2", 2026, { key: "club-falso", name: "Club Falso" })).toBe("/liga-2/2026/clubes/club-falso");
    expect(clubLinkHref("liga-3", 2025, { key: "club falso", name: "Club Falso" })).toBe("/liga-3/2025/clubes/club%20falso");
    expect(clubLinkHref("otra", 2026, { key: "club-falso", name: "Club Falso" })).toBeNull();
    expect(clubLinkHref("liga-1", 2026, null)).toBeNull();
  });
});

describe("anclas", () => {
  it("quedan en minúsculas, sin tildes ni símbolos", () => {
    expect(anchorId("jugadores-sec", "Porterías a cero")).toBe("jugadores-sec-porterias-a-cero");
    expect(anchorId("jugadores-sec", "")).toBe("jugadores-sec-x");
  });
});

describe("playerTablesView: lo que se pinta", () => {
  it("una respuesta completa arma secciones, tablas, filas formateadas e índice", () => {
    const view = playerTablesView(
      data({
        sections: [
          { id: "minutos", title: "Minutos y partidos", tables: [table({ min_required: { minutes: 450, label: "mín. 450 minutos" }, note: "Solo titulares." }, many(12))] },
          { id: "edad", title: "Edad", tables: [table({ id: "mayor-edad", title: "Mayor edad", metric: { key: "age", label: "Edad", unit: "años", decimals: 1, higher_is_better: true } })] },
        ],
        unavailable: [{ id: "tarjetas", title: "Tarjetas", reason: "Esta liga no registra tarjetas." }],
        notes: ["Los minutos cuentan los de la fase regular.", "Un empate comparte puesto."],
      }),
    );
    expect(view).not.toBeNull();
    expect(view!.index.map((entry) => entry.title)).toEqual(["Minutos y partidos", "Edad", "No disponible"]);
    expect(view!.index.map((entry) => entry.anchor)).toEqual(["jugadores-sec-minutos", "jugadores-sec-edad", "jugadores-no-disponible"]);
    const minutes = view!.sections[0].tables[0];
    expect(minutes.title).toBe("Más minutos jugados");
    expect(minutes.valueHeader).toBe("Minutos (min)");
    expect(minutes.extraHeaders).toEqual(["PJ"]);
    expect(minutes.caption).toBe("mín. 450 minutos");
    expect(minutes.note).toBe("Solo titulares.");
    expect(minutes.rows).toHaveLength(12);
    expect(minutes.rows.filter((item) => item.extra)).toHaveLength(2);
    expect(minutes.hidden).toBe(2);
    expect(minutes.more).toBe("Ver 2 más");
    expect(minutes.rows[0]).toMatchObject({ rank: "1", top: true, value: "999", extras: ["29"], extra: false });
    expect(minutes.rows[0].player).toMatchObject({ name: "Jugador 1", href: "/jugadores/101-jugador-1?season=2026", age: "21 años", role: { short: "DEF", label: "Defensa" } });
    expect(minutes.rows[0].club).toMatchObject({ name: "Club Falso", href: null }); // la clave «club-falso» no es un id de equipo de Liga 1
    expect(view!.sections[1].tables[0].rows[0].player?.age).toBeNull(); // la tabla ya es de edad
    expect(view!.unavailable).toEqual([{ id: "tarjetas", title: "Tarjetas", reason: "Esta liga no registra tarjetas." }]);
    expect(view!.notes).toHaveLength(2);
  });

  it("las filas de más de 10 quedan marcadas y las 10 primeras no", () => {
    const rows = playerTablesView(data({ sections: [{ id: "a", title: "A", tables: [table({}, many(25))] }] }))!.sections[0].tables[0].rows;
    expect(rows.slice(0, 10).every((item) => !item.extra)).toBe(true);
    expect(rows.slice(10).every((item) => item.extra)).toBe(true);
    expect(rows).toHaveLength(25);
    expect(new Set(rows.map((item) => item.key)).size).toBe(25);
  });

  it("una tabla de clubes no tiene jugador: el club es la celda principal", () => {
    const view = playerTablesView(
      data({ league: "liga-2", sections: [{ id: "clubes", title: "Clubes", tables: [table({ kind: "club" }, [row(1, { player: null }), row(2, { player: null })])] }] }),
    )!;
    const first = view.sections[0].tables[0].rows[0];
    expect(first.player).toBeNull();
    expect(first.club.href).toBe("/liga-2/2026/clubes/club-falso");
    expect(view.sections[0].tables[0].kind).toBe("club");
  });

  it("sin jugador en una fila de una tabla de jugadores, también se muestra el club", () => {
    const view = playerTablesView(data({ sections: [{ id: "a", title: "A", tables: [table({}, [row(1, { player: null })])] }] }))!;
    expect(view.sections[0].tables[0].rows[0].player).toBeNull();
  });

  it("las columnas secundarias pasan de tres: se descartan las que sobran", () => {
    const extras = ["a", "b", "c", "d", "e"].map((key) => ({ key, label: key.toUpperCase(), decimals: 0 }));
    const rows = [row(1, { extras: { a: 1, b: 2, c: 3, d: 4, e: 5 } })];
    const view = playerTablesView(data({ sections: [{ id: "a", title: "A", tables: [table({ extras }, rows)] }] }))!;
    expect(view.sections[0].tables[0].extraHeaders).toEqual(["A", "B", "C"]);
    expect(view.sections[0].tables[0].rows[0].extras).toEqual(["1", "2", "3"]);
  });

  it("una tabla sin filas sigue (con su explicación) pero una sección sin tablas no", () => {
    const view = playerTablesView(
      data({ sections: [{ id: "vacia", title: "Vacía", tables: [] }, { id: "a", title: "A", tables: [table({ min_required: { minutes: 900, label: "mín. 900 minutos" } }, [])] }] }),
    )!;
    expect(view.sections.map((section) => section.id)).toEqual(["a"]);
    expect(view.sections[0].tables[0].rows).toEqual([]);
    expect(view.sections[0].tables[0].empty).toBe("Aún sin filas: ninguno cumple mín. 900 minutos.");
    expect(view.index).toHaveLength(1);
  });

  it("solo «No disponible» también es algo que mostrar", () => {
    const view = playerTablesView(data({ sections: [], unavailable: [{ id: "a", title: "Posiciones", reason: "Esta liga no las registra." }] }))!;
    expect(view.sections).toEqual([]);
    expect(view.index).toEqual([{ anchor: "jugadores-no-disponible", title: "No disponible" }]);
  });

  it("los ids repetidos no chocan en el HTML", () => {
    const view = playerTablesView(data({ sections: [{ id: "a", title: "A", tables: [table(), table()] }, { id: "a", title: "A bis", tables: [table()] }] }))!;
    const anchors = [...view.sections.map((section) => section.anchor), ...view.sections.flatMap((section) => section.tables.map((item) => item.anchor))];
    expect(new Set(anchors).size).toBe(anchors.length);
  });
});

describe("respuestas vacías o con otra forma: nada que mostrar y ningún error", () => {
  it.each([
    ["null", null],
    ["undefined", undefined],
    ["un objeto vacío", {}],
    ["un texto", "hola"],
    ["secciones nulas", { league: "liga-1", season: 2026, sections: null, unavailable: null, notes: null }],
    ["secciones vacías", data({ sections: [], unavailable: [], notes: [] })],
    ["una sección sin tablas", data({ sections: [{ id: "a", title: "A", tables: [] }] })],
    ["una sección sin la lista de tablas", data({ sections: [{ id: "a", title: "A" } as unknown as PlayerTablesData["sections"][number]] })],
    ["tablas sin métrica", data({ sections: [{ id: "a", title: "A", tables: [{ id: "x", title: "X", rows: [] } as unknown as PlayerTable] }] })],
    ["tablas nulas", data({ sections: [{ id: "a", title: "A", tables: [null as unknown as PlayerTable] }] })],
    ["solo notas", data({ sections: [], notes: ["Algo."] })],
  ])("%s", (_name, input) => {
    expect(playerTablesView(input as PlayerTablesData | null | undefined)).toBeNull();
    expect(hasPlayerTables(input as PlayerTablesData | null | undefined)).toBe(false);
  });

  it("hasPlayerTables dice que sí cuando hay una tabla", () => {
    expect(hasPlayerTables(data())).toBe(true);
  });
});

describe("la web no nombra fuentes de datos", () => {
  it("publicText las cambia por «la fuente» en cualquier texto de la API", () => {
    expect(publicText("Dato de SofaScore.")).toBe("Dato de la fuente de respaldo.");
    expect(publicText("según dechalaca.com")).toBe("según la fuente");
    expect(publicText("edad de Transfermarkt.")).toBe("edad de la fuente.");
    expect(publicText("Transfermarkt.com y SOFASCORE")).toBe("la fuente y la fuente de respaldo");
    expect(publicText(null)).toBe("");
  });
  it("ningún texto de la vista las lleva: títulos, encabezados, notas, motivos y mínimo", () => {
    const dirty = "SofaScore, DeChalaca y Transfermarkt";
    const view = playerTablesView(
      data({
        sections: [
          {
            id: "a",
            title: dirty,
            tables: [table({ title: dirty, note: dirty, min_required: { minutes: 450, label: dirty }, extras: [{ key: "matches", label: dirty, decimals: 0 }], metric: { key: "m", label: dirty, unit: "min", decimals: 0, higher_is_better: true } })],
          },
        ],
        unavailable: [{ id: "u", title: dirty, reason: dirty }],
        notes: [dirty],
      }),
    )!;
    expect(JSON.stringify(view)).not.toMatch(/sofascore|dechalaca|transfermarkt/i);
  });
});

describe("temporada de las tablas de Liga 1", () => {
  it("con un año elegido, ese año", () => {
    expect(playerTablesSeason(2024, [2026, 2025, 2024])).toBe(2024);
    expect(playerTablesSeason(2026, [2026, 2025])).toBe(2026);
  });
  it("en la carrera usa la más reciente de las pestañas de año, sin importar el orden", () => {
    expect(playerTablesSeason(0, [2022, 2026, 2024])).toBe(2026);
    expect(playerTablesSeason(0, [2027, 2026])).toBe(2027);
  });
  it("en la carrera y sin pestañas (o con basura) pide 0 y no rompe", () => {
    expect(playerTablesSeason(0, [])).toBe(0);
    expect(playerTablesSeason(0, [Number.NaN, 0, -3])).toBe(0);
  });
  it("el subtítulo dice la temporada y, solo si venía de la carrera, que las tablas son de un año", () => {
    expect(playerTablesSubtitle(2025, 2025)).toBe("Temporada 2025");
    expect(playerTablesSubtitle(0, 2026)).toBe("Temporada 2026. Las tablas de jugadores son de una temporada: elige un año arriba para verlas de otra.");
    expect(playerTablesSubtitle(0, 0)).toBe("Carrera");
  });
});

describe("filas visibles de una tabla (visibleRows)", () => {
  const view = playerTablesView(data({ sections: [{ id: "a", title: "A", tables: [table({}, many(25))] }] }))!.sections[0].tables[0];
  it("cerrada, las 10 primeras; abierta, todas y en el mismo orden", () => {
    expect(visibleRows(view.rows, false)).toHaveLength(10);
    expect(visibleRows(view.rows, false).map((row) => row.key)).toEqual(view.rows.slice(0, 10).map((row) => row.key));
    expect(visibleRows(view.rows, true)).toHaveLength(25);
    expect(visibleRows(view.rows, true).map((row) => row.key)).toEqual(view.rows.map((row) => row.key));
  });
  it("devuelve una lista nueva: no toca la recibida", () => {
    const before = view.rows.length;
    visibleRows(view.rows, false).pop();
    visibleRows(view.rows, true).pop();
    expect(view.rows).toHaveLength(before);
  });
  it("una tabla corta no tiene nada que abrir", () => {
    const short = playerTablesView(data())!.sections[0].tables[0];
    expect(short.hidden).toBe(0);
    expect(visibleRows(short.rows, false)).toHaveLength(short.rows.length);
  });
});

describe("escudos: la dirección la arma quien llama", () => {
  const withCrest = data({ sections: [{ id: "a", title: "A", tables: [table({}, [row(1, { club: { ...club(), crest: "/assets/teams/7.png" } }), row(2, { club: { ...club(), crest: null } })])] }] });
  it("sin resolver, la ruta tal cual; con un resolver, lo que este devuelva", () => {
    expect(playerTablesView(withCrest)!.sections[0].tables[0].rows[0].club.crest).toBe("/assets/teams/7.png");
    const resolved = playerTablesView(withCrest, (path) => (path ? `https://api.test${path}` : null))!.sections[0].tables[0].rows;
    expect(resolved[0].club.crest).toBe("https://api.test/assets/teams/7.png");
    expect(resolved[1].club.crest).toBeNull(); // sin escudo, nada (el componente pinta las iniciales)
  });
});

describe("clic en el índice (jumpsInPage)", () => {
  const click = { button: 0, ctrlKey: false, metaKey: false, shiftKey: false, altKey: false };
  it("el clic principal sin modificadores se resuelve en la página", () => {
    expect(jumpsInPage(click)).toBe(true);
  });
  it.each([
    ["Ctrl", { ctrlKey: true }],
    ["Cmd", { metaKey: true }],
    ["Mayús", { shiftKey: true }],
    ["Alt", { altKey: true }],
    ["botón central", { button: 1 }],
    ["botón derecho", { button: 2 }],
    ["ya cancelado", { defaultPrevented: true }],
  ])("con %s lo deja al navegador", (_name, over) => {
    expect(jumpsInPage({ ...click, ...over })).toBe(false);
  });
});
