import Link from "next/link";
import AdminFootnote from "@/components/AdminFootnote";
import AdminMark from "@/components/AdminMark";
import CalendarStatus from "@/components/CalendarStatus";
import ClubLink from "@/components/competitions/ClubLink";
import PensMark from "@/components/competitions/PensMark";
import { labelWithAdmin } from "@/lib/adminResult";
import type { CompClubMatch, Liga } from "@/lib/competitionTypes";
import { clubPens, labelWithPens, matchHref, NO_DATA } from "@/lib/competitions";
import { formatDate } from "@/lib/format";
import { isUnusual, noteForMatch, type MovementsData } from "@/lib/movements";

/** Fondos suaves para que el texto de color llegue a 4,5:1 en los dos temas (con 15 % el verde del claro daba 4,36 y el rojo del oscuro 4,16). */
const CHIP = { G: "bg-win/10 text-win", E: "bg-draw/15 text-muted", P: "bg-loss/5 text-loss" } as const;
const WORD = { G: "Ganó", E: "Empató", P: "Perdió" } as const;

/** Partido a partido del club en la temporada: resultado escrito (G, E, P), condición, rival y marcador con enlace a la ficha.
 * Al final de la fila, el estado de un partido aplazado, anulado o de oficio y, si un movimiento de clubes lo explica, su motivo.
 * Un partido cuyo resultado cambió en mesa muestra el que se jugó con un «*», y debajo de la lista va el pie que lo explica. */
export default function ClubMatches({ liga, season, matches, phaseNames, movements }: { liga: Liga; season: number; matches: CompClubMatch[]; phaseNames: Record<string, string>; movements?: MovementsData | null }) {
  return (
    <>
      <ul className="divide-y divide-line rounded-lg border border-line bg-surface">
        {matches.map((match) => {
          const pens = clubPens(match); // el club primero: «(3–1 pen.)» es que ganó la tanda
          return (
            <li key={match.slug} className="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2 text-sm">
              <span className="num w-24 shrink-0 text-xs text-muted">{formatDate(match.date)}</span>
              <span className="w-28 shrink-0 text-xs text-muted">{phaseNames[match.phase] ?? match.phase}</span>
              <span
                title={match.result ? WORD[match.result] : "Sin resultado"}
                aria-label={match.result ? WORD[match.result] : "Sin resultado"}
                className={`w-6 shrink-0 rounded text-center text-xs font-semibold ${match.result ? CHIP[match.result] : "text-muted"}`}
              >
                {match.result ?? "—"}
              </span>
              <span className="w-14 shrink-0 text-xs text-muted">{match.condition === "local" ? "Local" : "Visita"}</span>
              <ClubLink liga={liga} season={season} club={match.rival} className="flex-1 basis-40" />
              <Link
                href={matchHref(liga, season, match.slug)}
                aria-label={labelWithAdmin(labelWithPens("Ver el partido", pens?.club, pens?.rival), match.result_override)}
                className="num shrink-0 rounded border border-line-strong px-2 py-0.5 text-center font-semibold hover:bg-wash"
              >
                {match.gf === null || match.gc === null ? NO_DATA : `${match.gf} – ${match.gc}`}
                <AdminMark override={match.result_override} side={match.condition === "local" ? "home" : "away"} />
                <PensMark home={pens?.club} away={pens?.rival} />
              </Link>
              <CalendarStatus status={match.calendar_status} note={noteForMatch(movements ?? null, match.slug)} />
              {/* un aplazado o un anulado ya lo dice CalendarStatus: no necesita además «sin hoja» */}
              {!match.walkover && !isUnusual(match.calendar_status) && !match.has_sheet ? <span className="text-xs text-muted">sin hoja</span> : null}
            </li>
          );
        })}
      </ul>
      <AdminFootnote rows={matches} />
    </>
  );
}
