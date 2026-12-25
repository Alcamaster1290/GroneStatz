import { getClubTrajectory, getMovements } from "./movementsApi";

const original = global.fetch;
afterEach(() => {
  global.fetch = original;
});

const answer = (status: number, body: unknown) => jest.fn().mockResolvedValue({ ok: status >= 200 && status < 300, status, json: async () => body });
const install = (mock: jest.Mock) => {
  global.fetch = mock as unknown as typeof fetch;
  return mock;
};

describe("getMovements", () => {
  it("pide la liga y la temporada y devuelve los datos", async () => {
    const data = { liga: "liga-2", season: 2025, count: 0, groups: {} };
    const mock = install(answer(200, data));
    expect(await getMovements("liga-2", 2025)).toEqual(data);
    expect(String(mock.mock.calls[0][0])).toMatch(/\/v1\/movimientos\?liga=liga-2&season=2025$/);
  });

  it.each([
    ["un 404", answer(404, { detail: "sin movimientos" })],
    ["un 500", answer(500, {})],
    ["un 503", answer(503, {})],
    ["una API apagada", jest.fn().mockRejectedValue(new TypeError("fetch failed"))],
  ])("con %s no tumba la página: devuelve null", async (_name, mock) => {
    install(mock);
    expect(await getMovements("liga-1", 2025)).toBeNull();
  });
});

describe("getClubTrajectory", () => {
  it("pide la trayectoria del club por su id o su clave", async () => {
    const data = { club_id: "3", name: "Gama", seasons: [], movements: [] };
    const mock = install(answer(200, data));
    expect(await getClubTrajectory(3)).toEqual(data);
    expect(String(mock.mock.calls[0][0])).toMatch(/\/v1\/clubs\/3\/trayectoria$/);
    await getClubTrajectory("gama fc");
    expect(String(mock.mock.calls[1][0])).toMatch(/\/v1\/clubs\/gama%20fc\/trayectoria$/);
  });

  it.each([
    ["un 404", answer(404, { detail: "club desconocido" })],
    ["un 500", answer(500, {})],
    ["una API apagada", jest.fn().mockRejectedValue(new TypeError("fetch failed"))],
  ])("con %s devuelve null", async (_name, mock) => {
    install(mock);
    expect(await getClubTrajectory(3)).toBeNull();
  });
});
