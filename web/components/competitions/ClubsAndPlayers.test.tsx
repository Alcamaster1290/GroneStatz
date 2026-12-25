import { renderToStaticMarkup } from "react-dom/server";
import CompClubsIndex from "./CompClubsIndex";
import CompPlayerProfile, { eventsText } from "./CompPlayerProfile";
import CompPlayersIndex from "./CompPlayersIndex";
import { asset, type ApiResult } from "@/lib/api";
import type { CompClub, CompClubsView, CompPlayerMatch, CompPlayerRow, CompPlayersView, CompPlayerView } from "@/lib/competitionTypes";
import { PLAYERS_DEFAULT, type PlayersView } from "@/lib/competitionPlayers";

/* Datos de ejemplo tipados según el contrato §2 del plan 2026-12-22. `SCALE` es el valor real de la API (nombra la fuente): la web solo muestra su rango. */
const SCALE = "nota DeChalaca (0-20)";
/** Ruta de foto como la manda la API (esquema 1.7.0): la URL pública la arma `asset`. */
const PHOTO = "/assets/players/123456.jpg";

const ada: CompClub = { key: "ada-jaen", name: "ADA Jaén", color: "#b91c1c", crest: null };
const cusco: CompClub = { key: "cusco", name: "Cusco", color: null, crest: null };
const huaral: CompClub = { key: "union-huaral", name: "Unión Huaral", color: "#f2c94c", crest: null };

const CLUBS: CompClubsView = {
  liga: "liga-2",
  season: 2026,
  nota_escala: SCALE,
  clubs: [
    {
      club: ada,
      groups: [
        { phase: "f1", phase_name: "Fase 1", group: "A", name: "Grupo A", pos: 3, pj: 18, pts: 30, gf: 28, gc: 20, dg: 8 },
        { phase: "f2", phase_name: "Fase 2", group: "B", name: "Grupo B", pos: 1, pj: 4, pts: 10, gf: 5, gc: 1, dg: 4 },
      ],
      record: { pj: 22, g: 10, e: 5, p: 7, gf: 33, gc: 25, pts: 35 },
      players_used: 27,
      top_scorer: { player_key: "catashunga junior", player: "Catashunga Junior", goals: 9 },
      yellow: 41,
      red: 3,
    },
    {
      club: cusco,
      groups: [{ phase: "f1", phase_name: "Fase 1", group: "A", name: "Grupo A", pos: 1, pj: 18, pts: 40, gf: 30, gc: 10, dg: 20 }],
      record: { pj: 18, g: 12, e: 4, p: 2, gf: 30, gc: 10, pts: 40 },
      players_used: 22,
      top_scorer: null,
      yellow: 20,
      red: 0,
    },
  ],
};

const clubsHtml = (view = { orden: "nombre" as const, dir: "asc" as const }, data: CompClubsView | null = CLUBS) =>
  renderToStaticMarkup(<CompClubsIndex liga="liga-2" season={2026} latest={2026} tabs={[{ label: "2026", href: "/liga-2/2026/clubes", active: true }]} data={data} view={view} />);

