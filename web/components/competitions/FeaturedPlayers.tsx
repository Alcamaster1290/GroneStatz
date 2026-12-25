import Link from "next/link";
import type { CompFeatured } from "@/lib/competitionTypes";
import { minutesLabel } from "@/lib/competitions";

/** Los tres mejores del plantel por goles y puntos que sumó el club con ellos en cancha. No usa la nota; la hoja de DeChalaca no trae asistencias. */
export default function FeaturedPlayers({ featured, profileHref }: { featured: CompFeatured[]; profileHref?: (playerKey: string) => string }) {
  if (featured.length === 0) return null;
  return (
    <section aria-label="Jugadores destacados" className="mb-8">
      <h2 className="mb-1 text-lg font-semibold">Jugadores destacados</h2>
      <p className="mb-3 text-xs text-muted">
        Los tres mejores del plantel por sus goles y por los puntos que sumó el club con ellos en cancha. Entran quienes jugaron al menos la cuarta parte de los minutos del club. La hoja del partido no
        trae asistencias, así que no cuentan.
      </p>
      <ol className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {featured.map((player, index) => (
          <li key={player.player_key} className="rounded-lg border border-line bg-surface px-4 py-3 text-sm">
            <div className="flex items-baseline justify-between gap-2">
              <span className="num text-xs font-semibold uppercase tracking-wide text-muted">#{index + 1}</span>
              <span className="num text-xs text-muted" title="Puntuación de 0 a 1: mitad por goles (frente al máximo goleador) y mitad por puntos por partido (sobre 3)">
                {player.score.toFixed(2).replace(".", ",")}
              </span>
            </div>
            <p className="mt-1 break-words text-base font-semibold">
              {profileHref ? (
                <Link href={profileHref(player.player_key)} className="underline-offset-2 hover:underline">
                  {player.player}
                </Link>
              ) : (
                player.player
              )}
            </p>
            <dl className="mt-2 space-y-1">
              <div className="flex justify-between gap-3">
                <dt className="text-muted">Goles</dt>
                <dd className="num font-medium">{player.goals}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-muted">Puntos con él en cancha</dt>
                <dd className="num font-medium">
                  {player.points_on} <span className="text-xs text-muted">({player.ppm.toFixed(2).replace(".", ",")} por partido)</span>
                </dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-muted">Partidos · minutos jugados</dt>
                <dd className="num font-medium">
                  {player.matches} · {minutesLabel(player.minutes)}
                </dd>
              </div>
            </dl>
          </li>
        ))}
      </ol>
    </section>
  );
}
