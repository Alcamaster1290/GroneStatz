/** Los cinco goleadores y los cinco asistentes que acompañan al podio del campeón. Funciones puras: la página trae los datos de la API y aquí solo se arman.
 * Liga 1 sale de `/v1/seasons/{s}/player-leaders` (goles y asistencias); Liga 2 y 3 de `/v1/competiciones/{liga}/{t}/goleadores`, que no tiene asistencias porque la fuente no las registra. */
import { slug } from "./format"; // relativo: los tests de lib/ no dependen del alias `@/`
import type { CompKeepers, CompScorers } from "./competitionTypes";
import type { LeaderRow as ApiLeaderRow, PlayerLeaders } from "./types";

export const LEADERS_SIZE = 5;

export interface LeaderRow {
  /** Posición 1..5 en la lista que se muestra. */
  rank: number;
  name: string;
  /** Vacío si el jugador no tiene club en el dato. */
  clubName: string;
  /** Ruta de la API (`/assets/teams/<id>.<ext>`); `null`: sin escudo (la tabla no pinta nada). */
  clubCrest: string | null;
  value: number;
  /** Ficha del jugador (solo Liga 1); `null` en Liga 2 y 3, que no tienen ficha de jugador. */
  href: string | null;
}

export interface PodiumLeaders {
  scorers: LeaderRow[];
  /** `null`: la liga no registra asistencias (Liga 2 y 3). `[]`: las registra pero no hay ninguna en esta temporada. */
  assists: LeaderRow[] | null;
  /** Liga 2 y 3, que no registran asistencias: los arqueros con más porterías a cero, en el lugar de los asistentes. `null` o ausente: sin dato (el API no lo trae o la petición falló) y la página
   * sigue con la nota de que no se registran las asistencias; `[]`: hay dato pero aún no hay ninguna portería a cero. Liga 1 no lo usa. */
  cleanSheets?: LeaderRow[] | null;
}

/** Un valor que cuenta: número finito y mayor que cero. Sin valor, `NaN` o 0 no hay nada que mostrar. */
const counts = (value: number | null | undefined): value is number => typeof value === "number" && Number.isFinite(value) && value > 0;

function liga1Rows(rows: ApiLeaderRow[] | undefined, season: number): LeaderRow[] {
  return (rows ?? [])
    .filter((row) => counts(row.value))
    .slice(0, LEADERS_SIZE)
    .map((row, index) => ({
      rank: index + 1,
      name: row.name,
      clubName: row.team?.name ?? "",
      clubCrest: row.team?.crest ?? null,
      value: row.value,
      href: `/jugadores/${slug(row.player_id, row.name)}?season=${season}`,
    }));
}

/**
 * Goleadores y asistentes de una temporada de Liga 1: las cinco primeras filas de «Goles» y de «Asistencias» tal como las ordena la API (no se reordena), sin las que no tienen valor o valen 0.
 * `null` si no queda ninguna fila en ninguna de las dos listas (no se pinta una tabla vacía). Si solo una queda vacía, es `[]`.
 */
export function leadersLiga1(data: PlayerLeaders | null | undefined): PodiumLeaders | null {
  if (!data) return null;
  const rowsOf = (key: string) => data.categories.find((category) => category.key === key)?.rows;
  const scorers = liga1Rows(rowsOf("goals"), data.season);
  const assists = liga1Rows(rowsOf("assists"), data.season);
  return scorers.length === 0 && assists.length === 0 ? null : { scorers, assists };
}

/** Los arqueros de Liga 2 o 3 con más porterías a cero (ya ordenados por la API, sin las de valor 0): los `size` primeros. Sin ficha de jugador (`href` null). */
function keeperRows(data: CompKeepers, size: number): LeaderRow[] {
  return data.rows
    .filter((row) => counts(row.clean_sheets))
    .slice(0, size)
    .map((row, index) => ({ rank: index + 1, name: row.player, clubName: row.club.name, clubCrest: row.club.crest, value: row.clean_sheets, href: null }));
}

/** Goleadores de una temporada de Liga 2 o 3 (sin autogoles, ya ordenados por la API): los `size` primeros (5 en el podio, 20 en Estadísticas de Torneo).
 * Las asistencias no se registran: `assists` es `null`; con la respuesta de `porterias-a-cero`, `cleanSheets` trae a los arqueros en su lugar (ver `PodiumLeaders`). `null` si no hay un solo gol. */
export function leadersCompetition(data: CompScorers | null | undefined, size: number = LEADERS_SIZE, keepers?: CompKeepers | null): PodiumLeaders | null {
  const scorers: LeaderRow[] = (data?.rows ?? [])
    .filter((row) => counts(row.goals))
    .slice(0, size)
    .map((row, index) => ({ rank: index + 1, name: row.player, clubName: row.club.name, clubCrest: row.club.crest, value: row.goals, href: null }));
  return scorers.length === 0 ? null : { scorers, assists: null, cleanSheets: keepers ? keeperRows(keepers, size) : null };
}