describe("Clubes: tabla", () => {
  it("es una tabla con caption, cabeceras con scope y una fila por club enlazada a su página", () => {
    const html = clubsHtml();
    expect(html).toContain("<caption");
    expect(html.match(/scope="col"/g)).toHaveLength(11);
    expect(html.match(/scope="row"/g)).toHaveLength(2);
    expect(html).toContain('href="/liga-2/2026/clubes/ada-jaen"');
    expect(html).toContain('href="/liga-2/2026/clubes/cusco"');
    expect(html).toContain("2 clubes");
  });
  it("posición por grupo («3.º · Grupo A»), varias con su fase si jugó varias", () => {
    const html = clubsHtml();
    expect(html).toContain("3.º · Grupo A");
    expect(html).toContain("1.º · Grupo B");
    expect(html).toContain(" · Fase 2");
    expect(html).toContain("10-5-7");
  });
  it("el goleador enlaza a su ficha (player_key codificado); sin goleador lo dice", () => {
    const html = clubsHtml();
    expect(html).toContain('href="/liga-2/2026/jugadores/ada-jaen/catashunga%20junior"');
    expect(html).toContain("Catashunga Junior");
    expect(html).toContain("Sin goles");
  });
  it("cabeceras ordenables: aria-sort solo en la ordenada, y su enlace invierte el sentido", () => {
    const html = clubsHtml();
    expect(html.match(/aria-sort=/g)).toHaveLength(1);
    expect(html).toContain('aria-sort="ascending"');
    expect(html).toContain('href="/liga-2/2026/clubes?dir=desc"'); // el nombre ya ordenado: invierte
    expect(html).toContain('href="/liga-2/2026/clubes?orden=pts"'); // otra columna: su sentido de omisión
    const byPoints = clubsHtml({ orden: "pts", dir: "desc" } as never);
    expect(byPoints).toContain('aria-sort="descending"');
    expect(byPoints.indexOf("Cusco")).toBeLessThan(byPoints.indexOf("ADA Jaén")); // 40 pts antes que 35
  });
  it("temporada que no ha empezado y temporada sin clubes: estados vacíos", () => {
    expect(clubsHtml(undefined, null)).toContain("la temporada no ha empezado");
    expect(clubsHtml(undefined, { ...CLUBS, clubs: [] })).toContain("Todavía no hay clubes con partidos");
  });
});

const player = (key: string, name: string, club: CompClub, extra: Partial<CompPlayerRow> = {}): CompPlayerRow => ({
  key, name, club, shirt: null, matches: 20, starts: 18, minutes: 1650, goals: 7, own_goals: 0, yellow: 3, red: 0, rating_avg: 6.4, rating_n: 17, ...extra,
});

const PLAYERS: CompPlayersView = {
  liga: "liga-2",
  season: 2026,
  nota_escala: SCALE,
  filters: { q: "", club: null, orden: "minutos", dir: "desc", min_minutos: 0 },
  page: { page: 2, limit: 50, total: 541, pages: 11 },
  clubs: [ada, cusco, huaral].map(({ key, name }) => ({ key, name })),
  players: [player("catashunga junior", "Catashunga Junior", ada, { shirt: 9 }), player("quispe juan", "Quispe Juan", cusco, { rating_avg: null, rating_n: 0 })],
  notes: ["Minutos estimados con la hoja del partido.", "Un jugador es la pareja jugador-club."],
};

const ok = (data: CompPlayersView): ApiResult<CompPlayersView> => ({ ok: true, data });
const playersHtml = (result: ApiResult<CompPlayersView> | null, view: PlayersView = { ...PLAYERS_DEFAULT, page: 2 }) =>
  renderToStaticMarkup(<CompPlayersIndex liga="liga-2" season={2026} latest={2026} tabs={[]} view={view} result={result} />);

