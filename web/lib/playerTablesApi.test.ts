import { getPlayerTables, PLAYER_TABLES_LIMIT, PLAYER_TABLES_ROUTES, playerTablesPath } from "./playerTablesApi";

const original = global.fetch;
afterEach(() => {
  global.fetch = original;
});

const answer = (status: number, body: unknown) => jest.fn().mockResolvedValue({ ok: status >= 200 && status < 300, status, json: async () => body });
const install = (mock: jest.Mock) => {
  global.fetch = mock as unknown as typeof fetch;
  return mock;
};

describe("playerTablesPath", () => {
  it("cada liga usa su ruta, con la temporada, y pide más de las 10 filas por defecto", () => {
    expect(PLAYER_TABLES_LIMIT).toBe(25);
    expect(playerTablesPath("liga-1", 2026)).toBe("/v1/seasons/2026/player-tables?limit=25");
    expect(playerTablesPath("liga-1", 0)).toBe("/v1/seasons/0/player-tables?limit=25");
    expect(playerTablesPath("liga-2", 2026)).toBe("/v1/competiciones/liga-2/2026/jugadores-estadisticas?limit=25");
    expect(playerTablesPath("liga-3", 2025)).toBe("/v1/competiciones/liga-3/2025/jugadores-estadisticas?limit=25");
  });
  it("las rutas viven en una sola constante, una por liga", () => {
    expect(Object.keys(PLAYER_TABLES_ROUTES)).toEqual(["liga-1", "liga-2", "liga-3"]);
    expect(PLAYER_TABLES_ROUTES["liga-2"](2026)).toBe("/v1/competiciones/liga-2/2026/jugadores-estadisticas");
  });
});

describe("getPlayerTables", () => {
  it("pide la ruta de la liga y devuelve los datos", async () => {
    const body = { league: "liga-2", season: 2026, sections: [], unavailable: [], notes: [] };
    const mock = install(answer(200, body));
    expect(await getPlayerTables("liga-2", 2026)).toEqual(body);
    expect(String(mock.mock.calls[0][0])).toMatch(/\/v1\/competiciones\/liga-2\/2026\/jugadores-estadisticas\?limit=25$/);
  });

  it.each([
    ["un 404 (API anterior, sin la ruta)", answer(404, { detail: "Not Found" })],
    ["un 422", answer(422, { detail: "temporada inválida" })],
    ["un 500", answer(500, {})],
    ["una respuesta que no es JSON", jest.fn().mockResolvedValue({ ok: true, status: 200, json: async () => { throw new SyntaxError("Unexpected token <"); } })],
    ["una API apagada", jest.fn().mockRejectedValue(new TypeError("fetch failed"))],
  ])("con %s la sección no aparece: devuelve null y no lanza", async (_name, mock) => {
    install(mock);
    expect(await getPlayerTables("liga-1", 2026)).toBeNull();
  });
});
