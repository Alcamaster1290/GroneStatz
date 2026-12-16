import MovementBadge from "@/components/MovementBadge";
import type { ClubTrajectory as Trajectory } from "@/lib/movements";

const LIGA_NAMES: Record<string, string> = { "liga-1": "Liga 1", "liga-2": "Liga 2", "liga-3": "Liga 3", fuera: "fuera de las ligas" };
const ligaName = (liga: string) => LIGA_NAMES[liga] ?? liga;

/** Los años del club por liga y, bajo cada uno, lo que le pasó (ascenso, descenso, retiro…); sin trayectoria no ocupa lugar. */
export default function ClubTrajectory({ data }: { data: Trajectory | null }) {
  if (data === null || data.seasons.length === 0) return null;
  return (
    <section aria-labelledby="trayectoria" className="mb-5 rounded-lg border border-line bg-surface p-3">
      <h2 id="trayectoria" className="text-base font-semibold">Trayectoria</h2>
      <ol className="mt-2 space-y-1 text-sm">
        {data.seasons.map((row) => (
          <li key={`${row.liga}-${row.season}`}>
            <span className="num font-medium">{row.season}</span> · {ligaName(row.liga)} <span className="text-xs text-muted">({row.n_matches} {row.n_matches === 1 ? "partido" : "partidos"})</span>
            {data.movements.filter((move) => move.liga === row.liga && move.season === row.season).map((move, index) => (
              <span key={`${move.tipo}-${index}`} className="block pl-4 text-xs text-muted"><MovementBadge tipo={move.tipo} /> {move.motivo} ({ligaName(move.desde_liga)} → {ligaName(move.hacia_liga)})</span>
            ))}
          </li>
        ))}
      </ol>
    </section>
  );
}