describe("Jugadores: lista", () => {
  it("formulario GET con búsqueda, club, minutos mínimos (0/90/450/900), orden y sentido", () => {
    const html = playersHtml(ok(PLAYERS));
    expect(html).toMatch(/<form method="get" action="\/liga-2\/2026\/jugadores"/);
    for (const name of ["q", "club", "min_minutos", "orden", "dir"]) expect(html).toContain(`name="${name}"`);
    for (const value of ["0", "90", "450", "900"]) expect(html).toContain(`<option value="${value}"`);
    expect(html).toContain('<option value="ada-jaen">ADA Jaén</option>');
    expect(html).toContain('class="field"');
    expect(html).toContain("btn btn-primary");
  });
  it("tabla con caption, scope, numeración que sigue a la página y enlace a la ficha con el player_key codificado", () => {
    const html = playersHtml(ok(PLAYERS));
    expect(html).toContain("<caption");
    expect(html.match(/scope="row"/g)).toHaveLength(2);
    expect(html).toMatch(/>51<\/td>/);
    expect(html).toMatch(/>52<\/td>/);
    expect(html).toContain('href="/liga-2/2026/jugadores/ada-jaen/catashunga%20junior"');
    expect(html).toContain('href="/liga-2/2026/clubes/cusco"');
  });
  it("avatar: el dorsal (dicho en texto oculto) o las iniciales; con color del club, tinta de contraste; sin color, tokens", () => {
    const html = playersHtml(ok(PLAYERS));
    expect(html).toContain("dorsal 9");
    expect(html).toContain("background:#b91c1c;color:#ffffff");
    expect(html).toMatch(/bg-wash text-ink[^>]*>QJ</);
  });
  it("la foto de la fila llega al avatar (imagen con la URL pública); sin foto, null o campo ausente, el avatar de siempre", () => {
    const withPhoto = { ...PLAYERS, players: [{ ...PLAYERS.players[0], photo: PHOTO }, { ...PLAYERS.players[1], photo: null }] };
    const html = playersHtml(ok(withPhoto));
    expect(html.match(/<img/g)).toHaveLength(1); // solo la fila con foto; los escudos de estos clubes no tienen archivo
    expect(html).toContain(`<img src="${asset(PHOTO)}" alt="" width="26" height="26" loading="lazy"`);
    expect(html).toContain("dorsal 9"); // el dorsal sigue dicho en texto oculto
    expect(html).toMatch(/bg-wash text-ink[^>]*>QJ</); // la fila sin foto conserva sus iniciales
    expect(html).toContain('href="/liga-2/2026/jugadores/ada-jaen/catashunga%20junior"');
    expect(playersHtml(ok(PLAYERS))).not.toContain("<img"); // sin el campo (servidor anterior): como hoy
  });
  it("nota media con su n; sin nota, un guion", () => {
    const html = playersHtml(ok(PLAYERS));
    expect(html).toContain("6,4 (17)");
    expect(html).toContain("sin nota");
    expect(html).toContain("Nota de 0 a 20.");
  });
  it("cabeceras ordenables con aria-sort; ordenar vuelve a la página 1 y conserva los filtros", () => {
    const html = playersHtml(ok(PLAYERS), { ...PLAYERS_DEFAULT, q: "jun", page: 2 });
    expect(html.match(/aria-sort=/g)).toHaveLength(1);
    expect(html).toMatch(/aria-sort="descending"[^>]*><a[^>]*>Min\./);
    expect(html).toContain('href="/liga-2/2026/jugadores?q=jun&amp;orden=goles"');
    expect(html).toContain('href="/liga-2/2026/jugadores?q=jun&amp;dir=asc"'); // minutos ya ordenado: invierte
    expect(html).toContain('href="/liga-2/2026/jugadores?q=jun&amp;orden=nombre"'); // el nombre empieza de la A a la Z
  });
  it("cuenta de resultados en texto y paginación «Anterior / Siguiente» con «Página x de y»", () => {
    const html = playersHtml(ok(PLAYERS));
    expect(html).toContain("51–52 de 541 jugadores");
    expect(html).toContain("Anterior");
    expect(html).toContain("Siguiente");
    expect(html).toMatch(/Página <span class="num">2<\/span> de <span class="num">11<\/span>/);
    expect(html).toContain('href="/liga-2/2026/jugadores?pagina=3"');
    expect(html).toContain('href="/liga-2/2026/jugadores"'); // la página 1 sin parámetro
    expect(html).toContain("541 jugadores en total");
  });
  it("muestra las notas de la API", () => {
    const html = playersHtml(ok(PLAYERS));
    expect(html).toContain("Minutos estimados con la hoja del partido.");
    expect(html).toContain("Un jugador es la pareja jugador-club.");
  });
  it("estado vacío con filtros: lo dice y enlaza a limpiarlos", () => {
    const empty = { ...PLAYERS, page: { page: 1, limit: 50, total: 0, pages: 0 }, players: [] };
    const html = playersHtml(ok(empty), { ...PLAYERS_DEFAULT, q: "zzz" });
    expect(html).toContain("Ningún jugador coincide");
    expect(html).toContain("Limpiar los filtros");
    expect(html).not.toContain("<table");
    expect(html).not.toContain("Siguiente");
  });
  it("un error de la API se dice con un enlace para limpiar; un club que no jugó, en palabras", () => {
    expect(playersHtml({ ok: false, status: 422, detail: "orden no válido" })).toContain("Los filtros no son válidos: orden no válido.");
    const club = playersHtml({ ok: false, status: 404, detail: "x" }, { ...PLAYERS_DEFAULT, club: "otro" });
    expect(club).toContain("Ese club no jugó esta temporada.");
    expect(club).toContain('role="alert"');
  });
  it("la temporada que no ha empezado", () => {
    expect(playersHtml(null)).toContain("la temporada no ha empezado");
  });
});

