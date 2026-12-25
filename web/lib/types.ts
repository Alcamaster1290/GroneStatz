/** Forma de las respuestas de la API (`gronestats/api/queries.py`). Un dato ausente llega como `null`, nunca como cero. */
import type { CalendarStatusValue } from "@/lib/movements";
import type { ResultOverride } from "@/lib/resultOverride";

export interface Team {
  team_id: number;
  name: string;
  full_name: string | null;
  color: string | null;
  level: string | null;
  stadium: string | null;
  department: string | null;
  region: string | null;
  crest: string | null;
}

export interface ReleaseInfo {
  release_id: string;
  schema_version: string;
  built_at: string | null;
  data_as_of: string | null;
  seasons: number[];
  models: Record<string, string>;
}

export interface SeasonInfo {
  season: number;
  tournaments: string[];
  rounds: Record<string, number>;
}

export interface StandingRow extends Partial<Team> {
  pos: number;
  team_id: number;
  pj: number;
  pg: number;
  pe: number;
  pp: number;
  gf: number;
  gc: number;
  dg: number;
  pts: number;
}

export interface Standings {
  release_id: string;
  season: number;
  tournament: string;
  round_number: number;
  rounds: number;
  rows: StandingRow[];
}

export type LeagueCondition = "general" | "local" | "visita";
export type LeagueValues = "promedio" | "total";

export interface LeagueRow {
  pos: number;
  team_id: number;
  name: string | null;
  color: string | null;
  crest: string | null;
  level: string | null;
  pj: number;
  pts: number;
  eff: number | null;
  gf: number;
  gc: number;
  dg: number;
  xg: number | null;
  xga: number | null;
  possession: number | null;
  shots: number | null;
  /** Tiros recibidos: los que hicieron los rivales en esos mismos partidos. */
  shots_against: number | null;
  shots_on_target: number | null;
  corners: number | null;
  saves: number | null;
  fouls: number | null;
  yellow: number | null;
  red: number | null;
  /** Partidos con estadísticas de equipo (los promedios se calculan sobre ellos). */
  n_stats: number;
}

export interface LeagueTableData {
  release_id: string;
  season: number;
  tournament: string;
  round_number: number;
  rounds: number;
  condition: LeagueCondition;
  /** Altura de la sede de los partidos que se cuentan: todas, llano o altura. */
  altitude: "todas" | "llano" | "altura";
  values: LeagueValues;
  sort: string;
  order: "asc" | "desc";
  note: string | null;
  rows: LeagueRow[];
}

export interface Importance {
  band: number | null;
  band_name: string | null;
  lives: number | null;
  threshold_used: number;
  matches_before: number;
  matches_remaining: number;
  points_before: number;
  points_needed: number;
}

export interface StripMatch {
  match_id: number;
  tournament: string;
  round_number: number | null;
  date: string | null;
  status: string | null;
  calendar_status?: CalendarStatusValue;
  is_home: boolean;
  rival: Team | null;
  estadio: string | null;
  ciudad: string | null;
  altitude_m: number | null;
  altitude_diff_m: number | null;
  goals_for: number | null;
  goals_against: number | null;
  result: "G" | "E" | "P" | null;
  xg_for: number | null;
  xg_against: number | null;
  yellow_for: number | null;
  yellow_against: number | null;
  red_for: number | null;
  red_against: number | null;
  formation: string | null;
  defenders_ok: boolean | null;
  importance: Importance | null;
  p_title_before: number | null;
  p_title_after: number | null;
  /** Un cambio en mesa del resultado: `goals_for`/`goals_against` ya son los de cancha y aquí va el oficial, en el orden del partido (local primero). `null` si no hubo; ausente en las respuestas antiguas. */
  result_override?: ResultOverride | null;
}

/** Récord del equipo en los partidos de llano o de altura (por la altitud de la sede). */
export interface AltitudeSplit {
  played: number;
  wins: number;
  draws: number;
  losses: number;
  points: number;
  /** Puntos obtenidos sobre los posibles, de 0 a 1; `null` sin partidos. */
  pct: number | null;
  goals_for: number;
  goals_against: number;
}

export interface TeamAltitude {
  cuts: AltitudeCuts;
  /** El tipo de su sede habitual; `null` si no tiene partidos de local con altitud. */
  base_band: "llano" | "altura" | "media" | null;
  /** Por torneo y para los dos juntos («Acumulada»); `unknown` son los partidos jugados sin altitud de la sede. */
  tournaments: Record<string, { llano: AltitudeSplit; altura: AltitudeSplit; unknown: number }>;
}

/** Promedios por partido de un conjunto de partidos del equipo (`/v1/teams/{id}/seasons/{temporada}/style`). Los de equipo salen solo de los partidos con estadísticas (`with_stats`). */
export interface StyleStats {
  matches: number;
  with_stats: number;
  points: number;
  points_per_match: number | null;
  goals_for: number | null;
  goals_against: number | null;
  xg_for: number | null;
  xg_against: number | null;
  possession: number | null;
  shots_for: number | null;
  shots_against: number | null;
  shots_on_target_for: number | null;
  /** Precisos sobre pases, de 0 a 1. */
  pass_pct: number | null;
  fouls: number | null;
}

