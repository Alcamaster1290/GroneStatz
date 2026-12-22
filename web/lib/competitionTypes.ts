/** Tipos de las respuestas de `/v1/competiciones/*` (Liga 2 y Liga 3). Contrato en `gronestats/api/competitions.py`. */

import type { CalendarStatusValue } from "@/lib/movements";
import type { ResultOverride } from "@/lib/resultOverride";

export type Liga = "liga-2" | "liga-3";

export interface CompClub {
  key: string;
  name: string;
  /** Color del club tal como lo sirve la API: la web no lo recalcula. */
  color: string | null;
  /** URL del escudo (`/assets/teams/<id>.png`) si el club tiene id de SofaScore e imagen; si no, `null` y se pinta el monograma. */
  crest: string | null;
}

export interface CompPhaseRef {
  phase: string;
  name: string;
}

export interface CompSeasonInfo {
  season: number;
  n_matches: number | null;
  n_clubs: number | null;
  n_with_sheet: number | null;
  n_expected: number | null;
  data_as_of: string | null;
  phases: CompPhaseRef[];
}

export interface CompLigaInfo {
  liga: Liga;
  nombre: string;
  temporadas: CompSeasonInfo[];
}

export interface CompetitionsIndex {
  release_id: string;
  schema_version: string | null;
  draft: boolean;
  data_as_of: string | null;
  fuente: { nombre: string; url: string };
  ligas: CompLigaInfo[];
}

export interface StandingRow {
  pos: number;
  club: CompClub;
  pj: number;
  pg: number;
  pe: number;
  pp: number;
  gf: number;
  gc: number;
  dg: number;
  pts: number;
  adj_pts: number | null;
  adj_note: string | null;
}

export interface CompMatchRow {
  slug: string;
  date: string | null;
  phase: string;
  group: string | null;
  home: CompClub | null;
  away: CompClub | null;
  home_score: number | null;
  away_score: number | null;
  /** Tanda de penales (local y visita) de un partido de playoff decidido así; ambos con valor o ambos `null`, nunca iguales. Ausentes en las respuestas antiguas: se tratan como `null`. */
  home_pens?: number | null;
  away_pens?: number | null;
  walkover: boolean;
  calendar_status?: CalendarStatusValue;
  has_sheet: boolean;
  /** Un cambio en mesa del resultado: `home_score`/`away_score` ya son los de cancha y aquí va el oficial. `null` si no hubo; ausente en las respuestas antiguas. */
  result_override?: ResultOverride | null;
}

/** Un partido de una serie que SofaScore ya programó y todavía falta en los datos: la vuelta de hoy, la final. */
export interface PendingLeg {
  kickoff: string | null;
  status: string;
  home: CompClub | null;
  away: CompClub | null;
  venue: string | null;
}

export interface SeriesAggregate {
  aggregate: { club: CompClub | null; goals: number }[];
  complete: boolean;
  /** Quien pasa: por goles o, con el global empatado, por la tanda de penales (entonces `definition` lo dice). `null` si no hay quien pase. */
  leader: CompClub | null;
  /** `null` si pasa por goles; «por penales (3–1)» (primero los penales del que pasa) si decidió la tanda; «definición no registrada en el origen» si la serie está completa, empatada y sin tanda. */
  definition: string | null;
  /** Partidos programados que faltan en los datos; vacío o ausente si no hay (la API los da solo con partidos programados). */
  pending?: PendingLeg[];
}

interface GroupBase {
  group: string;
  name: string;
  kind: "tabla" | "serie";
  legs: number | null;
  n_expected: number | null;
  n_matches: number | null;
  gaps: number;
}

export interface TableGroup extends GroupBase {
  kind: "tabla";
  table: StandingRow[];
}

export interface SeriesGroup extends GroupBase, SeriesAggregate {
  kind: "serie";
  clubs: (CompClub | null)[];
  matches: CompMatchRow[];
}

export type CompGroup = TableGroup | SeriesGroup;

export interface CompPhase {
  phase: string;
  name: string;
  ordinal: number;
  groups: CompGroup[];
}

export interface CompSeasonView {
  liga: Liga;
  season: number;
  name: string;
  data_as_of: string | null;
  note: string;
  phases: CompPhase[];
}

