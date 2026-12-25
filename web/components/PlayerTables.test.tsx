import { readFileSync } from "fs";
import { join } from "path";
import { renderToStaticMarkup } from "react-dom/server";
import PlayerTables from "./PlayerTables";
import PlayerTablesBody from "./PlayerTablesBody";
import { asset } from "@/lib/api";
import { type PlayerTable, type PlayerTablesData, playerTablesView, type TableRow } from "@/lib/playerTables";

const club = { key: "7", name: "Club Falso", color: "#123456", crest: null, team_id: 7 };

function row(order: number, over: Partial<TableRow> = {}): TableRow {
  return { rank: order, order, player: { key: String(100 + order), name: `Jugador ${order}`, role: "G", age: 20 + order }, club, value: 1000 - order, extras: { matches: 30 - order }, ...over };
}

const many = (n: number) => Array.from({ length: n }, (_, index) => row(index + 1));

function table(rows: TableRow[], over: Partial<PlayerTable> = {}): PlayerTable {
  return {
    id: "minutos",
    title: "Más minutos jugados",
    kind: "player",
    metric: { key: "minutes", label: "Minutos", unit: "min", decimals: 0, higher_is_better: true },
    extras: [{ key: "matches", label: "PJ", decimals: 0 }],
    min_required: { minutes: 450, label: "mín. 450 minutos" },
    note: "Cuenta la fase regular.",
    rows,
    ...over,
  };
}

function data(over: Partial<PlayerTablesData> = {}): PlayerTablesData {
  return { league: "liga-1", season: 2026, sections: [{ id: "minutos", title: "Minutos y partidos", tables: [table(many(3))] }], unavailable: [], notes: [], ...over };
}

const html = (input: PlayerTablesData | null | undefined, subtitle?: string) => renderToStaticMarkup(<PlayerTables data={input} subtitle={subtitle} />);

describe("PlayerTables: sin nada que mostrar", () => {
  it.each([null, undefined, {} as PlayerTablesData, data({ sections: [] })])("no pinta nada ni lanza (%#)", (input) => {
    expect(html(input)).toBe("");
  });
});