const match = (slug: string, extra: Partial<CompPlayerMatch> = {}): CompPlayerMatch => ({
  slug, date: "2026-03-01", phase: "f1", group: "A", condition: "local", rival: cusco, gf: 2, gc: 1, result: "G", walkover: false,
  starter: true, minutes: 90, minute_in: null, minute_out: null, rating: 6.8, goals: [], cards: [], ...extra,
});

const PROFILE: CompPlayerView = {
  liga: "liga-2",
  season: 2026,
  nota_escala: SCALE,
  player: { key: "catashunga junior", name: "Catashunga Junior" },
  club: ada,
  shirt: 9,
  summary: { matches: 2, starts: 1, minutes: 120, goals: 1, own_goals: 1, yellow: 1, red: 0, rating_avg: 6.4, rating_n: 1, points_on: 3, ppm: 1.5 },
  matches: [
    match("2026-03-01-ada-cusco", { goals: [{ minute: 34, own_goal: false }], cards: [{ kind: "amarilla", minute: 60 }] }),
    match("2026-03-08-huaral-ada", { condition: "visita", rival: huaral, gf: 0, gc: 1, result: "P", starter: false, minutes: 30, minute_in: 60, rating: null, goals: [{ minute: 80, own_goal: true }] }),
  ],
  seasons: [
    { season: 2025, current: false, matches: 12, starts: 9, minutes: 880, goals: 2, yellow: 1, red: 0, rating_avg: 6.1, rating_n: 10 },
    { season: 2026, current: true, matches: 2, starts: 1, minutes: 120, goals: 1, yellow: 1, red: 0, rating_avg: 6.4, rating_n: 1 },
  ],
  same_name: [{ club: cusco, season: 2024, matches: 5, minutes: 300 }],
  notes: ["Puede haber homónimos: el mismo nombre en otro club puede ser otra persona."],
};

const profileHtml = (data: CompPlayerView = PROFILE) => renderToStaticMarkup(<CompPlayerProfile liga="liga-2" season={2026} data={data} latest={2026} />);