export interface StyleBlock {
  index: number;
  complete: boolean;
  first_round: number | null;
  last_round: number | null;
  first_date: string | null;
  last_date: string | null;
  /** El torneo del bloque, o `null` si cruza de Apertura a Clausura. */
  tournament: string | null;
  stats: StyleStats;
  figure: { player_id: number; name: string | null; photo: string | null; rating: number; matches: number } | null;
}

export interface TeamStyle {
  release_id: string;
  team: Team;
  season: number;
  tournament: string;
  block_size: number;
  overall: StyleStats | null;
  blocks: StyleBlock[];
  missing_reason: string | null;
}

/** Récord del equipo en un grupo de partidos: un nivel de rival o una banda de importancia (`key`). */
export interface ContextRow extends AltitudeSplit {
  key: string;
}

export interface TeamContexts {
  /** Por torneo y para los dos juntos («Acumulada»). Los niveles vienen todos, de más a menos exigente; las bandas, solo las que tienen partidos. */
  tournaments: Record<string, { rival_level: ContextRow[]; importance: ContextRow[]; unknown_level: number; unknown_importance: number }>;
}

/** Cómo le fue a un equipo en una temporada, por altitud de la sede, nivel del rival e importancia del partido (`/v1/teams/{id}/history`). */
export interface TeamHistorySeason {
  season: number;
  base_altitude_m: number | null;
  altitude: { llano: AltitudeSplit; altura: AltitudeSplit; unknown: number };
  rival_level: ContextRow[];
  importance: ContextRow[];
  unknown_level: number;
  unknown_importance: number;
}

export interface TeamHistoryData {
  release_id: string;
  team: Team;
  tournament: string;
  /** De la temporada más antigua a la más reciente; una temporada sin ese torneo no aparece. */
  seasons: TeamHistorySeason[];
}

export interface TeamMatches {
  release_id: string;
  team: Team;
  season: number;
  /** Nivel del club en esa temporada (por su puesto en la acumulada), no el de referencia de `team.level`. */
  team_level?: string | null;
  base_altitude_m?: number | null;
  tournaments: Record<string, StripMatch[]>;
  altitude?: TeamAltitude;
  contexts?: TeamContexts;
  missing_reason?: string;
}

export interface TitlePoint {
  k: number;
  p_title: number;
  points: number | null;
  match_id: number | null;
}

export interface TitleSeries {
  team_id: number;
  name: string;
  color: string | null;
  crest: string | null;
  final_points: number | null;
  series: TitlePoint[];
}

export interface TitleRace {
  release_id: string;
  season: number;
  tournament: string | null;
  team: Team;
  teams: TitleSeries[];
  missing_reason?: string;
}

export interface TeamPlayer {
  player_id: number;
  name: string;
  short_name: string | null;
  position: string | null;
  photo: string | null;
  matches: number;
  minutes: number | null;
  goals: number | null;
  assists: number | null;
  rating: number | null;
  shots: number;
  xg: number;
}

export interface TeamPlayers {
  release_id: string;
  team: Team;
  season: number;
  players: TeamPlayer[];
  missing_reason: string | null;
}

export interface Shot {
  shot_id: number;
  player_id: number | null;
  player_name: string | null;
  team_id: number;
  is_home: boolean;
  minute: number | null;
  x: number | null;
  y: number | null;
  xg: number | null;
  is_goal: boolean;
  situation: string | null;
  body_part: string | null;
  shot_type: string | null;
  goal_mouth_y?: number | null;
  goal_mouth_z?: number | null;
  goal_mouth_zone?: string | null;
}

export interface MatchSide {
  team: Team | null;
  score: number | null;
  formation: string | null;
  defenders_ok: boolean | null;
  xg: number | null;
  importance: Importance | null;
  p_title_after: number | null;
}

export interface MatchPlayer {
  player_id: number;
  name: string;
  photo: string | null;
  team_id: number;
  position: string | null;
  minutesplayed: number | null;
  goals: number | null;
  assists: number | null;
  saves: number | null;
  rating: number | null;
}

export interface MatchTeams {
  home: Team | null;
  away: Team | null;
}

/** Valor de un equipo en una estadística del partido; ``made`` y ``of`` solo existen en las de «aciertos/intentos» (y la precisión de pases). */
export interface MatchStatCell {
  value: number;
  made: number | null;
  of: number | null;
}

export interface MatchStatMetric {
  key: string;
  label: string;
  unit: "%" | "";
  digits: number;
  lower_is_better: boolean;
  home: MatchStatCell | null;
  away: MatchStatCell | null;
}

export interface MatchStatsData {
  release_id: string;
  match_id: number;
  teams: MatchTeams;
  available: boolean;
  missing_reason: string | null;
  detailed: boolean;
  groups: { group: string; metrics: MatchStatMetric[] }[];
}

export interface MomentumPoint {
  minute: number;
  value: number;
  smooth: number;
}

export interface MatchMomentumData {
  release_id: string;
  match_id: number;
  teams: MatchTeams;
  available: boolean;
  missing_reason: string | null;
  points: MomentumPoint[];
  max_abs: number | null;
  dominance: { home: number; away: number; neutral: number } | null;
}

