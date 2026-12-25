import type { Liga } from "@/lib/competitionTypes";
import { PREVIEW_SEASON, previewFor, seasonTabs } from "@/lib/previewSeason";
import { href } from "@/lib/query";

export type Section = "liga" | "partidos" | "jugadores" | "comparador" | "simulador" | "estado";

export interface NavSeason {
  season: number;
  tournaments: string[];
}

export interface NavItem {
  section: Section;
  label: string;
  href: string;
  active: boolean;
}

/** Sección del encabezado a la que pertenece una pantalla: los equipos cuelgan de la liga, las fichas de jugador de los jugadores y «Partidos en altura» es una vista de los partidos. */
export function sectionOf(pathname: string): Section | null {
  const first = pathname.split("/")[1] ?? "";
  if (first === "liga" || first === "equipos") return "liga";
  if (first === "altura") return "partidos";
  if (first === "partidos" || first === "jugadores" || first === "comparador" || first === "simulador" || first === "estado") return first;
  return null;
}

/** Temporada que se está mirando: la de la ruta de la liga o la del parámetro `season`; sin ninguna, la última. */
export function contextSeason(pathname: string, search: { get(name: string): string | null }, seasons: NavSeason[]): number {
  const fromPath = /^\/liga\/(\d+)\//.exec(pathname)?.[1];
  const value = Number(fromPath ?? search.get("season"));
  return seasons.some((item) => item.season === value) ? value : seasons[0].season;
}

/** Una temporada de Liga 1 en su Clausura (o el primer torneo; una temporada sin torneos abre la acumulada, que toda temporada tiene). */
function seasonHref(item: NavSeason): string {
  return `/liga/${item.season}/${item.tournaments.includes("Clausura") ? "Clausura" : item.tournaments[0] ?? "Acumulada"}`;
}

/** Adonde lleva «Liga 1» cuando no se ha elegido temporada: la vista previa de 2027 mientras la API no la liste; si no, la última temporada en su Clausura (o el primer torneo). */
export function defaultLigaHref(seasons: NavSeason[]): string {
  if (previewFor("liga-1", PREVIEW_SEASON, seasons.map((item) => item.season))) return `/liga/${PREVIEW_SEASON}/Acumulada`;
  return seasonHref(seasons[0]);
}

/** El año que se está mirando en cualquier pantalla: el de la ruta de las tres ligas (pública o reescrita) o el parámetro `season`; `null` si ninguna lo dice. */
export function viewedYear(pathname: string, search: { get(name: string): string | null }): number | null {
  const fromPath = /^\/(?:liga|liga-[23]|competicion\/liga-[23])\/(\d+)(?:\/|$)/.exec(pathname)?.[1];
  const value = Number(fromPath ?? search.get("season"));
  return Number.isInteger(value) && value > 0 ? value : null;
}

/** La tabla de cada temporada de una liga, por año: las que lista la API y 2027 (vista previa) mientras no tenga datos. Liga 1 abre cada una en su Clausura (o el primer torneo) y 2027, en su vista previa. */
export function leagueYears(liga: Liga | "liga-1", seasons: { season: number; tournaments?: string[] }[]): Record<number, string> {
  const real = new Map(seasons.map((item) => [item.season, item]));
  return Object.fromEntries(
    seasonTabs(liga, seasons.map((item) => item.season)).map((tab) => {
      const item = real.get(tab.season);
      if (liga !== "liga-1") return [tab.season, `/${liga}/${tab.season}`];
      return [tab.season, tab.preview || !item ? `/liga/${tab.season}/Acumulada` : seasonHref({ season: item.season, tournaments: item.tournaments ?? [] })];
    }),
  );
}

/** El enlace del selector de liga: la misma temporada que se mira si la otra liga la tiene; si no (o si no se mira ninguna), el destino por defecto. Estando ya en una tabla de Liga 1 de ese año
 * (`pathname`), su propia píldora se queda en ese torneo en vez de saltar al Clausura. */
export function leagueHref(target: { href: string; years: Record<number, string> }, year: number | null, pathname?: string): string {
  const own = year !== null ? target.years[year] : undefined;
  if (own?.startsWith("/liga/") && pathname !== undefined && new RegExp(`^/liga/${year}/[^/]+$`).test(pathname)) return pathname;
  return own ?? target.href;
}

/** Torneo al que lleva «Liga»: el que se está mirando si la temporada lo tiene; si no, el Clausura (o el primero). */
function ligaTournament(pathname: string, search: { get(name: string): string | null }, info: NavSeason): string {
  const fromPath = /^\/liga\/\d+\/([^/?]+)/.exec(pathname)?.[1];
  const wanted = fromPath ? decodeURIComponent(fromPath) : search.get("torneo");
  if (wanted && (wanted === "Acumulada" || info.tournaments.includes(wanted))) return wanted;
  return info.tournaments.includes("Clausura") ? "Clausura" : info.tournaments[0];
}

