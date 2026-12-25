/** El color de cada club en un cara a cara: el que tiene asignado en el Excel base y, solo cuando dos se confunden, uno fijo. */

/** Sin color en el Excel el club sale gris, hasta que se le asigne uno. */
export const NEUTRAL_COLOR = "#8a8f98";

/** Dos colores a menos de esta distancia (CIELAB, ΔE76) se confunden: Cienciano y Sport Huancayo, o Melgar y Alianza Universidad, son rojos casi iguales. */
const CLASH_BELOW = 25;

/** Los colores de respaldo, en el orden en que se prueban. `hex` es el del tema claro, solo para medir distancias; en pantalla va el `css`, que cambia con el tema. */
const FALLBACKS = [
  { css: "var(--cmp-2)", hex: "#c9701a" },
  { css: "var(--cmp-1)", hex: "#2a5f91" },
  { css: "var(--cmp-3)", hex: "#1d8576" },
  { css: "var(--cmp-4)", hex: "#7d52c4" },
] as const;

export interface AssignedColor {
  /** `#rrggbb` del Excel, el gris neutro o un `var(--cmp-n)` de respaldo. */
  color: string;
  /** El color del Excel se cambió porque se confundía con otro de la misma comparación. */
  swapped: boolean;
}

const HEX = /^#[0-9a-f]{6}$/;

function lab(hex: string): [number, number, number] {
  const [r, g, b] = [1, 3, 5].map((index) => {
    const value = parseInt(hex.slice(index, index + 2), 16) / 255;
    return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  });
  const f = (t: number) => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116);
  const x = f((0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047);
  const y = f(0.2126 * r + 0.7152 * g + 0.0722 * b);
  const z = f((0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883);
  return [116 * y - 16, 500 * (x - y), 200 * (y - z)];
}

/** Qué tan distintos se ven dos colores `#rrggbb`: 0 es el mismo y por debajo de ~25 se confunden. */
export function colorDistance(a: string, b: string): number {
  const [l1, a1, b1] = lab(a.toLowerCase());
  const [l2, a2, b2] = lab(b.toLowerCase());
  return Math.hypot(l1 - l2, a1 - a2, b1 - b2);
}

/**
 * Un color por club, en el orden dado (el primero conserva siempre el suyo). Cada club conserva su color del Excel salvo que se confunda con uno ya tomado:
 * entonces recibe el primer color de respaldo que se distinga de todos los demás. Un club sin color, o con un valor que no es `#rrggbb`, sale en gris.
 */
export function assignColors(colors: Array<string | null | undefined>): AssignedColor[] {
  const taken: string[] = []; // los hex ya usados, para medir
  const used = new Set<string>();
  return colors.map((raw) => {
    const own = typeof raw === "string" && HEX.test(raw.trim().toLowerCase()) ? raw.trim().toLowerCase() : null;
    const wanted = own ?? NEUTRAL_COLOR;
    if (taken.every((hex) => colorDistance(wanted, hex) >= CLASH_BELOW)) {
      taken.push(wanted);
      return { color: wanted, swapped: false };
    }
    const free = FALLBACKS.filter((option) => !used.has(option.css));
    const pick = free.find((option) => taken.every((hex) => colorDistance(option.hex, hex) >= CLASH_BELOW)) ?? free[0] ?? FALLBACKS[0];
    used.add(pick.css);
    taken.push(pick.hex);
    return { color: pick.css, swapped: true };
  });
}
