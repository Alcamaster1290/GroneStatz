import Link from "next/link";
import AdminFootnote from "@/components/AdminFootnote";
import AdminMark from "@/components/AdminMark";
import CalendarStatus from "@/components/CalendarStatus";
import ClubLink from "@/components/competitions/ClubLink";
import PensMark from "@/components/competitions/PensMark";
import { labelWithAdmin } from "@/lib/adminResult";
import type { CompMatchRow, Liga } from "@/lib/competitionTypes";
import { labelWithPens, matchHref, NO_DATA } from "@/lib/competitions";
import { formatDate } from "@/lib/format";
import { isUnusual, noteForMatch, type MovementsData } from "@/lib/movements";

/** Lista de partidos apta para móvil: fecha y fase arriba (en estrecho), local, marcador (enlace a la ficha) y visita. Solo fecha, sin hora.
 * Al final de la fila, el estado de un partido aplazado, anulado o de oficio y, si un movimiento de clubes lo explica, su motivo.
 * Un partido cuyo resultado cambió en mesa muestra el que se jugó con un «*», y debajo de la lista va el pie que lo explica. */
export default function CompetitionMatchList({ liga, season, rows, phaseNames, groupNames, movements }: { liga: Liga; season: number; rows: CompMatchRow[]; phaseNames: Record<string, string>; groupNames: Record<string, string>; movements?: MovementsData | null }) {
  return (
    <>
      <ul className="divide-y divide-line rounded-lg border border-line bg-surface">
        {rows.map((row) => {
          const score = row.home_score === null || row.away_score === null ? NO_DATA : `${row.home_score} – ${row.away_score}`;
          const unusual = isUnusual(row.calendar_status); // ya lo dice CalendarStatus: un aplazado o un anulado sin hoja no necesita además «sin hoja»
          return (
            <li key={row.slug} className="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2 text-sm">
              <div className="w-full shrink-0 text-xs text-muted sm:w-52">
                <span className="num">{formatDate(row.date)}</span>
                <span className="block">
                  {phaseNames[row.phase] ?? row.phase}
                  {row.group ? ` · ${groupNames[`${row.phase}/${row.group}`] ?? row.group}` : ""}
                </span>
              </div>
              <ClubLink liga={liga} season={season} club={row.home} className="flex-1 basis-36 sm:justify-end sm:text-right" />
              <Link
                href={matchHref(liga, season, row.slug)}
                aria-label={labelWithAdmin(labelWithPens(`Ver el partido ${row.home?.name ?? ""} contra ${row.away?.name ?? ""}`, row.home_pens, row.away_pens), row.result_override)}
                className="num shrink-0 rounded border border-line-strong px-2 py-0.5 text-center font-semibold hover:bg-wash"
              >
                {score}
                <AdminMark override={row.result_override} />
                <PensMark home={row.home_pens} away={row.away_pens} />
              </Link>
              <ClubLink liga={liga} season={season} club={row.away} className="flex-1 basis-36" />
              <CalendarStatus status={row.calendar_status} note={noteForMatch(movements ?? null, row.slug)} />
              {!row.walkover && !unusual && !row.has_sheet ? <span className="text-xs text-muted">sin hoja</span> : null}
            </li>
          );
        })}
      </ul>
      <AdminFootnote rows={rows} />
    </>
  );
}
