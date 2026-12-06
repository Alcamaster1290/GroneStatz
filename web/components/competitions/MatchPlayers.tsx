import Crest from "@/components/Crest";
import { BallIcon, Cards, MoveText, Repeat } from "@/components/MatchIcons";
import PlayerPhoto from "@/components/PlayerPhoto";
import type { CompClub, CompPlayerLine } from "@/lib/competitionTypes";
import { NO_DATA } from "@/lib/competitions";
import { stintText, stintTitle } from "@/lib/stints";
import type { StintPlayer } from "@/lib/types";

const TH = "px-2 py-1.5 text-right";

/**
 * Los jugadores de un club en el partido, con el mismo aspecto que la tabla de Liga 1: jugador, minutos jugados, cuándo entró o salió, y goles.
 * `stints` son los mismos jugadores que `players` pero solo los que jugaron y en el mismo orden (`stintsFromLineups`). Quien no jugó va aparte, sin minutos inventados.
 */
export default function MatchPlayers({ club, players, stints }: { club: CompClub | null; players: CompPlayerLine[]; stints: StintPlayer[] }) {
  const played = players.filter((player) => player.played);
  const bench = players.filter((player) => !player.played);
  const rows = played.map((line, index) => ({ line, stint: stints[index] }));
  const color = club?.color ?? null;
  return (
    <div className="relative min-w-0 overflow-hidden rounded-lg border border-line bg-surface">
      {players.length === 0 ? (
        <>
          <h3 className="flex items-center gap-2 px-3 py-2 font-semibold">
            <Crest team={{ name: club?.name ?? "?", color: color ?? "var(--draw)", crest: club?.crest ?? null }} size={22} />
            {club?.name ?? NO_DATA}
          </h3>
          <p className="border-t border-line px-3 py-3 text-sm text-muted">{NO_DATA}: no hay alineación de este club.</p>
        </>
      ) : (
        <div className="relative overflow-x-auto">
          <table className="w-full min-w-[420px] border-collapse text-sm">
            <caption className="px-3 py-2 text-left font-semibold">
              <span className="flex items-center gap-2">
                <Crest team={{ name: club?.name ?? "?", color: color ?? "var(--draw)", crest: club?.crest ?? null }} size={22} />
                {club?.name ?? NO_DATA}
              </span>
            </caption>
            <thead>
              <tr className="border-y border-line text-left text-xs uppercase tracking-wide text-muted">
                <th scope="col" className="px-3 py-1.5">
                  Jugador
                </th>
                <th scope="col" className={TH}>
                  Minutos jugados
                </th>
                <th scope="col" className={TH}>
                  Entró/Salió
                </th>
                <th scope="col" className={TH}>
                  G
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map(({ line, stint }) => {
                const move = stint ? stintText(stint).move : "";
                const goals = line.goals;
                return (
                  <tr key={line.player_key} className="border-b border-line last:border-0">
                    <td className="px-3 py-1.5" title={stint ? stintTitle(stint) : undefined}>
                      <span className="flex items-center gap-2">
                        <PlayerPhoto name={line.player} photo={null} color={color} size={26} />
                        <span className="break-words">{line.player}</span>
                        {line.shirt !== null ? <span className="num text-xs text-muted">#{line.shirt}</span> : null}
                        <Cards player={stint} />
                      </span>
                    </td>
                    <td className="num px-2 py-1.5 text-right">{line.minutes === null ? <span className="text-xs text-muted">{NO_DATA}</span> : line.minutes}</td>
                    <td className="num px-2 py-1.5 text-right text-xs">{move ? <MoveText move={move} /> : "—"}</td>
                    <td className="num px-2 py-1.5 text-right">
                      {goals > 0 ? (
                        <Repeat count={goals} label={goals === 1 ? "gol" : "goles"}>
                          <BallIcon />
                        </Repeat>
                      ) : (
                        <span className="text-muted">0</span>
                      )}
                      {line.own_goals > 0 ? <span className="ml-1 text-xs text-muted" title="Autogoles">{line.own_goals} ag</span> : null}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {bench.length > 0 ? (
            <p className="border-t border-line px-3 py-2 text-xs text-muted">
              <span className="font-medium">No jugaron:</span> {bench.map((line) => `${line.player}${line.shirt !== null ? ` (#${line.shirt})` : ""}`).join(", ")}
            </p>
          ) : null}
        </div>
      )}
    </div>
  );
}
