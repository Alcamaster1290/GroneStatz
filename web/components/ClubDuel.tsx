import { metricText, sideShare, winner } from "@/lib/compare";
import type { ClubCell, ClubMetric, CompareClubsData } from "@/lib/types";

function Side({ cell, metric, wins, align, matches }: { cell: ClubCell; metric: ClubMetric; wins: boolean; align: "right" | "left"; matches: number }) {
  return (
    <div className={align === "right" ? "text-right" : "text-left"}>
      <span className={`num block text-base ${wins ? "font-semibold text-ink" : "font-medium text-muted"}`}>{metricText(cell.value, metric.unit, metric.digits)}</span>
      <span className="block text-xs text-muted" title={cell.rank !== null ? `Puesto ${cell.rank} de ${cell.n_clubs} clubes (1 es el mejor)` : "Sin dato"}>
        {cell.rank !== null ? `#${cell.rank}` : " "}
        {cell.n > 0 && cell.n < matches ? ` · n=${cell.n}` : ""}
      </span>
    </div>
  );
}

function Row({ metric, matches, differ }: { metric: ClubMetric; matches: CompareClubsData["matches"]; differ: boolean }) {
  const share = sideShare(metric.a.value, metric.b.value);
  const best = winner(metric.a.value, metric.b.value, metric.lower_is_better, metric.unit === "%" ? 1 : metric.digits);
  const text = (cell: ClubCell) => metricText(cell.value, metric.unit, metric.digits);
  const label = `${metric.label}: ${text(metric.a)} contra ${text(metric.b)}`;
  return (
    <li className="py-2">
      <div className="grid grid-cols-[4.25rem_1fr_4.25rem] items-center gap-x-3 sm:grid-cols-[6rem_1fr_6rem]">
        <Side cell={metric.a} metric={metric} wins={best === "a"} align="right" matches={matches.a} />
        <div className="min-w-0">
          <p className="break-words text-center text-sm leading-snug">
            {metric.label}
            {metric.lower_is_better ? <span className="text-xs text-muted"> · menos es mejor</span> : null}
          </p>
          <span role="img" aria-label={label} className="mt-1 flex h-2.5 overflow-hidden rounded-full bg-line">
            {share !== null ? (
              <>
                <span style={{ width: `${share * 100}%`, background: "var(--cmp-1)", opacity: best === "b" ? 0.55 : 1 }} />
                <span style={{ width: `${(1 - share) * 100}%`, background: "var(--cmp-2)", opacity: best === "a" ? 0.55 : 1 }} />
              </>
            ) : null}
          </span>
          {differ ? (
            <p className="num mt-0.5 flex items-center justify-center gap-1.5 text-xs text-muted" title="Promedio de la liga en el contexto de cada club">
              Liga:
              <span aria-hidden className="inline-block h-1.5 w-1.5 shrink-0 rounded-full" style={{ background: "var(--cmp-1)" }} />
              {metricText(metric.a.league, metric.unit, metric.digits)}
              <span aria-hidden className="inline-block h-1.5 w-1.5 shrink-0 rounded-full" style={{ background: "var(--cmp-2)" }} />
              {metricText(metric.b.league, metric.unit, metric.digits)}
            </p>
          ) : (
            <p className="num mt-0.5 text-center text-xs text-muted">Liga: {metricText(metric.league, metric.unit, metric.digits)}</p>
          )}
        </div>
        <Side cell={metric.b} metric={metric} wins={best === "b"} align="left" matches={matches.b} />
      </div>
    </li>
  );
}

/** Las estadísticas de dos clubes frente a frente, con barras de dos lados como en una transmisión. */
export default function ClubDuel({ data }: { data: CompareClubsData }) {
  const differ = data.contexts.a.condition !== data.contexts.b.condition || data.contexts.a.altitude !== data.contexts.b.altitude;
  return (
    <div className="lg:columns-2 lg:gap-x-12">
      {data.groups.map((group) => (
        <section key={group.group} aria-label={group.group} className="mb-6 break-inside-avoid">
          <h3 className="border-b border-line pb-1 text-xs font-semibold uppercase tracking-wide text-muted">{group.group}</h3>
          <ul className="divide-y divide-line">
            {group.metrics.map((metric) => (
              <Row key={metric.key} metric={metric} matches={data.matches} differ={differ} />
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
