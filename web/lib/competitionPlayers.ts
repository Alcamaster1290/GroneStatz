/** Pestañas «Clubes» y «Jugadores» de Liga 2 y 3 (plan 2026-12-22): utilidades puras de orden, parámetros de la URL, enlaces y avatar. Sin acceso a la API. */

import type { CompClubsGroup, CompClubsRow, CompPlayerMatch, CompPlayersOrder, Liga } from "@/lib/competitionTypes";
import { contrast } from "@/lib/format";
import { first, type RawSearch } from "@/lib/players";
import { href, type Params } from "@/lib/query";

export type Dir = "asc" | "desc";

const DASH = "—";

/** Texto sin tildes ni mayúsculas, para ordenar y comparar nombres. */
export function plain(text: string): string {
  return text
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .trim();
}

/* ------------------------------------------------------------------ Clubes ------------------------------------------------------------------ */

export const CLUBS_ORDERS = ["nombre", "pts", "gf", "gc", "jugadores", "amarillas"] as const;
export type ClubsOrder = (typeof CLUBS_ORDERS)[number];

export interface ClubsView {
  orden: ClubsOrder;
  dir: Dir;
}

/** El sentido de omisión de cada columna: el nombre de la A a la Z, las cifras de mayor a menor. */
export function defaultDir(orden: string): Dir {
  return orden === "nombre" ? "asc" : "desc";
}

function isClubsOrder(value: string | undefined): value is ClubsOrder {
  return (CLUBS_ORDERS as readonly string[]).includes(value ?? "");
}

/** Orden de la tabla de clubes a partir de la URL. Un valor desconocido se ignora y vale el de omisión (`nombre`; el sentido, el de la columna). */
export function parseClubsView(search: RawSearch): ClubsView {
  const raw = first(search.orden);
  const orden: ClubsOrder = isClubsOrder(raw) ? raw : "nombre";
  const dir = first(search.dir);
  return { orden, dir: dir === "asc" || dir === "desc" ? dir : defaultDir(orden) };
}

/** Parámetros de la URL de la tabla de clubes; lo que es de omisión no se escribe. */
export function clubsParams(view: ClubsView): Params {
  return { orden: view.orden === "nombre" ? undefined : view.orden, dir: view.dir === defaultDir(view.orden) ? undefined : view.dir };
}

export function clubsHref(liga: Liga, season: number, view?: ClubsView): string {
  return href(`/${liga}/${season}/clubes`, view ? clubsParams(view) : {});
}

/** Sentido al pulsar una cabecera: una columna nueva empieza en su sentido de omisión; la ya ordenada lo invierte. */
export function nextDir(current: string, chosen: string, dir: Dir): Dir {
  if (current !== chosen) return defaultDir(chosen);
  return dir === "asc" ? "desc" : "asc";
}

const CLUB_VALUE: Record<Exclude<ClubsOrder, "nombre">, (row: CompClubsRow) => number> = {
  pts: (row) => row.record.pts,
  gf: (row) => row.record.gf,
  gc: (row) => row.record.gc,
  jugadores: (row) => row.players_used,
  amarillas: (row) => row.yellow,
};

/** La tabla de clubes ordenada (copia; no toca la de la API). A igualdad, por nombre sin tildes, de la A a la Z en los dos sentidos. */
export function sortClubs(rows: CompClubsRow[], view: ClubsView): CompClubsRow[] {
  const byName = (a: CompClubsRow, b: CompClubsRow) => plain(a.club.name).localeCompare(plain(b.club.name), "es") || a.club.key.localeCompare(b.club.key);
  const sign = view.dir === "asc" ? 1 : -1;
  if (view.orden === "nombre") return [...rows].sort((a, b) => sign * byName(a, b));
  const value = CLUB_VALUE[view.orden];
  return [...rows].sort((a, b) => sign * (value(a) - value(b)) || byName(a, b));
}

/** «3.º · Grupo A»; sin posición (una serie de eliminación), solo el nombre del grupo. */
export function groupPositionLabel(group: Pick<CompClubsGroup, "pos" | "name">): string {
  return group.pos === null || group.pos === undefined ? group.name : `${group.pos}.º · ${group.name}`;
}

