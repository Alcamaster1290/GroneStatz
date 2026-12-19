import { metricText, sideShare, winner } from "./compare";
import { number, pct } from "./format";
import { simHref } from "./simulator";
import type { MatchForecast, MatchPlayer, MatchStatCell, MatchStatMetric, MatchStatsData, MomentumPoint, StripMatch } from "./types";

/** Las estadísticas de la capa de transmisión (las que se ven en la tele), en el orden en que se muestran. El resto vive en los grupos. */
export const TV_KEYS = ["ballPossession", "xgOwn", "totalShotsOnGoal", "shotsOnGoal", "cornerKicks", "goalkeeperSaves", "fouls", "yellowCards"] as const;

/** De los grupos del partido, las de la capa de transmisión que el partido trae (un partido con solo lo básico no tiene atajadas ni tiros al arco). */
export function tvMetrics(groups: MatchStatsData["groups"]): MatchStatMetric[] {
  const byKey = new Map(groups.flatMap((group) => group.metrics).map((metric) => [metric.key, metric] as const));
  return TV_KEYS.flatMap((key) => {
    const metric = byKey.get(key);
    return metric ? [metric] : [];
  });
}

/** La cifra grande de un equipo en una estadística: un porcentaje con coma, un conteo o el promedio con sus decimales; sin dato, un guion. */
export function cellText(cell: MatchStatCell | null, metric: Pick<MatchStatMetric, "unit" | "digits">): string {
  return cell === null ? "—" : metricText(cell.value, metric.unit, metric.digits);
}

/** El detalle bajo la cifra grande: «aciertos/intentos» cuando el porcentaje los trae (6/22), vacío en el resto. */
export function cellDetail(cell: MatchStatCell | null): string {
  return cell !== null && cell.made !== null && cell.of !== null ? `${number(cell.made, 0)}/${number(cell.of, 0)}` : "";
}

/** Parte del local en la barra de dos lados (0 a 1); si falta un lado no hay barra. */
export function duelShare(metric: Pick<MatchStatMetric, "home" | "away">): number | null {
  return sideShare(metric.home?.value ?? null, metric.away?.value ?? null);
}

/** Quién va mejor; un empate al redondear a lo que se muestra, o un lado sin dato, no tiene ganador. */
export function duelWinner(metric: MatchStatMetric): "home" | "away" | null {
  const best = winner(metric.home?.value ?? null, metric.away?.value ?? null, metric.lower_is_better, metric.unit === "%" ? 1 : metric.digits);
  return best === "a" ? "home" : best === "b" ? "away" : null;
}

export interface MomentumBar {
  minute: number;
  value: number;
  x: number;
  width: number;
  y: number;
  height: number;
}

export interface MomentumLayout {
  xMax: number;
  yMax: number;
  mid: number;
  bars: MomentumBar[];
  line: string;
  x: (minute: number) => number;
}

/** El eje vertical llega al mayor impulso, con el mínimo y el margen del dashboard de Streamlit (máx. 10, ×1,16). */
export const MOMENTUM_MIN_SCALE = 10;
/** Ancho del área de dibujo del impulso, en unidades del gráfico: la línea de tiempo de los minutos en cancha usa el mismo para quedar alineada. */
export const MOMENTUM_WIDTH = 700;
export const MOMENTUM_MARGIN = 1.16;

/**
 * Geometría de la curva de impulso: una barra por punto (arriba el local, abajo la visita) que llega hasta la mitad del hueco con sus vecinas, de modo que no se
 * solapan ni dejan huecos (los bloques de descuento 45,5 y 90,5 quedan angostos), más la línea suavizada. El eje x va de 0 al último minuto.
 */
