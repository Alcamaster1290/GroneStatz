import { signedNumber } from "./format";
import { MOMENTUM_WIDTH } from "./matchView";
import type { MatchStretch, MatchStretches, StretchPlayer } from "./matchStretchesTypes";

/**
 * MomentumChart y StintsTimeline dibujan en un SVG de viewBox `-30 … MOMENTUM_WIDTH + 40` a todo el ancho: el minuto 0 cae a 30 unidades del borde izquierdo
 * y el área de minutos mide MOMENTUM_WIDTH (quedan 10 a la derecha). En HTML eso es un margen y un ancho en % del contenedor, que es lo que usa la banda de tramos.
 */
const VIEW_LEFT = 30;
const VIEW_WIDTH = MOMENTUM_WIDTH + 40;
export const PLOT_LEFT_PCT = (VIEW_LEFT / VIEW_WIDTH) * 100;
export const PLOT_WIDTH_PCT = (MOMENTUM_WIDTH / VIEW_WIDTH) * 100;

/**
 * Por debajo de 3 puntos de impulso relativo no se marca diferencia. El impulso de SofaScore va de -100 a 100 por minuto y la media de un tramo se mueve
 * varios puntos solo por qué minutos con jugada caen dentro. En los 1238 tramos válidos de 2026 el relativo va de -18 a +18 entre los percentiles 5 y 95
 * (mediana 0,4); 3 puntos es la sexta parte de eso y deja como «sin diferencia clara» a cerca del 29 % de los tramos, los que apenas se separan del cero.
 */
export const STRETCH_TIE = 3;

/** Debajo de estos anchos (en % del eje) el segmento no lleva el valor o no lleva nada: el texto va en la lista. */
const LABEL_VALUE_MIN = 12;
const LABEL_MARK_MIN = 4;

export type StretchTone = "mas" | "menos" | "igual" | "sin_dato";
export type LabelMode = "valor" | "marca" | "nada";

/** Izquierda y ancho de un tramo en % del eje de minutos (0 a `xMax`), acotado al eje; `null` si no tiene duración. */
export function stretchBox(start: number, end: number, xMax = 91): { left: number; width: number } | null {
  const from = Math.min(Math.max(start, 0), xMax);
  const to = Math.min(Math.max(end, 0), xMax);
  if (!(to > from)) return null;
  const left = (from / xMax) * 100;
  return { left, width: (to / xMax) * 100 - left };
}

/** «+9,1», «-17,2» o «0,0» (el cero no lleva signo); sin dato, «—». */
export function relativeText(value: number | null): string {
  return signedNumber(value, 1);
}

export function stretchTone(value: number | null): StretchTone {
  if (value === null || Number.isNaN(value)) return "sin_dato";
  if (Math.abs(value) < STRETCH_TIE) return "igual";
  return value > 0 ? "mas" : "menos";
}

const TONE_MARK: Record<StretchTone, string> = { mas: "▲", menos: "▼", igual: "=", sin_dato: "·" };
export const TONE_TEXT: Record<StretchTone, string> = {
  mas: "más impulso que en el resto del partido",
  menos: "menos impulso que en el resto del partido",
  igual: "sin diferencia clara",
  sin_dato: "sin dato de impulso",
};

export function toneMark(tone: StretchTone): string {
  return TONE_MARK[tone];
}

const REASONS: Record<string, string> = {
  duracion: "descartado: tramo corto",
  expulsion: "descartado: hubo expulsión",
  gol_reciente: "descartado: gol reciente",
  minutos_no_exactos: "descartado: minutos no exactos",
  xi_incompleto: "descartado: once incompleto",
  sin_impulso: "descartado: sin datos de impulso",
};

export function reasonText(reason: string | null): string | null {
  if (reason === null) return null;
  return REASONS[reason] ?? "descartado";
}

export function labelMode(widthPct: number): LabelMode {
  return widthPct >= LABEL_VALUE_MIN ? "valor" : widthPct >= LABEL_MARK_MIN ? "marca" : "nada";
}

