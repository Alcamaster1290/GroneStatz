import Link from "next/link";
import Crest from "@/components/Crest";
import PlayerPhoto from "@/components/PlayerPhoto";
import { number, slug } from "@/lib/format";
import type { LeaderCategory } from "@/lib/types";

const DECIMALS: Record<string, number> = { xg: 1 };
/** Lo que cuenta cada lista cuando no basta «total de la temporada». */
const HINTS: Record<string, string> = {
  tackles: "entradas (tackles), total de la temporada",
  clearances: "total de la temporada",
  saves: "arqueros, total",
  clean_sheets: "arqueros: partidos sin recibir gol y con 60 minutos o más",
};

function Card({ category, season }: { category: LeaderCategory; season: number }) {
  const digits = DECIMALS[category.key] ?? 0;
  const hint = category.kind === "media" ? `promedio, mín. ${number(category.min_minutes)} min` : (HINTS[category.key] ?? (category.role === "G" ? "arqueros, total" : "total de la temporada"));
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
                <Link href={`/jugadores/${slug(row.player_id, row.name)}?season=${season}`} className={`block break-words text-sm leading-tight hover:underline ${index === 0 ? "font-semibold" : ""}`}>
                  {row.name}
                </Link>
                {row.team ? (
                  <Link href={`/equipos/${slug(row.team.team_id, row.team.name)}?season=${season}`} className="flex items-center gap-1 text-xs text-muted hover:underline">
                    <Crest team={row.team} size={12} />
                    {row.team.name}
                  </Link>
                ) : (
                  <span className="text-xs text-muted">—</span>
                )}
              </div>
              <span className={`num shrink-0 ${index === 0 ? "text-lg font-semibold" : "text-sm font-semibold"}`}>{number(row.value, digits)}</span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

const GROUPS: [LeaderCategory["group"], string][] = [
  ["ataque", "Ataque y juego"],
  ["defensa", "Defensa y portería"],
];

/** Las listas de televisión: los primeros de la temporada en goles, asistencias, xG, tiros al arco, pases clave, y en quites, despejes, atajadas y vallas invictas. */
export default function Leaders({ categories, season }: { categories: LeaderCategory[]; season: number }) {
  return (
    <div className="space-y-5">
      {GROUPS.map(([group, title]) => {
        const items = categories.filter((category) => category.group === group && category.key !== "rating"); // la nota de SofaScore no se muestra
        return items.length === 0 ? null : (
          <div key={group}>
            <p className="mb-2 text-xs uppercase tracking-wide text-muted">{title}</p>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {items.map((category) => (
                <Card key={category.key} category={category} season={season} />
              ))}
            </div>
          </div>
        );
      })}
    </div>
  );
}