/** `/v1/competiciones/{liga}/{temporada}/goleadores`: los máximos goleadores de la temporada (sin autogoles), ya ordenados; `rank` es la posición 1..n. Liga 2 y 3 no registran asistencias. */
export interface CompScorerRow {
  rank: number;
  player: string;
  player_key: string;
  club: CompClub;
  goals: number;
}

export interface CompScorers {
  liga: Liga;
  season: number;
  rows: CompScorerRow[];
}

/** `/v1/competiciones/{liga}/{temporada}/porterias-a-cero`: los arqueros con más porterías a cero de la temporada, ya ordenados; `rank` es la posición 1..n. Liga 2 y 3 no registran la posición: el arquero
 * es el primer titular de la ficha, y una portería a cero cuenta si jugó todo el partido y su club no recibió gol. `matches` son los partidos en que fue ese arquero. */
export interface CompKeeperRow {
  rank: number;
  player: string;
  player_key: string;
  club: CompClub;
  clean_sheets: number;
  matches: number;
}

export interface CompKeepers {
  liga: Liga;
  season: number;
  rows: CompKeeperRow[];
}

/** `/v1/competiciones/{liga}/{temporada}/estadisticas`: un club por fila con sus partidos jugados (sin walkovers ni partidos sin marcador), ordenados por porterías a cero. */
export interface CompClubStats {
  club: CompClub;
  played: number;
  gf: number;
  ga: number;
  clean_sheets: number;
  /** Fracción 0-1 de sus partidos jugados. */
  clean_sheet_share: number;
  gf_pg: number;
  ga_pg: number;
}

export interface CompStatsExcluded {
  walkovers: number;
  sin_marcador: number;
}

export interface CompTournamentStats {
  liga: Liga;
  season: number;
  clubs: CompClubStats[];
  excluded: CompStatsExcluded;
}

export interface CompMatchList {
  total: number;
  pag: number;
  paginas: number;
  limit: number;
  rows: CompMatchRow[];
}

export interface CompCoachRef {
  coach_key: string;
  name: string;
}

export interface CompPlayerLine {
  player_key: string;
  player: string;
  shirt: number | null;
  starter: boolean;
  played: boolean;
  minute_in: number | null;
  minute_out: number | null;
  minutes: number | null;
  rating: number | null;
  goals: number;
  own_goals: number;
  yellow: number;
  red: number;
  /**
   * Alineación estimada (`lib/xi.ts`): el lugar del jugador en la lista de la ficha (0 = primero) y su posición aproximada en la cancha, de 0 a 100 en las
   * coordenadas de `average_x/average_y` de Liga 1 (la perspectiva de su propio equipo). Solo los titulares de un partido que se pudo estimar las traen;
   * `null` si no, y ausentes con una API anterior (se tratan igual que `null`).
   */
  seq?: number | null;
  est_x?: number | null;
  est_y?: number | null;
}

export interface CompGoal {
  seq: number;
  club: CompClub | null;
  scorer_club: CompClub | null;
  player_key: string | null;
  player: string | null;
  minute: number | null;
  own_goal: boolean;
}

export interface CompCard {
  seq: number;
  club: CompClub | null;
  player_key: string | null;
  player: string | null;
  kind: "amarilla" | "roja";
  minute: number | null;
}

export interface CompGap {
  kind: string;
  category: string | null;
  scope: string | null;
  reason: string | null;
  source: string | null;
}

export interface CompMatchDetail {
  slug: string;
  liga: Liga;
  season: number;
  phase: CompPhaseRef;
  group: { group: string; name: string; kind: "tabla" | "serie" } | null;
  date: string | null;
  date_ok: boolean | null;
  venue: string | null;
  referee: string | null;
  walkover: boolean;
  calendar_status?: CalendarStatusValue;
  has_sheet: boolean;
  source_url: string | null;
  home: { club: CompClub | null; score: number | null; coach: CompCoachRef | null };
  away: { club: CompClub | null; score: number | null; coach: CompCoachRef | null };
  /** Tanda de penales que decidió el partido (local primero); `null` si no hubo. Ver `matchPens`. */
  home_pens?: number | null;
  away_pens?: number | null;
  /** El motivo y la fuente de un walkover, «<motivo> Fuente: <fuente>.»; nulo sin nota y ausente con una API anterior. */
  result_note?: string | null;
  /** El resultado oficial y el de cancha (anulado) de un partido que una resolución cambió; nulo sin cambio y ausente con una API anterior. `home.score` sigue siendo el de cancha. */
  result_override?: ResultOverride | null;
  goals: CompGoal[];
  lineups: { home: CompPlayerLine[]; away: CompPlayerLine[] };
  cards: CompCard[];
  series: ({ matches: CompMatchRow[] } & SeriesAggregate) | null;
  gaps: CompGap[];
  nota_escala: string;
}

