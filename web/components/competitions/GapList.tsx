import type { CompGap } from "@/lib/competitionTypes";
import { gapCategoryLabel, gapKindLabel, NO_DATA, scrub } from "@/lib/competitions";

/** Huecos conocidos de un partido, con su motivo y su fuente. */
export default function GapList({ gaps }: { gaps: CompGap[] }) {
  if (gaps.length === 0) return null;
  return (
    <section aria-label="Huecos conocidos" className="mt-6">
      <h2 className="mb-2 text-lg font-semibold">Huecos en los datos</h2>
      <ul className="space-y-2">
        {gaps.map((gap, index) => (
          <li key={index} className="rounded-lg border border-line bg-surface px-4 py-3 text-sm">
            <p>
              <span className="mr-2 rounded bg-bg px-1.5 py-0.5 text-xs font-semibold uppercase tracking-wide text-muted">{gapKindLabel(gap.kind)}</span>
              <span className="font-medium">{gapCategoryLabel(gap.category)}</span>
              {gap.scope ? <span className="text-muted"> · {scrub(gap.scope)}</span> : null}
            </p>
            <p className="mt-1 text-muted">{gap.reason ? scrub(gap.reason) : NO_DATA}</p>
            {gap.source ? <p className="mt-1 text-xs text-muted">Fuente: {scrub(gap.source)}</p> : null}
          </li>
        ))}
      </ul>
    </section>
  );
}