describe("Jugadores: ficha", () => {
  it("encabezado con nombre, club enlazado, temporada y dorsal", () => {
    const html = profileHtml();
    expect(html).toContain("<h1");
    expect(html).toContain("Catashunga Junior</h1>");
    expect(html).toContain('href="/liga-2/2026/clubes/ada-jaen"');
    expect(html).toMatch(/Dorsal <span class="num">9<\/span>/);
  });
  it("la foto de la ficha llega al avatar del encabezado (48 px, alt vacío); sin foto o con null, las iniciales y nada más cambia", () => {
    const html = profileHtml({ ...PROFILE, photo: PHOTO });
    expect(html.match(/<img/g)).toHaveLength(1);
    expect(html).toContain(`<img src="${asset(PHOTO)}" alt="" width="48" height="48" loading="lazy"`);
    expect(html).toMatch(/Dorsal <span class="num">9<\/span>/); // el dorsal visible está en el texto del encabezado, no en el avatar
    expect(html).not.toContain(">CJ</span>"); // con foto no hay iniciales
    for (const data of [PROFILE, { ...PROFILE, photo: null }]) {
      const plain = profileHtml(data);
      expect(plain).not.toContain("<img");
      expect(plain).toContain("background:#b91c1c;color:#ffffff");
      expect(plain).toContain(">CJ</span>");
    }
  });
  it("resumen en cifras con la nota media y su n; el autogol no suma a los goles", () => {
    const html = profileHtml();
    for (const text of ["Partidos jugados", "Titular", "Minutos", "Goles", "Amarillas", "Rojas", "Nota media"]) expect(html).toContain(text);
    expect(html).toContain("6,4");
    expect(html).toContain("en 1 partido");
    expect(html).toContain("más 1 en contra (autogol)");
  });
  it("partido a partido: rival enlazado al partido, resultado, titular o suplente, minutos con entrada, nota, goles y tarjetas con su minuto", () => {
    const html = profileHtml();
    expect(html).toContain("Partidos de Catashunga Junior con ADA Jaén en Liga 2 2026</caption>");
    expect(html).toContain('href="/liga-2/2026/partidos/2026-03-01-ada-cusco"');
    expect(html).toContain('href="/liga-2/2026/partidos/2026-03-08-huaral-ada"');
    expect(html).toContain("Titular");
    expect(html).toContain("Suplente");
    expect(html).toContain("30 · entró al min. 60");
    expect(html).toContain("6,8");
    expect(html).toContain("Gol (min. 34) · Amarilla (min. 60)");
    expect(html).toContain("Autogol (min. 80)");
    expect(html).toContain('aria-label="Perdió"');
  });
  it("otras temporadas con enlace a cada una (la actual sin enlace) y el mismo nombre en otros clubes con la nota de homónimos", () => {
    const html = profileHtml();
    expect(html).toContain("Otras temporadas");
    expect(html).toContain('href="/liga-2/2025/jugadores/ada-jaen/catashunga%20junior"');
    expect(html).not.toContain('href="/liga-2/2026/jugadores/ada-jaen/catashunga%20junior"');
    expect(html).toContain("Mismo nombre en otros clubes");
    expect(html).toContain("pueden ser homónimos");
    expect(html).toContain('href="/liga-2/2024/jugadores/cusco/catashunga%20junior"');
    expect(html).not.toContain("Puede haber homónimos");   // la nota de la API repetiría lo que la sección ya dice
    expect(html.match(/homónimos/g)).toHaveLength(1);
  });
  it("enlaces de vuelta a la lista y al club", () => {
    const html = profileHtml();
    expect(html).toContain('href="/liga-2/2026/jugadores"');
    expect(html).toContain("Ver ADA Jaén");
  });
  it("una sola temporada y sin homónimos: no aparecen esas secciones", () => {
    const html = profileHtml({ ...PROFILE, seasons: [PROFILE.seasons[1]], same_name: [], shirt: null });
    expect(html).not.toContain("Otras temporadas");
    expect(html).not.toContain("Mismo nombre");
    expect(html).not.toContain("Dorsal");
  });
  it("eventsText sin goles ni tarjetas es vacío; un minuto que falta se dice", () => {
    expect(eventsText({ goals: [], cards: [] })).toBe("");
    expect(eventsText({ goals: [], cards: [{ kind: "roja", minute: null }] })).toBe("Roja (min. sin dato)");
  });
});

describe("ningún texto nombra a las fuentes", () => {
  it("ni en los clubes, ni en la lista, ni en la ficha", () => {
    const all = [clubsHtml(), playersHtml(ok(PLAYERS)), profileHtml()].join("\n");
    expect(all).not.toMatch(/sofascore|dechalaca|transfermarkt/i);
  });
  it("tampoco con fotos (ni en el alt ni en ningún atributo)", () => {
    const withPhotos = { ...PLAYERS, players: PLAYERS.players.map((row) => ({ ...row, photo: PHOTO })) };
    const all = [playersHtml(ok(withPhotos)), profileHtml({ ...PROFILE, photo: PHOTO })].join("\n");
    expect(all).toContain("<img");
    expect(all).not.toMatch(/sofascore|dechalaca|transfermarkt/i);
  });
  it("las notas de la API se limpian si traen el nombre de una fuente", () => {
    const html = playersHtml(ok({ ...PLAYERS, notes: ["Datos de DeChalaca."] }));
    expect(html).not.toMatch(/dechalaca/i);
  });
});
