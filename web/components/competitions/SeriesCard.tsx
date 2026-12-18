import Link from "next/link";
import CalendarStatus from "@/components/CalendarStatus";
import ClubLink from "@/components/competitions/ClubLink";
import PensMark from "@/components/competitions/PensMark";
import type { Liga, SeriesGroup } from "@/lib/competitionTypes";
import { aggregateLabel, hasResults, labelWithPens, matchHref, NO_DATA, pendingLabel, todayLima } from "@/lib/competitions";
import { formatDate, formatKickoff } from "@/lib/format";
import { noteForMatch, type MovementsData } from "@/lib/movements";

/** Serie de eliminación: sus partidos con marcador y, debajo, el global. Si el global empata solo pasa quien gana la tanda de penales; sin tanda registrada no se inventa un ganador.
 * Cada partido aplazado, anulado o de oficio lo dice, con el motivo cuando un movimiento de clubes lo explica. */
export default function SeriesCard({ liga, season, group, movements }: { liga: Liga; season: number; group: SeriesGroup; movements?: MovementsData | null }) {
  const today = todayLima();
  return (
    <div className="px-3 py-2">
      <ul className="divide-y divide-line">
        {group.matches.map((match) => (
          <li key={match.slug} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2 text-sm">
            <span className="num w-24 shrink-0 text-xs text-muted">{formatDate(match.date)}</span>
            <ClubLink liga={liga} season={season} club={match.home} className="flex-1 basis-32" />
            <Link href={matchHref(liga, season, match.slug)} className="num shrink-0 rounded border border-line-strong px-2 py-0.5 text-center font-semibold hover:bg-wash" aria-label={labelWithPens("Ver el partido", match.home_pens, match.away_pens)}>
              {match.home_score === null || match.away_score === null ? NO_DATA : `${match.home_score} – ${match.away_score}`}
              <PensMark home={match.home_pens} away={match.away_pens} />
            </Link>
            <ClubLink liga={liga} season={season} club={match.away} className="flex-1 basis-32" />
            <CalendarStatus status={match.calendar_status} note={noteForMatch(movements ?? null, match.slug)} />
          </li>
        ))}
      </ul>
      {(group.pending ?? []).length > 0 ? (
        <ul className="divide-y divide-line border-t border-dashed border-line" aria-label="Partidos programados">
          {(group.pending ?? []).map((leg, index) => (
            <li key={`${leg.kickoff ?? "p"}-${index}`} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2 text-sm">
              <span className="num w-36 shrink-0 text-xs text-muted">
                {formatKickoff(leg.kickoff) ?? "fecha por definir"}
                {leg.status === "inprogress" ? " · en juego" : leg.status === "postponed" ? " · aplazado" : ""}
              </span>
              <ClubLink liga={liga} season={season} club={leg.home} className="flex-1 basis-32" />
              <span className="num shrink-0 rounded border border-dashed border-line-strong px-2 py-0.5 text-center text-muted" title={pendingLabel(leg.kickoff, today) === "sin resultado" ? "Su fecha ya pasó y todavía no hay un resultado cargado" : undefined}>
                {pendingLabel(leg.kickoff, today)}
              </span>
              <ClubLink liga={liga} season={season} club={leg.away} className="flex-1 basis-32" />
            </li>
          ))}
        </ul>
      ) : null}
      {group.matches.length === 0 && (group.pending ?? []).length === 0 ? <p className="py-2 text-sm text-muted">Sin partidos registrados.</p> : null}
      {hasResults(group) ? (
        <p className="num mt-1 border-t border-line pt-2 text-sm font-medium">
          {group.legs !== null && group.legs > 1 ? "Global: " : "Resultado: "}
          {aggregateLabel(group)}
        </p>
      ) : group.matches.length > 0 || (group.pending ?? []).length > 0 ? (
        <p className="mt-1 border-t border-line pt-2 text-sm text-muted">Sin resultados cargados todavía.</p>
      ) : null}
    </div>
  );
}
