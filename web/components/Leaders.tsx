import Link from "next/link";
import Crest from "@/components/Crest";
import PlayerPhoto from "@/components/PlayerPhoto";
import { number, slug } from "@/lib/format";
import type { LeaderCategory } from "@/lib/types";

const DECIMALS: Record<string, number> = { xg: 1, rating: 2 };

function Card({ category, season }: { category: LeaderCategory; season: number }) {
  const digits = DECIMALS[category.key] ?? 0;
  const hint = category.kind === "media" ? `promedio, mín. ${number(category.min_minutes)} min` : category.role === "G" ? "arqueros, total" : "total de la temporada";
  return (
    <section aria-label={category.label} className="rounded-lg border border-line bg-surface p-4">
      <h3 className="text-sm font-semibold">{category.label}</h3>
      <p className="mb-2 text-xs text-muted">{hint}</p>
      {category.rows.length === 0 ? (
        <p className="py-4 text-sm text-muted">Sin dato registrado en esta temporada.</p>
      ) : (
        <ol>
          {category.rows.map((row, index) => (
            <li key={row.player_id} className="flex items-center gap-2 border-t border-line py-1.5 first:border-0">
              <span className="num w-4 shrink-0 text-xs text-muted">{index + 1}</span>
              <PlayerPhoto name={row.name} photo={row.photo} color={row.team?.color} size={index === 0 ? 36 : 28} />
              <div className="min-w-0 flex-1">
                <Link href={`/jugadores/${slug(row.player_id, row.name)}?season=${season}`} className={`block truncate text-sm hover:underline ${index === 0 ? "font-semibold" : ""}`}>
                  {row.name}
                </Link>
                {row.team ? (
                  <Link href={`/equipos/${slug(row.team.team_id, row.team.name)}?season=${season}`} className="flex items-center gap-1 truncate text-xs text-muted hover:underline">
                    <Crest team={row.team} size={12} />
                    {row.team.name}
                  </Link>
                ) : (
                  <span className="text-xs text-muted">—</span>
                )}
              </div>
              <span className={`num shrink-0 ${index === 0 ? "text-lg font-bold" : "text-sm font-semibold"}`}>{number(row.value, digits)}</span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

/** Las listas de televisión: los primeros de la temporada en goles, asistencias, xG, tiros al arco, pases clave, atajadas y valoración. */
export default function Leaders({ categories, season }: { categories: LeaderCategory[]; season: number }) {
  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
      {categories.map((category) => (
        <Card key={category.key} category={category} season={season} />
      ))}
    </div>
  );
}
