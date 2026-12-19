import Link from "next/link";
import Crest from "@/components/Crest";
import MovementBadge from "@/components/MovementBadge";
import { formatDate } from "@/lib/format";
import { clubHref, GROUP_LABELS, isLongGroup, presentGroups, type GroupKey, type MovementItem, type MovementsData } from "@/lib/movements";

/** Quién subió, bajó, llegó, fue repuesto o salió con el torneo en marcha; sin datos o sin movimientos no ocupa lugar.
 * Los grupos fluyen en columnas (2 desde `md`, 3 desde `xl`) sin partirse, así que un grupo corto no deja un hueco junto a uno largo. Cada club es una fila de dos líneas: escudo, nombre y motivo a
 * la izquierda; insignia y fecha a la derecha. `linkClubs` en false quita los enlaces a la ficha del club: la vista previa de una temporada que no empieza no tiene ficha a la que llevar. */
export default function MovementsBlock({ data, season, linkClubs = true }: { data: MovementsData | null; season: number; linkClubs?: boolean }) {
  const groups = presentGroups(data); // un grupo que falta en la respuesta no tumba el bloque
  if (data === null || data.count === 0 || groups.length === 0) return null;
  return (
    <section aria-labelledby="movimientos" className="mb-5 rounded-lg border border-line bg-surface p-4">
      <h2 id="movimientos" className="text-base font-semibold">
        Movimientos de clubes · {season}
      </h2>
      <div className="mt-3 -mb-5 md:columns-2 md:[column-gap:2rem] xl:columns-3">
        {groups.map(({ key, rows }) => (
          <div key={key} className="mb-5 min-w-0 break-inside-avoid">
            {isLongGroup(rows.length) ? (
              <details>
                <summary className="cursor-pointer list-none [&::-webkit-details-marker]:hidden">
                  <GroupHeading name={key} count={rows.length} expandable />
                </summary>
                <RowList rows={rows} liga={data.liga} season={season} linkClubs={linkClubs} />
              </details>
            ) : (
              <>
                <GroupHeading name={key} count={rows.length} />
                <RowList rows={rows} liga={data.liga} season={season} linkClubs={linkClubs} />
              </>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}

function GroupHeading({ name, count, expandable = false }: { name: GroupKey; count: number; expandable?: boolean }) {
  return (
    <h3 className="flex items-center justify-between gap-2 border-b border-line pb-1.5 text-xs font-semibold uppercase tracking-wide text-muted">
      <span>{GROUP_LABELS[name]}</span>
      <span className="flex items-center gap-1.5">
        <span className="num rounded-full bg-wash px-1.5 py-0.5 text-[0.7rem] leading-4 text-ink">{count}</span>
        {expandable ? <span aria-hidden="true" className="text-[0.7rem] normal-case tracking-normal">ver</span> : null}
      </span>
    </h3>
  );
}

function RowList({ rows, liga, season, linkClubs }: { rows: MovementItem[]; liga: string; season: number; linkClubs: boolean }) {
  return (
    <ul className="divide-y divide-line">
      {rows.map((entry) => (
        <MovementRow key={`${entry.club_id}-${entry.tipo}-${entry.fecha ?? ""}`} entry={entry} liga={liga} season={season} linkClubs={linkClubs} />
      ))}
    </ul>
  );
}

function MovementRow({ entry, liga, season, linkClubs }: { entry: MovementItem; liga: string; season: number; linkClubs: boolean }) {
  const href = linkClubs ? clubHref(entry, liga, season) : null;
  const name = entry.name ?? entry.club_id;
  return (
    <li className="grid grid-cols-[1.5rem_minmax(0,1fr)_auto] items-center gap-x-2.5 py-1.5">
      <Crest team={{ name, color: entry.color ?? null, crest: entry.crest ?? null }} size={24} />
      <div className="min-w-0">
        {href ? (
          <Link href={href} className="block truncate text-sm font-medium leading-5 hover:underline">
            {name}
          </Link>
        ) : (
          <span className="block truncate text-sm font-medium leading-5">{name}</span>
        )}
        <p className="line-clamp-3 text-xs leading-4 text-muted" title={entry.motivo}>
          {entry.motivo}
        </p>
      </div>
      <div className="flex flex-col items-end gap-1">
        <MovementBadge tipo={entry.tipo} />
        {entry.fecha ? <span className="num whitespace-nowrap text-[0.7rem] leading-3 text-muted">{formatDate(entry.fecha)}</span> : null}
      </div>
    </li>
  );
}
