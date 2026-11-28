import { number, shownPercentile } from "@/lib/format";
import { ROLE_PLURAL } from "@/lib/labels";
import type { PlayerScouting, ScoutingMetric } from "@/lib/types";

function valueText(metric: ScoutingMetric): string {
  return metric.unit === "%" ? `${number(metric.value, 1)} %` : number(metric.value, 2);
}

function Row({ metric }: { metric: ScoutingMetric }) {
  const percentile = metric.percentile;
  const label = percentile === null ? `${metric.label}: ${valueText(metric)}, sin percentil` : `${metric.label}: ${valueText(metric)}, percentil ${shownPercentile(percentile)}`;
  return (
    <li className="grid grid-cols-[minmax(0,9.5rem)_1fr_auto] items-center gap-x-3 py-1.5 sm:grid-cols-[minmax(0,13rem)_1fr_auto]">
      <span className="min-w-0 text-sm">
        {metric.label}
        <span className="block text-xs text-muted">
          {valueText(metric)}
          {metric.unit === "por 90" ? " por 90" : ""}
          {metric.lower_is_better ? " · menos es mejor" : ""}
        </span>
      </span>
      <span role="img" aria-label={label} className="relative block h-3 rounded-full bg-line">
        {percentile !== null ? (
          <>
            <span className="absolute inset-y-0 left-0 rounded-full bg-accent" style={{ width: `${Math.max(percentile, 1.5)}%`, opacity: 0.4 + 0.6 * (percentile / 100) }} />
            <span aria-hidden className="absolute inset-y-[-2px] left-1/2 w-px bg-muted/60" />
          </>
        ) : null}
      </span>
      <span className="num w-9 text-right text-sm font-semibold">{percentile === null ? "—" : shownPercentile(percentile)}</span>
    </li>
  );
}

/** Cifras por 90 de la posición del jugador y su percentil frente a la misma posición y temporada. Más alto siempre es mejor. */
export default function PercentileBars({ scouting }: { scouting: PlayerScouting }) {
  const role = scouting.role ?? "";
  const pool = scouting.groups.flatMap((group) => group.metrics).find((metric) => metric.pool !== null)?.pool ?? null;
  return (
    <div>
      {scouting.eligible === false ? (
        <p className="mb-3 rounded-md border border-dashed border-line p-3 text-sm text-muted">
          Muestra chica: jugó {number(scouting.minutes)} minutos en {scouting.season} y el percentil pide al menos {number(scouting.min_minutes)}. Se muestran sus cifras sin compararlas.
        </p>
      ) : (
        <p className="mb-3 text-sm text-muted">
          Frente a {pool !== null ? `${number(pool)} ` : ""}
          {ROLE_PLURAL[role] ?? "jugadores"} con al menos {number(scouting.min_minutes)} minutos en {scouting.season}. La barra es el percentil (la raya marca el 50); más alto siempre es mejor, incluso donde menos es mejor (pérdidas, faltas, goles
          recibidos).
        </p>
      )}
      <div className="grid grid-cols-1 gap-x-10 gap-y-4 md:grid-cols-2">
        {scouting.groups.map((group) => (
          <section key={group.group} aria-label={group.group}>
            <h3 className="mb-1 border-b border-line pb-1 text-xs font-semibold uppercase tracking-wide text-muted">{group.group}</h3>
            <ul>
              {group.metrics.map((metric) => (
                <Row key={metric.key} metric={metric} />
              ))}
            </ul>
          </section>
        ))}
      </div>
    </div>
  );
}