/** Un jugador que jugó, con sus minutos de entrada y salida (`/v1/matches/{id}/stints`). `minute_in` 0 es titular; `minute_out` nulo, que jugó hasta el final. */
export interface StintPlayer {
  player_id: number;
  name: string;
  short_name: string | null;
  photo: string | null;
  team_id: number;
  shirt_number: number | null;
  is_starter: boolean | null;
  minute_in: number | null;
  minute_out: number | null;
  minutes: number | null;
  exit_reason: "cambio" | "expulsion" | null;
  /** «sofascore»: el minuto exacto de los incidentes de SofaScore (manda donde existen); «dechalaca»: el minuto exacto de la ficha; «estimado»: deducido de los minutos de SofaScore (las entradas pueden errar unos minutos). */
  source: "sofascore" | "dechalaca" | "estimado";
  /** La ficha (o los incidentes) no cuadran con los minutos de SofaScore (otro titular o un tiempo en cancha que no cuadra con sus minutos). */
  review: boolean;
  /** Amarillas del jugador en el partido según la ficha: 0 si la ficha no lista ninguna; `null` sin ficha o con la pareja dudosa (no se sabe, no es cero). La roja es `exit_reason` «expulsion». */
  yellows: number | null;
  /** Rojas del jugador en el partido (0 si el partido tiene registro y no hay roja; `null` sin registro). Cuenta también la roja de minuto desconocido de quien ya había salido en un cambio: `exit_reason` sigue diciendo cómo salió. */
  reds: number | null;
  position: string | null;
  rating: number | null;
}

export interface StintChange {
  minute: number;
  side: "home" | "away";
  approx: boolean;
  in: number[];
  out: number[];
}

export interface StintRed {
  minute: number;
  side: "home" | "away";
  player_id: number;
}

export interface MatchStintsData {
  release_id: string;
  match_id: number;
  teams: MatchTeams;
  available: boolean;
  missing_reason: string | null;
  sources: { sofascore: number; dechalaca: number; estimado: number; review: number };
  players: { home: StintPlayer[]; away: StintPlayer[] };
  changes: StintChange[];
  reds: StintRed[];
}

export interface PositionPlayer {
  player_id: number;
  name: string | null;
  shirt_number: number | null;
  position: string | null;
  x: number;
  y: number;
  points_count: number | null;
  minutes: number | null;
  /** Defensa declarado que fue el punto más adelantado de su equipo, con toques y minutos que lo respaldan. */
  ahead_of_role: boolean;
  /** Delantero declarado que quedó por detrás de la línea de defensas de su equipo, con toques y minutos que lo respaldan. */
  behind_defense: boolean;
}

export interface PositionSide {
  strategy: "titulares" | "minutos" | "todos" | "sin datos";
  players: PositionPlayer[];
}

export interface MatchPositionsData {
  release_id: string;
  match_id: number;
  teams: MatchTeams;
  available: boolean;
  missing_reason: string | null;
  home: PositionSide;
  away: PositionSide;
}

export interface OddsTeam {
  team: { team_id: number; name: string | null; color: string | null; crest: string | null };
  p: number[];
  points: number[];
  /** Partidos pendientes en cada fecha (alineado con `rounds`): de esa fecha o antes y que todavía no cuentan. Falta en una API anterior. */
  pending?: number[];
}

export interface OddsTournament {
  tournament: string;
  rounds: number[];
  last_round: number | null;
  complete: boolean;
  split: number | null;
  teams: OddsTeam[];
}

/** Un partido de un equipo en el Apertura o el Clausura; el marcador es el del equipo y falta si no se jugó. */
export interface OddsFixture {
  match_id: number;
  round: number | null;
  date: string | null;
  rival: string | null;
  home: boolean;
  goals_for: number | null;
  goals_against: number | null;
  status: string | null;
  calendar_status?: CalendarStatusValue;
  /** Fecha en que cuenta en la curva: la suya o, si es aplazado, la jornada más cercana a la que se jugó. Falta en una API anterior (se usa `round`). */
  effective_round?: number | null;
}

export interface TitleOddsData {
  release_id: string;
  season: number;
  tournaments: OddsTournament[];
  /** Torneo (Apertura o Clausura) → equipo → sus partidos por fecha. */
  schedule?: Record<string, Record<string, OddsFixture[]>>;
}

export interface SimTeam {
  team: Team | null;
  played: number;
  points: number;
  goal_diff: number;
  position_now: number;
  rating: number;
  p_title: number;
  p_title_base: number;
  p_podium: number;
  points_expected: number;
  points_low: number;
  points_high: number;
  position_expected: number;
  final: { pos: number; pts: number } | null;
  sanction: number | null;
}

export interface SimFixture {
  match_id: number;
  round: number | null;
  date: string | null;
  status: string | null;
  /** Del partido de verdad, no de la simulación; un pendiente que aún no se juega es `pending` y no muestra texto (ver `pendingStatusLabel`). */
  calendar_status?: CalendarStatusValue;
  home: Team | null;
  away: Team | null;
  p_home: number;
  p_draw: number;
  p_away: number;
  real: { home: number; away: number } | null;
  fixed: { home: number; away: number; source: "hipotesis" | "real" } | null;
}

