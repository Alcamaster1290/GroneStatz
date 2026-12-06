import Link from "next/link";
import ClubLink from "@/components/competitions/ClubLink";
import type { CompMatchRow, Liga } from "@/lib/competitionTypes";
import { matchHref, NO_DATA } from "@/lib/competitions";
import { formatDate } from "@/lib/format";

/** Lista de partidos apta para móvil: fecha y fase arriba (en estrecho), local, marcador (enlace a la ficha) y visita. Solo fecha, sin hora. */
export default function CompetitionMatchList({ liga, season, rows, phaseNames, groupNames }: { liga: Liga; season: number; rows: CompMatchRow[]; phaseNames: Record<string, string>; groupNames: Record<string, string> }) {
  return (
    <ul className="divide-y divide-line rounded-lg border border-line bg-surface">
      {rows.map((row) => {
        const score = row.home_score === null || row.away_score === null ? NO_DATA : `${row.home_score} – ${row.away_score}`;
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
              aria-label={`Ver el partido ${row.home?.name ?? ""} contra ${row.away?.name ?? ""}`}
              className="num shrink-0 rounded border border-line-strong px-2 py-0.5 text-center font-semibold hover:bg-wash"
            >
              {score}
            </Link>
            <ClubLink liga={liga} season={season} club={row.away} className="flex-1 basis-36" />
            {row.walkover || !row.has_sheet ? <span className="text-xs text-muted">{row.walkover ? "de oficio" : "sin hoja"}</span> : null}
          </li>
        );
      })}
    </ul>
  );
}
