/** Tipos de `GET /v1/lines`: Estadísticas de Torneo de las líneas de Liga 1 (combinaciones de un mismo equipo).
 * centrales = dupla de centrales con 4 atrás; medios = dupla dentro de un mediocampo de 3 o 4 titulares; trios = trío dentro de ese bloque;
 * delanteros = dupla con exactamente 2 delanteros. Las filas llegan ordenadas por `rank` (el puntaje encogido `score_shrunk`). */

export type LineKey = "centrales" | "medios" | "trios" | "delanteros";

/** Métrica única con que se ordenaba antes cada línea (compatibilidad). */
export type LineMetric = "ga_pg" | "gf_pg" | "points_pg";

/** Variables con que se compara cada combinación frente a las demás del alcance (`z_<v>` y `pct_<v>`: más es mejor siempre). */
export type LineFeature =
  | "ga_pg"
  | "gf_pg"
  | "points_pg"
  | "clean_sheet_share"
  | "ga90"
  | "xga90"
  | "sa90"
  | "gf90"
  | "xgf90"
  | "sf90"
  | "xgd90"
  | "member_goals90"
  | "member_assists90"
  | "member_shots90"
  | "member_xg90";

export interface LinePlayer {
  player_id: number;
  name: string;
  short_name: string | null;
  photo: string | null;
}

export interface LineTeam {
  team_id: number;
  name: string;
  full_name?: string | null;
  color: string | null;
  crest: string | null;
}

type Num = number | null | undefined;

/** Una combinación. Las cifras «por partido» son del equipo en los partidos que empezó con ella; las «por 90» cuentan solo el tiempo en que estuvieron juntos en cancha
 * («on») frente al resto del tiempo del equipo («off»). Porcentajes en fracción 0-1; percentiles `pct_*` de 0 a 100. */
export type LineRow = {
  season: number;
  line: LineKey;
  /** Puesto por `score_shrunk` (en coma flotante; los empates comparten puesto); nulo sin puntaje. */
  rank: number | null;
  /** Posición única 1..n (desempatada con las demás variables): la API ya ordena por ella. */
  order?: number | null;
  n_effective?: Num;
  tie_break_z?: Num;
  matches: number;
  /** Temporadas en que la combinación sumó partidos, separadas por comas: «2022,2023». */
  seasons: string;
  team: LineTeam;
  players: LinePlayer[];
  /** Puntos por partido sobre el promedio de las combinaciones del alcance, sin y con acercamiento al promedio. */
  score?: Num;
  score_shrunk?: Num;
  shrink_k?: Num;
  /** Probabilidad 0-1 de que el equipo rinda mejor con la combinación que sin ella; `null` cuando la API no la publica (hoy, en todas las filas). */
  p_improves?: Num;
  improve_diff?: Num;
  improve_diff_shrunk?: Num;
  rank_metric?: Num;
  ga_pg?: Num;
  gf_pg?: Num;
  points_pg?: Num;
  clean_sheets?: Num;
  clean_sheet_share?: Num;
  without_ga_pg?: Num;
  without_gf_pg?: Num;
  without_points_pg?: Num;
  without_clean_sheet_share?: Num;
  diff_clean_sheet_share?: Num;
  diff_points_pg?: Num;
  on_ga90?: Num;
  off_ga90?: Num;
  on_gf90?: Num;
  off_gf90?: Num;
  on_xga90?: Num;
  off_xga90?: Num;
  on_xgf90?: Num;
  off_xgf90?: Num;
  on_xgd90?: Num;
  off_xgd90?: Num;
  on_sf?: Num;
  on_sa?: Num;
  off_sf?: Num;
  off_sa?: Num;
  on_sf90?: Num;
  on_sa90?: Num;
  off_sf90?: Num;
  off_sa90?: Num;
  diff_ga90?: Num;
  diff_xga90?: Num;
  diff_sa90?: Num;
  diff_gf90?: Num;
  diff_xgf90?: Num;
  diff_sf90?: Num;
  member_goals?: Num;
  member_assists?: Num;
  member_shots?: Num;
  member_xg?: Num;
  member_goals90?: Num;
  member_assists90?: Num;
  member_shots90?: Num;
  member_xg90?: Num;
  member_goal_share?: Num;
  member_assist_share?: Num;
  member_shot_share?: Num;
  member_xg_share?: Num;
  /** La parte que les tocaría si los 10 titulares de campo aportaran igual: integrantes / 10. */
  fair_share?: Num;
} & Partial<Record<`pct_${LineFeature}` | `z_${LineFeature}`, Num>>;

/** Peso de una variable en el puntaje de la línea (puntos por partido por cada desviación por encima del promedio). */
export interface LineWeight {
  variable: string;
  higher_is_better: boolean;
  weight: number;
  prior_weight?: number | null;
  baseline_weight?: number | null;
  /** Marca la variable que lleva el peso. */
  is_baseline: boolean;
  /** Es la métrica con que se ordenaba antes la línea. */
  is_current_metric?: boolean | null;
}

/** Ajuste y validación del puntaje de la línea (iguales en todas sus filas). `alpha` nulo = infinito: el puntaje es exactamente una variable. */
export interface LineModel {
  alpha: number | null;
  shrink_k: Num;
  prior_sd_improve?: Num;
  improve_sigma?: Num;
  improve_pairs?: Num;
  improve_tau2_z?: Num;
  n_obs: Num;
  n_combos: Num;
  train_seasons: string | null;
  baseline_variable: string | null;
  prior_variable: string | null;
  cv_spearman_model: Num;
  cv_spearman_baseline: Num;
  cv_spearman_xgd: Num;
  cv_rmse_model: Num;
  cv_rmse_baseline: Num;
  cv_rmse_xgd: Num;
  cv_rmse_null: Num;
  cv_detail: string | null;
  fallback: boolean | null;
  signal?: boolean | null;
  /** Falso: en esa línea el puntaje no predijo los puntos de temporadas no vistas mejor que el promedio. */
  signal_score?: boolean | null;
  /** Falso: el contraste con y sin la combinación no se repitió entre mitades; no se publica `p_improves`. */
  signal_improves?: boolean | null;
  single_variable?: boolean | null;
  beats_current_metric?: boolean | null;
  beats_null?: boolean | null;
  tie_break?: string | null;
  /** Verdadero cuando `alpha` es nulo (infinito): el puntaje es exactamente una variable. */
  alpha_infinite?: boolean | null;
}

export interface LineCoverage {
  reason: string;
  team_matches: number;
}

export interface LinesData {
  release_id: string;
  line: LineKey;
  season: number;
  sort?: string;
  /** Aviso público de la línea (solo si no tiene señal), o nulo. */
  notice?: string | null;
  metric: LineMetric;
  lower_is_better: boolean;
  minimums: Partial<Record<LineKey, number>>;
  coverage: LineCoverage[];
  /** La única nota metodológica, en tono público. */
  note: string;
  weights?: LineWeight[];
  model?: LineModel | null;
  rows: LineRow[];
}