export interface CompClubGroup {
  phase: string;
  phase_name: string;
  group: string;
  name: string;
  kind: "tabla" | "serie";
  pos: number | null;
  pj: number | null;
  pg: number | null;
  pe: number | null;
  pp: number | null;
  gf: number | null;
  gc: number | null;
  dg: number | null;
  pts: number | null;
  adj_pts: number | null;
  adj_note: string | null;
}

export interface CompClubMatch {
  slug: string;
  date: string | null;
  phase: string;
  group: string | null;
  condition: "local" | "visita";
  rival: CompClub | null;
  gf: number | null;
  gc: number | null;
  result: "G" | "E" | "P" | null;
  walkover: boolean;
  calendar_status?: CalendarStatusValue;
  has_sheet: boolean;
  /** Tanda de penales como el partido (local primero, no como `gf`/`gc`); `null` si no hubo. Ver `clubPens`. */
  home_pens?: number | null;
  away_pens?: number | null;
  /** Un cambio en mesa del resultado: `gf`/`gc` ya son los de cancha y aquí va el oficial, en el orden del partido (local primero, como las penales). `null` si no hubo; ausente en las respuestas antiguas. */
  result_override?: ResultOverride | null;
}

export interface CompSquadRow {
  player_key: string;
  player: string;
  matches: number;
  starts: number;
  minutes: number | null;
  goals: number;
  own_goals: number;
  yellow: number;
  red: number;
  rating_avg: number | null;
  rating_n: number;
  /** Puntos que sumó el club (3, 1 o 0) en los partidos con resultado en que jugó; nulo si ninguno tiene resultado. */
  points_on: number | null;
  /** Esos puntos por partido (de 0 a 3). */
  ppm: number | null;
}

/** Uno de los tres mejores del plantel por goles y puntos con él en cancha; `score` va de 0 a 1. Sin nota ni asistencias (la hoja de DeChalaca no las trae). */
export interface CompFeatured {
  player_key: string;
  player: string;
  score: number;
  goals: number;
  ppm: number;
  points_on: number;
  matches: number;
  minutes: number;
}

export interface CompStint {
  stint: number;
  desde: string | null;
  hasta: string | null;
  partidos: number;
  g: number;
  e: number;
  p: number;
  pts: number;
  pct_pts: number;
}

export interface CompCoach {
  coach_key: string;
  name: string;
  partidos: number;
  stints: CompStint[];
}

export interface CompClubView {
  liga: Liga;
  season: number;
  club: CompClub;
  groups: CompClubGroup[];
  matches: CompClubMatch[];
  record: { pj: number; g: number; e: number; p: number; gf: number; gc: number; pts: number };
  squad: CompSquadRow[];
  featured: CompFeatured[];
  coaches: CompCoach[];
  coach_unknown_matches: number;
  nota_escala: string;
}

export interface CompStatusSeason {
  liga: Liga;
  season: number;
  n_matches: number | null;
  n_with_sheet: number | null;
  n_expected: number | null;
  n_missing: number;
  missing_by_category: Record<string, number>;
  open_quality_errors: number;
}

export interface CompStatusGap {
  liga: Liga;
  season: number;
  phase: string | null;
  group: string | null;
  kind: string;
  category: string | null;
  home: CompClub | null;
  away: CompClub | null;
  slug: string | null;
  scope: string | null;
  reason: string | null;
  source: string | null;
}

export interface CompStatus {
  release_id: string;
  draft: boolean;
  warnings: string[];
  seasons: CompStatusSeason[];
  gaps: CompStatusGap[];
}

