import Link from "next/link";
import Crest from "@/components/Crest";
import { number, slug } from "@/lib/format";
import type { Keeper } from "@/lib/matchView";
import type { Team } from "@/lib/types";

/** Los arqueros de un equipo en el partido con sus atajadas; un guion es que el partido no las trae, no un cero. */
export default function KeeperSaves({ team, keepers, season }: { team: Team | null; keepers: Keeper[]; season: number }) {
  return (
    <div className="rounded-lg border border-line bg-surface p-4">
      <p className="flex items-center gap-2 font-semibold">
        <Crest team={team} size={22} />
        {team?.name}
      </p>
      {keepers.length === 0 ? (
        <p className="mt-2 text-sm text-muted">Sin arquero registrado en este partido.</p>
      ) : (
        <ul className="mt-2 divide-y divide-line text-sm">
          {keepers.map((keeper) => (
            <li key={keeper.player_id} className="flex items-baseline justify-between gap-3 py-1.5">
              <Link href={`/jugadores/${slug(keeper.player_id, keeper.name)}?season=${season}`} className="min-w-0 truncate hover:underline">
                {keeper.name}
              </Link>
              <span className="num shrink-0 text-muted">
                {number(keeper.minutes)} min · <span className="font-semibold text-ink">{keeper.saves === null ? "—" : number(keeper.saves)}</span> {keeper.saves === 1 ? "atajada" : "atajadas"}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
