/** Tablas de jugadores (y de clubes) de Estadísticas de Torneo: minutos, partidos, porterías a cero, edad… La API entrega secciones con tablas ya ordenadas (`/v1/seasons/{season}/player-tables` en Liga 1,
 * `/v1/competiciones/{liga}/{temporada}/jugadores-estadisticas` en Liga 2 y 3; las rutas viven en `playerTablesApi.ts`) y aquí solo se arman para pintarlas. Funciones puras, sin DOM ni red: el componente es `PlayerTables.tsx`. */
import { number, slug } from "./format"; // relativo: los tests de lib/ no dependen del alias `@/`
import { clubHref as competitionClubHref, scrub } from "./competitions";
import { POSITION_LABEL, ROLE_SHORT } from "./labels";
import { ALL_SEASONS } from "./playerSeason";

export type TablesLeague = "liga-1" | "liga-2" | "liga-3";
export type PlayerRole = "G" | "D" | "M" | "F";

/** La cifra que ordena la tabla. `unit` es «min», «años», «%»…; `higher_is_better` en falso si menos es mejor (p. ej. goles recibidos). */
export interface TableMetric {
  key: string;
  label: string;
  unit: string;
  decimals: number;
  higher_is_better: boolean;
}

/** Columna secundaria (0 a 3 por tabla). */
export interface TableExtra {
  key: string;
  label: string;
  decimals: number;
}

export interface TableMinimum {
  minutes: number;
  /** Cómo se dice al lector: «mín. 450 minutos». */
  label: string;
}

/** Un club como lo pinta la web: el de Liga 2 y 3 (`CompClub`) o el de Liga 1 (`team_id` numérico, o la clave numérica del equipo). */
export interface TableClub {
  key: string;
  name: string;
  color: string | null;
  crest: string | null;
  team_id?: number | null;
}

export interface TablePlayer {
  /** Liga 1: el id numérico del jugador (con él se enlaza su ficha). Liga 2 y 3: una clave de texto, sin ficha. */
  key: string;
  name: string;
  role: PlayerRole | null;
  age: number | null;
}

export interface TableRow {
  /** Puesto con empates (1, 2, 2, 4). */
  rank: number;
  /** Posición única en la lista: el orden en que se muestran. */
  order: number;
  /** `null` en una tabla de clubes. */
  player: TablePlayer | null;
  club: TableClub;
  value: number;
  extras: Record<string, number>;
}

export interface PlayerTable {
  id: string;
  title: string;
  kind: "player" | "club";
  metric: TableMetric;
  extras: TableExtra[];
  min_required: TableMinimum | null;
  note: string | null;
  rows: TableRow[];
}

export interface TableSection {
  id: string;
  title: string;
  tables: PlayerTable[];
}

export interface TableUnavailable {
  id: string;
  title: string;
  reason: string;
}

/** Respuesta de los dos endpoints. `season` 0 es la carrera (Liga 1). */
export interface PlayerTablesData {
  league: TablesLeague;
  season: number;
  sections: TableSection[];
  unavailable: TableUnavailable[];
  notes: string[];
}

/** Filas que muestra cada tabla antes de «Ver más». */
export const DEFAULT_ROWS = 10;
/** Columnas secundarias que caben junto a la cifra principal; lo que sobre se descarta. */
export const MAX_EXTRAS = 3;
/** Ancla de la sección «Jugadores» y de lo que cuelga de ella; las páginas enlazan al ancla principal. */
export const PLAYER_TABLES_ANCHOR = "jugadores";
export const INDEX_ANCHOR = "jugadores-indice";
export const UNAVAILABLE_ANCHOR = "jugadores-no-disponible";
export const LESS_LABEL = "Ver menos";

const DASH = "—";
/** Claves de métrica que ya son la edad: entonces no se repite en la segunda línea de cada jugador. */
const AGE_KEYS = new Set(["age", "edad"]);

const isNum = (value: unknown): value is number => typeof value === "number" && Number.isFinite(value);
const clean = (value: unknown): string => (typeof value === "string" ? value.trim() : "");

/** Texto de la API listo para mostrar: la web no nombra a las fuentes de los datos, así que «SofaScore», «DeChalaca» (ver `scrub`) y «Transfermarkt» pasan a «la fuente». */
export function publicText(raw: string | null | undefined): string {
  return scrub(raw).replace(/transfermarkt(\.\w+)?/gi, "la fuente").trim();
}

