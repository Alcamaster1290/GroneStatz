import type { CalendarStatusValue } from "@/lib/movements";

const LABELS: Record<Exclude<CalendarStatusValue, "played">, string> = { awarded: "De oficio", annulled: "Anulado", postponed: "Aplazado" };

/** Estado de un partido que no se jugó con normalidad, con su motivo cuando un movimiento lo explica. Lo jugado no muestra nada.
 * `className` añade la colocación (por ejemplo `mt-1 block` bajo un marcador) solo cuando hay algo que mostrar. */
export default function CalendarStatus({ status, note, className = "" }: { status: CalendarStatusValue | undefined; note?: string | null; className?: string }) {
  if (status === undefined || status === "played") return null;
  return (
    <span className={`text-xs text-muted ${className}`.trim()} title={note ?? undefined}>
      {LABELS[status]}
      {note ? (
        <>
          {" "}
          <span className="block max-w-prose">{note}</span>
        </>
      ) : null}
    </span>
  );
}