export interface SimulatorData {
  release_id: string;
  season: number;
  tournament: string;
  round: number;
  rounds: { last: number; default: number };
  complete: boolean;
  real: boolean;
  model: { k: number; home: number; altitude: number; draw_max: number; sigma: number; n_sim: number };
  teams: SimTeam[];
  remaining: SimFixture[];
  hypotheses: number;
  fixed: number;
  ignored: number[];
}

/** Predicción previa de un partido de los torneos cortos (`match_forecast`): 1X2 y probabilidad de título antes y después; `*_after` es nulo si aún no se jugó. */
export interface MatchForecast {
  p_home: number;
  p_draw: number;
  p_away: number;
  p_title_home_before: number;
  p_title_away_before: number;
  p_title_home_after: number | null;
  p_title_away_after: number | null;
  as_of: string;
  as_of_estimated: boolean;
  model_version: string;
}

export interface MatchDetail {
  release_id: string;
  match: {
    match_id: number;
    season: number;
    tournament: string;
    round_number: number | null;
    date: string | null;
    status: string | null;
    calendar_status?: CalendarStatusValue;
    estadio: string | null;
    ciudad: string | null;
    arbitro: string | null;
    altitude_m: number | null;
    /** Solo en los partidos de la fase final que se definieron por penales. */
    penalties?: { home: number; away: number };
    home: MatchSide;
    away: MatchSide;
    /** Lo que decía el modelo justo antes del partido (sin verlo); nulo sin predicción (anulado, fase final) y ausente con una API anterior. */
    forecast?: MatchForecast | null;
    /** El motivo y la fuente de un resultado administrativo (anulado o adjudicado), «<motivo> Fuente: <fuente>.»; nulo sin nota y ausente con una API anterior. */
    result_note?: string | null;
    /** El resultado oficial y el de cancha (anulado) de un partido que una resolución cambió; nulo sin cambio y ausente con una API anterior. `home.score` ya es el oficial. */
    result_override?: ResultOverride | null;
  };
  shots: Shot[];
  players: MatchPlayer[];
}

export interface PlayerSeason {
  season: number;
  team_id: number | null;
  team: Team | null;
  matches: number;
  minutes: number | null;
  goals: number | null;
  assists: number | null;
  yellow: number | null;
  red: number | null;
  rating: number | null;
  shots: number;
  xg: number;
  goals_minus_xg: number;
  /** Amarillas y rojas de las fichas de DeChalaca (~95 % de los partidos): `null` si el jugador no tiene ninguna ficha con dato en esa temporada (no es un cero). */
  yellow_cards: number | null;
  red_cards: number | null;
}

/** Las cifras de la ficha: una temporada o, en «Todas», la suma de todas (`season` `null`). */
export type PlayerStats = Omit<PlayerSeason, "season"> & { season: number | null };

export interface PlayerProfile {
  release_id: string;
  player: { player_id: number; name: string; short_name: string | null; position: string | null; team: Team | null; photo: string | null };
  seasons: PlayerSeason[];
  /** «season» (una temporada) o «career» (`?season=todas`: `selected_season` es `null` y `season_stats` suma todas). */
  scope: "season" | "career";
  selected_season: number | null;
  season_stats: PlayerStats | null;
  missing_reason: string | null;
}

export interface PlayerShot {
  match_id: number;
  season: number;
  minute: number | null;
  x: number | null;
  y: number | null;
  xg: number | null;
  is_goal: boolean;
  situation: string | null;
  body_part: string | null;
  shot_type: string | null;
  goal_mouth_y?: number | null;
  goal_mouth_z?: number | null;
  goal_mouth_zone?: string | null;
  date: string | null;
  rival: string | null;
}

export interface PlayerShots {
  release_id: string;
  player_id: number;
  season: number | null;
  shots: PlayerShot[];
  missing_reason: string | null;
}

export interface Heatmap {
  release_id: string;
  player_id: number;
  season: number | null;
  cols: number;
  rows: number;
  total: number;
  matches: number;
  cells: { ix: number; iy: number; n: number }[];
  missing_reason: string | null;
}

export interface CoverageRow {
  season: number;
  kind: string;
  expected: number;
  present: number;
  missing: number;
  /** SofaScore respondió 404: no se puede recuperar. */
  missing_from_source: number;
  /** Nunca se pidió. */
  pending: number;
  failed: number;
  blocked: number;
}

export interface ActionableGap {
  season: number;
  kind: string;
  pending: number;
  failed: number;
  blocked: number;
}

export interface KnownGap {
  season: number | null;
  kind: string;
  scope: string;
  reason: string;
  source: string;
}

export interface ModelRun {
  model: string;
  version: string;
  trained_on: string;
  params: Record<string, unknown> | string;
  metrics: unknown;
}

export interface Status {
  release_id: string;
  built_at: string | null;
  data_as_of: string | null;
  stale: boolean;
  stale_after_hours: number;
  overdue_matches: number;
  coverage: CoverageRow[];
  actionable: ActionableGap[];
  known_gaps: KnownGap[];
  ledger: Record<string, Record<string, Record<string, number>>>;
  models: ModelRun[];
  release_log: { release_id: string; built_at: string; matches: number; data_as_of: string | null }[];
}

/* --- jugadores y scouting --------------------------------------------------------------------------------------------- */

export type PlayerValues = "totales" | "por90";