/** Decimales a mostrar: un entero de 0 a 6; sin dato o con basura, 0. */
function digits(decimals: number | null | undefined): number {
  return isNum(decimals) ? Math.min(6, Math.max(0, Math.round(decimals))) : 0;
}

/** La cifra de la tabla con coma decimal y sus decimales; «%» se pega al número («62,5 %») y el resto de unidades va en el encabezado (`columnLabel`). Sin dato, un guion, nunca un 0 inventado. */
export function valueText(metric: Pick<TableMetric, "decimals" | "unit"> | null | undefined, value: number | null | undefined): string {
  const shown = number(isNum(value) ? value : null, digits(metric?.decimals));
  return shown !== DASH && clean(metric?.unit) === "%" ? `${shown} %` : shown;
}

/** Las palabras de un texto en minúsculas, separadas por un solo espacio y rodeadas de espacios (para buscar una frase completa, no un pedazo de palabra). */
function padded(text: string): string {
  return ` ${text.toLowerCase().split(/[^\p{L}\p{N}]+/u).filter(Boolean).join(" ")} `;
}

/** Encabezado de la columna de la cifra: «Minutos jugados (min)». Sin unidad, con la unidad «%» (va pegada a cada valor) o si la etiqueta ya la dice como palabra o frase («Goles por 90» con unidad «por 90», «Partidos» con «partidos»), solo la etiqueta. */
export function columnLabel(metric: Pick<TableMetric, "label" | "unit">): string {
  const label = publicText(metric.label);
  const unit = clean(metric.unit);
  if (!unit || unit === "%" || padded(label).includes(padded(unit))) return label;
  return `${label} (${unit})`;
}

/** Una columna secundaria de una fila; sin la cifra, un guion. */
export function extraText(extra: Pick<TableExtra, "key" | "decimals">, row: Pick<TableRow, "extras">): string {
  const raw = row.extras?.[extra.key];
  return number(isNum(raw) ? raw : null, digits(extra.decimals));
}

/** «2.º». */
export function ordinal(rank: number): string {
  return `${Math.round(rank)}.º`;
}

/** El puesto de la fila (los empates repiten el número: 1, 2, 2, 4); sin puesto, un guion. */
export function rankText(rank: number | null | undefined): string {
  return isNum(rank) ? String(Math.round(rank)) : DASH;
}

/** Quien comparte puesto con otra fila lo dice: «Empatado en el 2.º puesto». `null` si el puesto es solo suyo. Cuenta también las filas que aún no se ven (tras «Ver más»). */
export function tieText(row: Pick<TableRow, "rank">, rows: readonly Pick<TableRow, "rank">[]): string | null {
  if (!isNum(row.rank)) return null;
  const sharing = rows.filter((other) => other.rank === row.rank).length;
  return sharing > 1 ? `Empatado en el ${ordinal(row.rank)} puesto` : null;
}

/** Las filas en el orden de la API (`order`, único) sin tocar la lista recibida; lo que no es una fila se descarta. Sin `order`, queda en el orden de llegada. */
export function sortedRows(rows: readonly TableRow[] | null | undefined): TableRow[] {
  const key = (row: TableRow) => (isNum(row.order) ? row.order : Number.MAX_SAFE_INTEGER);
  return (Array.isArray(rows) ? rows : []).filter((row) => row !== null && typeof row === "object").sort((a, b) => key(a) - key(b));
}

/** Las filas que se ven de entrada (`limit`, 10 por defecto) y las que quedan tras «Ver más». */
export function splitRows<T>(rows: readonly T[], limit: number = DEFAULT_ROWS): { shown: T[]; more: T[] } {
  const cut = Math.max(0, Math.floor(limit));
  return { shown: rows.slice(0, cut), more: rows.slice(cut) };
}

/** El botón que despliega lo que falta: «Ver 15 más». */
export function moreLabel(hidden: number): string {
  return `Ver ${hidden} más`;
}

/** El mínimo para entrar en la tabla, como lo dice la API («mín. 450 minutos»); sin texto, se arma con los minutos. `null` si no hay mínimo. */
export function minimumText(minimum: Partial<TableMinimum> | null | undefined): string | null {
  const label = publicText(minimum?.label);
  if (label) return label;
  return isNum(minimum?.minutes) ? `mín. ${number(minimum.minutes)} minutos` : null;
}

