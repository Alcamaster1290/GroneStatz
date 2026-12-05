import MethodNote from "@/components/MethodNote";
import { barWidth, isFragile, periodText, sortedCoaches } from "@/lib/coaches";
import { number, pct } from "@/lib/format";
import type { TeamCoaches as TeamCoachesData } from "@/lib/types";

/** Las cifras del equipo en la temporada repartidas por entrenador (fase regular). */
export default function TeamCoaches({ data, season }: { data: TeamCoachesData; season: number }) {
  const coaches = sortedCoaches(data.coaches);
  if (coaches.length === 0) {
    return <p className="rounded-lg border border-line bg-surface p-4 text-sm text-muted">Sin datos de entrenador para esta temporada.</p>;
  }
  return (
    <div>
      <div className="overflow-x-auto rounded-lg border border-line bg-surface">
        <table className="w-full min-w-[640px] border-collapse text-sm">
          <caption className="sr-only">{`Cifras de ${data.team.name} en ${season} por entrenador`}</caption>
          <thead>
            <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-muted">
              <th scope="col" className="px-3 py-2">Entrenador</th>
              <th scope="col" className="px-2 py-2">Periodo</th>
              <th scope="col" className="px-2 py-2 text-right">PJ</th>
              <th scope="col" className="px-2 py-2">Pts/PJ</th>
              <th scope="col" className="px-2 py-2 text-right">GF/PJ</th>
              <th scope="col" className="px-2 py-2 text-right">GC/PJ</th>
              <th scope="col" className="px-2 py-2 text-right">xGA/PJ</th>
              <th scope="col" className="px-2 py-2 text-right">Arco en 0</th>
            </tr>
          </thead>
          <tbody>
            {coaches.map((coach) => (
              <tr key={coach.coach_key} className="border-b border-line last:border-0">
                <th scope="row" className="px-3 py-2 text-left font-medium">
                  {coach.name}
                  {isFragile(coach) ? <span className="block text-xs font-normal text-muted">pocos partidos: los promedios son frágiles</span> : null}
                  {coach.final_matches > 0 ? <span className="block text-xs font-normal text-muted">{`+${coach.final_matches} de fase final (fuera de los promedios)`}</span> : null}
                </th>
                <td className="whitespace-nowrap px-2 py-2 text-muted">{periodText(coach)}</td>
                <td className="num px-2 py-2 text-right">{coach.matches}</td>
                <td className="px-2 py-2">
                  <span className="flex items-center gap-2">
                    <span className="num w-9 shrink-0 font-semibold">{number(coach.points_per_match, 2)}</span>
                    <span className="h-2 w-16 shrink-0 overflow-hidden rounded bg-bg" aria-hidden="true">
                      <span className="block h-full bg-accent" style={{ width: `${barWidth(coach.points_per_match)}%` }} />
                    </span>
                  </span>
                </td>
                <td className="num px-2 py-2 text-right">{number(coach.gf_per_match, 2)}</td>
                <td className="num px-2 py-2 text-right">{number(coach.ga_per_match, 2)}</td>
                <td className="num px-2 py-2 text-right">{coach.xga_per_match === null ? "s/d" : number(coach.xga_per_match, 2)}</td>
                <td className="num px-2 py-2 text-right">{pct(coach.clean_sheet_rate, 0)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {data.without_coach > 0 ? (
        <p className="mt-2 text-xs text-muted">{`${data.without_coach} ${data.without_coach === 1 ? "partido sin entrenador cruzado" : "partidos sin entrenador cruzado"} (faltan fichas): no ${data.without_coach === 1 ? "entra" : "entran"} en ninguna fila.`}</p>
      ) : null}
      <MethodNote title="Cómo leer esta tabla">
        <p>Los entrenadores salen de las fichas de los partidos, cruzadas por fecha y equipo; las variantes de ortografía de un mismo nombre se unen con una tabla de alias. Los promedios son de la fase regular.</p>
        <p>Es una asociación, no una causa: un entrenador dirige a un plantel y un calendario distintos de los del anterior.</p>
      </MethodNote>
    </div>
  );
}