/* ----------------------------------------------------------------- Jugadores ----------------------------------------------------------------- */

export const PLAYERS_ORDERS: readonly CompPlayersOrder[] = ["minutos", "partidos", "titularidades", "goles", "amarillas", "rojas", "nota", "nombre"];
export const PLAYERS_MIN_OPTIONS = [0, 90, 450, 900] as const;
export const PLAYERS_LIMIT = 50;
export const PLAYERS_Q_MAX = 40;

export interface PlayersView {
  q: string;
  club: string;
  orden: CompPlayersOrder;
  dir: Dir;
  min: number;
  page: number;
}

export const PLAYERS_DEFAULT: PlayersView = { q: "", club: "", orden: "minutos", dir: "desc", min: 0, page: 1 };

function isPlayersOrder(value: string | undefined): value is CompPlayersOrder {
  return (PLAYERS_ORDERS as readonly string[]).includes(value ?? "");
}

function intIn(value: string | undefined, low: number, high: number): number | null {
  if (value === undefined || !/^\d+$/.test(value.trim())) return null;
  const parsed = Number(value);
  return parsed >= low && parsed <= high ? parsed : null;
}

/** Filtros de la lista de jugadores a partir de la URL. La API rechaza (422) cualquier valor fuera de rango, así que la web nunca se lo manda: lo que no vale vuelve al de omisión.
 * `q` se recorta a 40 caracteres (el máximo de la API). `min_minutos` admite cualquier entero de 0 a 5000 (el formulario ofrece 0, 90, 450 y 900). */
export function parsePlayersView(search: RawSearch): PlayersView {
  const raw = first(search.orden);
  const orden: CompPlayersOrder = isPlayersOrder(raw) ? raw : "minutos";
  const dir = first(search.dir);
  return {
    q: (first(search.q) ?? "").trim().slice(0, PLAYERS_Q_MAX).trim(),
    club: (first(search.club) ?? "").trim().slice(0, 80),
    orden,
    dir: dir === "asc" || dir === "desc" ? dir : defaultDir(orden),
    min: intIn(first(search.min_minutos), 0, 5000) ?? 0,
    page: intIn(first(search.pagina), 1, 100_000) ?? 1,
  };
}

/** Parámetros de la URL de la lista (los mismos nombres que la API); lo que es de omisión no se escribe. */
export function playersParams(view: PlayersView): Params {
  return {
    q: view.q || undefined,
    club: view.club || undefined,
    orden: view.orden === "minutos" ? undefined : view.orden,
    dir: view.dir === defaultDir(view.orden) ? undefined : view.dir,
    min_minutos: view.min === 0 ? undefined : view.min,
    pagina: view.page === 1 ? undefined : view.page,
  };
}

export function playersHref(liga: Liga, season: number, view: Partial<PlayersView> = {}): string {
  return href(`/${liga}/${season}/jugadores`, playersParams({ ...PLAYERS_DEFAULT, ...view }));
}

/** La consulta de `GET /jugadores` para la API: todos los valores explícitos y el tamaño de página. */
export function playersApiQuery(view: PlayersView): string {
  const query = new URLSearchParams();
  if (view.q) query.set("q", view.q);
  if (view.club) query.set("club", view.club);
  query.set("orden", view.orden);
  query.set("dir", view.dir);
  query.set("min_minutos", String(view.min));
  query.set("pagina", String(view.page));
  query.set("limite", String(PLAYERS_LIMIT));
  return query.toString();
}

/** Un tramo de la ruta tal como llega a la página: Next puede darlo aún codificado («catashunga%20junior»). Si no es una codificación válida, se usa tal cual. */
export function decodeSegment(raw: string): string {
  try {
    return decodeURIComponent(raw);
  } catch {
    return raw;
  }
}

