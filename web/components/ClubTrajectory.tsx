import MovementBadge from "@/components/MovementBadge";
import { calendarMatchesLabel, trajectoryRows, TYPE_LABELS, type ClubTrajectory as Trajectory, type TrajectoryMove } from "@/lib/movements";

const LIGA_NAMES: Record<string, string> = { "liga-1": "Liga 1", "liga-2": "Liga 2", "liga-3": "Liga 3", fuera: "fuera de las ligas" };
const ligaName = (liga: string) => LIGA_NAMES[liga] ?? liga;
const ABSENCE = { no_jugo: "no jugó", sin_partidos: "sin partidos en los datos" } as const;

/** Lo que le pasó al club en un año, con el cambio de liga entre paréntesis. */
function moveText(move: TrajectoryMove) {
  return `${move.motivo} (${ligaName(move.desde_liga)} → ${ligaName(move.hacia_liga)})`;
}

/**
 * Los años del club por liga y, bajo cada uno, lo que le pasó (ascenso, descenso, retiro…). Un movimiento de un año que el club no jugó o que no tiene partidos en los datos
 * es una fila propia («2026 · Liga 3 · ✖ Descalificación…, no jugó»), para que no se pierda. Sin trayectoria no ocupa lugar.
 */
export default function ClubTrajectory({ data }: { data: Trajectory | null }) {
  const rows = trajectoryRows(data);
  if (rows.length === 0) return null;
  return (
    <section aria-labelledby="trayectoria" className="mb-5 rounded-lg border border-line bg-surface p-3">
      <h2 id="trayectoria" className="text-base font-semibold">Trayectoria</h2>
      <ol className="mt-2 space-y-1 text-sm">
        {rows.map((row, index) =>
          row.kind === "season" ? (
            <li key={`${row.kind}-${row.liga}-${row.season}-${index}`}>
              <span className="num font-medium">{row.season}</span> · {ligaName(row.liga)} <span className="text-xs text-muted">({calendarMatchesLabel(row.n_matches)})</span>
              {row.moves.map((move, at) => (
                <span key={`${move.tipo}-${at}`} className="block pl-4 text-xs text-muted"><MovementBadge tipo={move.tipo} /> {moveText(move)}</span>
              ))}
            </li>
          ) : (
            <li key={`${row.kind}-${row.liga}-${row.season}-${index}`}>
              <span className="num font-medium">{row.season}</span> · {ligaName(row.liga)} · <MovementBadge tipo={row.move.tipo} /> {TYPE_LABELS[row.move.tipo]}: {moveText(row.move)}, <span className="text-muted">{ABSENCE[row.absence]}</span>
            </li>
          ),
        )}
      </ol>
    </section>
  );
}
