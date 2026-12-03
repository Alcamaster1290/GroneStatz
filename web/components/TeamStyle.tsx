import Link from "next/link";
import MethodNote from "@/components/MethodNote";
import { pctText } from "@/lib/altitude";
import { slug } from "@/lib/format";
import { blockLabel, deltaText, STYLE_NOTE, valueText } from "@/lib/style";
import type { StyleBlock, StyleStats, TeamStyle as TeamStyleData } from "@/lib/types";

function Cell({ value, delta, muted = false }: { value: string; delta?: string; muted?: boolean }) {
  return (
    <td className={`num px-2 py-2 text-right ${muted ? "text-muted" : ""}`}>
      {value}
      {delta ? <span className="block text-xs text-muted">{delta}</span> : null}
    </td>
  );
}

const pair = (a: number | null, b: number | null, digits: number): string => (a === null || b === null ? "—" : `${valueText(a, digits)}–${valueText(b, digits)}`);
const passDelta = (stats: StyleStats, base: StyleStats): string => {
  const delta = deltaText(stats.pass_pct === null ? null : stats.pass_pct * 100, base.pass_pct === null ? null : base.pass_pct * 100, 0);
  return delta && delta !== "=" ? `${delta} pp` : delta;
};

/** El estilo de juego del equipo en bloques de cinco partidos, con el torneo entero como referencia. */
export default function TeamStyle({ data, season }: { data: TeamStyleData; season: number }) {
  const overall = data.overall;
  if (overall === null || data.blocks.length === 0) return <p className="text-muted">Sin partidos jugados de {data.team.name} en este torneo.</p>;
  const noStats = overall.with_stats === 0;
  return (
    <div>
      <div className="overflow-x-auto rounded-lg border border-line bg-surface">
        <table className="w-full min-w-[760px] border-collapse text-sm">
          <caption className="sr-only">Estilo de juego de {data.team.name} por bloques de {data.block_size} partidos</caption>
          <thead>
            <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-muted">
              <th scope="col" className="px-3 py-2">Bloque</th>
              <th scope="col" className="px-2 py-2 text-right">PJ</th>
              <th scope="col" className="px-2 py-2 text-right">Pts/PJ</th>
              <th scope="col" className="px-2 py-2 text-right">Goles</th>
              <th scope="col" className="px-2 py-2 text-right">xG</th>
              <th scope="col" className="px-2 py-2 text-right">Posesión</th>
              <th scope="col" className="px-2 py-2 text-right">Tiros</th>
              <th scope="col" className="px-2 py-2 text-right">Pases</th>
              <th scope="col" className="px-3 py-2">Figura</th>
            </tr>
          </thead>
          <tbody>
            {data.blocks.map((block: StyleBlock) => {
              const s = block.stats;
              const partial = !block.complete;
              return (
                <tr key={block.index} className={`border-b border-line ${partial ? "text-muted" : ""}`}>
                  <th scope="row" className="px-3 py-2 text-left font-medium">
                    {blockLabel(block)}
                    {partial ? <span className="block text-xs font-normal">incompleto</span> : null}
                  </th>
                  <Cell value={String(s.matches)} />
                  <Cell value={valueText(s.points_per_match, 2)} delta={deltaText(s.points_per_match, overall.points_per_match, 2)} />
                  <Cell value={pair(s.goals_for, s.goals_against, 1)} />
                  <Cell value={pair(s.xg_for, s.xg_against, 2)} />
                  <Cell value={s.possession === null ? "—" : `${valueText(s.possession, 0)} %`} delta={deltaText(s.possession, overall.possession, 0)} />
                  <Cell value={pair(s.shots_for, s.shots_against, 1)} />
                  <Cell value={pctText(s.pass_pct)} delta={passDelta(s, overall)} />
                  <td className="px-3 py-2">
                    {block.figure ? (
                      <Link href={`/jugadores/${slug(block.figure.player_id, block.figure.name ?? "jugador")}?season=${season}`} className="hover:underline">
                        {block.figure.name ?? "—"}
                        <span className="num block text-xs text-muted">
                          {valueText(block.figure.rating, 2)} · {block.figure.matches} partidos
                        </span>
                      </Link>
                    ) : (
                      <span className="text-muted">—</span>
                    )}
                  </td>
                </tr>
              );
            })}
            <tr className="border-t-2 border-line bg-accent/5 font-medium">
              <th scope="row" className="px-3 py-2 text-left">Torneo</th>
              <Cell value={String(overall.matches)} />
              <Cell value={valueText(overall.points_per_match, 2)} />
              <Cell value={pair(overall.goals_for, overall.goals_against, 1)} />
              <Cell value={pair(overall.xg_for, overall.xg_against, 2)} />
              <Cell value={overall.possession === null ? "—" : `${valueText(overall.possession, 0)} %`} />
              <Cell value={pair(overall.shots_for, overall.shots_against, 1)} />
              <Cell value={pctText(overall.pass_pct)} />
              <td className="px-3 py-2" />
            </tr>
          </tbody>
        </table>
      </div>
      <p className="mt-2 text-xs text-muted">
        Goles, xG y tiros: a favor–en contra, por partido.
        {noStats ? " Este torneo no tiene estadísticas de equipo: solo se muestran los puntos y los goles." : overall.with_stats < overall.matches ? ` Estadísticas de equipo en ${overall.with_stats} de ${overall.matches} partidos.` : ""}
      </p>
      <MethodNote>
        <p>{STYLE_NOTE}</p>
        <p>La figura es el jugador con mejor valoración media del bloque, con al menos dos partidos de 45 minutos.</p>
      </MethodNote>
    </div>
  );
}
