import { getOptional } from "./competitions";
import type { ClubTrajectory, MovementsData } from "./movements";

/** Los movimientos y la trayectoria son información complementaria: si la API responde un error (4xx o 5xx) o está apagada, `null` y la página sigue sin ellos.
 * `getOptional` es quien atrapa el error, porque `getJsonSafe` solo devuelve el 4xx y lanza ante un 5xx. */
export function getMovements(liga: string, season: number): Promise<MovementsData | null> {
  return getOptional<MovementsData>(`/v1/movimientos?liga=${encodeURIComponent(liga)}&season=${season}`);
}

/** `clubId` es el `team_id` (Liga 1) o la clave del club (Liga 2 y 3). */
export function getClubTrajectory(clubId: string | number): Promise<ClubTrajectory | null> {
  return getOptional<ClubTrajectory>(`/v1/clubs/${encodeURIComponent(String(clubId))}/trayectoria`);
}
