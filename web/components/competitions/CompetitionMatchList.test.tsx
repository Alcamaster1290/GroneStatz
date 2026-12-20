import { renderToStaticMarkup } from "react-dom/server";
import CompetitionMatchList from "./CompetitionMatchList";
import { ADMIN_FOOTNOTE } from "@/lib/adminResult";
import type { CompClub, CompMatchRow } from "@/lib/competitionTypes";
import type { ResultOverride } from "@/lib/resultOverride";

const CHANGED: ResultOverride = { field: { home: 1, away: 1 }, official: { home: 0, away: 3 } };
const club = (key: string, name: string): CompClub => ({ key, name, color: null, crest: null });
const row = (slug: string, home_score: number, away_score: number, extra: Partial<CompMatchRow> = {}): CompMatchRow => ({
  slug, date: "2025-03-01", phase: "f1", group: null, home: club("a", "Alfa"), away: club("b", "Beta"), home_score, away_score, walkover: false, has_sheet: true, ...extra,
});
/** El enlace del marcador (el que lleva «Ver el partido» en su nombre accesible), con lo que tiene dentro. */
const scoreLink = (markup: string): string => markup.match(/<a [^>]*aria-label="Ver el partido[^"]*"[^>]*>.*?<\/a>/)?.[0] ?? "";
const html = (rows: CompMatchRow[]) => renderToStaticMarkup(<CompetitionMatchList liga="liga-2" season={2025} rows={rows} phaseNames={{ f1: "Fase 1" }} groupNames={{}} />);

describe("CompetitionMatchList: resultado cambiado administrativamente", () => {
  it("pone el asterisco pegado al marcador jugado, dentro del enlace, y lo dice en el nombre accesible del enlace", () => {
    const markup = html([row("m1", 1, 1, { result_override: CHANGED })]);
    expect(markup).toContain('1 – 1<span aria-hidden="true" title="Resultado oficial 0 – 3">*</span>');
    expect(markup).toContain('aria-label="Ver el partido Alfa contra Beta, resultado cambiado administrativamente"');
    expect(scoreLink(markup)).toContain("*"); // dentro del enlace del marcador, no suelto en la fila
    expect(markup.replace(ADMIN_FOOTNOTE, "").match(/\*/g)).toHaveLength(1); // un solo asterisco de marca (el del pie no cuenta)
  });

  it("el pie sale una sola vez, debajo de la lista, aunque haya varias filas marcadas", () => {
    const markup = html([row("m1", 1, 1, { result_override: CHANGED }), row("m2", 2, 0), row("m3", 0, 0, { result_override: CHANGED })]);
    expect(markup.match(/title="Resultado oficial 0 – 3"/g)).toHaveLength(2);
    expect(markup.match(/\(\*\)/g)).toHaveLength(1);
    expect(markup).toContain(`<p class="mt-2 text-xs text-muted">${ADMIN_FOOTNOTE}</p>`);
    expect(markup.indexOf(ADMIN_FOOTNOTE)).toBeGreaterThan(markup.lastIndexOf("</li>"));
    expect(markup.indexOf(ADMIN_FOOTNOTE)).toBeGreaterThan(markup.indexOf("</ul>"));
  });

  it("sin filas marcadas la lista queda como estaba: ni asterisco ni pie, y el nombre accesible no cambia", () => {
    const markup = html([row("m1", 2, 0), row("m2", 1, 1, { result_override: null }), row("m3", 3, 3, { result_override: { field: { home: 3, away: 3 }, official: { home: 3, away: 3 } } })]);
    expect(markup).not.toContain("*");
    expect(markup).not.toContain("administrativamente");
    expect(markup).toContain('aria-label="Ver el partido Alfa contra Beta"');
  });
});