/** Minuto en el reloj del impulso: 45,5 y 90,5 son los descuentos y 91 (o más), el final. */
export function minuteLabel(minute: number): string {
  if (minute >= 91) return "final";
  if (minute === 45.5 || minute === 90.5) return `${Math.floor(minute)}+'`;
  return `${Number.isInteger(minute) ? minute : String(Math.round(minute * 10) / 10).replace(".", ",")}'`;
}

export function playerLabel(player: StretchPlayer): string {
  return player.short_name || player.name;
}

/** Quién entra y quién sale entre dos onces consecutivos (por `player_id`, en el orden del once). */
export function lineupDiff(previous: StretchPlayer[], next: StretchPlayer[]): { in: StretchPlayer[]; out: StretchPlayer[] } {
  const before = new Set(previous.map((x) => x.player_id));
  const after = new Set(next.map((x) => x.player_id));
  return { in: next.filter((x) => !before.has(x.player_id)), out: previous.filter((x) => !after.has(x.player_id)) };
}

function names(players: StretchPlayer[]): string {
  const labels = players.map(playerLabel);
  return labels.length > 1 ? `${labels.slice(0, -1).join(", ")} y ${labels[labels.length - 1]}` : labels[0];
}

/** «Entra X, sale Y», «Sale Y» (expulsión), plural si son varios; «Once inicial» en el primer tramo. */
export function lineupChangeText(previous: StretchPlayer[] | null, next: StretchPlayer[]): string {
  if (previous === null) return "Once inicial";
  const diff = lineupDiff(previous, next);
  const parts: string[] = [];
  if (diff.in.length) parts.push(`${diff.in.length > 1 ? "Entran" : "Entra"} ${names(diff.in)}`);
  if (diff.out.length) parts.push(`${diff.out.length > 1 ? "salen" : "sale"} ${names(diff.out)}`);
  if (!parts.length) return "Sin cambios en este equipo";
  const text = parts.join(", ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export interface StretchSegment {
  stretch: number;
  start: number;
  end: number;
  duration: number;
  left: number;
  width: number;
  relative: number | null;
  text: string;
  tone: StretchTone;
  label: LabelMode;
  valid: boolean;
  reason: string | null;
  change: string;
  xiSize: number;
  lineup: StretchPlayer[];
}

export interface StretchSideView {
  side: "home" | "away";
  teamName: string | null;
  anyValid: boolean;
  validMinutes: number;
  segments: StretchSegment[];
}

/** Las bandas listas para dibujar: local primero, tramos por inicio y sin los de duración nula; el cambio de once se compara con el tramo anterior que se muestra. */
export function stretchSides(data: MatchStretches, xMax = 91): StretchSideView[] {
  if (!data.available) return [];
  return [...data.sides]
    .sort((a, b) => (a.side === b.side ? 0 : a.side === "home" ? -1 : 1))
    .map((side) => {
      let previous: StretchPlayer[] | null = null;
      const segments: StretchSegment[] = [];
      for (const item of [...side.stretches].sort((a: MatchStretch, b: MatchStretch) => a.start - b.start)) {
        const box = stretchBox(item.start, item.end, xMax);
        if (!box) continue;
        segments.push({
          stretch: item.stretch,
          start: item.start,
          end: item.end,
          duration: item.duration,
          left: box.left,
          width: box.width,
          relative: item.relative,
          text: relativeText(item.relative),
          tone: stretchTone(item.relative),
          label: labelMode(box.width),
          valid: item.valid,
          reason: item.valid ? null : (reasonText(item.reason) ?? "descartado"),
          change: lineupChangeText(previous, item.lineup),
          xiSize: item.xi_size,
          lineup: item.lineup,
        });
        previous = item.lineup;
      }
      return { side: side.side, teamName: side.team?.name ?? null, anyValid: segments.some((s) => s.valid), validMinutes: side.valid_minutes, segments };
    });
}