/** Ficha de un jugador: `/{liga}/{temporada}/jugadores/{club}/{player_key}`, con el `player_key` (que lleva espacios) codificado. */
export function playerHref(liga: Liga, season: number, club: string, playerKey: string): string {
  return `/${liga}/${season}/jugadores/${encodeURIComponent(club)}/${encodeURIComponent(playerKey)}`;
}

/** La misma ficha en la API (las claves ya decodificadas se vuelven a codificar una sola vez). */
export function playerApiPath(liga: Liga, season: number, club: string, playerKey: string): string {
  return `/v1/competiciones/${liga}/${season}/jugadores/${encodeURIComponent(club)}/${encodeURIComponent(playerKey)}`;
}

/** «Desde» y «hasta» de la cuenta de resultados de una página: «51–100 de 541». */
export function pageRange(page: { page: number; limit: number; total: number }, shown: number): { from: number; to: number } {
  if (page.total === 0 || shown === 0) return { from: 0, to: 0 };
  const from = (page.page - 1) * page.limit + 1;
  return { from, to: from + shown - 1 };
}

/** Cuántos jugadores, dicho en texto: «1 jugador», «541 jugadores» (miles con punto). */
export function playersCount(total: number): string {
  return total === 1 ? "1 jugador" : `${String(total).replace(/\B(?=(\d{3})+(?!\d))/g, ".")} jugadores`;
}

/** La escala de la nota dicha sin nombrar la fuente: la API manda `nota_escala` como «nota … (0-20)» (en las rutas de Clubes y Jugadores, neutro; en las demás, con el nombre de la fuente), así que de ahí solo se toma el rango: «Nota de 0 a 20.».
 * Sin rango reconocible, una frase genérica. */
export function scaleSentence(notaEscala: string | null | undefined): string {
  const range = /(\d+(?:[.,]\d+)?)\s*[-–]\s*(\d+(?:[.,]\d+)?)/.exec(notaEscala ?? "");
  return range ? `Nota de ${range[1]} a ${range[2]}.` : "Nota de cada partido según la hoja.";
}

/** Nota media con su n: «6,4 (17)»; sin nota, un guion (nunca se rellena). */
export function ratingWithN(avg: number | null | undefined, n: number): string {
  return avg === null || avg === undefined || Number.isNaN(avg) ? DASH : `${avg.toFixed(1).replace(".", ",")} (${n})`;
}

/** Minutos de un partido con su entrada y su salida: «90», «30 · entró al min. 60», «75 · salió al min. 75». */
export function matchMinutesText(match: Pick<CompPlayerMatch, "minutes" | "minute_in" | "minute_out">): string {
  const parts = [match.minutes === null || match.minutes === undefined ? DASH : String(Math.round(match.minutes))];
  if (match.minute_in !== null && match.minute_in !== undefined) parts.push(`entró al min. ${match.minute_in}`);
  if (match.minute_out !== null && match.minute_out !== undefined) parts.push(`salió al min. ${match.minute_out}`);
  return parts.join(" · ");
}

/* ------------------------------------------------------------------ Avatar ------------------------------------------------------------------ */

/** Iniciales del nombre (dos como mucho): «Catashunga Junior» → «CJ». */
export function initials(name: string): string {
  const letters = name
    .split(/\s+/)
    .filter(Boolean)
    .map((word) => word[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();
  return letters || "?";
}

const BLACK = "#000000";
const WHITE = "#ffffff";

/** Fondo y tinta del avatar sin foto. Con un color de club `#rrggbb`, el fondo es ese color y la tinta, negra o blanca, la de más contraste: la mejor de las dos nunca baja de 4,58:1,
 * y como el fondo es el mismo en los dos temas, vale en claro y en oscuro. Sin color (o con uno que no es `#rrggbb`), `null`: el avatar usa los tokens `bg-wash` y `text-ink`. */
export function avatarColors(color: string | null | undefined): { background: string; color: string } | null {
  const hex = color?.trim() ?? "";
  if (!/^#[0-9a-f]{6}$/i.test(hex)) return null;
  return { background: hex, color: contrast(hex, BLACK) >= contrast(hex, WHITE) ? BLACK : WHITE };
}
