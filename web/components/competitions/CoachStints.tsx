import type { CompCoach } from "@/lib/competitionTypes";
import { formatDate } from "@/lib/format";

const TH = "px-1.5 py-2 text-right font-medium";
const TD = "num px-1.5 py-1.5 text-right";

/** Técnicos del club con sus tramos (un técnico que vuelve tiene dos). Los partidos sin técnico en el origen se cuentan aparte. */
export default function CoachStints({ coaches, unknown }: { coaches: CompCoach[]; unknown: number }) {
  return (
    <div>
      {coaches.length === 0 ? (
        <p className="rounded-lg border border-dashed border-line p-4 text-sm text-muted">Sin dato en origen: no hay técnico registrado en ningún partido.</p>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-line bg-surface">
          <table className="w-full border-collapse text-sm">
            <caption className="sr-only">Técnicos y tramos</caption>
            <thead>
              <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
                <th scope="col" className="px-3 py-2 text-left font-medium">
                  Técnico
                </th>
                <th scope="col" className="px-2 py-2 text-left font-medium">
                  Tramo
                </th>
                <th scope="col" className={TH} title="Partidos">
                  PJ
                </th>
                <th scope="col" className={TH} title="Ganados">
                  G
                </th>
                <th scope="col" className={TH} title="Empatados">
                  E
                </th>
                <th scope="col" className={TH} title="Perdidos">
                  P
                </th>
                <th scope="col" className={TH} title="Puntos">
                  Pts
                </th>
                <th scope="col" className={`${TH} pr-3`} title="Porcentaje de los puntos posibles">
                  % pts
                </th>
              </tr>
            </thead>
            <tbody>
              {coaches.flatMap((coach) =>
                coach.stints.map((stint, index) => (
                  <tr key={`${coach.coach_key}-${stint.stint}`} className="border-b border-line last:border-0">
                    <td className="px-3 py-1.5 font-medium">{index === 0 ? coach.name : <span className="sr-only">{coach.name}</span>}</td>
                    <td className="px-2 py-1.5 text-muted">
                      <span className="num">{formatDate(stint.desde)}</span> a <span className="num">{formatDate(stint.hasta)}</span>
                    </td>
                    <td className={TD}>{stint.partidos}</td>
                    <td className={TD}>{stint.g}</td>
                    <td className={TD}>{stint.e}</td>
                    <td className={TD}>{stint.p}</td>
                    <td className={TD}>{stint.pts}</td>
                    <td className={`${TD} pr-3`}>{stint.pct_pts} %</td>
                  </tr>
                )),
              )}
            </tbody>
          </table>
        </div>
      )}
      {unknown > 0 ? (
        <p className="mt-2 text-xs text-muted">
          <span className="num">{unknown}</span> {unknown === 1 ? "partido jugado no tiene" : "partidos jugados no tienen"} técnico en el origen (Sin dato en origen); no rompen los tramos.
        </p>
      ) : null}
    </div>
  );
}