export interface PlayerTeamRef {
  team_id: number;
  name: string;
  color: string | null;
  crest: string | null;
}

export interface PlayerRef {
  player_id: number;
  name: string;
  short_name: string | null;
  photo: string | null;
  team: PlayerTeamRef | null;
}

/** Una fila del índice: cifras por 90 o totales según el filtro «valores»; `null` = la temporada no la registró. */
export interface PlayerRow extends PlayerRef {
  role: string | null;
  age: number | null;
  height: number | null;
  matches: number;
  minutes: number;
  rating: number | null;
  goals: number | null;
  assists: number | null;
  xg: number | null;
  shots: number | null;
  shots_on_target: number | null;
  key_passes: number | null;
  dribbles_won: number | null;
  passes: number | null;
  tackles: number | null;
  interceptions: number | null;
  aerials_won: number | null;
  saves: number | null;
  pass_pct: number | null;
  duel_pct: number | null;
}

export interface PlayersData {
  release_id: string;
  season: number;
  total: number;
  limit: number;
  offset: number;
  filters: { q: string | null; team_id: number | null; role: string | null; min_minutes: number; age_min: number | null; age_max: number | null; values: PlayerValues; sort: string; order: "asc" | "desc" };
  unavailable: string[];
  note: string | null;
  rows: PlayerRow[];
}

export interface LeaderRow extends PlayerRef {
  value: number;
  matches: number | null;
  minutes: number | null;
}

export interface LeaderCategory {
  key: string;
  label: string;
  /** «ataque» (goles, asistencias, tiros, pases, valoración) o «defensa» (quites, despejes y lo del arquero). */
  group: "ataque" | "defensa";
  kind: "total" | "media";
  min_minutes: number | null;
  role: string | null;
  rows: LeaderRow[];
}

export interface PlayerLeaders {
  release_id: string;
  season: number;
  categories: LeaderCategory[];
}

export interface ScoutingMetric {
  key: string;
  label: string;
  unit: "por 90" | "%";
  value: number;
  percentile: number | null;
  pool: number | null;
  /** Puesto entre los de su posición y temporada (1 = el mejor, también donde menos es mejor); `null` sin percentil. */
  rank: number | null;
  /** Media de la métrica en ese grupo, con las mismas unidades que `value`. */
  pool_mean: number | null;
  lower_is_better: boolean;
}

export interface SimilarPlayer extends PlayerRef {
  rank: number;
  similarity: number;
  age: number | null;
  minutes: number | null;
}

export interface PlayerScouting {
  release_id: string;
  player_id: number;
  season: number | null;
  seasons: number[];
  available: boolean;
  missing_reason: string | null;
  min_minutes: number;
  role?: string | null;
  role_label?: string | null;
  age?: number | null;
  height?: number | null;
  matches?: number | null;
  minutes?: number | null;
  rating?: number | null;
  team?: Team | null;
  eligible?: boolean;
  groups: { group: string; metrics: ScoutingMetric[] }[];
  similar: SimilarPlayer[];
}

/* --- comparador ------------------------------------------------------------------------------------------------------- */

export type ClubSide = "favor" | "contra";

export interface ClubCell {
  value: number | null;
  n: number;
  rank: number | null;
  /** Clubes con dato en el contexto de este lado: el puesto es entre ellos. */
  n_clubs: number;
  /** Promedio de la liga en el contexto de este lado. */
  league: number | null;
}

/** El contexto con que se midió a un club: condición y altura de la sede. */
export interface ClubContext {
  condition: LeagueCondition;
  altitude: "todas" | "llano" | "altura";
}

export interface ClubMetric {
  key: string;
  label: string;
  unit: "%" | "por partido";
  digits: number;
  lower_is_better: boolean;
  league: number;
  n_clubs: number;
  a: ClubCell;
  b: ClubCell;
}

export interface CompareClubsData {
  release_id: string;
  season: number;
  tournament: string;
  condition: LeagueCondition;
  side: ClubSide;
  contexts: { a: ClubContext; b: ClubContext };
  teams: { a: PlayerTeamRef; b: PlayerTeamRef };
  matches: { a: number; b: number };
  groups: { group: string; metrics: ClubMetric[] }[];
  unavailable: string[];
  note: string | null;
  /** Solo entre temporadas (`season_b` distinto): la temporada de cada lado. Sin el campo, los dos lados son de `season`. */
  seasons?: { a: number; b: number };
}

export interface CompareCell {
  player_id: number;
  value: number | null;
  percentile: number | null;
  pool: number | null;
}

export interface CompareMetric {
  key: string;
  label: string;
  unit: "por 90" | "%";
  lower_is_better: boolean;
  values: CompareCell[];
  leader_id: number | null;
}

export interface ComparedPlayer extends PlayerRef {
  role: string;
  age: number | null;
  height: number | null;
  matches: number | null;
  minutes: number | null;
  rating: number | null;
  eligible: boolean;
}

/** Un eje del radar: promedio de los percentiles de sus métricas; `available` es falso si la posición no tiene ninguna (no se dibuja, no vale 0). */
export interface RadarAxis {
  key: string;
  label: string;
  metrics: string[];
  available: boolean;
  /** Promedio del eje en el grupo de la posición (0 a 100); nulo si el eje no tiene datos. */
  average: number | null;
}

