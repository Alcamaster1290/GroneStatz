const MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
const DASH = "—";

/** Porcentaje con coma decimal: 0.1837 → "18,4 %". Sin dato, un guion (nunca un 0 inventado). */
export function pct(p: number | null | undefined, digits = 1): string {
  if (p === null || p === undefined || Number.isNaN(p)) return DASH;
  return `${(p * 100).toFixed(digits).replace(".", ",")} %`;
}

/** La API entrega las fechas ya en hora de Lima y sin zona: se muestran tal cual, sin convertir. */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "sin fecha";
  const match = /^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}))?/.exec(iso);
  if (!match) return "sin fecha";
  const [, year, month, day, hour, minute] = match;
  const date = `${Number(day)} ${MONTHS[Number(month) - 1]} ${year}`;
  return hour ? `${date} · ${hour}:${minute}` : date;
}

const WEEKDAYS = ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"];

/** Fecha y hora de un partido programado, como las entrega la API (ya en hora de Lima): `vie 4 dic 2026 · 20:00`. Con la hora provisional (`timeConfirmed` en falso) solo el día y «hora por confirmar».
 * Sin dato o con texto que no es fecha, `null`. */
export function formatKickoff(iso: string | null | undefined, timeConfirmed: boolean = true): string | null {
  const match = iso ? /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(iso) : null;
  if (!match) return null;
  const [, year, month, day, hour, minute] = match;
  const weekday = WEEKDAYS[new Date(Date.UTC(Number(year), Number(month) - 1, Number(day))).getUTCDay()];
  const date = `${weekday} ${Number(day)} ${MONTHS[Number(month) - 1]} ${year}`;
  return timeConfirmed ? `${date} · ${hour}:${minute}` : `${date} · hora por confirmar`;
}

export function shortDate(iso: string | null | undefined): string {
  const match = iso ? /^(\d{4})-(\d{2})-(\d{2})/.exec(iso) : null;
  return match ? `${Number(match[3])}/${match[2]}` : DASH;
}

export function slug(id: number, name: string): string {
  const text = name
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
  return text ? `${id}-${text}` : String(id);
}

export function idFromSlug(value: string): number | null {
  const match = /^(\d+)(?:-|$)/.exec(value);
  return match ? Number(match[1]) : null;
}

function grouped(n: number): string {
  return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
}

export function meters(n: number | null | undefined): string {
  return n === null || n === undefined || Number.isNaN(n) ? DASH : `${grouped(Math.round(n))} m`;
}

export function signedMeters(n: number | null | undefined): string {
  if (n === null || n === undefined || Number.isNaN(n)) return DASH;
  const rounded = Math.round(n);
  if (rounded === 0) return "0 m";
  return `${rounded > 0 ? "+" : "−"}${grouped(Math.abs(rounded))} m`;
}

export function number(n: number | null | undefined, digits = 0): string {
  return n === null || n === undefined || Number.isNaN(n) ? DASH : n.toFixed(digits).replace(".", ",");
}

export type Tone = "win" | "loss" | "even";

/** El valor tal como se muestra (`digits` decimales) decide el color: lo que se ve «0,00» es cero aunque sea -0 o 0,004. Sin dato, `null` (sin color). */
export function signTone(value: number | null | undefined, digits = 2): Tone | null {
  if (value === null || value === undefined || Number.isNaN(value)) return null;
  const shown = Number(value.toFixed(digits));
  return shown > 0 ? "win" : shown < 0 ? "loss" : "even";
}

/** «+1,23», «-1,23» o «0,00» (el cero nunca lleva signo, tampoco el que viene de redondear). */
export function signedNumber(value: number | null | undefined, digits = 2): string {
  const tone = signTone(value, digits);
  if (tone === null) return DASH;
  return `${tone === "win" ? "+" : ""}${number(tone === "even" ? 0 : value, digits)}`;
}

/** Razón de contraste WCAG entre dos colores `#rrggbb`. */
export function contrast(a: string, b: string): number {
  const luminance = (hex: string) => {
    const [r, g, bl] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * bl;
  };
  const [x, y] = [luminance(a), luminance(b)];
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
}

/** Percentil entero entre 1 y 99: con n jugadores el percentil por rango medio nunca llega a 0 ni a 100. */
export function shownPercentile(percentile: number): number {
  return Math.min(99, Math.max(1, Math.round(percentile)));
}

/** El nombre del catálogo que corresponde a ``value`` sin importar mayúsculas ni la codificación de la URL («acumulada» → «Acumulada»); null si no está. */
export function canonicalName(value: string, options: string[]): string | null {
  const wanted = value.toLowerCase();
  return options.find((option) => option.toLowerCase() === wanted) ?? null;
}
