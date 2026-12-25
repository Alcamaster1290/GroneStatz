import Link from "next/link";
import Crest from "@/components/Crest";
import PlayerPhoto from "@/components/PlayerPhoto";
import { MAX_COMPARED, metricText, playerCompareHref } from "@/lib/compare";
import { type AssignedColor, assignColors } from "@/lib/duelColors";
import { number, shownPercentile, slug } from "@/lib/format";
import type { ComparePlayersData } from "@/lib/types";

export const SWAPPED_TITLE = "Color distinto al de su club para no confundirlo con otro jugador";

/** El color de cada jugador de la comparación, por `player_id`: el de su club en el Excel base y, solo si se confunde con otro, uno de respaldo. */
export function playerColors(players: Array<{ player_id: number; team?: { color: string | null } | null }>): Map<number, AssignedColor> {
  const assigned = assignColors(players.map((player) => player.team?.color));
  return new Map(players.map((player, index) => [player.player_id, assigned[index]]));
}

/** Una muestra de color con un anillo fino: un color claro (el crema de Universitario) se ve también sobre fondo claro. */
export const swatchStyle = (color: string, extra: React.CSSProperties = {}): React.CSSProperties => ({
  background: color,
  boxShadow: "0 0 0 1px color-mix(in srgb, var(--ink) 22%, transparent)",
  ...extra,
});

/** Jugadores de la misma posición lado a lado: por cada métrica, su cifra y su percentil; el mejor de la fila va resaltado. `removeHref` cambia a dónde lleva «Quitar» (o lo oculta si devuelve `null`). */
export default function PlayerCompareTable({ data, removeHref, colors }: { data: ComparePlayersData; removeHref?: (id: number) => string | null; colors?: Map<number, AssignedColor> }) {
  const ids = data.players.map((player) => player.player_id);
  const fallback = colors ?? playerColors(data.players);
  const colorOf = (id: number): AssignedColor => fallback.get(id) ?? playerColors(data.players).get(id)!;
  return (
    <div className="overflow-x-auto rounded-lg border border-line bg-surface">
      <table className="w-full min-w-[640px] border-collapse text-sm">
        <caption className="sr-only">
          Comparación de {data.players.map((player) => player.name).join(", ")} en {data.season}
        </caption>
        <thead>
          <tr className="border-b border-line align-bottom">
            <th scope="col" className="sticky left-0 z-10 w-48 bg-surface px-3 py-3 text-left text-xs font-semibold uppercase tracking-wide text-muted">
              {data.role_label}s · por 90
            </th>
            {data.players.map((player) => (
              <th key={player.player_id} scope="col" className="px-3 py-3 text-left align-top font-normal">
                <span className="mb-2 block h-1 rounded-full" style={swatchStyle(colorOf(player.player_id).color)} title={colorOf(player.player_id).swapped ? SWAPPED_TITLE : undefined} aria-hidden />
                <span className="flex items-start gap-2">
                  <PlayerPhoto name={player.name} photo={player.photo} color={player.team?.color} size={40} />
                  <span className="min-w-0">
                    <Link href={`/jugadores/${slug(player.player_id, player.name)}?season=${data.season}`} className="block font-semibold hover:underline">
                      {player.name}
                    </Link>
                    {player.team ? (
                      <Link href={`/equipos/${slug(player.team.team_id, player.team.name)}?season=${data.season}`} className="flex items-center gap-1 text-xs text-muted hover:underline">
                        <Crest team={player.team} size={12} />
                        {player.team.name}
                      </Link>
                    ) : null}
                    <span className="block text-xs text-muted">
                      {player.age !== null ? `${number(player.age, 0)} años · ` : ""}
                      {number(player.minutes)} min
                      {player.eligible ? "" : " · sin percentil"}
                    </span>
                    {(removeHref ? removeHref(player.player_id) : playerCompareHref(ids.filter((id) => id !== player.player_id), data.season)) ? (
                      <Link href={(removeHref ? removeHref(player.player_id) : playerCompareHref(ids.filter((id) => id !== player.player_id), data.season))!} scroll={false} className="text-xs text-muted underline hover:text-ink" aria-label={`Quitar a ${player.name} de la comparación`}>
                        Quitar
                      </Link>
                    ) : null}
                  </span>
                </span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.groups.map((group) => (
            <GroupRows key={group.group} group={group} data={data} colorOf={colorOf} />
          ))}
        </tbody>
      </table>
      {data.players.length < MAX_COMPARED ? null : <p className="px-3 py-2 text-xs text-muted">Son {MAX_COMPARED} jugadores, el máximo.</p>}
    </div>
  );
}

function GroupRows({ group, data, colorOf }: { group: ComparePlayersData["groups"][number]; data: ComparePlayersData; colorOf: (id: number) => AssignedColor }) {
  return (
    <>
      <tr className="border-b border-line bg-bg">
        <th scope="colgroup" colSpan={data.players.length + 1} className="px-3 py-1.5 text-left text-xs font-semibold uppercase tracking-wide text-muted">
          {group.group}
        </th>
      </tr>
      {group.metrics.map((metric) => (
        <tr key={metric.key} className="border-b border-line last:border-0">
          <th scope="row" className="sticky left-0 z-10 bg-surface px-3 py-2 text-left font-normal">
            {metric.label}
            <span className="block text-xs text-muted">
              {metric.unit === "%" ? "porcentaje" : "por 90"}
              {metric.lower_is_better ? " · menos es mejor" : ""}
            </span>
          </th>
          {data.players.map((player) => {
            const cell = metric.values.find((item) => item.player_id === player.player_id);
            const best = metric.leader_id === player.player_id;
            return (
              <td key={player.player_id} className={`px-3 py-2 align-top ${best ? "bg-accent/10" : ""}`}>
                <span className={`num block ${best ? "font-semibold" : ""}`}>{metricText(cell?.value, metric.unit, 2)}</span>
                {cell?.percentile !== null && cell?.percentile !== undefined ? (
                  <span className="mt-1 flex items-center gap-2">
                    <span role="img" aria-label={`${player.name}, ${metric.label}: percentil ${shownPercentile(cell.percentile)}`} className="relative block h-2 flex-1 rounded-full bg-line">
                      <span className="absolute inset-y-0 left-0 rounded-full" style={swatchStyle(colorOf(player.player_id).color, { width: `${Math.max(cell.percentile, 1.5)}%` })} />
                      <span aria-hidden className="absolute inset-y-[-2px] left-1/2 w-px bg-muted/60" />
                    </span>
                    <span className="num w-7 text-right text-xs text-muted">{shownPercentile(cell.percentile)}</span>
                  </span>
                ) : (
                  <span className="mt-1 block text-xs text-muted">sin percentil</span>
                )}
              </td>
            );
          })}
        </tr>
      ))}
    </>
  );
}
