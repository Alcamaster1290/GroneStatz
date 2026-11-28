import Link from "next/link";
import Crest from "@/components/Crest";
import PlayerPhoto from "@/components/PlayerPhoto";
import { number, slug } from "@/lib/format";
import type { SimilarPlayer } from "@/lib/types";

/** Los jugadores de su misma posición y temporada con el perfil más cercano. La similitud es un índice (100 = perfil idéntico), no una probabilidad. */
export default function SimilarPlayers({ players, season }: { players: SimilarPlayer[]; season: number }) {
  if (players.length === 0) return <p className="text-sm text-muted">Sin jugadores parecidos: se buscan solo entre quienes tienen minutos suficientes en su posición.</p>;
  return (
    <ol>
      {players.map((player) => (
        <li key={player.player_id} className="flex items-center gap-3 border-t border-line py-2 first:border-0">
          <span className="num w-4 text-xs text-muted">{player.rank}</span>
          <PlayerPhoto name={player.name} photo={player.photo} color={player.team?.color} size={36} />
          <div className="min-w-0 flex-1">
            <Link href={`/jugadores/${slug(player.player_id, player.name)}?season=${season}`} className="block truncate text-sm font-medium hover:underline">
              {player.name}
            </Link>
            <span className="flex items-center gap-1 truncate text-xs text-muted">
              {player.team ? (
                <Link href={`/equipos/${slug(player.team.team_id, player.team.name)}?season=${season}`} className="flex items-center gap-1 hover:underline">
                  <Crest team={player.team} size={12} />
                  {player.team.name}
                </Link>
              ) : (
                "—"
              )}
              {player.age !== null ? ` · ${number(player.age, 0)} años` : ""}
            </span>
          </div>
          <span className="shrink-0 text-right" title="Índice de similitud entre sus perfiles por 90 (100 = idéntico)">
            <span className="num block text-sm font-semibold">{number(player.similarity, 0)}</span>
            <span className="block text-[10px] uppercase tracking-wide text-muted">similitud</span>
          </span>
        </li>
      ))}
    </ol>
  );
}