export function momentumLayout(points: MomentumPoint[], maxAbs: number, width: number, height: number): MomentumLayout {
  const last = points.length ? points[points.length - 1].minute : 90;
  const xMax = Math.max(91, last + 0.5);
  const yMax = Math.max(maxAbs, MOMENTUM_MIN_SCALE) * MOMENTUM_MARGIN;
  const mid = height / 2;
  const x = (minute: number) => (minute / xMax) * width;
  const y = (value: number) => mid - (value / yMax) * mid;
  const bars = points.map((point, index) => {
    const before = index > 0 ? points[index - 1].minute : null;
    const after = index < points.length - 1 ? points[index + 1].minute : null;
    const left = before !== null ? (before + point.minute) / 2 : point.minute - (after !== null ? (after - point.minute) / 2 : 0.5);
    const right = after !== null ? (point.minute + after) / 2 : point.minute + (before !== null ? (point.minute - before) / 2 : 0.5);
    const top = Math.min(y(point.value), mid);
    return { minute: point.minute, value: point.value, x: x(left), width: x(right) - x(left), y: top, height: Math.abs(y(point.value) - mid) };
  });
  const line = points.map((point) => `${x(point.minute).toFixed(1)},${y(point.smooth).toFixed(1)}`).join(" ");
  return { xMax, yMax, mid, bars, line, x };
}

/** La curva dicha con palabras para quien no la ve: cuántos minutos dominó cada lado. */
export function dominanceText(dominance: { home: number; away: number; neutral: number } | null, home: string, away: string): string {
  if (dominance === null) return "Sin curva de impulso.";
  const total = dominance.home + dominance.away + dominance.neutral;
  const lead = dominance.home === dominance.away ? "El impulso estuvo repartido" : dominance.home > dominance.away ? `Dominó ${home}` : `Dominó ${away}`;
  return `${lead}: ${home} llevó el impulso en ${dominance.home} de ${total} minutos y ${away} en ${dominance.away}.`;
}

export interface Keeper {
  player_id: number;
  name: string;
  minutes: number;
  saves: number | null;
}

/** Los arqueros que jugaron de un equipo, con sus atajadas (nulo: el partido no las trae). */
export function keepersOf(players: MatchPlayer[], teamId: number | undefined): Keeper[] {
  return players
    .filter((player) => player.team_id === teamId && player.position === "G" && (player.minutesplayed ?? 0) > 0)
    .sort((a, b) => (b.minutesplayed ?? 0) - (a.minutesplayed ?? 0))
    .map((player) => ({ player_id: player.player_id, name: player.name, minutes: player.minutesplayed ?? 0, saves: player.saves }));
}

/** Cómo se eligió la alineación que se dibuja, dicho para el pie de la cancha. */
export function strategyText(strategy: string): string {
  switch (strategy) {
    case "titulares":
      return "los titulares";
    case "minutos":
      return "los 11 con más minutos";
    case "todos":
      return "los 11 con más toques";
    default:
      return "sin datos";
  }
}

/** Los colores con que se pinta cada lado de la ficha: el del club en el Excel base, o el de respaldo si se confundía con el rival (`lib/duelColors.ts`). */
export interface DuelColors {
  home: string;
  away: string;
}

/** Sin colores asignados, el azul y el naranja fijos de las comparaciones. */
export const DEFAULT_DUEL_COLORS: DuelColors = { home: "var(--cmp-1)", away: "var(--cmp-2)" };

/** Un borde fino para que un color muy claro (el crema de Universitario) se vea sobre fondo claro y uno muy oscuro (el azul de Alianza Lima) sobre fondo oscuro. */
export const COLOR_OUTLINE = "color-mix(in srgb, var(--ink) 50%, transparent)";

