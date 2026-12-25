import { getOptional } from "./competitions";
import type { PlayerTablesData, TablesLeague } from "./playerTables";

/** LAS RUTAS del endpoint de tablas de jugadores, en un solo lugar: si el backend las renombra, se ajustan aquí y en ningún otro archivo (la consulta `?limit=` se agrega en `playerTablesPath`). */
export const PLAYER_TABLES_ROUTES: Record<TablesLeague, (season: number) => string> = {
  /** Liga 1: por temporada (`season` 0 sería la carrera, si el backend la admite; si no, responde error y la sección no aparece). */
  "liga-1": (season) => `/v1/seasons/${season}/player-tables`,
  "liga-2": (season) => `/v1/competiciones/liga-2/${season}/jugadores-estadisticas`,
  "liga-3": (season) => `/v1/competiciones/liga-3/${season}/jugadores-estadisticas`,
};

/** Filas que se piden por tabla: las dos rutas devuelven 10 si no se pide más, y entonces «Ver más» no tendría nada que mostrar (el máximo del backend es 50). */
export const PLAYER_TABLES_LIMIT = 25;

/** La ruta de la API (con su consulta) de las tablas de jugadores de una liga y temporada. */
export function playerTablesPath(league: TablesLeague, season: number): string {
  return `${PLAYER_TABLES_ROUTES[league](season)}?limit=${PLAYER_TABLES_LIMIT}`;
}

/** Las tablas de jugadores son información complementaria: si la API es anterior y no tiene la ruta (404), responde un error o está apagada, `null` y la página sigue sin la sección «Jugadores».
 * `getOptional` es quien atrapa el error, porque `getJsonSafe` solo devuelve el 4xx y lanza ante un 5xx. */
export function getPlayerTables(league: TablesLeague, season: number): Promise<PlayerTablesData | null> {
  return getOptional<PlayerTablesData>(playerTablesPath(league, season));
}