/** La línea breve bajo el título: el mínimo y, si menos es mejor, que el orden va de menor a mayor. `null` si no hay nada que decir. */
export function captionText(table: Pick<PlayerTable, "metric" | "min_required">): string | null {
  const parts = [minimumText(table.min_required), table.metric?.higher_is_better === false ? "menos es mejor" : null].filter((part): part is string => Boolean(part));
  return parts.length > 0 ? parts.join(" · ") : null;
}

/** Lo que dice una tabla sin filas: con mínimo, que nadie lo cumple todavía. */
export function emptyText(table: Pick<PlayerTable, "min_required">): string {
  const minimum = minimumText(table.min_required);
  return minimum ? `Aún sin filas: ninguno cumple ${minimum}.` : "Aún sin filas en esta tabla.";
}

/** «24 años»; sin edad, `null`. */
export function ageText(age: number | null | undefined): string | null {
  return isNum(age) && age > 0 ? `${Math.round(age)} años` : null;
}

/** La posición abreviada («ARQ») y su nombre completo («Arquero»); `null` si no hay o no se conoce. */
export function roleView(role: string | null | undefined): { short: string; label: string } | null {
  return role && ROLE_SHORT[role] && POSITION_LABEL[role] ? { short: ROLE_SHORT[role], label: POSITION_LABEL[role] } : null;
}

/** ¿Se escribe la edad en la segunda línea de cada jugador? No si la tabla ya es de edad (la cifra o una columna). */
export function showsAge(table: Pick<PlayerTable, "metric" | "extras">): boolean {
  return !AGE_KEYS.has(clean(table.metric?.key).toLowerCase()) && !(table.extras ?? []).some((extra) => AGE_KEYS.has(clean(extra?.key).toLowerCase()));
}

/** Un texto convertido en un id de HTML: minúsculas, sin tildes, solo letras, cifras y guiones. */
export function anchorId(prefix: string, id: string): string {
  const body = id
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
  return `${prefix}-${body || "x"}`;
}

/** La clave como número entero (un id de jugador o de equipo de Liga 1); `null` si no lo es. */
function numericId(value: string | number | null | undefined): number | null {
  const text = String(value ?? "").trim();
  return /^\d+$/.test(text) ? Number(text) : null;
}

/** La ficha del jugador. Solo Liga 1 tiene página de jugador y solo si la clave es su id numérico; en Liga 2 y 3, o con otra clave, `null` y el nombre va sin enlace. La carrera (`season` 0) abre «todas». */
export function playerHref(league: string, season: number, player: Pick<TablePlayer, "key" | "name"> | null | undefined): string | null {
  const id = league === "liga-1" && player ? numericId(player.key) : null;
  return id === null || !player ? null : `/jugadores/${slug(id, player.name)}?season=${season === 0 ? ALL_SEASONS : season}`;
}

/** La pantalla del club: en Liga 1 `/equipos/<id>-<nombre>` (el `team_id` o una clave numérica) y en Liga 2 y 3 la ficha de la temporada. Sin con qué enlazar, `null`. */
export function clubLinkHref(league: string, season: number, club: Pick<TableClub, "key" | "name" | "team_id"> | null | undefined): string | null {
  if (!club) return null;
  if (league === "liga-1") {
    const id = numericId(club.team_id) ?? numericId(club.key);
    return id === null ? null : `/equipos/${slug(id, club.name)}${season === 0 ? "" : `?season=${season}`}`;
  }
  if ((league === "liga-2" || league === "liga-3") && clean(club.key) && season > 0) return competitionClubHref(league, season, club.key);
  return null;
}

export interface ClubCell {
  name: string;
  color: string | null;
  crest: string | null;
  href: string | null;
}

export interface PlayerCell {
  name: string;
  href: string | null;
  role: { short: string; label: string } | null;
  /** «24 años»; `null` si no hay edad o la tabla ya es de edad. */
  age: string | null;
}

/** Una fila lista para pintar: todo el texto ya formateado. */
export interface RowView {
  key: string;
  /** Queda tras «Ver más». */
  extra: boolean;
  rank: string;
  tie: string | null;
  /** El primero de la tabla (puesto 1), en negrita. */
  top: boolean;
  /** `null` en una tabla de clubes (o sin jugador en la fila): entonces el club es la celda principal. */
  player: PlayerCell | null;
  club: ClubCell;
  value: string;
  extras: string[];
}

