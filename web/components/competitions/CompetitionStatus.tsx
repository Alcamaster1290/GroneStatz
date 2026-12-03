import Link from "next/link";
import type { CompStatus } from "@/lib/competitionTypes";
import { gapCategoryLabel, gapKindLabel, LIGA_LABEL, matchHref, NO_DATA, scrub } from "@/lib/competitions";
import { number } from "@/lib/format";

const TH = "px-2 py-2 text-right font-medium";

/** Sección «Liga 2 y Liga 3» de /estado: release, cobertura por temporada, huecos por motivo y, en un borrador, los avisos del constructor. */
export default function CompetitionStatus({ status }: { status: CompStatus }) {
  return (
    <section className="mt-10" aria-labelledby="estado-competiciones">
      <h2 id="estado-competiciones" className="mb-1 text-lg font-semibold">
        Liga 2 y Liga 3
      </h2>
      <p className="mb-3 text-xs text-muted">
        Release <span className="num">{status.release_id}</span>
        {status.draft ? " (borrador: datos sin verificar)" : ""}. Los datos de estas ligas se publican aparte de los de Liga 1.
      </p>

      <div className="overflow-x-auto rounded-lg border border-line bg-surface">
        <table className="w-full min-w-[720px] border-collapse text-sm">
          <caption className="sr-only">Cobertura de Liga 2 y Liga 3 por temporada</caption>
          <thead>
            <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
              <th scope="col" className="px-3 py-2 text-left font-medium">
                Liga y temporada
              </th>
              <th scope="col" className={TH}>
                Partidos
              </th>
              <th scope="col" className={TH} title="Partidos con alineaciones, goles y tarjetas">
                Con hoja
              </th>
              <th scope="col" className={TH}>
                Esperados
              </th>
              <th scope="col" className={TH}>
                Faltan
              </th>
              <th scope="col" className="px-2 py-2 text-left font-medium">
                Por motivo
              </th>
              <th scope="col" className={`${TH} pr-3`} title="Errores de calidad abiertos">
                Errores
              </th>
            </tr>
          </thead>
          <tbody>
            {status.seasons.map((row) => (
              <tr key={`${row.liga}-${row.season}`} className="border-b border-line last:border-0">
                <th scope="row" className="px-3 py-2 text-left font-medium">
                  {LIGA_LABEL[row.liga]} <span className="num">{row.season}</span>
                </th>
                <td className="num px-2 py-2 text-right">{row.n_matches === null ? NO_DATA : number(row.n_matches)}</td>
                <td className="num px-2 py-2 text-right">{row.n_with_sheet === null ? NO_DATA : number(row.n_with_sheet)}</td>
                <td className="num px-2 py-2 text-right">{row.n_expected === null ? NO_DATA : number(row.n_expected)}</td>
                <td className={`num px-2 py-2 text-right ${row.n_missing ? "font-semibold" : "text-muted"}`}>{row.n_missing}</td>
                <td className="px-2 py-2 text-xs text-muted">
                  {Object.keys(row.missing_by_category).length === 0
                    ? "—"
                    : Object.entries(row.missing_by_category)
                        .map(([category, n]) => `${gapCategoryLabel(category)}: ${n}`)
                        .join(" · ")}
                </td>
                <td className={`num px-2 py-2 pr-3 text-right ${row.open_quality_errors ? "font-semibold text-loss" : "text-muted"}`}>{row.open_quality_errors}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {status.warnings.length > 0 ? (
        <details className="mt-3 rounded-lg border border-line bg-surface px-4 py-3 text-sm">
          <summary className="cursor-pointer font-medium">
            Avisos del constructor (<span className="num">{status.warnings.length}</span>)
          </summary>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-muted">
            {status.warnings.map((warning) => (
              <li key={warning} className="break-words">
                {scrub(warning)}
              </li>
            ))}
          </ul>
        </details>
      ) : null}

      <details className="mt-3 rounded-lg border border-line bg-surface px-4 py-3 text-sm">
        <summary className="cursor-pointer font-medium">
          Huecos conocidos (<span className="num">{status.gaps.length}</span>)
        </summary>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[760px] border-collapse text-sm">
            <caption className="sr-only">Huecos conocidos con su motivo</caption>
            <thead>
              <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-muted">
                <th scope="col" className="py-2 pr-2 font-medium">
                  Temporada
                </th>
                <th scope="col" className="px-2 py-2 font-medium">
                  Tipo
                </th>
                <th scope="col" className="px-2 py-2 font-medium">
                  Motivo
                </th>
                <th scope="col" className="px-2 py-2 font-medium">
                  Partido
                </th>
                <th scope="col" className="px-2 py-2 font-medium">
                  Detalle
                </th>
              </tr>
            </thead>
            <tbody>
              {status.gaps.map((gap, index) => (
                <tr key={index} className="border-b border-line align-top last:border-0">
                  <td className="py-2 pr-2">
                    {LIGA_LABEL[gap.liga]} <span className="num">{gap.season}</span>
                  </td>
                  <td className="px-2 py-2">{gapKindLabel(gap.kind)}</td>
                  <td className="px-2 py-2 font-medium">{gapCategoryLabel(gap.category)}</td>
                  <td className="px-2 py-2">
                    {gap.slug ? (
                      <Link href={matchHref(gap.liga, gap.season, gap.slug)} className="underline hover:text-ink">
                        {gap.home?.name ?? NO_DATA} – {gap.away?.name ?? NO_DATA}
                      </Link>
                    ) : gap.home || gap.away ? (
                      `${gap.home?.name ?? "—"} – ${gap.away?.name ?? "—"}`
                    ) : (
                      "—"
                    )}
                  </td>
                  <td className="px-2 py-2 text-xs text-muted">
                    {gap.reason ? scrub(gap.reason) : NO_DATA}
                    {gap.source ? <span className="block">Fuente: {scrub(gap.source)}</span> : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}