/* Pestañas «Clubes» y «Jugadores» (plan 2026-12-22, §2): un jugador es la pareja (player_key, club_key) dentro de una liga. */

/** Posición del club en un grupo, `GET /clubes`: las mismas reglas que `CompClubGroup` de `club_view`. */
export interface CompClubsGroup {
  phase: string;
  phase_name: string;
  group: string;
  name: string;
  pos: number | null;
  pj: number | null;
  pts: number | null;
  gf: number | null;
  gc: number | null;
  dg: number | null;
}

export interface CompClubsRow {
  club: CompClub;
  groups: CompClubsGroup[];
  record: { pj: number; g: number; e: number; p: number; gf: number; gc: number; pts: number };
  players_used: number;
  /** Máximo goleador del club (sin autogoles); `null` si nadie marcó. */
  top_scorer: { player_key: string; player: string; goals: number } | null;
  yellow: number;
  red: number;
}

/** `GET /v1/competiciones/{liga}/{temporada}/clubes`: un club por fila, por nombre sin tildes. */
export interface CompClubsView {
  liga: Liga;
  season: number;
  nota_escala: string;
  clubs: CompClubsRow[];
}

export type CompPlayersOrder = "minutos" | "partidos" | "titularidades" | "goles" | "amarillas" | "rojas" | "nota" | "nombre";

export interface CompPlayerRow {
  key: string;
  name: string;
  club: CompClub;
  /** Dorsal más usado en la temporada; `null` si no hay. */
  shirt: number | null;
  /** Ruta de la foto (`/assets/players/<id>.<ext>`); `null` si no se conoce con confianza o el archivo no está. Opcional: un servidor anterior al esquema 1.7.0 no la manda. */
  photo?: string | null;
  matches: number;
  starts: number;
  minutes: number;
  goals: number;
  own_goals: number;
  yellow: number;
  red: number;
  rating_avg: number | null;
  rating_n: number;
}

/** `GET /v1/competiciones/{liga}/{temporada}/jugadores`. */
export interface CompPlayersView {
  liga: Liga;
  season: number;
  nota_escala: string;
  filters: { q: string; club: string | null; orden: CompPlayersOrder; dir: "asc" | "desc"; min_minutos: number };
  page: { page: number; limit: number; total: number; pages: number };
  clubs: { key: string; name: string }[];
  players: CompPlayerRow[];
  notes: string[];
}

export interface CompPlayerSummary {
  matches: number;
  starts: number;
  minutes: number;
  goals: number;
  own_goals: number;
  yellow: number;
  red: number;
  rating_avg: number | null;
  rating_n: number;
  points_on: number | null;
  ppm: number | null;
}

export interface CompPlayerMatch {
  slug: string;
  date: string | null;
  phase: string;
  group: string | null;
  condition: "local" | "visita";
  rival: CompClub | null;
  gf: number | null;
  gc: number | null;
  result: "G" | "E" | "P" | null;
  walkover: boolean;
  starter: boolean;
  minutes: number | null;
  minute_in: number | null;
  minute_out: number | null;
  rating: number | null;
  goals: { minute: number | null; own_goal: boolean }[];
  cards: { kind: "amarilla" | "roja"; minute: number | null }[];
}

export interface CompPlayerSeason {
  season: number;
  current: boolean;
  matches: number;
  starts: number;
  minutes: number;
  goals: number;
  yellow: number;
  red: number;
  rating_avg: number | null;
  rating_n: number;
}

export interface CompSameName {
  club: CompClub;
  season: number;
  matches: number;
  minutes: number;
}

/** `GET /v1/competiciones/{liga}/{temporada}/jugadores/{club}/{player_key}`. */
export interface CompPlayerView {
  liga: Liga;
  season: number;
  nota_escala: string;
  player: { key: string; name: string };
  club: CompClub;
  shirt: number | null;
  /** Ruta de la foto (`/assets/players/<id>.<ext>`); `null` si no hay. Opcional por la misma razón que en `CompPlayerRow`. */
  photo?: string | null;
  summary: CompPlayerSummary;
  matches: CompPlayerMatch[];
  seasons: CompPlayerSeason[];
  same_name: CompSameName[];
  notes: string[];
}
