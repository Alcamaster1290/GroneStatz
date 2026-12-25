import { cellDetail, colorOutline, cellText, DEFAULT_DUEL_COLORS, type DuelColors, duelShare, duelWinner } from "@/lib/matchView";
import type { MatchStatMetric } from "@/lib/types";

function Side({ metric, side, wins }: { metric: MatchStatMetric; side: "home" | "away"; wins: boolean }) {
  const cell = metric[side];
  return (
    <div className={side === "home" ? "text-right" : "text-left"}>
      <span className={`num block text-base ${wins ? "font-semibold text-ink" : "font-medium text-muted"}`}>{cellText(cell, metric)}</span>
      <span className="num block min-h-4 text-xs text-muted">{cellDetail(cell)}</span>
    </div>
  );
}

function Row({ metric, colors }: { metric: MatchStatMetric; colors: DuelColors }) {
  const share = duelShare(metric);
  const best = duelWinner(metric);
  const label = `${metric.label}: ${cellText(metric.home, metric)} contra ${cellText(metric.away, metric)}`;
  return (
    <li className="py-2">
      <div className="grid grid-cols-[4.25rem_1fr_4.25rem] items-center gap-x-3 sm:grid-cols-[6rem_1fr_6rem]">
        <Side metric={metric} side="home" wins={best === "home"} />
        <div className="min-w-0">
          <p className="break-words text-center text-sm leading-snug">
            {metric.label}
            {metric.lower_is_better ? <span className="text-xs text-muted"> · menos es mejor</span> : null}
          </p>
          <span role="img" aria-label={label} className="mt-1 flex h-2.5 overflow-hidden rounded-full bg-line">
            {share !== null ? (
              <>
                <span style={{ width: `${share * 100}%`, background: colors.home, boxShadow: `inset 0 0 0 1px ${colorOutline(colors.home)}`, opacity: best === "away" ? 0.55 : 1 }} />
                <span style={{ width: `${(1 - share) * 100}%`, background: colors.away, boxShadow: `inset 0 0 0 1px ${colorOutline(colors.away)}`, opacity: best === "home" ? 0.55 : 1 }} />
              </>
            ) : null}
          </span>
        </div>
        <Side metric={metric} side="away" wins={best === "away"} />
      </div>
    </li>
  );
}

/** Las estadísticas de un partido con barras de dos lados como en una transmisión: el local a la izquierda y la visita a la derecha, cada uno con el color de su club. */
export default function MatchStats({ metrics, label, colors = DEFAULT_DUEL_COLORS }: { metrics: MatchStatMetric[]; label: string; colors?: DuelColors }) {
  return (
    <ul aria-label={label} className="divide-y divide-line">
      {metrics.map((metric) => (
        <Row key={metric.key} metric={metric} colors={colors} />
      ))}
    </ul>
  );
}
