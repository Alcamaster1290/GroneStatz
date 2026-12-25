import { renderToStaticMarkup } from "react-dom/server";
import ClubMatches from "./ClubMatches";
import { ADMIN_FOOTNOTE } from "@/lib/adminResult";
import type { CompClub, CompClubMatch } from "@/lib/competitionTypes";
import type { ResultOverride } from "@/lib/resultOverride";

const CHANGED: ResultOverride = { field: { home: 1, away: 1 }, official: { home: 0, away: 3 } };
const rival: CompClub = { key: "b", name: "Beta", color: null, crest: null };
const match = (slug: string, gf: number, gc: number, extra: Partial<CompClubMatch> = {}): CompClubMatch => ({
  slug, date: "2025-03-01", phase: "f1", group: null, condition: "local", rival, gf, gc, result: gf > gc ? "G" : gf < gc ? "P" : "E", walkover: false, has_sheet: true, ...extra,
});
/** El enlace del marcador (el que lleva «Ver el partido» en su nombre accesible), con lo que tiene dentro. */
const scoreLink = (markup: string): string => markup.match(/<a [^>]*aria-label="Ver el partido[^"]*"[^>]*>.*?<\/a>/)?.[0] ?? "";
const html = (matches: CompClubMatch[]) => renderToStaticMarkup(<ClubMatches liga="liga-2" season={2025} matches={matches} phaseNames={{ f1: "Fase 1" }} />);

describe("ClubMatches: resultado cambiado administrativamente", () => {
  it("pone el asterisco pegado al marcador jugado, dentro del enlace, y lo dice en el nombre accesible del enlace", () => {
    const markup = html([match("m1", 1, 1, { result_override: CHANGED })]);
    expect(markup).toContain('1 – 1<span aria-hidden="true" title="Resultado oficial 0 – 3">*</span>');
    expect(markup).toContain('aria-label="Ver el partido, resultado cambiado administrativamente"');
    expect(scoreLink(markup)).toContain("*"); // dentro del enlace del marcador, no suelto en la fila
    expect(markup.replace(ADMIN_FOOTNOTE, "").match(/\*/g)).toHaveLength(1); // un solo asterisco de marca (el del pie no cuenta)
  });

  it("en un partido de visita el tooltip da el oficial en el orden de la fila (club primero), no el del partido", () => {
    const away = match("m1", 1, 1, { condition: "visita", result_override: CHANGED }); // el club (visita) perdió 0-3: local 3, visita 0 en el partido
    const swapped = { field: { home: 1, away: 1 }, official: { home: 3, away: 0 } } as ResultOverride;
    expect(html([{ ...away, result_override: swapped }])).toContain('title="Resultado oficial 0 – 3"'); // oficial del partido 3–0 visto desde la visita: 0 – 3
    expect(html([away])).toContain('title="Resultado oficial 3 – 0"'); // el mismo override del partido (0–3) visto desde la visita: 3 – 0
    expect(html([match("m1", 1, 1, { condition: "local", result_override: CHANGED })])).toContain('title="Resultado oficial 0 – 3"');
  });

  it("el chip G/E/P no cambia: lo que decida la API sigue como llega", () => {
    expect(html([match("m1", 1, 1, { result_override: CHANGED })])).toContain(">E</span>");
  });

  it("el pie sale una sola vez, debajo de la lista, aunque haya varias filas marcadas", () => {
    const markup = html([match("m1", 1, 1, { result_override: CHANGED }), match("m2", 2, 0), match("m3", 0, 0, { result_override: CHANGED })]);
    expect(markup.match(/title="Resultado oficial 0 – 3"/g)).toHaveLength(2);
    expect(markup.match(/\(\*\)/g)).toHaveLength(1);
    expect(markup).toContain(`<p class="mt-2 text-xs text-muted">${ADMIN_FOOTNOTE}</p>`);
    expect(markup.indexOf(ADMIN_FOOTNOTE)).toBeGreaterThan(markup.indexOf("</ul>"));
  });

  it("sin filas marcadas la lista queda como estaba: ni asterisco ni pie", () => {
    const markup = html([match("m1", 2, 0), match("m2", 1, 1, { result_override: null })]);
    expect(markup).not.toContain("*");
    expect(markup).not.toContain("administrativamente");
    expect(markup).toContain('aria-label="Ver el partido"');
  });
});
