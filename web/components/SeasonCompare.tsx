import MethodNote from "@/components/MethodNote";
import { gaSegments, METRIC_ORDER, metricCells, plain, readingOf, shortfall, signed, verdictTone } from "@/lib/seasonCompare";
import type { SeasonCompare as SeasonCompareData, SeasonMetric } from "@/lib/types";

/** «2023», «2023 y 2024», «2023, 2024 y 2025». */
function yearsText(years: number[]): string {
  if (years.length <= 1) return years.join("");
  return `${years.slice(0, -1).join(", ")} y ${years[years.length - 1]}`;
}

const DIRECTION_CLASS: Record<SeasonMetric["direction"] | "descriptiva", string> = {
  peor: "text-loss",
  mejor: "text-win",
  "sin diferencia": "text-muted",
  descriptiva: "text-muted",
};

/** Color de relleno y de tinta de cada parte de la barra (los tokens del comparador, legibles en claro y oscuro). */
const PART_COLOR = ["var(--cmp-1)", "var(--cmp-2)", "var(--cmp-3)"];
const PART_INK = ["var(--cmp-1-ink)", "var(--cmp-2-ink)", "var(--cmp-3-ink)"];

function MetricsTable({ data, matchesTarget, matchesReference }: { data: SeasonCompareData; matchesTarget: number; matchesReference: number }) {
  const rows = METRIC_ORDER.map((name) => data.metrics[name]).filter((metric): metric is SeasonMetric => Boolean(metric));
  return (
    <div className="min-w-0">
      <h3 className="mb-1 text-sm font-semibold">Objetivo contra referencia</h3>
      <p className="mb-2 text-xs text-muted">Promedios por partido. La diferencia es objetivo menos referencia; en goles en contra y xG en contra, menos es mejor.</p>
      <div className="overflow-x-auto rounded-lg border border-line bg-surface">
        <table className="w-full min-w-[720px] border-collapse text-sm">
          <caption className="sr-only">
            {`${data.team.name}: promedios por partido de ${yearsText(data.target)} contra ${yearsText(data.reference)}, con su diferencia, el intervalo del 95 % y su lectura`}
          </caption>
          <thead>
            <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-muted">
              <th scope="col" className="px-3 py-2">Métrica</th>
              <th scope="col" className="px-2 py-2 text-right">Objetivo</th>
              <th scope="col" className="px-2 py-2 text-right">Referencia</th>
              <th scope="col" className="px-2 py-2 text-right">Diferencia</th>
              <th scope="col" className="px-2 py-2 text-right">IC95</th>
              <th scope="col" className="px-3 py-2">Lectura</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((metric) => {
              const cells = metricCells(metric);
              const gap = shortfall(metric, matchesTarget, matchesReference);
              const reading = readingOf(metric);
              const cut = reading.indexOf(": ");
              const sense = metric.diff === null ? null : metric.higher_is_better === null ? "descriptiva" : metric.direction;
              return (
                <tr key={metric.name} className="border-b border-line align-top last:border-0">
                  <th scope="row" className="px-3 py-2 text-left font-medium">
                    {metric.label}
                    {metric.higher_is_better === false ? <span className="block text-xs font-normal text-muted">menos es mejor</span> : null}
                    {gap ? <span className="block text-xs font-normal text-[color:var(--warn)]">Datos incompletos: {gap}</span> : null}
                  </th>
                  <td className="num whitespace-nowrap px-2 py-2 text-right">{cells.target}</td>
                  <td className="num whitespace-nowrap px-2 py-2 text-right">{cells.reference}</td>
                  <td className="num whitespace-nowrap px-2 py-2 text-right font-semibold">{cells.diff}</td>
                  <td className="num whitespace-nowrap px-2 py-2 text-right">{cells.ci}</td>
                  <td className="min-w-[14rem] px-3 py-2 text-xs">
                    {sense && cut > 0 ? (
                      <>
                        <span className={`font-semibold uppercase tracking-wide ${DIRECTION_CLASS[sense]}`}>{reading.slice(0, cut)}</span>
                        <span className="text-muted">{reading.slice(cut)}</span>
                      </>
                    ) : (
                      <span className="text-muted">{reading}</span>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function GaBreakdown({ decomposition }: { decomposition: SeasonCompareData["ga_decomposition"] }) {
  const { split, mixedSigns, parts } = gaSegments(decomposition);
  return (
    <div className="min-w-0">
      <h3 className="mb-1 text-sm font-semibold">De dónde sale la brecha de goles en contra</h3>
      <p className="mb-2 text-xs text-muted">
        Brecha total: <span className="num font-semibold text-ink">{signed(decomposition.gap)}</span> goles en contra por partido (objetivo menos referencia), en tres partes que la suman.
      </p>
      <div className="rounded-lg border border-line bg-surface p-3">
        {split ? (
          <div className="mb-3 flex h-7 w-full overflow-hidden rounded-md border border-line" aria-hidden="true">
            {parts.map((part, i) =>
              part.width > 0 ? (
                <div
                  key={part.key}
                  className="num flex min-w-0 items-center justify-center overflow-hidden whitespace-nowrap text-xs font-semibold"
                  style={{ width: `${part.width}%`, background: PART_COLOR[i], color: PART_INK[i] }}
                >
                  {part.width >= 14 ? part.share : null}
                </div>
              ) : null,
            )}
          </div>
        ) : null}
        <ul className="space-y-1.5 text-sm">
          {parts.map((part, i) => (
            <li key={part.key} className="flex flex-wrap items-baseline gap-x-2">
              {split ? <span className="inline-block h-3 w-3 shrink-0 translate-y-0.5 rounded-sm" style={{ background: PART_COLOR[i] }} aria-hidden="true" /> : null}
              <span className="min-w-0 flex-1">{part.label}</span>
              <span className="num whitespace-nowrap font-semibold">{part.goals}</span>
              {part.share !== null ? <span className="num whitespace-nowrap text-muted">({part.share} de la brecha)</span> : null}
            </li>
          ))}
        </ul>
        {!split ? <p className="mt-2 text-xs text-muted">La brecha es casi cero: no se reparte en porcentajes.</p> : null}
        {mixedSigns ? <p className="mt-2 text-xs text-muted">Alguna parte va en sentido contrario a la brecha (porcentaje negativo): la barra muestra el tamaño de cada parte, no su signo.</p> : null}
      </div>
    </div>
  );
}

function SeasonsTable({ data }: { data: SeasonCompareData }) {
  const rows = [...data.seasons].sort((a, b) => a.season - b.season);
  return (
    <div className="min-w-0">
      <h3 className="mb-1 text-sm font-semibold">Cada temporada frente a su liga</h3>
      <div className="overflow-x-auto rounded-lg border border-line bg-surface">
        <table className="w-full min-w-[560px] border-collapse text-sm">
          <caption className="sr-only">{`${data.team.name}: promedios por partido de cada temporada comparada y su puesto por diferencia de gol en la liga de ese año`}</caption>
          <thead>
            <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-muted">
              <th scope="col" className="px-3 py-2">Temporada</th>
              <th scope="col" className="px-2 py-2">Grupo</th>
              <th scope="col" className="px-2 py-2 text-right">PJ</th>
              <th scope="col" className="px-2 py-2 text-right">Pts/PJ</th>
              <th scope="col" className="px-2 py-2 text-right">DG/PJ</th>
              <th scope="col" className="px-2 py-2 text-right">xGD/PJ</th>
              <th scope="col" className="px-3 py-2 text-right">Puesto de DG en su liga</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.season} className={`border-b border-line last:border-0 ${row.group === "objetivo" ? "bg-wash" : ""}`}>
                <th scope="row" className="num px-3 py-2 text-left font-medium">{row.season}</th>
                <td className={`px-2 py-2 ${row.group === "objetivo" ? "font-semibold" : "text-muted"}`}>{row.group}</td>
                <td className="num whitespace-nowrap px-2 py-2 text-right">
                  {row.matches}
                  {row.partial ? <span className="ml-1 text-xs text-[color:var(--warn)]">parcial</span> : null}
                </td>
                <td className="num px-2 py-2 text-right">{plain(row.points)}</td>
                <td className="num px-2 py-2 text-right">{signed(row.gd)}</td>
                <td className="num px-2 py-2 text-right">{signed(row.xgd)}</td>
                <td className="num whitespace-nowrap px-3 py-2 text-right">{row.rank_gd === null ? "—" : `${row.rank_gd}.º de ${row.pool}`}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/** ¿Jugó peor el equipo en las temporadas objetivo que en las de referencia? Veredicto, métricas con su IC95, de dónde sale la brecha de goles en contra y cada año frente a su liga. */
export default function SeasonCompare({ data }: { data: SeasonCompareData }) {
  const tone = verdictTone(data.verdict, data.verdict_status);
  const matchesTarget = data.seasons.filter((row) => row.group === "objetivo").reduce((sum, row) => sum + row.matches, 0);
  const matchesReference = data.seasons.filter((row) => row.group === "referencia").reduce((sum, row) => sum + row.matches, 0);
  return (
    <div className="space-y-5">
      <div className="rounded-lg border border-line bg-surface px-4 py-3">
        <p className="text-xs uppercase tracking-wide text-muted">
          ¿Jugó peor en {yearsText(data.target)} que en {yearsText(data.reference)}?
        </p>
        <p className="mt-2">
          <span className={tone.className}>{tone.label}</span>
        </p>
        <p className="mt-2 max-w-prose text-sm leading-relaxed">{data.verdict_reason}</p>
        <p className="mt-2 text-xs text-muted">
          Ataque: <span className="font-medium text-ink">{data.components.ataque}</span> · Defensa: <span className="font-medium text-ink">{data.components.defensa}</span>
        </p>
        {data.verdict_status === "frontera" ? (
          <p role="note" className="mt-3 rounded-md border border-dashed border-[color:var(--warn)] bg-wash px-3 py-2 text-sm">
            <span className="font-semibold">En la frontera:</span> con otra semilla el veredicto podría cambiar.
          </p>
        ) : null}
      </div>

      <MetricsTable data={data} matchesTarget={matchesTarget} matchesReference={matchesReference} />
      <GaBreakdown decomposition={data.ga_decomposition} />
      <SeasonsTable data={data} />

      {data.warnings.length ? (
        <details className="text-sm">
          <summary className="inline-block cursor-pointer select-none text-xs font-medium text-muted hover:text-ink">Avisos sobre los datos ({data.warnings.length})</summary>
          <ul className="mt-2 max-w-prose list-disc space-y-1 pl-5 text-xs text-muted">
            {data.warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </details>
      ) : null}

      <MethodNote title="Cómo se decide">
        <p>La diferencia de gol por partido decide: si su intervalo no cruza el cero, ese es el veredicto; si lo cruza, decide la diferencia de xG. Los puntos solos no deciden.</p>
        <p>Los intervalos son del 95 % por bootstrap (remuestreo de partidos); «frontera» quiere decir que el intervalo que decide toca el cero dentro del error del remuestreo.</p>
        <p>Es una asociación entre temporadas, no una causa: no dice por qué cambió el rendimiento.</p>
      </MethodNote>
    </div>
  );
}
