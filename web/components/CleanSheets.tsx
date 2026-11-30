import Link from "next/link";
import StatCard from "@/components/StatCard";
import { CLEAN_SHEET_CAUTION, cleanSheetsText, shareText, SMALL_WITHOUT, withoutHint } from "@/lib/cleanSheets";
import { number, shortDate } from "@/lib/format";
import { matchHref } from "@/lib/matches";
import type { PlayerCleanSheets } from "@/lib/types";

/** Las vallas invictas de un jugador en una temporada: cuántas con él en la cancha, cómo le va al equipo sin él y el detalle partido a partido. */
export default function CleanSheets({ data, playerName, season }: { data: PlayerCleanSheets; playerName: string; season: number }) {
  const summary = data.summary;
  if (summary === null) return <p className="text-muted">Sin partidos jugados de {playerName} en {season}.</p>;
  const { with: withHim, without } = summary;
  const dimWith = withHim.matches < 6;
  const dimWithout = without.matches < SMALL_WITHOUT;
  const games = data.games.filter((game) => game.season === season);
  return (
    <div>
      <p className="mb-3 text-sm text-muted">
        Partidos en que {playerName} jugó {data.min_minutes} minutos o más y su equipo no recibió gol.
      </p>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <StatCard label="Vallas invictas" value={cleanSheetsText(withHim)} hint={withHim.matches === 0 ? `ningún partido con ${data.min_minutes}+ min` : `${shareText(withHim)} de los partidos con ${data.min_minutes}+ min`} dim={dimWith} />
        <StatCard label="Goles recibidos con él" value={number(withHim.goals_against_per_match, 2)} hint={withHim.matches === 0 ? undefined : `por partido · ${withHim.goals_against} en ${withHim.matches}`} dim={dimWith} />
        {without.matches > 0 ? (
          <>
            <StatCard label="Vallas sin él" value={cleanSheetsText(without)} hint={withoutHint(without)} dim={dimWithout} />
            <StatCard label="Goles recibidos sin él" value={number(without.goals_against_per_match, 2)} hint={`por partido · ${without.goals_against} en ${without.matches}`} dim={dimWithout} />
          </>
        ) : null}
      </div>
      {without.matches === 0 ? <p className="mt-2 text-xs text-muted">El equipo no jugó ningún partido sin {playerName} en {season}, así que no hay con qué comparar.</p> : null}
      {summary.partial > 0 ? (
        <p className="mt-2 text-xs text-muted">
          {summary.partial === 1 ? "1 partido" : `${summary.partial} partidos`} con menos de {data.min_minutes} minutos no cuenta{summary.partial === 1 ? "" : "n"} ni con ni sin él.
        </p>
      ) : null}
      <p className="mt-2 text-xs text-muted">{CLEAN_SHEET_CAUTION}</p>

      {games.length > 0 ? (
        <details className="mt-4 rounded-lg border border-line bg-surface">
          <summary className="cursor-pointer px-4 py-2 text-sm font-medium">Partido a partido ({games.length})</summary>
          <div className="overflow-x-auto border-t border-line">
            <table className="w-full min-w-[520px] border-collapse text-sm">
              <caption className="sr-only">Partidos de {playerName} en {season} y si el equipo dejó la valla en cero</caption>
              <thead>
                <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-muted">
                  <th scope="col" className="px-3 py-2">Fecha</th>
                  <th scope="col" className="px-2 py-2">Rival</th>
                  <th scope="col" className="px-2 py-2 text-right">Marcador</th>
                  <th scope="col" className="px-2 py-2 text-right">Min</th>
                  <th scope="col" className="px-2 py-2 text-right">Valla</th>
                </tr>
              </thead>
              <tbody>
                {games.map((game) => (
                  <tr key={game.match_id} className={`border-b border-line last:border-0 ${game.stint === "with" ? "" : "text-muted"}`}>
                    <td className="num px-3 py-2">{shortDate(game.date)}</td>
                    <td className="px-2 py-2">
                      <Link href={matchHref(game.match_id, game.season)} className="hover:underline">
                        {game.home ? "vs" : "@"} {game.rival ?? "—"}
                      </Link>
                    </td>
                    <td className="num px-2 py-2 text-right">{game.goals_for}-{game.goals_against}</td>
                    <td className="num px-2 py-2 text-right">{game.stint === "out" ? "no jugó" : game.minutes}</td>
                    <td className="px-2 py-2 text-right">{game.stint === "with" ? (game.clean_sheet ? "Sí" : "No") : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      ) : null}
    </div>
  );
}
