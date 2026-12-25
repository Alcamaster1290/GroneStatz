import type { CompClubsRow } from "./competitionTypes";
import {
  avatarColors,
  clubsHref,
  clubsParams,
  decodeSegment,
  groupPositionLabel,
  initials,
  matchMinutesText,
  nextDir,
  pageRange,
  parseClubsView,
  parsePlayersView,
  playerApiPath,
  playerHref,
  playersApiQuery,
  playersCount,
  playersHref,
  playersParams,
  PLAYERS_DEFAULT,
  ratingWithN,
  scaleSentence,
  sortClubs,
} from "./competitionPlayers";
import { contrast } from "./format";

const row = (key: string, name: string, extra: { pts?: number; gf?: number; gc?: number; used?: number; yellow?: number } = {}): CompClubsRow => ({
  club: { key, name, color: null, crest: null },
  groups: [],
  record: { pj: 10, g: 3, e: 3, p: 4, gf: extra.gf ?? 10, gc: extra.gc ?? 10, pts: extra.pts ?? 12 },
  players_used: extra.used ?? 20,
  top_scorer: null,
  yellow: extra.yellow ?? 10,
  red: 0,
});

describe("Clubes: parámetros del orden", () => {
  it("por omisión ordena por nombre de la A a la Z", () => {
    expect(parseClubsView({})).toEqual({ orden: "nombre", dir: "asc" });
  });
  it("cada columna numérica empieza de mayor a menor y respeta un dir válido", () => {
    expect(parseClubsView({ orden: "pts" })).toEqual({ orden: "pts", dir: "desc" });
    expect(parseClubsView({ orden: "gc", dir: "asc" })).toEqual({ orden: "gc", dir: "asc" });
    expect(parseClubsView({ orden: ["jugadores", "pts"] })).toEqual({ orden: "jugadores", dir: "desc" });
  });
  it("un valor desconocido se ignora y vale el de omisión", () => {
    expect(parseClubsView({ orden: "xg" })).toEqual({ orden: "nombre", dir: "asc" });
    expect(parseClubsView({ orden: "pts", dir: "arriba" })).toEqual({ orden: "pts", dir: "desc" });
    expect(parseClubsView({ orden: "PTS" })).toEqual({ orden: "nombre", dir: "asc" });
  });
  it("los enlaces omiten lo que es de omisión", () => {
    expect(clubsParams({ orden: "nombre", dir: "asc" })).toEqual({ orden: undefined, dir: undefined });
    expect(clubsHref("liga-2", 2026)).toBe("/liga-2/2026/clubes");
    expect(clubsHref("liga-2", 2026, { orden: "nombre", dir: "desc" })).toBe("/liga-2/2026/clubes?dir=desc");
    expect(clubsHref("liga-3", 2025, { orden: "pts", dir: "desc" })).toBe("/liga-3/2025/clubes?orden=pts");
    expect(clubsHref("liga-3", 2025, { orden: "pts", dir: "asc" })).toBe("/liga-3/2025/clubes?orden=pts&dir=asc");
  });
  it("nextDir: una columna nueva empieza en su sentido; la ya ordenada lo invierte", () => {
    expect(nextDir("nombre", "pts", "asc")).toBe("desc");
    expect(nextDir("pts", "nombre", "desc")).toBe("asc");
    expect(nextDir("pts", "pts", "desc")).toBe("asc");
    expect(nextDir("nombre", "nombre", "asc")).toBe("desc");
  });
});

