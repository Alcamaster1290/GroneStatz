import ClubLink from "@/components/competitions/ClubLink";
import MovementBadge from "@/components/MovementBadge";
import MovementLegend from "@/components/MovementLegend";
import type { Liga, TableGroup } from "@/lib/competitionTypes";
import { signedNumber } from "@/lib/format";
import type { MovementType } from "@/lib/movements";

const HEAD = "px-1.5 py-2 text-right font-medium";
const CELL = "num px-1.5 py-2 text-right";

/** Tabla de un grupo. Un ajuste de puntos se marca con ◆ y su motivo va a la vista debajo de la tabla (no solo en `title`). Las cifras con la clase `num`; el cero sale liso.
 * `badges` es el movimiento más grave de cada club (por `club_key`), que se muestra como insignia junto al nombre, con su leyenda visible bajo la tabla. */
export default function GroupTable({ liga, season, group, badges }: { liga: Liga; season: number; group: TableGroup; badges?: Record<string, MovementType> }) {
  const adjusted = group.table.filter((row) => row.adj_pts !== null || row.adj_note);
  const withBadge = group.table.some((row) => badges?.[row.club.key] !== undefined);
  return (
    <>
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-sm">
          <caption className="sr-only">Tabla de {group.name}</caption>
          <thead>
            <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
              <th scope="col" className="w-8 py-2 pl-3 pr-1 text-right font-medium">
                #
              </th>
              <th scope="col" className="px-2 py-2 text-left font-medium">
                Club
              </th>
              <th scope="col" className={HEAD} title="Partidos jugados">
                PJ
              </th>
              <th scope="col" className={HEAD} title="Partidos ganados">
                PG
              </th>
              <th scope="col" className={HEAD} title="Partidos empatados">
                PE
              </th>
              <th scope="col" className={HEAD} title="Partidos perdidos">
                PP
              </th>
              <th scope="col" className={`${HEAD} hidden sm:table-cell`} title="Goles a favor">
                GF
              </th>
              <th scope="col" className={`${HEAD} hidden sm:table-cell`} title="Goles en contra">
                GC
              </th>
              <th scope="col" className={HEAD} title="Diferencia de gol">
                DG
              </th>
              <th scope="col" className="py-2 pl-1.5 pr-3 text-right font-medium" title="Puntos">
                PTS
              </th>
            </tr>
          </thead>
          <tbody>
            {group.table.map((row) => (
              <tr key={row.club.key} className="border-b border-line last:border-0">
                <td className="num py-2 pl-3 pr-1 text-right text-muted">{row.pos}</td>
                <td className="px-2 py-2">
                  <div className="flex items-center gap-2">
                    <ClubLink liga={liga} season={season} club={row.club} />
                    {badges?.[row.club.key] ? <MovementBadge tipo={badges[row.club.key]} /> : null}
                  </div>
                </td>
                <td className={CELL}>{row.pj}</td>
                <td className={CELL}>{row.pg}</td>
                <td className={CELL}>{row.pe}</td>
                <td className={CELL}>{row.pp}</td>
                <td className={`${CELL} hidden sm:table-cell`}>{row.gf}</td>
                <td className={`${CELL} hidden sm:table-cell`}>{row.gc}</td>
                <td className={CELL}>{signedNumber(row.dg, 0)}</td>
                <td className="num py-2 pl-1.5 pr-3 text-right font-semibold">
                  {row.pts}
                  {row.adj_pts !== null || row.adj_note ? (
                    <span title={row.adj_note ?? "Ajuste de puntos"} aria-label={`ajuste de puntos: ${row.adj_note ?? ""}`} className="ml-0.5 text-[color:var(--warn)]">
                      ◆
                    </span>
                  ) : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {adjusted.length > 0 ? (
        <ul className="border-t border-line px-3 py-2 text-xs text-muted">
          {adjusted.map((row) => (
            <li key={row.club.key}>
              <span aria-hidden className="text-[color:var(--warn)]">
                ◆
              </span>{" "}
              {row.adj_note ?? "Ajuste de puntos"}
              {row.adj_pts !== null ? (
                <>
                  {" ("}
                  <span className="num">{signedNumber(row.adj_pts, 0)}</span>
                  {" pts)"}
                </>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}
      {withBadge ? <MovementLegend className="border-t border-line px-3 py-2" /> : null}
    </>
  );
}