export interface TableView {
  id: string;
  /** Id del HTML de la tabla (para `aria-controls` y el enlace del índice). */
  anchor: string;
  title: string;
  kind: "player" | "club";
  /** Encabezado de la columna de la cifra, con su unidad. */
  valueHeader: string;
  extraHeaders: string[];
  /** Mínimo y sentido del orden, bajo el título. */
  caption: string | null;
  note: string | null;
  rows: RowView[];
  /** Filas que quedan tras «Ver más». */
  hidden: number;
  more: string;
  less: string;
  empty: string;
}

export interface SectionView {
  id: string;
  anchor: string;
  title: string;
  tables: TableView[];
}

export interface IndexEntry {
  anchor: string;
  title: string;
}

export interface PlayerTablesView {
  sections: SectionView[];
  unavailable: TableUnavailable[];
  /** Notas de la API en texto público; el componente las junta en una sola nota metodológica. */
  notes: string[];
  /** Una entrada por sección con tablas y, si hay, «No disponible». */
  index: IndexEntry[];
}

/** Un id que no se repite: si ya está usado, se le suma el lugar que ocupa. */
function unique(base: string, used: Set<string>, position: number): string {
  const anchor = used.has(base) ? `${base}-${position + 1}` : base;
  used.add(anchor);
  return anchor;
}

/** Convierte la ruta del escudo que da la API (`/assets/teams/7.png`) en lo que se pone en `src`; sin más, la misma ruta. */
export type CrestResolver = (path: string | null) => string | null;

interface RowContext {
  league: string;
  season: number;
  age: boolean;
  extras: TableExtra[];
  metric: TableMetric;
  crest: CrestResolver;
}

function rowView(row: TableRow, index: number, all: readonly TableRow[], context: RowContext, extra: boolean): RowView {
  const club: ClubCell = {
    name: clean(row.club?.name) || "Sin club",
    color: row.club?.color ?? null,
    crest: context.crest(row.club?.crest ?? null),
    href: clubLinkHref(context.league, context.season, row.club),
  };
  const player: PlayerCell | null = row.player
    ? { name: clean(row.player.name) || "Sin nombre", href: playerHref(context.league, context.season, row.player), role: roleView(row.player.role), age: context.age ? ageText(row.player.age) : null }
    : null;
  return {
    key: `${isNum(row.order) ? row.order : "x"}-${index}`,
    extra,
    rank: rankText(row.rank),
    tie: tieText(row, all),
    top: row.rank === 1,
    player,
    club,
    value: valueText(context.metric, row.value),
    extras: context.extras.map((item) => extraText(item, row)),
  };
}

function tableView(table: PlayerTable | null | undefined, anchor: string, league: string, season: number, crest: CrestResolver): TableView | null {
  if (!table || typeof table !== "object" || !table.metric || typeof table.metric !== "object") return null;
  const extras = (Array.isArray(table.extras) ? table.extras : []).filter((item) => item && clean(item.key)).slice(0, MAX_EXTRAS).map((item) => ({ ...item, label: publicText(item.label) }));
  const rows = sortedRows(table.rows);
  const { shown, more } = splitRows(rows);
  const context: RowContext = { league, season, age: table.kind !== "club" && showsAge({ metric: table.metric, extras }), extras, metric: table.metric, crest };
  return {
    id: clean(table.id),
    anchor,
    title: publicText(table.title) || publicText(table.metric.label),
    kind: table.kind === "club" ? "club" : "player",
    valueHeader: columnLabel(table.metric),
    extraHeaders: extras.map((item) => item.label),
    caption: captionText(table),
    note: publicText(table.note) || null,
    rows: [...shown.map((row, index) => rowView(row, index, rows, context, false)), ...more.map((row, index) => rowView(row, shown.length + index, rows, context, true))],
    hidden: more.length,
    more: moreLabel(more.length),
    less: LESS_LABEL,
    empty: emptyText(table),
  };
}

/**
 * Lo que se pinta de la respuesta: las secciones con al menos una tabla (con cifra y filas, o una tabla vacía que explica por qué), lo «No disponible», las notas y el índice.
 * `null` (nada que mostrar) con `null`, `undefined`, una respuesta que no tiene la forma, o sin tablas ni «No disponible»: la sección «Jugadores» entonces no aparece.
 * Todo el texto pasa por `publicText`. `crest` arma la dirección de cada escudo (el servidor pasa `asset`, que conoce la dirección pública de la API: un componente de cliente no la ve).
 */