describe("Clubes: sortClubs", () => {
  const rows = [row("u", "Unión Huaral", { pts: 30, gf: 20, yellow: 5 }), row("a", "Alianza UDH", { pts: 30, gf: 25, yellow: 9 }), row("ada", "ADA Jaén", { pts: 41, gf: 20, yellow: 9 }), row("c", "Cusco", { pts: 12 })];
  const keys = (list: CompClubsRow[]) => list.map((item) => item.club.key);

  it("por nombre sin tildes ni mayúsculas, y al revés", () => {
    expect(keys(sortClubs(rows, { orden: "nombre", dir: "asc" }))).toEqual(["ada", "a", "c", "u"]);
    expect(keys(sortClubs(rows, { orden: "nombre", dir: "desc" }))).toEqual(["u", "c", "a", "ada"]);
  });
  it("por puntos; a igualdad, por nombre de la A a la Z en los dos sentidos", () => {
    expect(keys(sortClubs(rows, { orden: "pts", dir: "desc" }))).toEqual(["ada", "a", "u", "c"]);
    expect(keys(sortClubs(rows, { orden: "pts", dir: "asc" }))).toEqual(["c", "a", "u", "ada"]);
  });
  it("por goles a favor, goles en contra, jugadores y amarillas", () => {
    expect(keys(sortClubs(rows, { orden: "gf", dir: "desc" }))[0]).toBe("a");
    expect(keys(sortClubs(rows, { orden: "amarillas", dir: "asc" }))[0]).toBe("u");
    expect(keys(sortClubs([row("x", "X", { used: 31 }), row("y", "Y", { used: 22 })], { orden: "jugadores", dir: "desc" }))).toEqual(["x", "y"]);
    expect(keys(sortClubs([row("x", "X", { gc: 3 }), row("y", "Y", { gc: 9 })], { orden: "gc", dir: "desc" }))).toEqual(["y", "x"]);
  });
  it("no toca la lista de la API", () => {
    const copy = [...rows];
    sortClubs(rows, { orden: "pts", dir: "desc" });
    expect(rows).toEqual(copy);
  });
  it("la posición por grupo se escribe «3.º · Grupo A»; sin posición, solo el grupo", () => {
    expect(groupPositionLabel({ pos: 3, name: "Grupo A" })).toBe("3.º · Grupo A");
    expect(groupPositionLabel({ pos: null, name: "Final" })).toBe("Final");
  });
});

describe("Jugadores: parámetros de la URL", () => {
  it("por omisión: minutos de mayor a menor, sin mínimo, página 1", () => {
    expect(parsePlayersView({})).toEqual(PLAYERS_DEFAULT);
  });
  it("lee cada filtro válido", () => {
    expect(parsePlayersView({ q: "  Catashunga ", club: "ada-jaen", orden: "goles", dir: "asc", min_minutos: "450", pagina: "3" })).toEqual({
      q: "Catashunga",
      club: "ada-jaen",
      orden: "goles",
      dir: "asc",
      min: 450,
      page: 3,
    });
  });
  it("el nombre empieza de la A a la Z; las cifras de mayor a menor", () => {
    expect(parsePlayersView({ orden: "nombre" }).dir).toBe("asc");
    expect(parsePlayersView({ orden: "nota" }).dir).toBe("desc");
    expect(parsePlayersView({ orden: "nombre", dir: "" }).dir).toBe("asc"); // «Según la columna» del formulario
  });
  it("lo que la API rechazaría vuelve al de omisión (la web nunca le manda un 422)", () => {
    const bad = parsePlayersView({ orden: "xg", dir: "up", min_minutos: "-5", pagina: "0" });
    expect(bad).toMatchObject({ orden: "minutos", dir: "desc", min: 0, page: 1 });
    expect(parsePlayersView({ min_minutos: "5001" }).min).toBe(0);
    expect(parsePlayersView({ min_minutos: "90.5" }).min).toBe(0);
    expect(parsePlayersView({ min_minutos: "5000" }).min).toBe(5000);
    expect(parsePlayersView({ pagina: "abc" }).page).toBe(1);
    expect(parsePlayersView({ q: "x".repeat(60) }).q).toHaveLength(40);
  });
  it("los enlaces omiten lo que es de omisión y cambiar de orden no arrastra el sentido de otra columna", () => {
    expect(playersParams(PLAYERS_DEFAULT)).toEqual({ q: undefined, club: undefined, orden: undefined, dir: undefined, min_minutos: undefined, pagina: undefined });
    expect(playersHref("liga-2", 2026)).toBe("/liga-2/2026/jugadores");
    expect(playersHref("liga-2", 2026, { orden: "nombre", dir: "asc" })).toBe("/liga-2/2026/jugadores?orden=nombre");
    expect(playersHref("liga-2", 2026, { q: "José Pérez", club: "ada-jaen", min: 90, page: 2 })).toBe("/liga-2/2026/jugadores?q=Jos%C3%A9%20P%C3%A9rez&club=ada-jaen&min_minutos=90&pagina=2");
  });
  it("lo que sale de la URL vuelve a la misma URL (ida y vuelta)", () => {
    const view = { ...PLAYERS_DEFAULT, q: "junior", club: "cusco", orden: "nota" as const, dir: "asc" as const, min: 900, page: 4 };
    const url = new URL(`https://x.test${playersHref("liga-3", 2025, view)}`);
    expect(parsePlayersView(Object.fromEntries(url.searchParams))).toEqual(view);
  });
  it("la consulta a la API lleva todos los valores y el tamaño de página", () => {
    expect(playersApiQuery(PLAYERS_DEFAULT)).toBe("orden=minutos&dir=desc&min_minutos=0&pagina=1&limite=50");
    expect(new URLSearchParams(playersApiQuery({ ...PLAYERS_DEFAULT, q: "catashunga junior", club: "ada-jaen" })).get("q")).toBe("catashunga junior");
  });
});

