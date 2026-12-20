import { renderToStaticMarkup } from "react-dom/server";
import MatchesTable from "./MatchesTable";
import { ADMIN_FOOTNOTE } from "@/lib/adminResult";
import type { MatchView } from "@/lib/matches";
import type { MatchCatalogRow } from "@/lib/types";
import type { ResultOverride } from "@/lib/resultOverride";

const CHANGED: ResultOverride = { field: { home: 1, away: 1 }, official: { home: 0, away: 3 } };
const VIEW: MatchView = { season: 2025, tournament: null, round: null, team: null, rival: null, cond: "general", res: null, alt: "todas", state: "all", q: "", from: "", to: "", sort: "date", dir: "desc", page: 1 };
const team = (team_id: number, name: string) => ({ team_id, name, color: null, crest: null });
const row = (match_id: number, home_score: number | null, away_score: number | null, extra: Partial<MatchCatalogRow> = {}): MatchCatalogRow => ({
  match_id, season: 2025, tournament: "Apertura", round_number: 1, date: "2025-03-01", status: "finished", home: team(1, "Alfa"), away: team(2, "Beta"), home_score, away_score,
  estadio: null, ciudad: null, altitude_m: null, arbitro: null, xg: { home: null, away: null }, possession: { home: null, away: null }, shots: { home: null, away: null }, shots_on_target: { home: null, away: null }, result: null, ...extra,
});
/** El enlace del marcador (el que lleva «Ver el partido» en su nombre accesible), con lo que tiene dentro. */
const scoreLink = (markup: string): string => markup.match(/<a [^>]*aria-label="Ver el partido[^"]*"[^>]*>.*?<\/a>/)?.[0] ?? "";
const html = (rows: MatchCatalogRow[]) => renderToStaticMarkup(<MatchesTable rows={rows} view={VIEW} baseHref="/partidos" offset={0} />);

describe("MatchesTable: resultado cambiado administrativamente", () => {
  it("pone el asterisco pegado al marcador jugado, dentro del enlace, y lo dice en el nombre accesible del enlace", () => {
    const markup = html([row(10, 1, 1, { result_override: CHANGED })]);
    expect(markup).toContain('1 – 1<span aria-hidden="true" title="Resultado oficial 0 – 3">*</span>');
    expect(markup).toContain('aria-label="Ver el partido Alfa contra Beta, resultado cambiado administrativamente"');
    expect(scoreLink(markup)).toContain("*"); // dentro del enlace del marcador, no suelto en la celda
    expect(markup.replace(ADMIN_FOOTNOTE, "").match(/\*/g)).toHaveLength(1); // un solo asterisco de marca (el del pie no cuenta)
  });

  it("el pie sale una sola vez, debajo de la tabla (fuera de su contenedor con scroll), aunque haya varias filas marcadas", () => {
    const markup = html([row(10, 1, 1, { result_override: CHANGED }), row(11, 2, 0), row(12, 0, 0, { result_override: CHANGED })]);
    expect(markup.match(/title="Resultado oficial 0 – 3"/g)).toHaveLength(2);
    expect(markup.match(/\(\*\)/g)).toHaveLength(1);
    expect(markup).toContain(`<p class="mt-2 text-xs text-muted">${ADMIN_FOOTNOTE}</p>`);
    expect(markup.indexOf(ADMIN_FOOTNOTE)).toBeGreaterThan(markup.indexOf("</table>"));
    expect(markup.endsWith(`${ADMIN_FOOTNOTE}</p>`)).toBe(true);
  });

  it("sin filas marcadas la tabla queda como estaba: ni asterisco ni pie", () => {
    const markup = html([row(10, 2, 0), row(11, 1, 1, { result_override: null }), row(12, null, null)]);
    expect(markup).not.toContain("*");
    expect(markup).not.toContain("administrativamente");
    expect(markup).toContain('aria-label="Ver el partido Alfa contra Beta"');
  });
});