export interface RadarData {
  axes: RadarAxis[];
  players: { player_id: number; values: Record<string, number | null> }[];
  /** «Promedio de delanteros». */
  average_label: string;
}

export interface ComparePlayersData {
  release_id: string;
  season: number;
  role: string;
  role_label: string;
  min_minutes: number;
  players: ComparedPlayer[];
  groups: { group: string; metrics: CompareMetric[] }[];
  /** Campo añadido después: las respuestas anteriores no lo traen. */
  radar?: RadarData;
}

/* --- carrera de puntos ------------------------------------------------------------------------------------------------- */

/** El partido que dio los puntos de una jornada: rival (`o`), si fue de local (`h`), goles a favor y en contra, puntos ganados y sanción aplicada en ese partido. */
export interface RaceGame {
  m: number;
  o: number;
  h: boolean;
  gf: number;
  gc: number;
  pts: number;
  adj: number;
}

export interface RaceTeam {
  team_id: number;
  name: string;
  color: string | null;
  crest: string | null;
  points: number[];
  pos: number[];
  games: (RaceGame | null)[];
}

export interface PointsRaceData {
  release_id: string;
  season: number;
  tournament: string;
  frames: number;
  teams: RaceTeam[];
  phase_split: number | null;
  note: string;
}

/* --- catálogo de partidos ---------------------------------------------------------------------------------------------- */

export interface Pair<T> {
  home: T | null;
  away: T | null;
}

export interface MatchCatalogRow {
  match_id: number;
  season: number;
  tournament: string;
  round_number: number | null;
  date: string | null;
  status: string | null;
  /** Estado normalizado del calendario (jugado, de oficio, anulado o aplazado); la API lo entrega junto a `status`. */
  calendar_status?: CalendarStatusValue;
  home: PlayerTeamRef;
  away: PlayerTeamRef;
  home_score: number | null;
  away_score: number | null;
  estadio: string | null;
  ciudad: string | null;
  /** Altitud de la sede en metros; `null` si no la tenemos. */
  altitude_m: number | null;
  arbitro: string | null;
  xg: Pair<number>;
  possession: Pair<number>;
  shots: Pair<number>;
  shots_on_target: Pair<number>;
  /** Resultado desde el lado del equipo elegido: G, E o P; `null` sin equipo o sin marcador. */
  result: "G" | "E" | "P" | null;
  /** Un cambio en mesa del resultado: `home_score`/`away_score` ya son los de cancha y aquí va el oficial. `null` si no hubo; ausente en las respuestas antiguas. */
  result_override?: ResultOverride | null;
}

export interface MatchSummary {
  matches: number;
  goals_per_match?: number;
  home_wins?: number;
  draws?: number;
  away_wins?: number;
  xg_per_match?: number | null;
  xg_matches?: number;
  team?: { wins: number; draws: number; losses: number; goals_for: number; goals_against: number; points: number };
}

export interface MatchCatalog {
  release_id: string;
  season: number;
  total: number;
  limit: number;
  offset: number;
  summary: MatchSummary;
  rows: MatchCatalogRow[];
}

/** Los cortes de altitud con que la API clasifica las sedes: llano por debajo de `llano_max_m`, altura desde `altura_min_m`. */
export interface AltitudeCuts {
  llano_max_m: number;
  altura_min_m: number;
}

export interface AltitudeMatch {
  match_id: number;
  tournament: string;
  round_number: number | null;
  date: string | null;
  /** El club figura de local en el fixture (no siempre es la sede donde se jugó). */
  home: boolean;
  rival: PlayerTeamRef;
  estadio: string | null;
  ciudad: string | null;
  altitude_m: number | null;
  gf: number | null;
  ga: number | null;
  result: "G" | "E" | "P";
}

export interface AltitudeClub extends PlayerTeamRef {
  /** Sede habitual: la mediana de la altitud de sus partidos de local. */
  base_altitude_m: number;
  played: number;
  wins: number;
  draws: number;
  losses: number;
  points: number;
  /** Puntos obtenidos sobre los posibles, de 0 a 1. */
  pct: number | null;
  /** Partidos de local en una sede del mismo tipo que su sede habitual. */
  home_played: number;
  home_pct: number | null;
  /** % de puntos de local menos el % en el contexto: positivo si saca menos allí. */
  effect: number | null;
  matches: AltitudeMatch[];
}

export interface AltitudeReport {
  release_id: string;
  season: number;
  tournament: string;
  cuts: AltitudeCuts;
  high_clubs: AltitudeClub[];
  low_clubs: AltitudeClub[];
  matches_considered: number;
  unknown_matches: number;
}

export interface PositionGame {
  match_id: number;
  /** Si una resolución cambió el resultado en mesa: el partido (local primero) con lo jugado y lo oficial; `goals_for`/`goals_against` ya son lo jugado. Nulo sin cambio y ausente con una API anterior. */
  result_override?: ResultOverride | null;
  season: number | null;
  date: string | null;
  tournament: string | null;
  round_number: number | null;
  rival: string | null;
  home: boolean;
  goals_for: number | null;
  goals_against: number | null;
  minutes: number;
  starter: boolean;
}

export interface PositionCount {
  code: string;
  label: string;
  matches: number;
  minutes: number;
  share: number;
  games: PositionGame[];
}

