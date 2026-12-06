import type { MatchTeams, Team } from "@/lib/types";

/** Por qué un tramo no entra en la comparación (`valid: false`). */
export type StretchReason = "sin_impulso" | "xi_incompleto" | "minutos_no_exactos" | "expulsion" | "gol_reciente" | "duracion";

export interface StretchPlayer {
  player_id: number;
  name: string;
  short_name: string | null;
}

/**
 * Un tramo con el mismo once en cancha. `start`/`end` van en el reloj del impulso (0 a 91; 45,5 y 90,5 son los descuentos).
 * `relative` es el impulso medio del tramo desde la perspectiva del equipo menos el del partido entero: positivo, el equipo dominó más que en el resto del partido.
 */
export interface MatchStretch {
  stretch: number;
  start: number;
  end: number;
  duration: number;
  xi_size: number;
  exact: boolean;
  team_momentum: number | null;
  relative: number | null;
  valid: boolean;
  /** Solo cuando `valid` es falso. Se tipa como `string` también para no romper con razones nuevas del API. */
  reason: StretchReason | string | null;
  lineup: StretchPlayer[];
}

export interface MatchStretchSide {
  team: Team | null;
  side: "home" | "away";
  /** Minutos cubiertos por tramos válidos. */
  valid_minutes: number;
  stretches: MatchStretch[];
}

/** `GET /v1/matches/{id}/stretches`. */
export interface MatchStretches {
  release_id?: string;
  match_id?: number;
  teams?: MatchTeams;
  available: boolean;
  missing_reason?: string | null;
  sides: MatchStretchSide[];
}
