import Crest from "@/components/Crest";
import { number } from "@/lib/format";
import { assumptions, backtestLine, barScale, ordinal, positionRange, rangeText, share, type PreseasonClub, type PreseasonData } from "@/lib/preseason";

const BAR = { width: 4, gap: 1, height: 20 } as const;

/** La probabilidad de cada puesto en barras mínimas (todas con la misma escala); las del tramo central (al menos el 80 %; en los extremos de la tabla, más) van en el color de acento. Para lectores de pantalla, una frase con ese rango. */
function PositionBars({ club, scale }: { club: PreseasonClub; scale: number }) {
  const [from, to] = positionRange(club.positions);
  const width = club.positions.length * (BAR.width + BAR.gap) - BAR.gap;
  return (
    <svg role="img" aria-label={`En al menos 8 de cada 10 simulaciones termina entre el ${ordinal(from)} y el ${ordinal(to)} puesto`} width={width} height={BAR.height} className="shrink-0">
      <rect x={0} y={BAR.height - 1} width={width} height={1} fill="var(--line)" />
      {club.positions.map((p, i) => {
        const height = scale > 0 ? Math.max((p / scale) * BAR.height, p > 0 ? 1 : 0) : 0;
        const inside = i + 1 >= from && i + 1 <= to;
        return <rect key={i} x={i * (BAR.width + BAR.gap)} y={BAR.height - height} width={BAR.width} height={height} fill={inside ? "var(--accent)" : "var(--line-strong)"} />;
      })}
    </svg>
  );
}

function Tag({ children }: { children: string }) {
  return <span className="whitespace-nowrap rounded-full border border-line-strong px-1.5 py-px text-[11px] font-medium leading-4 text-muted">{children}</span>;
}

/** La tabla final simulada del primer torneo de una temporada que aún no empieza, con sus supuestos a la vista y lo que dijo la retroprueba. Sin datos no ocupa lugar. */
export default function PreseasonBlock({ data }: { data: PreseasonData | null }) {
  if (data === null || data.clubs.length === 0) return null;
  const scale = barScale(data.clubs);
  const half = Math.floor(data.clubs.length / 2);
  const honest = backtestLine(data);
  return (
    <section aria-labelledby="simulacion" className="mb-6">
      <h2 id="simulacion" className="text-base font-semibold">
        {data.tournament} {data.season}: tabla simulada
      </h2>
      <p className="mt-1 max-w-3xl text-sm text-muted">
        Cómo podría terminar la tabla del {data.tournament} según los resultados de los años anteriores. Todavía no hay calendario ni reglamento de {data.season}; esto es lo que se supone:
      </p>
      <ul className="mt-2 max-w-3xl list-disc space-y-1 pl-5 text-sm text-muted">
        {assumptions(data).map((text) => (
          <li key={text}>{text}</li>
        ))}
      </ul>

      <div className="mt-3 overflow-x-auto rounded-lg border border-line bg-surface">
        <table className="w-full min-w-[46rem] border-collapse text-sm">
          <caption className="sr-only">
            Tabla simulada del {data.tournament} {data.season}: puntos y puesto esperados, puestos más probables y probabilidad de terminar primero o en la mitad de arriba de cada club
          </caption>
          <thead>
            <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-muted">
              <th scope="col" className="w-8 px-3 py-2 text-right">
                <abbr title="Orden por puesto esperado" className="no-underline">#</abbr>
              </th>
              <th scope="col" className="px-3 py-2">Club</th>
              <th scope="col" className="px-2 py-2 text-right">
                Puntos <span className="normal-case tracking-normal">(80 %)</span>
              </th>
              <th scope="col" className="px-2 py-2 text-right">Puesto esperado</th>
              <th scope="col" className="px-3 py-2">Puestos más probables</th>
              <th scope="col" className="px-2 py-2 text-right">
                Primero<sup aria-hidden>*</sup>
              </th>
              <th scope="col" className="px-3 py-2 text-right">
                1.º a {ordinal(half)}
              </th>
            </tr>
          </thead>
          <tbody>
            {data.clubs.map((club, index) => (
              <tr key={club.club_id} className="border-b border-line last:border-0">
                <td className="num px-3 py-2 text-right text-muted">{index + 1}</td>
                <th scope="row" className="px-3 py-2 text-left font-normal">
                  <span className="flex items-center gap-2">
                    <Crest team={club} size={22} />
                    <span className="truncate">{club.name}</span>
                    {club.source !== "liga-1" ? <Tag>Sube</Tag> : null}
                    {club.in_dispute ? <Tag>Plaza en disputa</Tag> : null}
                  </span>
                </th>
                <td className="num whitespace-nowrap px-2 py-2 text-right">
                  <span className="font-semibold">{number(club.points_mean, 1)}</span>
                  <span className="text-muted">
                    {" "}
                    ({number(club.points_low, 0)}–{number(club.points_high, 0)})
                  </span>
                </td>
                <td className="num px-2 py-2 text-right">{number(club.position_mean, 1)}</td>
                <td className="px-3 py-2">
                  <span className="flex items-center gap-2">
                    <PositionBars club={club} scale={scale} />
                    <span className="num whitespace-nowrap text-xs text-muted" aria-hidden>
                      {rangeText(positionRange(club.positions))}
                    </span>
                  </span>
                </td>
                <td className="num px-2 py-2 text-right font-semibold">{share(club.p_first)}</td>
                <td className="num px-3 py-2 text-right">{share(club.p_top_half)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-2 max-w-3xl text-xs text-muted">
        <span className="font-medium">Puntos</span>: el promedio de las simulaciones y, entre paréntesis, el rango en que cae el 80 % central. <span className="font-medium">Puestos más probables</span>: una barra por
        puesto, del 1.º al {ordinal(data.clubs.length)}; en color, los que reúnen al menos 8 de cada 10 simulaciones. <span className="font-medium">Primero</span>: terminar primero en la tabla de este
        torneo, no ganar el título de la temporada. (*) Con {data.backtest?.temporadas.length ? `${data.backtest.temporadas.length} temporadas` : "tan pocas temporadas"} de prueba no se puede comprobar si estos porcentajes están bien calibrados. La incertidumbre mínima de la fuerza de cada
        club está fijada por diseño: sin ella los rangos se quedaban cortos (se decidió viendo los años de prueba).
      </p>
      {honest ? <p className="mt-1 max-w-3xl text-xs text-muted">{honest}</p> : null}
    </section>
  );
}