export interface PlayerPositions {
  release_id: string;
  player_id: number;
  season: number | null;
  appearances: number;
  classified: number;
  min_minutes: number;
  positions: PositionCount[];
  main: string | null;
  missing_reason: string | null;
}

/** Partidos, vallas invictas y goles recibidos del equipo en un conjunto de partidos del jugador (`/v1/players/{id}/clean-sheets`). */
export interface CleanSheetBlock {
  matches: number;
  clean_sheets: number;
  goals_against: number;
  share: number | null;
  goals_against_per_match: number | null;
}

export interface CleanSheetSplit {
  with: CleanSheetBlock;
  without: CleanSheetBlock;
  partial: number;
}

export interface CleanSheetGame {
  match_id: number;
  season: number;
  date: string | null;
  tournament: string;
  round_number: number | null;
  rival: string | null;
  home: boolean;
  goals_for: number;
  goals_against: number;
  minutes: number;
  stint: "with" | "partial" | "out";
  clean_sheet: boolean;
}

export interface PlayerCleanSheets {
  release_id: string;
  player_id: number;
  season: number | null;
  min_minutes: number;
  role: string | null;
  summary: CleanSheetSplit | null;
  seasons: (CleanSheetSplit & { season: number })[];
  games: CleanSheetGame[];
  missing_reason: string | null;
}

/** Las llaves de fin de año (`/v1/seasons/{temporada}/final-stage`). */
export interface FinalLeg {
  number: number;
  match_id: number | null;
  date: string | null;
  status: string | null;
  home: Team | null;
  away: Team | null;
  score: { home: number; away: number } | null;
  pens: { home: number; away: number } | null;
  source: "real" | "hipotesis" | null;
  pickable: boolean;
  /** 1X2 del Elo con los ratings previos a la fase final; en un partido jugado es la predicción que tenía antes de jugarse. */
  odds: { p_home: number; p_draw: number; p_away: number } | null;
  /** Probabilidad de pasar la llave justo antes de este partido (solo en los jugados; vacío si no). Ausente en una API anterior. */
  advance_before?: { team: Team | null; p: number }[];
  /** Fecha y hora (de Lima) de un partido sin jugar que SofaScore ya programó; ausente si no hay dato. */
  kickoff?: string | null;
  /** Estado del partido programado (`notstarted`, `inprogress`, `postponed`). */
  kickoff_status?: string | null;
  /** En falso cuando la hora es provisional (la fuente aún no la confirma): se muestra solo el día. */
  kickoff_time_confirmed?: boolean;
  venue?: string | null;
}

export interface FinalTie {
  id: string;
  stage: string;
  purpose: "title" | "runner_up";
  a: Team | null;
  b: Team | null;
  a_from: string | null;
  b_from: string | null;
  legs: FinalLeg[];
  winner: Team | null;
  reason: string | null;
  advance: { team: Team | null; p: number }[];
  /** Probabilidad de pasar antes de la ida (la de su primer partido jugado); se conserva aunque la llave esté decidida. Vacío si no empezó. */
  advance_before_tie?: { team: Team | null; p: number }[];
}

export interface FinalTeam {
  team: Team | null;
  reason: string;
  rank: number | null;
  points: number | null;
  p_final: number;
  p_champion: number;
  p_runner_up: number;
  /** Probabilidades antes del primer partido jugado de la fase final. Ausentes en una API anterior. */
  p_final_before?: number;
  p_champion_before?: number;
}

export interface FinalStageData {
  release_id: string;
  season: number;
  status: "ok" | "pending" | "no_rule";
  detail?: string;
  state?: "not_started" | "in_progress" | "complete";
  outcome?: "same_winner" | "playoffs";
  rules: { winner_top: number; runner_up_playoff: boolean; note: string };
  finished: Record<string, boolean>;
  winners?: { Apertura: Team | null; Clausura: Team | null };
  aggregate?: { team: Team | null; pos: number; pts: number }[];
  qualified: { team: Team | null; reason: string; rank: number | null; points: number | null }[];
  champion?: Team | null;
  ties: FinalTie[];
  teams: FinalTeam[];
  model?: { k: number; home: number; altitude: number; draw_max: number; sigma: number; n_sim: number };
  picks?: number;
  ignored?: { tie: string; leg: number }[];
  unassigned?: number[];
}

/** Compañeros de equipo (`/v1/players/{id}/teammates`): una temporada o toda la carrera (`season` null). */
export type SynergyVerdict = "better" | "worse" | "unclear" | "none";

export interface Teammate extends PlayerRef {
  n_with: number;
  n_one: number;
  starts_together: number;
  minutes_together: number;
  share_of_player: number | null;
  share_of_mate: number | null;
  eligible: boolean;
  pts_with: number | null;
  pts_one: number | null;
  pae_with: number | null;
  pae_one: number | null;
  gd_with: number | null;
  gd_one: number | null;
  xgd_with: number | null;
  xgd_one: number | null;
  distance_m: number | null;
  lane_gap_m: number | null;
  heat_overlap: number | null;
  synergy: number | null;
  synergy_low: number | null;
  synergy_high: number | null;
  verdict: SynergyVerdict;
  pos: { x: number; y: number } | null;
}

