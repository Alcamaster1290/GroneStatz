import type { CompSquadRow } from "@/lib/competitionTypes";
import { minutesLabel, NO_DATA, RATING_SCALE, ratingLabel } from "@/lib/competitions";
import { number } from "@/lib/format";

const TH = "px-1.5 py-2 text-right font-medium";
const TD = "num px-1.5 py-1.5 text-right";

/** Plantel: solo quien jugó. Los goles no incluyen autogoles; cada media de nota lleva su n (hay partidos sin nota) y los minutos son una estimación. */
export default function SquadTable({ squad }: { squad: CompSquadRow[] }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-line bg-surface">
      <table className="w-full border-collapse text-sm">
        <caption className="sr-only">Plantel con quien jugó en la temporada</caption>
        <thead>
          <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
            <th scope="col" className="px-3 py-2 text-left font-medium">
              Jugador
            </th>
            <th scope="col" className={TH} title="Partidos jugados">
              PJ
            </th>
            <th scope="col" className={`${TH} hidden sm:table-cell`} title="Partidos como titular">
              Tit.
            </th>
            <th scope="col" className={TH} title="Minutos estimados">
              min (est.)
            </th>
            <th scope="col" className={TH} title="Goles, sin autogoles">
              Goles
            </th>
            <th scope="col" className={`${TH} hidden sm:table-cell`} title="Autogoles">
              AG
            </th>
            <th scope="col" className={TH} title="Tarjetas amarillas">
              TA
            </th>
            <th scope="col" className={TH} title="Tarjetas rojas">
              TR
            </th>
            <th scope="col" className={`${TH} pr-3`} title={`${RATING_SCALE}: media y número de partidos con nota`}>
              Nota (n)
            </th>
          </tr>
        </thead>
        <tbody>
          {squad.map((row) => (
            <tr key={row.player_key} className="border-b border-line last:border-0">
              <td className="px-3 py-1.5 font-medium">{row.player}</td>
              <td className={TD}>{row.matches}</td>
              <td className={`${TD} hidden sm:table-cell`}>{row.starts}</td>
              <td className={TD}>{minutesLabel(row.minutes)}</td>
              <td className={TD}>{row.goals}</td>
              <td className={`${TD} hidden sm:table-cell`}>{row.own_goals}</td>
              <td className={TD}>{row.yellow}</td>
              <td className={TD}>{row.red}</td>
              <td className={`${TD} pr-3`}>
                {row.rating_avg === null ? (
                  <span className="text-xs text-muted">{NO_DATA}</span>
                ) : (
                  <>
                    {ratingLabel(row.rating_avg)} <span className="text-xs text-muted">({number(row.rating_n)})</span>
                  </>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
