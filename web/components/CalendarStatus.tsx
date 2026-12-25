import type { CalendarStatusValue } from "@/lib/movements";

const LABELS = { awarded: "De oficio", annulled: "Anulado", postponed: "Aplazado" } as const;

/** Estado de un partido que no se jugó con normalidad, con su motivo cuando un movimiento lo explica. Lo jugado y lo `pending` (aún sin jugar o sin dato) no muestran nada.
 * `className` añade la colocación (por ejemplo `mt-1 block` bajo un marcador) solo cuando hay algo que mostrar. */
export default function CalendarStatus({ status, note, className = "" }: { status: CalendarStatusValue | undefined; note?: string | null; className?: string }) {
  if (status !== "awarded" && status !== "annulled" && status !== "postponed") return null;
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