describe("PlayerTables: estructura de cada tabla", () => {
  const markup = html(data(), "Temporada 2026");
  it("título como caption, mínimo y nota visibles, cabeceras con scope y el nombre como cabecera de fila", () => {
    expect(markup).toContain("<caption");
    expect(markup).toMatch(/<caption[^>]*>.*Más minutos jugados.*mín\. 450 minutos.*<\/caption>/);
    expect(markup).toContain("Cuenta la fase regular.");
    expect(markup).toContain('<th scope="col"');
    expect(markup).toContain('<th scope="row"');
    expect(markup.match(/<th scope="col"/g)).toHaveLength(4); // puesto, jugador, minutos y la columna secundaria
    expect(markup).toContain("Minutos (min)");
    expect(markup).toContain(">PJ<");
  });
  it("la nota describe la tabla (aria-describedby apunta a ella)", () => {
    const described = /<table id="([^"]+)" aria-describedby="([^"]+)"/.exec(markup);
    expect(described).not.toBeNull();
    expect(markup).toContain(`<p id="${described![2]}"`);
  });
  it("encabezado de la sección con su subtítulo y la cuadrícula de dos columnas en escritorio (una en pantallas angostas)", () => {
    expect(markup).toContain('<section id="jugadores"');
    expect(markup).toMatch(/<h2[^>]*>Jugadores<\/h2>/);
    expect(markup).toContain("Temporada 2026");
    expect(markup).toContain("grid grid-cols-1 items-start gap-4 xl:grid-cols-2");
    expect(markup).toContain("overflow-x-auto"); // la tabla se desplaza si no cabe
  });
  it("usa solo los colores del tema: ni colores sueltos en las clases ni en los estilos del texto", () => {
    expect(markup).not.toMatch(/(?:text|bg|border)-\[#/);
    expect(markup).not.toMatch(/style="[^"]*color:/);
  });
});

describe("PlayerTables: «Ver más»", () => {
  const long = html(data({ sections: [{ id: "minutos", title: "Minutos", tables: [table(many(25))] }] }));
  it("cerrada, el HTML lleva solo las 10 primeras filas: las otras 15 viajan en los datos, no en el HTML", () => {
    expect(long.match(/<tr class="border-t border-line first:border-0"/g)).toHaveLength(10);
    expect(long).toContain("Jugador 10");
    expect(long).not.toContain("Jugador 11");
    expect(long).not.toContain("data-extra");
  });
  it("el botón informa su estado, apunta a la tabla, dice de cuál es y va fuera de ella", () => {
    expect(long).toContain('<table id="jugadores-tabla-minutos-minutos"');
    expect(long).toMatch(/<button[^>]*aria-expanded="false"[^>]*aria-controls="jugadores-tabla-minutos-minutos"[^>]*>Ver 15 más<span class="sr-only"> filas de Más minutos jugados<\/span><\/button>/);
    expect(long.indexOf("<button")).toBeGreaterThan(long.indexOf("</table>"));
  });
  it("abierta (`initiallyOpen`), todas las filas en orden y el botón pasa a «Ver menos» con aria-expanded verdadero", () => {
    const view = playerTablesView(data({ sections: [{ id: "minutos", title: "Minutos", tables: [table(many(25))] }] }))!;
    const open = renderToStaticMarkup(<PlayerTablesBody view={view} initiallyOpen />);
    expect(open.match(/<tr class="border-t border-line first:border-0"/g)).toHaveLength(25);
    expect(open.indexOf("Jugador 25")).toBeGreaterThan(open.indexOf("Jugador 11"));
    expect(open).toMatch(/<button[^>]*aria-expanded="true"[^>]*>Ver menos<span class="sr-only"> filas de Más minutos jugados<\/span><\/button>/);
  });
  it("con 10 filas o menos no hay botón", () => {
    const short = html(data({ sections: [{ id: "minutos", title: "Minutos", tables: [table(many(10))] }] }));
    expect(short).not.toContain("<button");
  });
});

describe("PlayerTables: contenido de las filas", () => {
  it("Liga 1: el jugador y el club enlazan a sus fichas; la posición lleva su nombre completo", () => {
    const markup = html(data());
    expect(markup).toContain('href="/jugadores/101-jugador-1?season=2026"');
    expect(markup).toContain('href="/equipos/7-club-falso?season=2026"');
    expect(markup).toContain('title="Arquero"');
    expect(markup).toContain("21 años");
  });
  it("Liga 2 y 3: el jugador va en texto plano (no hay ficha) y el club enlaza a su pantalla de la temporada", () => {
    const markup = html(data({ league: "liga-2", sections: [{ id: "m", title: "M", tables: [table([row(1, { club: { key: "club-falso", name: "Club Falso", color: null, crest: null } })], { id: "t" })] }] }));
    expect(markup).not.toContain("/jugadores/");
    expect(markup).toContain("Jugador 1");
    expect(markup).toContain('href="/liga-2/2026/clubes/club-falso"');
  });
  it("una tabla de clubes pone el club en la celda principal y rotula la columna «Club»", () => {
    const markup = html(data({ sections: [{ id: "c", title: "Clubes", tables: [table([row(1, { player: null }), row(2, { player: null })], { kind: "club" })] }] }));
    expect(markup).toMatch(/<th scope="col"[^>]*>Club<\/th>/);
    expect(markup).not.toContain("Jugador 1");
    expect(markup.match(/<th scope="row"/g)).toHaveLength(2);
  });
  it("los empates repiten el puesto y lo dicen en el título de la celda y para lectores de pantalla", () => {
    const rows = [1, 2, 2, 4].map((rank, index) => row(index + 1, { rank }));
    const markup = html(data({ sections: [{ id: "m", title: "M", tables: [table(rows)] }] }));
    expect(markup.match(/title="Empatado en el 2\.º puesto"/g)).toHaveLength(2);
    expect(markup).toContain("(Empatado en el 2.º puesto)");
  });
  it("la cifra va destacada, con sus decimales y sin unidad repetida; un dato que falta es un guion", () => {
    const markup = html(
      data({
        sections: [{ id: "m", title: "M", tables: [table([row(1, { value: 33.456, extras: {} })], { metric: { key: "age", label: "Edad", unit: "años", decimals: 1, higher_is_better: true } })] }],
      }),
    );
    expect(markup).toContain("Edad (años)");
    expect(markup).toContain('font-semibold text-ink">33,5</td>');
    expect(markup).toContain(">—</td>"); // la columna secundaria sin cifra
  });
  it("una tabla sin filas explica por qué en vez de quedar en blanco", () => {
    expect(html(data({ sections: [{ id: "m", title: "M", tables: [table([])] }] }))).toContain("Aún sin filas: ninguno cumple mín. 450 minutos.");
  });
});

describe("PlayerTables: índice, no disponible y nota", () => {
  const markup = html(
    data({
      sections: [
        { id: "minutos", title: "Minutos y partidos", tables: [table(many(3))] },
        { id: "edad", title: "Edad", tables: [table(many(3), { id: "edad" })] },
      ],
      unavailable: [{ id: "tarjetas", title: "Tarjetas", reason: "Esta liga no registra tarjetas." }],
      notes: ["Los minutos cuentan la fase regular.", "Un empate comparte el puesto."],
    }),
  );
  it("el índice enlaza a anclas del mismo documento (sin Link: no navega ni toca el foco ni el scroll del sitio)", () => {
    expect(markup).toMatch(/<nav id="jugadores-indice" aria-label="Secciones de jugadores"/);
    expect(markup).toContain('href="#jugadores-sec-minutos"');
    expect(markup).toContain('href="#jugadores-sec-edad"');
    expect(markup).toContain('href="#jugadores-no-disponible"');
    expect(markup).toContain('<section id="jugadores-sec-edad"');
    expect(markup).toContain('href="#jugadores-indice"'); // «Ir al índice» desde cada sección
  });
  it("con una sola sección no hace falta índice", () => {
    expect(html(data())).not.toContain("jugadores-indice");
  });
  it("«No disponible» dice qué falta y por qué", () => {
    expect(markup).toContain('<section id="jugadores-no-disponible"');
    expect(markup).toMatch(/<dt[^>]*>Tarjetas<\/dt><dd[^>]*>Esta liga no registra tarjetas\.<\/dd>/);
  });
  it("las notas van en una sola nota metodológica, al final", () => {
    expect(markup.match(/Nota metodológica de jugadores/g)).toHaveLength(1);
    expect(markup).toContain("Los minutos cuentan la fase regular.");
    expect(markup).toContain("Un empate comparte el puesto.");
    expect(markup.indexOf("Nota metodológica de jugadores")).toBeGreaterThan(markup.indexOf("No disponible"));
    expect(markup.endsWith("</p></div></section></section>")).toBe(true);
  });
  it("sin notas no hay nota", () => {
    expect(html(data())).not.toContain("Nota metodológica");
  });
});

describe("PlayerTables: la web no nombra fuentes de datos", () => {
  it("ni en títulos, notas, motivos ni mínimos, aunque la API los traiga", () => {
    const dirty = "SofaScore, DeChalaca y Transfermarkt";
    const markup = html(
      data({
        sections: [{ id: "m", title: dirty, tables: [table(many(2), { title: dirty, note: dirty, min_required: { minutes: 450, label: dirty } })] }],
        unavailable: [{ id: "u", title: dirty, reason: dirty }],
        notes: [dirty],
      }),
    );
    expect(markup).not.toMatch(/sofascore|dechalaca|transfermarkt/i);
  });
});

describe("PlayerTables: peso de la página", () => {
  const read = (name: string) => readFileSync(join(__dirname, name), "utf8");
  const code = (name: string) => read(name).replace(/\/\*[\s\S]*?\*\//g, ""); // sin los comentarios
  it("el componente de servidor solo arma datos: entrega la vista al de cliente y no le pasa elementos ya pintados", () => {
    // Lo que el servidor pinta como elementos viaja dos veces en la respuesta (HTML y datos de la página): la sección llegó a hacer pesar /estadisticas 4,6 MB. Un componente de cliente que recibe solo datos los manda una vez.
    expect(read("PlayerTablesBody.tsx").startsWith('"use client"')).toBe(true);
    expect(code("PlayerTables.tsx")).toMatch(/<PlayerTablesBody view=\{view\} subtitle=\{subtitle\} \/>/);
    expect(code("PlayerTables.tsx")).not.toMatch(/<\/PlayerTablesBody>|<table|<tr\b/);
  });
  it("el componente de cliente no calcula direcciones de la API (no ve la variable del servidor): no usa `Crest` ni `asset`", () => {
    expect(code("PlayerTablesBody.tsx")).not.toMatch(/\bCrest\b|\basset\(/);
  });
  it("el escudo sale con la dirección que armó el servidor (`asset`), también en el HTML del cliente", () => {
    const withCrest = html(data({ sections: [{ id: "a", title: "A", tables: [table([row(1, { club: { ...club, crest: "/assets/teams/7.png" } })])] }] }));
    expect(withCrest).toContain(`src="${asset("/assets/teams/7.png")}"`);
    expect(withCrest).toContain('loading="lazy"');
  });
  it("51 tablas de 25 filas: el HTML solo lleva 10 por tabla y cada fila pesa poco", () => {
    const tables = Array.from({ length: 51 }, (_, index) => table(many(25), { id: `t${index}`, title: `Tabla ${index}` }));
    const markup = html(data({ sections: [{ id: "grande", title: "Grande", tables }] }));
    expect(markup.match(/<tr class="border-t/g)).toHaveLength(51 * 10);
    expect(markup.length / (51 * 10)).toBeLessThan(1500); // bytes por fila visible (con escudo de iniciales); hoy ~1.100
  });
  it("el índice y los encabezados de sección admiten el foco por código (tabindex -1) y sus enlaces llevan al encabezado", () => {
    const markup = html(data({ sections: [{ id: "a", title: "A", tables: [table(many(2))] }, { id: "b", title: "B", tables: [table(many(2), { id: "b" })] }], unavailable: [{ id: "u", title: "U", reason: "r" }] }));
    expect(markup).toMatch(/<nav id="jugadores-indice"[^>]*tabindex="-1"/);
    expect(markup).toMatch(/<h3 id="jugadores-sec-a-titulo" tabindex="-1"/);
    expect(markup).toMatch(/<h3 id="jugadores-no-disponible-titulo" tabindex="-1"/);
    expect(markup).toContain('href="#jugadores-sec-a"');
    expect(markup).toContain('href="#jugadores-indice"');
  });
});
