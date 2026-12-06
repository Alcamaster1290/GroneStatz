import type { Tone } from "@/lib/format";

/** Color de la cifra según su signo: verde (--win), rojo (--loss) y amarillo oscuro (--warn) en cero; los tres con más de 3:1 sobre la tarjeta en claro y oscuro (`lib/tokens.test.ts`). */
export const TONE_CLASS: Record<Tone, string> = { win: "text-win", loss: "text-loss", even: "text-[color:var(--warn)]" };

/** La fila de tarjetas de una sola línea: en pantallas anchas se reparten el ancho; en las estrechas la fila se desplaza dentro de su contenedor, sin ensanchar la página. */
export const STAT_ROW = "flex gap-3 overflow-x-auto pb-1";
export const STAT_ROW_ITEM = "min-w-[7.5rem] flex-1 shrink-0";

/** Una cifra con su rótulo; `hint` muestra su detalle y `tone` pinta la cifra según su signo. */
export default function StatCard({ label, value, hint, tone = null, className = "" }: { label: string; value: string; hint?: string; tone?: Tone | null; className?: string }) {
  return (
    <div className={`rounded-lg border border-line bg-surface px-4 py-3 ${className}`}>
      <p className="text-xs uppercase tracking-wide text-muted">{label}</p>
      <p className={`num mt-1 break-words text-xl font-semibold leading-tight lg:text-2xl ${tone ? TONE_CLASS[tone] : ""}`}>{value}</p>
      {hint ? <p className="mt-1 text-xs text-muted">{hint}</p> : null}
    </div>
  );
}
