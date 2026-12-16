import type { CalendarStatusValue } from "@/lib/movements";

const LABELS: Record<Exclude<CalendarStatusValue, "played">, string> = { awarded: "De oficio", annulled: "Anulado", postponed: "Aplazado" };

/** Estado de un partido que no se jugó con normalidad, con su motivo cuando un movimiento lo explica. Lo jugado no muestra nada. */
export default function CalendarStatus({ status, note }: { status: CalendarStatusValue | undefined; note?: string | null }) {
  if (status === undefined || status === "played") return null;
  return (
    <span className="text-xs text-muted" title={note ?? undefined}>
      {LABELS[status]}
      {note ? <span className="block max-w-prose">{note}</span> : null}
    </span>
  );
}
