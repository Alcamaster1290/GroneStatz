/** Estadísticas de Torneo de Liga 2 y Liga 3: la tabla por club de `GET /v1/competiciones/{liga}/{temporada}/estadisticas` (solo partidos jugados) en texto.
 * Funciones puras: la página trae los datos y aquí solo se arman. */
import { number, pct } from "./format"; // relativo: los tests de lib/ no dependen del alias `@/`
import type { CompClub, CompClubStats, CompStatsExcluded } from "./competitionTypes";

/** Goleadores que muestra la pestaña (el podio de la temporada sigue con 5). */
export const STATS_SCORERS = 20;

export interface ClubStatRow {
  pos: number;
  key: string;
  club: CompClub;
  played: string;
  gf: string;
  ga: string;
  cleanSheets: string;
  /** Porterías a cero sobre sus partidos jugados. */
  cleanShare: string;
  gfPg: string;
  gaPg: string;
}

/** Un club por fila, en el orden de la API (más porterías a cero; luego menos goles en contra por partido). */
export function clubStatRows(clubs: CompClubStats[] | null | undefined): ClubStatRow[] {
  return (clubs ?? []).map((item, index) => ({
    pos: index + 1,
    key: item.club.key,
    club: item.club,
    played: number(item.played),
    gf: number(item.gf),
    ga: number(item.ga),
    cleanSheets: number(item.clean_sheets),
    cleanShare: pct(item.clean_sheet_share, 0),
    gfPg: number(item.gf_pg, 2),
    gaPg: number(item.ga_pg, 2),
  }));
}

function matches(n: number, one: string, many: string): string {
  return `${n} ${n === 1 ? one : many}`;
}

/** Qué partidos no cuentan en la tabla: los adjudicados de oficio y los que no tienen marcador. */
export function excludedNote(excluded: CompStatsExcluded | null | undefined): string {
  const head = "Solo cuentan los partidos jugados, de todas las fases";
  const walkovers = excluded?.walkovers ?? 0;
  const blank = excluded?.sin_marcador ?? 0;
  const parts = [
    walkovers > 0 ? matches(walkovers, "partido adjudicado de oficio", "partidos adjudicados de oficio") : null,
    blank > 0 ? `${walkovers > 0 ? blank : matches(blank, "partido", "partidos")} sin marcador registrado` : null,
  ].filter((part): part is string => part !== null);
  if (parts.length === 0) return `${head}.`;
  const total = walkovers + blank;
  return `${head}: ${total === 1 ? "queda" : "quedan"} fuera ${parts.join(" y ")}.`;
}
