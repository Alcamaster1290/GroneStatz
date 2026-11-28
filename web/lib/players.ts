import { href, type Params } from "@/lib/query";

/** Columnas por las que la API ordena el índice de jugadores (`PLAYER_SORTS` de `gronestats/api/queries.py`). */
export const PLAYER_SORTS = ["name", "age", "matches", "minutes", "rating", "goals", "assists", "xg", "shots", "shots_on_target", "key_passes", "dribbles_won", "passes", "tackles", "interceptions", "aerials_won", "saves", "pass_pct", "duel_pct"];
export const ROLES = ["G", "D", "M", "F"];
export const MIN_MINUTES_OPTIONS = [0, 450, 900, 1500];
export const DEFAULT_MIN_MINUTES = 450; // el mismo mínimo que usan los percentiles
export const PAGE_SIZE = 50;
export const MAX_SHORTLIST = 50; // lo que admite la API en una sola petición

export interface PlayerView {
  season: number;
  q: string;
  team: number | null;
  role: string | null;
  min: number;
  ageMin: number | null;
  ageMax: number | null;
  values: "totales" | "por90";
  sort: string;
  dir: "asc" | "desc";
  page: number;
}

export type RawSearch = Record<string, string | string[] | undefined>;

export const first = (value: string | string[] | undefined): string | undefined => (Array.isArray(value) ? value[0] : value);

export function numberOf(value: string | undefined): number | null {
  if (value === undefined || value.trim() === "") return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function inRange(value: number | null, low: number, high: number): number | null {
  return value !== null && value >= low && value <= high ? value : null;
}

/** Filtros del índice de jugadores a partir de la URL. Un valor inválido vuelve al valor por defecto: la página nunca se rompe por un enlace viejo. */
export function parsePlayerView(search: RawSearch, season: number): PlayerView {
  const requestedSeason = numberOf(first(search.season));
  const team = numberOf(first(search.equipo));
  const role = first(search.rol);
  const page = numberOf(first(search.pag));
  const sort = first(search.orden) ?? "";
  return {
    season: requestedSeason !== null && Number.isInteger(requestedSeason) ? requestedSeason : season,
    q: (first(search.q) ?? "").trim().slice(0, 80),
    team: team !== null && Number.isInteger(team) && team > 0 ? team : null,
    role: role !== undefined && ROLES.includes(role) ? role : null,
    min: inRange(numberOf(first(search.min)), 0, 5000) ?? DEFAULT_MIN_MINUTES,
    ageMin: inRange(numberOf(first(search.edad_min)), 14, 60),
    ageMax: inRange(numberOf(first(search.edad_max)), 14, 60),
    values: first(search.valores) === "por90" ? "por90" : "totales",
    sort: PLAYER_SORTS.includes(sort) ? sort : "goals",
    dir: first(search.dir) === "asc" ? "asc" : "desc",
    page: page !== null && Number.isInteger(page) && page >= 1 ? page : 1,
  };
}

/** Parámetros de la URL del índice; lo que es el valor por defecto se omite para que los enlaces queden limpios (la temporada siempre va). */
export function playerParams(view: PlayerView): Params {
  return {
    season: view.season,
    q: view.q || undefined,
    equipo: view.team ?? undefined,
    rol: view.role ?? undefined,
    min: view.min === DEFAULT_MIN_MINUTES ? undefined : view.min,
    edad_min: view.ageMin ?? undefined,
    edad_max: view.ageMax ?? undefined,
    valores: view.values === "totales" ? undefined : view.values,
    orden: view.sort === "goals" ? undefined : view.sort,
    dir: view.dir === "desc" ? undefined : view.dir,
    pag: view.page === 1 ? undefined : view.page,
  };
}

/** Sentido al pulsar un encabezado: el nombre empieza de la A a la Z, las cifras de mayor a menor; la columna ya ordenada invierte el sentido. */
export function nextPlayerDirection(current: string, chosen: string, direction: "asc" | "desc"): "asc" | "desc" {
  if (current !== chosen) return chosen === "name" ? "asc" : "desc";
  return direction === "desc" ? "asc" : "desc";
}

export function shortlistHref(ids: number[], season: number): string {
  return href("/jugadores/lista", { ids: ids.length ? ids.join(",") : undefined, season });
}
