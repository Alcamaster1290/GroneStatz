import { stintsFromLineups } from "./competitionStints";
import type { CompCard, CompPlayerLine } from "./competitionTypes";

const line = (shirt: number, over: Partial<CompPlayerLine> = {}): CompPlayerLine => ({
  player_key: `jugador ${shirt}`, player: `Jugador ${shirt}`, shirt, starter: true, played: true, minute_in: null, minute_out: null, minutes: 90, rating: null, goals: 0, own_goals: 0, yellow: 0, red: 0, ...over,
});

const club = (key: string) => ({ key, name: key.toUpperCase(), color: "#111111", crest: null });

const card = (player_key: string, kind: "amarilla" | "roja", minute: number | null, clubKey: string): CompCard => ({ seq: 1, club: club(clubKey), player_key, player: null, kind, minute });

describe("stintsFromLineups", () => {
  const home = [line(1), line(2, { minute_out: 70, minutes: 70 }), line(14, { starter: false, minute_in: 70, minutes: 20 }), line(15, { starter: false, played: false, minutes: null })];
  const away = [line(1), line(9, { yellow: 1 })];

  it("un titular entra al minuto 0 y sale al final; un suplente entra cuando entró", () => {
    const data = stintsFromLineups(home, away, []);
    const byShirt = Object.fromEntries(data.players.home.map((p) => [p.shirt_number, p]));
    expect(byShirt[1]).toMatchObject({ is_starter: true, minute_in: 0, minute_out: null, minutes: 90, exit_reason: null });
    expect(byShirt[2]).toMatchObject({ minute_in: 0, minute_out: 70, exit_reason: "cambio" });
    expect(byShirt[14]).toMatchObject({ is_starter: false, minute_in: 70, minute_out: null, minutes: 20 });
  });

  it("quien no jugó no entra en la línea de minutos", () => {
    const data = stintsFromLineups(home, away, []);
    expect(data.players.home.map((p) => p.shirt_number)).toEqual([1, 2, 14]);
  });

  it("los cambios se agrupan por minuto y equipo, con quién entra y quién sale", () => {
    const data = stintsFromLineups(home, away, []);
    expect(data.changes).toHaveLength(1);
    const [change] = data.changes;
    expect(change).toMatchObject({ minute: 70, side: "home", approx: false });
    const ids = Object.fromEntries(data.players.home.map((p) => [p.shirt_number, p.player_id]));
    expect(change.in).toEqual([ids[14]]);
    expect(change.out).toEqual([ids[2]]);
  });

  it("las tarjetas amarillas y la roja salen de la ficha; la roja es una expulsión con su minuto", () => {
    const cards = [card("jugador 9", "roja", 62, "visita")];
    const data = stintsFromLineups(home, [line(1), line(9, { yellow: 1, red: 1 })], cards);
    const nine = data.players.away.find((p) => p.shirt_number === 9)!;
    expect(nine).toMatchObject({ yellows: 1, reds: 1, exit_reason: "expulsion", minute_out: 62 });
    expect(data.reds).toEqual([{ minute: 62, side: "away", player_id: nine.player_id }]);
  });

  it("una roja sin minuto no inventa la salida", () => {
    const data = stintsFromLineups(home, [line(1), line(9, { red: 1 })], [card("jugador 9", "roja", null, "visita")]);
    const nine = data.players.away.find((p) => p.shirt_number === 9)!;
    expect(nine.reds).toBe(1);
    expect(nine.minute_out).toBeNull();
    expect(data.reds).toEqual([]);
  });

  it("todas las filas son exactas de la ficha (no hay estimadas) y los ids no se repiten entre equipos", () => {
    const data = stintsFromLineups(home, away, []);
    expect(data.sources).toMatchObject({ dechalaca: 5, estimado: 0, sofascore: 0 });
    const ids = [...data.players.home, ...data.players.away].map((p) => p.player_id);
    expect(new Set(ids).size).toBe(ids.length);
    expect(data.players.home.every((p) => p.team_id === 1) && data.players.away.every((p) => p.team_id === 2)).toBe(true);
  });
});

describe("stintsFromLineups: la roja se busca en el club del jugador", () => {
  it("un homónimo del rival con roja no le quita minutos a quien no la tuvo", () => {
    const rival = [line(1), line(9, { red: 1 })];
    const mine = [line(1), line(9)];                                   // mismo nombre y dorsal, otro club
    const cards = [card("jugador 9", "roja", 40, "visita")];
    const data = stintsFromLineups(mine, rival, cards, { home: "local", away: "visita" });
    expect(data.players.home.find((p) => p.shirt_number === 9)).toMatchObject({ reds: 0, minute_out: null, exit_reason: null });
    expect(data.players.away.find((p) => p.shirt_number === 9)).toMatchObject({ reds: 1, minute_out: 40, exit_reason: "expulsion" });
  });
});
