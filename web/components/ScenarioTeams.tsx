import Link from "next/link";
import Crest from "@/components/Crest";
import { number, pct, slug } from "@/lib/format";
import { deltaPoints, deltaText } from "@/lib/simulator";
import type { SimulatorData } from "@/lib/types";

/** Cuánto cambia la probabilidad frente a la base; el color acompaña a la flecha y al signo, nunca los reemplaza. */
function Delta({ probability, base }: { probability: number; base: number }) {
  const delta = deltaPoints(probability, base);
  const text = deltaText(delta);
  const tone = text === "sin cambio" ? "text-muted" : delta > 0 ? "text-win" : "text-loss";
  return <span className={`num whitespace-nowrap text-xs ${tone}`}>{text}</span>;
}

/**
 * Las probabilidades de cada equipo tras el escenario: campeón (con el cambio frente a la base cuando hay hipótesis), podio y puntos finales esperados con el rango del 80 % central.
 * En un torneo terminado, la última columna es la tabla real.
 */
export default function ScenarioTeams({ data }: { data: SimulatorData }) {
  const changed = data.fixed > 0;
  return (
    <div className="overflow-x-auto rounded-lg border border-line bg-surface">
      <table className="w-full min-w-[760px] border-collapse text-sm">
        <caption className="sr-only">
          Probabilidades de campeonar el {data.tournament} {data.season} de cada equipo
        </caption>
        <thead>
          <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-muted">
            <th scope="col" className="px-3 py-2">
              Equipo
            </th>
            <th scope="col" className="px-2 py-2 text-right" title="Partidos jugados en esa fecha">
              PJ
            </th>
            <th scope="col" className="px-2 py-2 text-right" title="Puntos en esa fecha">
              PTS
            </th>
            <th scope="col" className="px-2 py-2 text-right" title="Fuerza del equipo según el Elo en esa fecha">
              Elo
            </th>
            <th scope="col" className="min-w-[11rem] px-3 py-2">
              Campeón
              {changed ? <span className="ml-1 normal-case tracking-normal">· cambio frente a la base</span> : null}
            </th>
            <th scope="col" className="px-2 py-2 text-right" title="Probabilidad de terminar entre los tres primeros">
              Podio
            </th>
            <th scope="col" className="px-2 py-2 text-right" title="Puntos finales esperados y, entre paréntesis, el 80 % central de las simulaciones">
              Puntos finales
            </th>
            {data.complete ? (
              <th scope="col" className="px-3 py-2 text-right" title="La tabla real del torneo">
                Final real
              </th>
            ) : null}
          </tr>
        </thead>
        <tbody>
          {data.teams.map((row) => (
            <tr key={row.team?.team_id} className="border-b border-line last:border-0">
              <td className="px-3 py-2">
                {row.team ? (
                  <Link href={`/equipos/${slug(row.team.team_id, row.team.name)}?season=${data.season}&torneo=${data.tournament}`} className="flex items-center gap-2 hover:underline">
                    <Crest team={row.team} size={22} />
                    <span className="truncate">{row.team.name}</span>
                  </Link>
                ) : (
                  "—"
                )}
              </td>
              <td className="num px-2 py-2 text-right">{row.played}</td>
              <td className="num px-2 py-2 text-right font-semibold">{row.points}</td>
              <td className="num px-2 py-2 text-right text-muted">{Math.round(row.rating)}</td>
              <td className="px-3 py-2">
                <div className="flex items-center gap-2">
                  <span role="img" aria-label={`Probabilidad de campeonar ${pct(row.p_title)}`} className="block h-2 w-24 shrink-0 overflow-hidden rounded-full bg-line">
                    <span className="block h-full rounded-full" style={{ width: `${Math.max(row.p_title * 100, row.p_title > 0 ? 2 : 0)}%`, background: "var(--accent)" }} />
                  </span>
                  <span className="num w-16 shrink-0 whitespace-nowrap text-right font-semibold">{pct(row.p_title)}</span>
                  {changed ? <Delta probability={row.p_title} base={row.p_title_base} /> : null}
                </div>
              </td>
              <td className="num px-2 py-2 text-right">{pct(row.p_podium, 0)}</td>
              <td className="num px-2 py-2 text-right">
                {number(row.points_expected, 1)}
                <span className="text-muted">
                  {" "}
                  ({number(row.points_low, 0)}–{number(row.points_high, 0)})
                </span>
              </td>
              {data.complete ? (
                <td className="num px-3 py-2 text-right">
                  {row.final ? `${row.final.pos}.º · ${row.final.pts} pts` : "—"}
                  {row.sanction ? (
                    <span className="ml-1 text-xs text-muted" title="Sanción oficial de puntos, ya incluida en la tabla real y en los puntos finales">
                      ({row.sanction > 0 ? "+" : "−"}
                      {Math.abs(row.sanction)} sanción)
                    </span>
                  ) : null}
                </td>
              ) : null}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
