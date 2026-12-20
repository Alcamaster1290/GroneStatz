import type { Liga } from "@/lib/competitionTypes";
import { PREVIEW_SEASON, previewFor } from "@/lib/previewSeason";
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

/** Sección del encabezado a la que pertenece una pantalla: los equipos cuelgan de la liga, las fichas de jugador de los jugadores. */
export function sectionOf(pathname: string): Section | null {
  const first = pathname.split("/")[1] ?? "";
  if (first === "liga" || first === "equipos") return "liga";
  if (first === "partidos" || first === "jugadores" || first === "comparador" || first === "simulador" || first === "estado") return first;
  return null;
}

/** Temporada que se está mirando: la de la ruta de la liga o la del parámetro `season`; sin ninguna, la última. */
export function contextSeason(pathname: string, search: { get(name: string): string | null }, seasons: NavSeason[]): number {
  const fromPath = /^\/liga\/(\d+)\//.exec(pathname)?.[1];
  const value = Number(fromPath ?? search.get("season"));
  return seasons.some((item) => item.season === value) ? value : seasons[0].season;
}

/** Adonde lleva «Liga 1» cuando no se ha elegido temporada: la vista previa de 2027 mientras la API no la liste; si no, la última temporada en su Clausura (o el primer torneo). */
export function defaultLigaHref(seasons: NavSeason[]): string {
  if (previewFor("liga-1", PREVIEW_SEASON, seasons.map((item) => item.season))) return `/liga/${PREVIEW_SEASON}/Acumulada`;
  const latest = seasons[0];
  return `/liga/${latest.season}/${latest.tournaments.includes("Clausura") ? "Clausura" : latest.tournaments[0]}`;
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
  key: "tabla" | "partidos" | "estadisticas" | "estado";
  label: string;
  href: string;
  active: boolean;
}

/** Menú reducido bajo Liga 2 y Liga 3 (D7): Tabla, Partidos, Estadísticas de Torneo y Estado de los datos. `null` fuera de ellas o si la liga no está en el índice. */
export function competitionNavItems(pathname: string, competitions: CompNavIndex): CompNavItem[] | null {
  const liga = ligaOf(pathname);
  const info = liga ? competitions.ligas.find((item) => item.liga === liga) : undefined;
  if (!liga || !info || info.temporadas.length === 0) return null;
  const rest = pathname.replace(/^\/competicion/, "").split("/"); // ["", "liga-2", "2025", "partidos", ...]
  const asked = Number(rest[2]);
  const season = info.temporadas.some((item) => item.season === asked) ? asked : info.temporadas[0].season;
  const inMatches = rest[3] === "partidos";
  const inStats = rest[3] === "estadisticas";
  const upcoming = asked === PREVIEW_SEASON && previewFor(liga, asked, info.temporadas.map((item) => item.season)) !== null; // la vista previa de 2027: su tabla es ella misma; los partidos siguen en la última con datos
  return [
    { key: "tabla", label: "Tabla", href: `/${liga}/${upcoming ? asked : season}`, active: !inMatches && !inStats },
    { key: "partidos", label: "Partidos", href: `/${liga}/${season}/partidos`, active: inMatches },
    { key: "estadisticas", label: STATS_LABEL, href: `/${liga}/${season}/estadisticas`, active: inStats },
    { key: "estado", label: "Estado de los datos", href: "/estado", active: false },
  ];
}

/** Lo mínimo del índice de competiciones que necesita el encabezado (se pasa al cliente: sin fases ni cifras). */
export interface CompNavIndex {
  ligas: { liga: Liga; nombre: string; temporadas: { season: number }[] }[];
}