export function playerTablesView(data: PlayerTablesData | null | undefined, crest: CrestResolver = (path) => path): PlayerTablesView | null {
  if (!data || typeof data !== "object") return null;
  const league = clean(data.league);
  const season = isNum(data.season) ? data.season : 0;
  const used = new Set<string>();
  const sections: SectionView[] = [];
  (Array.isArray(data.sections) ? data.sections : []).forEach((section, position) => {
    if (!section || typeof section !== "object") return;
    const id = clean(section.id) || `seccion-${position + 1}`;
    const anchor = unique(anchorId("jugadores-sec", id), used, position);
    const tables = (Array.isArray(section.tables) ? section.tables : [])
      .map((table, index) => tableView(table, unique(anchorId(anchorId("jugadores-tabla", id), clean(table?.id) || String(index + 1)), used, index), league, season, crest))
      .filter((table): table is TableView => table !== null);
    if (tables.length > 0) sections.push({ id, anchor, title: publicText(section.title) || id, tables });
  });
  const unavailable = (Array.isArray(data.unavailable) ? data.unavailable : [])
    .filter((item) => item && typeof item === "object" && clean(item.title))
    .map((item, index) => ({ id: clean(item.id) || String(index + 1), title: publicText(item.title), reason: publicText(item.reason) }));
  if (sections.length === 0 && unavailable.length === 0) return null;
  const notes = (Array.isArray(data.notes) ? data.notes : []).map((note) => publicText(typeof note === "string" ? note : "")).filter(Boolean);
  const index: IndexEntry[] = [...sections.map((section) => ({ anchor: section.anchor, title: section.title })), ...(unavailable.length > 0 ? [{ anchor: UNAVAILABLE_ANCHOR, title: "No disponible" }] : [])];
  return { sections, unavailable, notes, index };
}

/** ¿Hay algo que pintar? Las páginas lo usan para ofrecer el enlace «Jugadores» solo cuando la sección existe. */
export function hasPlayerTables(data: PlayerTablesData | null | undefined): boolean {
  return playerTablesView(data) !== null;
}

/** La temporada de la que se piden las tablas de jugadores en Liga 1. Con un año elegido, ese año. En el alcance «Carrera» (`viewSeason` 0) el backend no sirve las tablas, así que se usa la más reciente de las que
 * ofrece la propia página (`seasons`, las pestañas de año); sin ninguna, 0 (se pide igual y la sección desaparece si no hay datos). */
export function playerTablesSeason(viewSeason: number, seasons: readonly number[]): number {
  if (viewSeason !== 0) return viewSeason;
  const valid = seasons.filter((season) => Number.isInteger(season) && season > 0);
  return valid.length > 0 ? Math.max(...valid) : 0;
}

/** El subtítulo de la sección «Jugadores» de Liga 1: la temporada de las tablas y, si el alcance elegido era la carrera, una frase corta que dice que las tablas son de un solo año. */
export function playerTablesSubtitle(viewSeason: number, tablesSeason: number): string {
  const season = tablesSeason === 0 ? "Carrera" : `Temporada ${tablesSeason}`;
  return viewSeason === 0 && tablesSeason !== 0 ? `${season}. Las tablas de jugadores son de una temporada: elige un año arriba para verlas de otra.` : season;
}

/** Las filas que se ven: con la tabla cerrada, las que no quedan tras «Ver más»; abierta, todas. Una lista nueva, sin tocar la recibida. */
export function visibleRows(rows: readonly RowView[], open: boolean): RowView[] {
  return open ? [...rows] : rows.filter((row) => !row.extra);
}

/** ¿Un clic en un enlace del índice se resuelve dentro de la página (desplazar y enfocar la sección, sin tocar la URL ni el historial)? Solo el clic principal sin modificadores: con Ctrl, Cmd, Mayús o
 * Alt, o con otro botón, el navegador hace lo suyo (abrir en otra pestaña, copiar…). */
export function jumpsInPage(click: { button: number; ctrlKey: boolean; metaKey: boolean; shiftKey: boolean; altKey: boolean; defaultPrevented?: boolean }): boolean {
  return click.button === 0 && !click.ctrlKey && !click.metaKey && !click.shiftKey && !click.altKey && !click.defaultPrevented;
}
