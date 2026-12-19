import type { Metadata } from "next";
import Link from "next/link";
import LinesRanking from "@/components/LinesRanking";
import LinesSummary from "@/components/LinesSummary";
import Pills from "@/components/Pills";
import { getJson } from "@/lib/api";
import {
  comboRows,
  DEFAULT_MINIMUM,
  emptyText,
  LINE_KEYS,
  LINE_LABEL,
  LINE_TITLE,
  linesParams,
  METRIC_LABEL,
  MIN_CHOICES,
  parseLinesView,
  type RawSearch,
  scopeLabel,
} from "@/lib/lines";
import type { LinesData } from "@/lib/linesTypes";
import { href } from "@/lib/query";
import type { SeasonInfo } from "@/lib/types";

export const metadata: Metadata = { title: "Mejores líneas" };

const BASE = "/lineas";
const LIMIT = 20;
/** Pastillas de al menos 44 px de alto sin tocar el componente compartido. */
const TALL_PILLS = "[&_a]:inline-flex [&_a]:min-h-[44px] [&_a]:items-center";

export default async function LineasPage({ searchParams }: { searchParams: RawSearch }) {
  const { seasons: seasonInfo } = await getJson<{ seasons: SeasonInfo[] }>("/v1/seasons");
  const seasons = seasonInfo.map((item) => item.season);
  const view = parseLinesView(searchParams, seasons);
  const data = await getJson<LinesData>(`/v1/lines?line=${view.line}&season=${view.season}&limit=${LIMIT}${view.min ? `&min_matches=${view.min}` : ""}`);

  const rows = comboRows(data.rows, view.line);
  const scope = scopeLabel(view.season, seasons);
  const lineMinimum = data.minimums?.[view.line] ?? DEFAULT_MINIMUM[view.line];
  const minimum = Math.max(lineMinimum, view.min ?? 0);
  const order = data.lower_is_better ? "menos es mejor" : "más es mejor";
  const mins = (line: keyof typeof DEFAULT_MINIMUM) => data.minimums?.[line] ?? DEFAULT_MINIMUM[line];

  return (
    <div>
      <header className="mb-5">
        <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">{LINE_TITLE[view.line]}</h1>
        <p className="mt-1 text-sm text-muted">
          {scope} · por {METRIC_LABEL[view.line]} del equipo ({order}) · mínimo {minimum} partidos juntos como titulares
        </p>
      </header>

      <div className="mb-6 space-y-3">
        <div>
          <p className="mb-1 text-xs uppercase tracking-wide text-muted">Línea</p>
          <div className={TALL_PILLS}>
            <Pills label="Línea" items={LINE_KEYS.map((line) => ({ label: LINE_LABEL[line], href: href(BASE, linesParams({ ...view, line })), active: line === view.line }))} />
          </div>
        </div>
        <div>
          <p className="mb-1 text-xs uppercase tracking-wide text-muted">Alcance</p>
          <div className={TALL_PILLS}>
            <Pills
              label="Alcance"
              items={[0, ...seasons].map((season) => ({ label: scopeLabel(season, seasons), href: href(BASE, linesParams({ ...view, season })), active: season === view.season }))}
            />
          </div>
        </div>
        <div>
          <p className="mb-1 text-xs uppercase tracking-wide text-muted">Mínimo de partidos juntos</p>
          <div className={TALL_PILLS}>
            <Pills
              label="Mínimo de partidos juntos"
              items={[null, ...MIN_CHOICES].map((min) => ({ label: min === null ? `${lineMinimum} o más` : `${min} o más`, href: href(BASE, linesParams({ ...view, min })), active: min === view.min }))}
            />
          </div>
        </div>
      </div>

      <LinesSummary summary={data.summary ?? null} line={view.line} minimum={lineMinimum} />

      {rows.length > 0 ? (
        <LinesRanking rows={rows} season={view.season} />
      ) : (
        <div className="rounded-lg border border-dashed border-line p-6 text-muted">
          <p>{emptyText(minimum, scope, view.line)}</p>
          {view.season !== 0 ? (
            <p className="mt-2">
              <Link href={href(BASE, linesParams({ ...view, season: 0 }))} scroll={false} className="inline-flex min-h-[44px] items-center underline">
                Ver la carrera {scopeLabel(0, seasons).replace("Carrera ", "")}
              </Link>
            </p>
          ) : null}
        </div>
      )}
    </div>
  );
}
