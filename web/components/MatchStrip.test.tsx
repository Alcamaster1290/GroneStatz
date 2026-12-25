import { renderToStaticMarkup } from "react-dom/server";
import MatchStrip from "./MatchStrip";
import { ADMIN_FOOTNOTE } from "@/lib/adminResult";
import type { ResultOverride } from "@/lib/resultOverride";
import type { StripMatch } from "@/lib/types";

const CHANGED: ResultOverride = { field: { home: 1, away: 1 }, official: { home: 0, away: 3 } };
const RIVAL = { team_id: 2, name: "Beta", full_name: null, color: null, level: null, stadium: null, department: null, region: null, crest: null };
const match = (match_id: number, goals_for: number, goals_against: number, extra: Partial<StripMatch> = {}): StripMatch => ({
  match_id, tournament: "Apertura", round_number: match_id, date: "2025-03-01", status: "finished", is_home: true, rival: RIVAL, estadio: null, ciudad: null, altitude_m: null, altitude_diff_m: null,
  goals_for, goals_against, result: goals_for > goals_against ? "G" : goals_for < goals_against ? "P" : "E", xg_for: null, xg_against: null, yellow_for: null, yellow_against: null, red_for: null, red_against: null,
  formation: null, defenders_ok: null, importance: null, p_title_before: null, p_title_after: null, ...extra,
});
const html = (matches: StripMatch[]) => renderToStaticMarkup(<MatchStrip matches={matches} tournament="Apertura" season={2025} />);

describe("MatchStrip: resultado cambiado administrativamente", () => {
  it("pone el asterisco pegado al resultado jugado, dentro del enlace (el texto del enlace es su nombre accesible)", () => {
    const markup = html([match(10, 1, 1, { result_override: CHANGED })]);
    expect(markup).toContain('E 1–1<span aria-hidden="true" title="Resultado oficial 0 – 3">*</span><span class="sr-only">, resultado cambiado administrativamente</span></a>');
  });

  it("en la fila de un partido de visita el tooltip da el oficial desde el club (club primero)", () => {
    const markup = html([match(10, 0, 1, { is_home: false, result_override: { field: { home: 1, away: 0 }, official: { home: 0, away: 3 } } })]);
    expect(markup).toContain('title="Resultado oficial 3 – 0"'); // el club (visita) ganó 3-0 de oficio
    expect(html([match(10, 1, 0, { is_home: true, result_override: { field: { home: 1, away: 0 }, official: { home: 0, away: 3 } } })])).toContain('title="Resultado oficial 0 – 3"');
  });

  it("no hay pie huérfano: una fila sin resultado no pinta asterisco, así que tampoco cuenta para el pie", () => {
    const markup = html([match(10, 1, 1, { result: null, result_override: CHANGED })]);
    expect(markup).not.toContain('title="Resultado oficial');
    expect(markup).not.toContain(ADMIN_FOOTNOTE);
  });

  it("el pie sale una sola vez, debajo de la tabla (fuera de su contenedor con scroll), aunque haya varias filas marcadas", () => {
    const markup = html([match(10, 1, 1, { result_override: CHANGED }), match(11, 2, 0), match(12, 0, 0, { result_override: CHANGED })]);
    expect(markup.match(/title="Resultado oficial 0 – 3"/g)).toHaveLength(2);
    expect(markup.match(/\(\*\)/g)).toHaveLength(1);
    expect(markup).toContain(`<p class="mt-2 text-xs text-muted">${ADMIN_FOOTNOTE}</p>`);
    expect(markup.indexOf(ADMIN_FOOTNOTE)).toBeGreaterThan(markup.indexOf("</table>"));
    expect(markup.endsWith(`${ADMIN_FOOTNOTE}</p>`)).toBe(true);
  });

  it("sin filas marcadas la tabla queda como estaba: ni pie ni marca de resultado (el * de importancia es otra cosa)", () => {
    const markup = html([match(10, 2, 0), match(11, 1, 1, { result_override: null })]);
    expect(markup).not.toContain("administrativamente");
    expect(markup).not.toContain("(*)");
    expect(markup).not.toContain("Resultado oficial");
  });
});
