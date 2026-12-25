import { renderToStaticMarkup } from "react-dom/server";
import type { CompFeatured, CompSquadRow } from "@/lib/competitionTypes";
import FeaturedPlayers from "./FeaturedPlayers";
import SquadTable from "./SquadTable";

const ROW: CompSquadRow = {
  player_key: "perez ñandú juan", player: "Juan Pérez Ñandú", matches: 10, starts: 9, minutes: 800, goals: 3, own_goals: 0, yellow: 1, red: 0, rating_avg: 12.5, rating_n: 9, points_on: 15, ppm: 1.5,
};
const FEATURED: CompFeatured = { player_key: "perez ñandú juan", player: "Juan Pérez Ñandú", score: 0.8, goals: 3, ppm: 1.5, points_on: 15, matches: 10, minutes: 800 };
const href = (key: string) => `/liga-2/2026/jugadores/club-x/${encodeURIComponent(key)}`;

describe("plantel con enlace a la ficha del jugador", () => {
  it("con `profileHref` el nombre es un enlace a su ficha, con la clave codificada una sola vez", () => {
    const html = renderToStaticMarkup(<SquadTable squad={[ROW]} profileHref={href} />);
    expect(html).toContain('href="/liga-2/2026/jugadores/club-x/perez%20%C3%B1and%C3%BA%20juan"');
    expect(html).toMatch(/<a [^>]*>Juan Pérez Ñandú<\/a>/);
  });

  it("sin `profileHref` el nombre es texto, como hasta ahora", () => {
    const html = renderToStaticMarkup(<SquadTable squad={[ROW]} />);
    expect(html).not.toContain("<a ");
    expect(html).toContain("Juan Pérez Ñandú");
  });

  it("los destacados enlazan igual cuando se les da el enlace", () => {
    expect(renderToStaticMarkup(<FeaturedPlayers featured={[FEATURED]} profileHref={href} />)).toContain('href="/liga-2/2026/jugadores/club-x/perez%20%C3%B1and%C3%BA%20juan"');
    expect(renderToStaticMarkup(<FeaturedPlayers featured={[FEATURED]} />)).not.toContain("<a ");
  });
});