export interface PlayerTeammates {
  release_id: string;
  player_id: number;
  season: number | null;
  min_matches: number;
  total: number;
  own: { x: number; y: number } | null;
  teammates: Teammate[];
  missing_reason: string | null;
}

/** El jugador frente a otros de su posición (`/v1/players/{id}/peers`). */
export interface PeerHeat {
  cols: number;
  rows: number;
  total: number;
  matches: number;
  cells: { ix: number; iy: number; n: number }[];
}

export interface PeerPlayer extends PlayerRef {
  is_self: boolean;
  suggested: boolean;
  rank: number | null;
  profile_similarity: number | null;
  age: number | null;
  minutes: number | null;
  heat: PeerHeat;
  heat_similarity: number | null;
}

export interface PlayerPeers {
  release_id: string;
  player_id: number;
  season: number;
  max_peers: number;
  available: boolean;
  missing_reason: string | null;
  role: string | null;
  role_label?: string;
  suggested: SimilarPlayer[];
  compared: PeerPlayer[];
  rejected: { player_id: number; name: string | null; reason: "unknown" | "no_data_for_season" | "other_role" | "too_many" }[];
  stats: ComparePlayersData | null;
  difference: { ix: number; iy: number; d: number }[];
}

/** Una métrica de `/v1/teams/{id}/compare-seasons`: objetivo contra referencia, con su intervalo del 95 %. */
export interface SeasonMetric {
  name: string;
  label: string;
  target_mean: number | null;
  reference_mean: number | null;
  /** Objetivo menos referencia. */
  diff: number | null;
  ci_low: number | null;
  ci_high: number | null;
  p_perm: number | null;
  p_perm_worse: number | null;
  p_mw: number | null;
  n_target: number;
  n_reference: number;
  /** `null` en las métricas descriptivas (penales). */
  higher_is_better: boolean | null;
  significant: boolean;
  direction: "peor" | "mejor" | "sin diferencia";
}

/** Una temporada de la comparación: promedios por partido y su lugar en la liga de ese año (`z_*` positivo = mejor que la media; `rank_*` 1 = mejor). */
export interface SeasonCompareRow {
  season: number;
  group: "objetivo" | "referencia";
  matches: number;
  partial: boolean;
  pool: number;
  points: number | null;
  gf: number | null;
  ga: number | null;
  gd: number | null;
  xg: number | null;
  xga: number | null;
  xgd: number | null;
  npxga: number | null;
  xpts: number | null;
  points_minus_xpts: number | null;
  clean_sheet: number | null;
  z_gd: number | null;
  rank_gd: number | null;
  z_points: number | null;
  rank_points: number | null;
}

export interface SeasonCompare {
  release_id: string;
  team: Team;
  target: number[];
  reference: number[];
  verdict: "SÍ, peor" | "NO, mejor" | "EN PARTE" | "sin diferencia distinguible";
  verdict_reason: string;
  /** «frontera»: el intervalo que decide toca el cero dentro del error del bootstrap; otra semilla podría cambiar el veredicto. */
  verdict_status: "firme" | "frontera";
  components: { ataque: string; defensa: string };
  metrics: Record<string, SeasonMetric>;
  seasons: SeasonCompareRow[];
  /** La brecha de goles en contra (objetivo menos referencia) en tres partes que suman `gap`; `shares` queda vacío si la brecha es casi cero. */
  ga_decomposition: { n_target: number; n_reference: number; gap: number | null; penalties: number | null; npxga: number | null; finishing: number | null; shares: Partial<Record<"penales" | "xga_sin_penales" | "finalizacion", number>> };
  warnings: string[];
  markdown: string;
}

/** Cifras del equipo repartidas por entrenador (`/v1/teams/{id}/seasons/{season}/coaches`). */
export interface TeamCoach {
  coach_key: string;
  name: string;
  matches: number;
  points_per_match: number;
  gf_per_match: number;
  ga_per_match: number;
  xg_per_match: number | null;
  xga_per_match: number | null;
  clean_sheet_rate: number;
  first_date: string;
  last_date: string;
  /** Partidos de fase final que dirigió; no entran en los promedios. */
  final_matches: number;
}

export interface TeamCoaches {
  release_id: string;
  team: Team;
  season: number;
  coaches: TeamCoach[];
  /** Partidos de la fase regular sin entrenador cruzado (fichas ausentes). */
  without_coach: number;
}

/** Arquero del equipo en la temporada (`/v1/teams/{id}/seasons/{season}/goalkeepers`). Solo cuentan los partidos con un único arquero de 90 minutos o más. */
export interface TeamKeeper {
  player_id: number;
  name: string | null;
  matches: number;
  minutes: number;
  full_matches: number;
  excluded_matches: number;
  shots_on_target_against: number | null;
  goals_against: number | null;
  saves: number | null;
  /** Fracción 0-1 con penales; `null` si no hay partidos atribuibles. */
  save_pct: number | null;
  np_shots_on_target_against: number | null;
  np_saves: number | null;
  np_save_pct: number | null;
  pens_faced: number | null;
  pens_saved: number | null;
  pens_scored: number | null;
}

export interface TeamKeepers {
  release_id: string;
  team: Team;
  season: number;
  goalkeepers: TeamKeeper[];
}