/** El brillo relativo (WCAG) de un color `#rrggbb`; `null` si no lo es (una variable de respaldo cambia con el tema). */
function luminanceOf(color: string): number | null {
  const match = /^#([0-9a-f]{6})$/i.exec(color.trim());
  if (!match) return null;
  const [r, g, b] = [0, 2, 4].map((index) => {
    const value = parseInt(match[1].slice(index, index + 2), 16) / 255;
    return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** Un relleno oscuro: contrasta menos de 3:1 con el fondo del tema oscuro (#0e1218), así que sin un borde claro casi no se ve (el azul marino de Alianza Lima). */
export function isDarkFill(color: string): boolean {
  const luminance = luminanceOf(color);
  return luminance !== null && (luminance + 0.05) / (0.006 + 0.05) < 3;
}

/** El borde de lo que se rellena con un color de club: blanco y fino sobre un relleno oscuro; el borde de tinta de siempre sobre los demás. */
export function colorOutline(color: string): string {
  return isDarkFill(color) ? "#ffffff" : COLOR_OUTLINE;
}

/** Los penales de un partido que terminó igualado, si los hubo: «Penales 4–5». */
export function penaltiesText(penalties: { home: number; away: number } | null | undefined): string | null {
  return penalties ? `Penales ${penalties.home}–${penalties.away}` : null;
}

/** El color de lo que se dibuja encima de un relleno de club (flechas, números): oscuro sobre un color claro y blanco sobre uno oscuro. */
export function inkOn(color: string): string {
  const fallback = /^var\(--cmp-([1-4])\)$/.exec(color.trim());
  if (fallback) return `var(--cmp-${fallback[1]}-ink)`; // el tono de estas variables cambia con el tema: la tinta también (globals.css)
  const match = /^#([0-9a-f]{6})$/i.exec(color.trim());
  if (!match) return "#ffffff";
  const [r, g, b] = [0, 2, 4].map((index) => {
    const value = parseInt(match[1].slice(index, index + 2), 16) / 255;
    return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  });
  const luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  const DARK = 0.0097; // luminancia de #111827
  return (luminance + 0.05) / (DARK + 0.05) > 1.05 / (luminance + 0.05) ? "#111827" : "#ffffff"; // el de mayor contraste, no un umbral fijo
}

/** El 1X2 que daba el modelo antes del partido, rotulado como tal para no confundirlo con el resultado; `null` sin predicción. */
export function forecastOddsText(forecast: MatchForecast | null | undefined): string | null {
  if (!forecast) return null;
  return `Antes del partido: 1 ${pct(forecast.p_home, 0)} · X ${pct(forecast.p_draw, 0)} · 2 ${pct(forecast.p_away, 0)}`;
}

/** Probabilidad de ganar el torneo de un lado antes y después del partido; `null` sin predicción (la página muestra entonces solo el «después» de siempre). */
export function titleBeforeAfter(forecast: MatchForecast | null | undefined, side: "home" | "away"): { before: number; after: number | null } | null {
  if (!forecast) return null;
  return side === "home" ? { before: forecast.p_title_home_before, after: forecast.p_title_home_after } : { before: forecast.p_title_away_before, after: forecast.p_title_away_after };
}

/** «62,0 % → 100,0 %»; sin «después» (partido por jugar), solo lo de antes. */
export function titleChangeText(pair: { before: number; after: number | null }): string {
  return pair.after === null ? `${pct(pair.before)} antes del partido` : `${pct(pair.before)} → ${pct(pair.after)}`;
}

/** El simulador desde justo antes de la fecha del partido: la fecha anterior y lo que faltaba simulado (no fijado al resultado real, que ya decide el torneo). `null` sin fecha. */
export function simulateFromMatchHref(match: { season: number; tournament: string; round_number: number | null }): string | null {
  if (match.round_number === null || match.round_number < 1) return null;
  return simHref({ season: match.season, tournament: match.tournament, round: match.round_number - 1, real: false, picks: {} });
}

/** La probabilidad de título que tenía el equipo justo antes de su último partido jugado (sin anulados), por fecha; `null` si no hay. */
export function lastMatchTitleBefore(matches: Pick<StripMatch, "match_id" | "date" | "result" | "status" | "p_title_before">[]): number | null {
  const played = matches.filter((match) => match.result !== null && match.status !== "annulled").sort((a, b) => (a.date ?? "").localeCompare(b.date ?? "") || a.match_id - b.match_id);
  return played.at(-1)?.p_title_before ?? null;
}
