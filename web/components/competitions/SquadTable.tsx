import Link from "next/link";
import type { CompSquadRow } from "@/lib/competitionTypes";
import { minutesLabel } from "@/lib/competitions";
import { extremes } from "@/lib/squadHighlights";

const TH = "px-1.5 py-2 text-right font-medium";
const TD = "num px-1.5 py-1.5 text-right";
const BEST = "bg-win/15 font-semibold text-win";
const WORST = "bg-loss/10 font-semibold text-loss";

type Column = { key: string; label: string; title: string; better: "high" | "low"; value: (row: CompSquadRow) => number | null; show: (row: CompSquadRow) => string; wide?: boolean };

const COLUMNS: Column[] = [
  { key: "matches", label: "PJ", title: "Partidos jugados", better: "high", value: (r) => r.matches, show: (r) => String(r.matches) },
  { key: "starts", label: "Tit.", title: "Partidos como titular", better: "high", value: (r) => r.starts, show: (r) => String(r.starts), wide: true },
  { key: "minutes", label: "Minutos jugados", title: "Minutos jugados", better: "high", value: (r) => r.minutes, show: (r) => minutesLabel(r.minutes) },
  { key: "goals", label: "Goles", title: "Goles, sin autogoles", better: "high", value: (r) => r.goals, show: (r) => String(r.goals) },
  { key: "ppm", label: "Pts/PJ", title: "Puntos que sumó el club por partido con él en cancha", better: "high", value: (r) => r.ppm, show: (r) => (r.ppm === null ? "—" : r.ppm.toFixed(2).replace(".", ",")) },
  { key: "own", label: "AG", title: "Autogoles (menos es mejor)", better: "low", value: (r) => r.own_goals, show: (r) => String(r.own_goals), wide: true },
  { key: "yellow", label: "TA", title: "Tarjetas amarillas (menos es mejor)", better: "low", value: (r) => r.yellow, show: (r) => String(r.yellow) },
  { key: "red", label: "TR", title: "Tarjetas rojas (menos es mejor)", better: "low", value: (r) => r.red, show: (r) => String(r.red) },
];

/**
 * Plantel: solo quien jugó. Los goles no incluyen autogoles. En cada columna se marca en verde al mejor del plantel y en rojo al peor (en las tarjetas y los autogoles, el mejor es quien menos tiene);
 * si lo comparten más de dos jugadores no se marca, y sin variación tampoco. El color va con texto oculto para quien no lo ve.
 */
export default function SquadTable({ squad, profileHref }: { squad: CompSquadRow[]; profileHref?: (playerKey: string) => string }) {
  const marks = Object.fromEntries(COLUMNS.map((column) => [column.key, extremes(squad.map(column.value), column.better)]));
  return (
    <div className="overflow-x-auto rounded-lg border border-line bg-surface">
      <table className="w-full border-collapse text-sm">
        <caption className="sr-only">Plantel con quien jugó en la temporada</caption>
        <thead>
          <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
            <th scope="col" className="px-3 py-2 text-left font-medium">
              Jugador
            </th>
            {COLUMNS.map((column) => (
              <th key={column.key} scope="col" className={`${TH} ${column.wide ? "hidden sm:table-cell" : ""}`} title={column.title}>
                {column.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {squad.map((row, index) => (
            <tr key={row.player_key} className="border-b border-line last:border-0">
              <td className="px-3 py-1.5 font-medium">
                {profileHref ? (
                  <Link href={profileHref(row.player_key)} className="underline-offset-2 hover:underline">
                    {row.player}
                  </Link>
                ) : (
                  row.player
                )}
              </td>
              {COLUMNS.map((column) => {
                const best = marks[column.key].best.includes(index);
                const worst = marks[column.key].worst.includes(index);
                return (
                  <td key={column.key} className={`${TD} ${column.wide ? "hidden sm:table-cell" : ""} ${best ? BEST : worst ? WORST : ""}`}>
                    {column.show(row)}
                    {best ? <span className="sr-only"> (el mejor del plantel)</span> : worst ? <span className="sr-only"> (el peor del plantel)</span> : null}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="border-t border-line px-3 py-2 text-xs text-muted">
        <span className="rounded bg-win/15 px-1 font-semibold text-win">Verde</span> el mejor del plantel en la columna, <span className="rounded bg-loss/10 px-1 font-semibold text-loss">rojo</span> el
        peor; en tarjetas y autogoles el mejor es quien menos tiene. No se marca si lo comparten más de dos jugadores.
      </p>
    </div>
  );
}
