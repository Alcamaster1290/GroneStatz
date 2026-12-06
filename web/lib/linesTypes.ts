/** Tipos de `GET /v1/lines`: ranking de combinaciones de un mismo equipo (L3 de `docs/plan-mejores-lineas.md`).
 * centrales = dupla de centrales con 4 atrás; medios = dupla dentro de un mediocampo de 3 o 4 titulares; trios = trío dentro de ese bloque;
 * cuartetos = los 4 mediocampistas de un bloque de 4; delanteros = dupla con exactamente 2 delanteros. */

export type LineKey = "centrales" | "medios" | "trios" | "cuartetos" | "delanteros";

/** Métrica que ordena: goles recibidos (centrales), puntos (medios, tríos, cuartetos) o goles a favor (delanteros), por partido. */
export type LineMetric = "ga_pg" | "gf_pg" | "points_pg";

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

/** Una combinación: las cifras son del equipo en los partidos que empezó con ella. Porcentajes en fracción 0-1. */
export interface LineRow {
  season: number;
  line: LineKey;
  rank: number;
  matches: number;
  /** Temporadas en que la combinación sumó partidos, separadas por comas: «2022,2023». */
  seasons: string;
  metric: LineMetric;
  value: number;
  ga_pg: number;
  gf_pg: number;
  gd_pg: number | null;
  points_pg: number | null;
  win_share: number | null;
  clean_sheet_share: number | null;
  xg_pg: number | null;
  xga_pg: number | null;
  xg_matches: number | null;
  n_without: number;
  without_value: number | null;
  without_ga_pg: number | null;
  without_gf_pg: number | null;
  without_points_pg: number | null;
  diff: number | null;
  diff_low: number | null;
  diff_high: number | null;
  ci_low: number | null;
  ci_high: number | null;
  league_mean: number | null;
  shrunk: number | null;
  sample: "corta" | "suficiente";
  distinguishable: boolean;
  z?: Num;
  /** Probabilidad 0-1 de que la combinación sea MEJOR que su equipo sin ella; el sentido (menos o más) ya viene resuelto por línea. */
  p_better?: Num;
  /** Contraste por minutos en cancha: solo los minutos en que estuvieron juntos («on») frente al resto del equipo («off»). */
  minutes_together?: Num;
  off_minutes?: Num;
  on_gf?: Num;
  on_ga?: Num;
  on_xgf?: Num;
  on_xga?: Num;
  off_gf?: Num;
  off_ga?: Num;
  off_xgf?: Num;
  off_xga?: Num;
  on_gd90?: Num;
  off_gd90?: Num;
  on_xgd90?: Num;
  off_xgd90?: Num;
  /** Diferencias on menos off, por 90 minutos, con su IC95. */
  diff_gd90?: Num;
  diff_gd90_low?: Num;
  diff_gd90_high?: Num;
  diff_xgd90?: Num;
  diff_xgd90_low?: Num;
  diff_xgd90_high?: Num;
  on_yellows_own?: Num;
  on_reds_own?: Num;
  on_yellows_rival?: Num;
  on_reds_rival?: Num;
  off_yellows_own?: Num;
  off_reds_own?: Num;
  off_yellows_rival?: Num;
  off_reds_rival?: Num;
  /** Probabilidad de que la diferencia de xGD por 90 sea favorable. */
  p_better_min?: Num;
  distinguishable_min?: boolean | null;
  /** Falso = pocos minutos exactos: no se muestra el contraste por minutos. */
  minutes_ok?: boolean | null;
  team: LineTeam;
  players: LinePlayer[];
}

/** Resultado agregado de la línea y el alcance (todas las combinaciones que llegan al mínimo de la línea, no solo las listadas). */
export interface LineSummary {
  n_combos: number;
  n_compared: number;
  n_favorable?: Num;
  share_favorable: Num;
  mean_diff?: Num;
  mean_z?: Num;
  n_trend_favorable: Num;
  n_trend_unfavorable?: Num;
  share_trend_favorable: Num;
  /** Proporción con tendencia que se esperaría por puro azar (0,20). */
  expected_trend_by_chance?: Num;
  /** Prueba binomial de que más de la mitad son favorables: optimista, porque las combinaciones comparten jugadores y partidos. */
  p_value_favorable: Num;
  /** El mismo contraste con un nulo por permutación (baraja los resultados dentro de cada equipo y temporada): la que decide el veredicto. Nulo si no se calculó. */
  p_value_perm?: Num;
  n_distinguishable?: Num;
  n_combos_min?: Num;
  share_favorable_min?: Num;
  mean_diff_xgd90?: Num;
  mean_diff_gd90?: Num;
  n_trend_favorable_min?: Num;
  share_trend_favorable_min?: Num;
  p_value_favorable_min?: Num;
  n_distinguishable_min?: Num;
}

export interface LineCoverage {
  reason: string;
  team_matches: number;
}

export interface LinesData {
  release_id: string;
  line: LineKey;
  season: number;
  metric: LineMetric;
  lower_is_better: boolean;
  minimums: Partial<Record<LineKey, number>>;
  coverage: LineCoverage[];
  summary: LineSummary | null;
  note: string;
  rows: LineRow[];
}