describe("Jugadores: ficha y player_key con espacios", () => {
  it("el enlace codifica el player_key y el club", () => {
    expect(playerHref("liga-2", 2026, "ada-jaen", "catashunga junior")).toBe("/liga-2/2026/jugadores/ada-jaen/catashunga%20junior");
    expect(playerApiPath("liga-2", 2026, "ada-jaen", "catashunga junior")).toBe("/v1/competiciones/liga-2/2026/jugadores/ada-jaen/catashunga%20junior");
  });
  it("ida y vuelta: el tramo de la URL decodificado es el player_key original (con espacios, eñes o signos)", () => {
    for (const key of ["catashunga junior", "pena jose", "nuñez d'alessandro", "o brien  jr", "50%", "a/b"]) {
      const segment = playerHref("liga-3", 2025, "x", key).split("/").pop()!;
      expect(segment).not.toContain(" ");
      expect(decodeSegment(segment)).toBe(key);
      expect(playerApiPath("liga-3", 2025, "x", decodeSegment(segment))).toBe(playerApiPath("liga-3", 2025, "x", key)); // codificado una sola vez, sin dobles %25
    }
  });
  it("si Next ya entregó el tramo decodificado, decodificarlo otra vez no lo cambia (sin %)", () => {
    expect(decodeSegment("catashunga junior")).toBe("catashunga junior");
  });
  it("un tramo mal codificado se usa tal cual en vez de romper la página", () => {
    expect(decodeSegment("%E0%A4%A")).toBe("%E0%A4%A");
  });
});

describe("textos y avatar", () => {
  it("cuenta de jugadores, rango de la página y nota con su n", () => {
    expect(playersCount(1)).toBe("1 jugador");
    expect(playersCount(1541)).toBe("1.541 jugadores");
    expect(pageRange({ page: 2, limit: 50, total: 541 }, 50)).toEqual({ from: 51, to: 100 });
    expect(pageRange({ page: 11, limit: 50, total: 541 }, 41)).toEqual({ from: 501, to: 541 });
    expect(pageRange({ page: 1, limit: 50, total: 0 }, 0)).toEqual({ from: 0, to: 0 });
    expect(ratingWithN(6.44, 17)).toBe("6,4 (17)");
    expect(ratingWithN(null, 0)).toBe("—");
  });
  it("la escala de la nota sin el nombre de la fuente que trae la API", () => {
    expect(scaleSentence("nota DeChalaca (0-20)")).toBe("Nota de 0 a 20.");
    expect(scaleSentence("0–10")).toBe("Nota de 0 a 10.");
    expect(scaleSentence("nota de la fuente")).toBe("Nota de cada partido según la hoja.");
    expect(scaleSentence(null)).not.toMatch(/dechalaca/i);
  });
  it("minutos con su entrada y su salida", () => {
    expect(matchMinutesText({ minutes: 90, minute_in: null, minute_out: null })).toBe("90");
    expect(matchMinutesText({ minutes: 30, minute_in: 60, minute_out: null })).toBe("30 · entró al min. 60");
    expect(matchMinutesText({ minutes: 15, minute_in: 60, minute_out: 75 })).toBe("15 · entró al min. 60 · salió al min. 75");
    expect(matchMinutesText({ minutes: null, minute_in: null, minute_out: null })).toBe("—");
  });
  it("iniciales", () => {
    expect(initials("Catashunga Junior")).toBe("CJ");
    expect(initials("ñaña")).toBe("Ñ");
    expect(initials("  ")).toBe("?");
  });
  it("el avatar con color de club tiene contraste de al menos 4,5:1 con cualquier color; sin color usa los tokens", () => {
    for (let r = 0; r < 256; r += 17)
      for (let g = 0; g < 256; g += 17)
        for (let b = 0; b < 256; b += 17) {
          const hex = `#${[r, g, b].map((v) => v.toString(16).padStart(2, "0")).join("")}`;
          const colors = avatarColors(hex)!;
          expect(contrast(colors.background, colors.color)).toBeGreaterThanOrEqual(4.5);
        }
    expect(avatarColors("#B91C1C")).toEqual({ background: "#B91C1C", color: "#ffffff" });
    expect(avatarColors("#f2c94c")?.color).toBe("#000000");
    expect(avatarColors(null)).toBeNull();
    expect(avatarColors("var(--draw)")).toBeNull();
    expect(avatarColors("#abc")).toBeNull();
  });
});
