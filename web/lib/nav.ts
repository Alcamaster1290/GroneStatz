import type { Liga } from "@/lib/competitionTypes";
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
  const items: [Section, string, string][] = [
    ["liga", "Liga", `/liga/${season}/${ligaTournament(pathname, search, info)}`],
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

export interface CompNavItem {
  key: "tabla" | "partidos" | "estado";
  label: string;
  href: string;
  active: boolean;
}

/** Menú reducido bajo Liga 2 y Liga 3 (D7): Tabla, Partidos y Estado de los datos. `null` fuera de ellas o si la liga no está en el índice. */
export function competitionNavItems(pathname: string, competitions: CompNavIndex): CompNavItem[] | null {
  const liga = ligaOf(pathname);
  const info = liga ? competitions.ligas.find((item) => item.liga === liga) : undefined;
  if (!liga || !info || info.temporadas.length === 0) return null;
  const rest = pathname.replace(/^\/competicion/, "").split("/"); // ["", "liga-2", "2025", "partidos", ...]
  const asked = Number(rest[2]);
  const season = info.temporadas.some((item) => item.season === asked) ? asked : info.temporadas[0].season;
  const inMatches = rest[3] === "partidos";
  return [
    { key: "tabla", label: "Tabla", href: `/${liga}/${season}`, active: !inMatches },
    { key: "partidos", label: "Partidos", href: `/${liga}/${season}/partidos`, active: inMatches },
    { key: "estado", label: "Estado de los datos", href: "/estado", active: false },
  ];
}

/** Lo mínimo del índice de competiciones que necesita el encabezado (se pasa al cliente: sin fases ni cifras). */
export interface CompNavIndex {
  ligas: { liga: Liga; nombre: string; temporadas: { season: number }[] }[];
}