/** Enlaces del encabezado según la pantalla: llevan la temporada que se mira (no siempre la última) y marcan la sección activa. */
export function navItems(pathname: string, search: { get(name: string): string | null }, seasons: NavSeason[]): NavItem[] {
  const season = contextSeason(pathname, search, seasons);
  const info = seasons.find((item) => item.season === season) ?? seasons[0];
  const latest = seasons[0].season;
  const active = sectionOf(pathname);
  // sin temporada elegida (o mirando la que está por empezar), «Liga» abre la vista previa de 2027 mientras la API no la liste; las demás secciones siguen en la última temporada con datos
  const asked = /^\/liga\/(\d+)\//.exec(pathname)?.[1] ?? search.get("season");
  const upcoming = (asked == null || Number(asked) === PREVIEW_SEASON) && previewFor("liga-1", PREVIEW_SEASON, seasons.map((item) => item.season)) !== null;
  const items: [Section, string, string][] = [
    ["liga", "Liga", upcoming ? defaultLigaHref(seasons) : `/liga/${season}/${ligaTournament(pathname, search, info)}`],
    ["partidos", "Partidos", href("/partidos", { season })],
    ["jugadores", "Jugadores", href("/jugadores", { season })],
    ["comparador", "Comparador", href("/comparador/clubes", { season: season === latest ? undefined : season })],
    ["simulador", "Simulador", href("/simulador", { season })],
  ];
  return items.map(([section, label, target]) => ({ section, label, href: target, active: active === section }));
}

/** Liga de la ruta: la pública (`/liga-2/...`) o la reescrita por Next (`/competicion/liga-2/...`). `usePathname` puede dar una u otra según SSR o cliente. */
export function ligaOf(pathname: string): Liga | null {
  const found = /^\/(?:competicion\/)?(liga-[23])(?:\/|$)/.exec(pathname);
  return found ? (found[1] as Liga) : null;
}

/** Nombre de la pestaña de estadísticas en las tres ligas (Alvaro, 2026-12-19: reemplaza a «Líneas»). */
export const STATS_LABEL = "Estadísticas de Torneo";

/** «Estadísticas de Torneo» de Liga 1: abre en la carrera (no en la temporada que se mira) y queda activa también en la ruta antigua `/lineas`, que redirige. */
export function statsNavItem(pathname: string): { label: string; href: string; active: boolean } {
  const active = /^\/(estadisticas|lineas)(\/|$)/.test(pathname);
  return { label: STATS_LABEL, href: "/estadisticas", active };
}

export interface CompNavItem {
  key: "tabla" | "partidos" | "clubes" | "jugadores" | "estadisticas" | "estado";
  label: string;
  href: string;
  active: boolean;
}

/** Pestañas de Liga 2 y 3 que cuelgan de una carpeta de la temporada (`/liga-2/2026/<carpeta>/…`); la tabla es la temporada misma. */
const COMP_SECTIONS = ["partidos", "clubes", "jugadores", "estadisticas"] as const;

/** Menú reducido bajo Liga 2 y Liga 3 (D7): Tabla, Partidos, Clubes, Jugadores, Estadísticas de Torneo y Estado de los datos. La página de un club marca Clubes y la ficha de un jugador,
 * Jugadores. `null` fuera de ellas o si la liga no está en el índice. */
export function competitionNavItems(pathname: string, competitions: CompNavIndex): CompNavItem[] | null {
  const liga = ligaOf(pathname);
  const info = liga ? competitions.ligas.find((item) => item.liga === liga) : undefined;
  if (!liga || !info || info.temporadas.length === 0) return null;
  const rest = pathname.replace(/^\/competicion/, "").split("/"); // ["", "liga-2", "2025", "partidos", ...]
  const asked = Number(rest[2]);
  const season = info.temporadas.some((item) => item.season === asked) ? asked : info.temporadas[0].season;
  const section = COMP_SECTIONS.find((name) => name === rest[3]) ?? null;
  const upcoming = asked === PREVIEW_SEASON && previewFor(liga, asked, info.temporadas.map((item) => item.season)) !== null; // la vista previa de 2027: su tabla es ella misma; las demás pestañas siguen en la última con datos
  return [
    { key: "tabla", label: "Tabla", href: `/${liga}/${upcoming ? asked : season}`, active: section === null },
    { key: "partidos", label: "Partidos", href: `/${liga}/${season}/partidos`, active: section === "partidos" },
    { key: "clubes", label: "Clubes", href: `/${liga}/${season}/clubes`, active: section === "clubes" },
    { key: "jugadores", label: "Jugadores", href: `/${liga}/${season}/jugadores`, active: section === "jugadores" },
    { key: "estadisticas", label: STATS_LABEL, href: `/${liga}/${season}/estadisticas`, active: section === "estadisticas" },
    { key: "estado", label: "Estado de los datos", href: "/estado", active: false },
  ];
}

/** Lo mínimo del índice de competiciones que necesita el encabezado (se pasa al cliente: sin fases ni cifras). */
export interface CompNavIndex {
  ligas: { liga: Liga; nombre: string; temporadas: { season: number }[] }[];
}
