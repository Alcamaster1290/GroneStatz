/** Tipos de `GET /v1/lines`: ranking de duplas de centrales y de delanteros de un mismo equipo (L3 de `docs/plan-mejores-lineas.md`). */

export type LineKey = "centrales" | "delanteros";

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

/** Una combinación: las cifras son del equipo en los partidos que empezó con ella. Porcentajes en fracción 0-1. */
export interface LineRow {
  season: number;
  line: LineKey;
  rank: number;
  matches: number;
  /** Temporadas en que la combinación sumó partidos, separadas por comas: «2022,2023». */
  seasons: string;
  metric: "ga_pg" | "gf_pg";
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
  sample: "justa" | "suficiente";
  distinguishable: boolean;
  team: LineTeam;
  players: LinePlayer[];
}

export interface LineCoverage {
  reason: string;
  team_matches: number;
}

export interface LinesData {
  release_id: string;
  line: LineKey;
  season: number;
  metric: "ga_pg" | "gf_pg";
  lower_is_better: boolean;
  minimums: Record<LineKey, number>;
  coverage: LineCoverage[];
  note: string;
  rows: LineRow[];
}
