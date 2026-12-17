import Link from "next/link";
import MovementBadge from "@/components/MovementBadge";
import { formatDate } from "@/lib/format";
import { clubHref, GROUP_LABELS, isLongGroup, presentGroups, type MovementItem, type MovementsData } from "@/lib/movements";

/** Quién subió, bajó, llegó, fue repuesto o salió con el torneo en marcha; sin datos o sin movimientos no ocupa lugar. */
export default function MovementsBlock({ data, season }: { data: MovementsData | null; season: number }) {
  const groups = presentGroups(data); // un grupo que falta en la respuesta no tumba el bloque
  if (data === null || data.count === 0 || groups.length === 0) return null;
  return (
    <section aria-labelledby="movimientos" className="mb-5 rounded-lg border border-line bg-surface p-3">
      <h2 id="movimientos" className="text-base font-semibold">Movimientos de clubes · {season}</h2>
      <div className="mt-2 grid gap-x-6 gap-y-3 sm:grid-cols-2">
        {groups.map(({ key, rows }) => {
          const list = (
            <ul className="mt-1 space-y-1 text-sm">
              {rows.map((entry) => (
                <MovementRow key={`${entry.club_id}-${entry.tipo}-${entry.fecha ?? ""}`} entry={entry} liga={data.liga} season={season} />
              ))}
            </ul>
          );
          return (
            <div key={key}>
              {isLongGroup(rows.length) ? (
                <details>
                  <summary className="cursor-pointer text-sm font-medium text-muted">{GROUP_LABELS[key]} · {rows.length} clubes</summary>
                  {list}
                </details>
              ) : (
                <>
                  <h3 className="text-sm font-medium text-muted">{GROUP_LABELS[key]}</h3>
                  {list}
                </>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}

function MovementRow({ entry, liga, season }: { entry: MovementItem; liga: string; season: number }) {
  const href = clubHref(entry, liga, season);
  const name = entry.name ?? entry.club_id;
  return (
    <li>
      <MovementBadge tipo={entry.tipo} />{" "}
      {href ? <Link href={href} className="font-medium hover:underline">{name}</Link> : <span className="font-medium">{name}</span>}
      {entry.fecha ? <span className="num text-xs text-muted"> · {formatDate(entry.fecha)}</span> : null}
      <span className="block text-xs text-muted">{entry.motivo}</span>
    </li>
  );
}
