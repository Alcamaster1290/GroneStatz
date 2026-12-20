import Link from "next/link";
import AdminFootnote from "@/components/AdminFootnote";
import AdminMark from "@/components/AdminMark";
import CalendarStatus from "@/components/CalendarStatus";
import Crest from "@/components/Crest";
import { labelWithAdmin } from "@/lib/adminResult";
import { formatDate, meters, number, slug } from "@/lib/format";
import { matchHref, matchParams, nextMatchDirection, resultLabel, type MatchView } from "@/lib/matches";
import { noteForMatch, type MovementsData } from "@/lib/movements";
import { href } from "@/lib/query";
import type { MatchCatalogRow, Pair } from "@/lib/types";

const pair = (value: Pair<number>, digits: number, suffix = ""): string =>
  value.home === null || value.away === null ? "—" : `${number(value.home, digits)}${suffix} – ${number(value.away, digits)}${suffix}`;

const CHIP = { G: "bg-win/15 text-win", E: "bg-draw/15 text-muted", P: "bg-loss/15 text-loss" } as const;

function TeamCell({ team, season, tournament, align }: { team: MatchCatalogRow["home"]; season: number; tournament: string; align: "right" | "left" }) {
  return (
    <Link href={`/equipos/${slug(team.team_id, team.name)}?season=${season}&torneo=${tournament}`} className={`flex items-center gap-2 font-medium hover:underline ${align === "right" ? "flex-row-reverse text-right" : ""}`}>
      <Crest team={team} size={22} />
      <span className="truncate">{team.name}</span>
    </Link>
  );
}

/** Lista de partidos con su marcador (que lleva al detalle) y lo que se ve en televisión: xG, posesión y tiros.
 * Bajo el marcador, el estado de un partido aplazado, anulado o de oficio y, si un movimiento de clubes lo explica, su motivo.
 * Un partido cuyo resultado cambió en mesa muestra el que se jugó con un «*», y debajo de la tabla va el pie que lo explica (fuera del contenedor con scroll, para que no se desplace con ella). */
export default function MatchesTable({ rows, view, baseHref, offset, movements }: { rows: MatchCatalogRow[]; view: MatchView; baseHref: string; offset: number; movements?: MovementsData | null }) {
  const sortHref = (key: string) => href(baseHref, matchParams({ ...view, sort: key, dir: nextMatchDirection(view.sort, key, view.dir), page: 1 }));
  const header = (key: string, label: string, title: string, align: "left" | "right" | "center" = "right") => {
    const sorted = view.sort === key;
    return (
      <th scope="col" aria-sort={sorted ? (view.dir === "asc" ? "ascending" : "descending") : undefined} className={`px-2 py-2 text-${align}`}>
        <Link href={sortHref(key)} scroll={false} title={`${title}. Pulsa para ordenar.`} className={`inline-flex items-center gap-0.5 whitespace-nowrap hover:text-ink ${sorted ? "text-ink" : ""}`}>
          {label}
          {sorted ? <span aria-hidden>{view.dir === "asc" ? "▲" : "▼"}</span> : null}
        </Link>
      </th>
    );
  };

  return (
    <>
      <div className="overflow-x-auto rounded-lg border border-line bg-surface">
        <table className="w-full min-w-[980px] border-collapse text-sm">
          <caption className="sr-only">Partidos de {view.season}</caption>
          <thead>
            <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
              <th scope="col" className="w-10 px-3 py-2 text-right">
                #
              </th>
              {header("date", "Fecha", "Fecha y hora del partido", "left")}
              <th scope="col" className="px-2 py-2 text-right">
                Local
              </th>
              {header("goals", "Marcador", "Goles del partido", "center")}
              <th scope="col" className="px-2 py-2 text-left">
                Visita
              </th>
              {view.team !== null ? (
                <th scope="col" className="px-2 py-2 text-center">
                  Resultado
                </th>
              ) : null}
              {header("xg", "xG", "Goles esperados de cada equipo, con el modelo propio", "center")}
              <th scope="col" className="px-2 py-2 text-center" title="Posesión de cada equipo">
                Pos %
              </th>
              <th scope="col" className="px-2 py-2 text-center" title="Tiros (y entre paréntesis, al arco)">
                Tiros
              </th>
              <th scope="col" className="px-2 py-2 text-left">
                Sede
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => {
              const played = row.home_score !== null && row.away_score !== null;
              return (
                <tr key={row.match_id} className={`border-b border-line last:border-0 hover:bg-bg ${row.status === "annulled" ? "opacity-60" : ""}`}>
                  <td className="num px-3 py-2 text-right text-muted">{offset + index + 1}</td>
                  <td className="whitespace-nowrap px-2 py-2">
                    <span className="block">{formatDate(row.date)}</span>
                    <span className="block text-xs text-muted">
                      {row.tournament}
                      {row.round_number !== null ? ` · fecha ${row.round_number}` : ""}
                    </span>
                  </td>
                  <td className="max-w-[12rem] px-2 py-2">
                    <TeamCell team={row.home} season={row.season} tournament={row.tournament} align="right" />
                  </td>
                  <td className="px-2 py-2 text-center">
                    <Link href={matchHref(row.match_id, row.season)} className="num inline-block min-w-[4.5rem] rounded-md border border-line px-2 py-1 font-semibold hover:border-accent hover:text-accent" aria-label={labelWithAdmin(`Ver el partido ${row.home.name} contra ${row.away.name}`, row.result_override)}>
                      {played ? `${row.home_score} – ${row.away_score}` : "vs"}
                      <AdminMark override={row.result_override} />
                    </Link>
                    <CalendarStatus status={row.calendar_status} note={noteForMatch(movements ?? null, String(row.match_id))} className="mx-auto mt-1 block max-w-[14rem]" />
                  </td>
                  <td className="max-w-[12rem] px-2 py-2">
                    <TeamCell team={row.away} season={row.season} tournament={row.tournament} align="left" />
                  </td>
                  {view.team !== null ? (
                    <td className="px-2 py-2 text-center">
                      {row.result ? <span className={`inline-block rounded px-2 py-0.5 text-xs font-semibold ${CHIP[row.result]}`}>{resultLabel(row.result)}</span> : <span className="text-muted">—</span>}
                    </td>
                  ) : null}
                  <td className="num whitespace-nowrap px-2 py-2 text-center">{pair(row.xg, 2)}</td>
                  <td className="num whitespace-nowrap px-2 py-2 text-center">{pair(row.possession, 0, " %")}</td>
                  <td className="num whitespace-nowrap px-2 py-2 text-center">
                    {row.shots.home === null || row.shots.away === null
                      ? "—"
                      : `${number(row.shots.home)}${row.shots_on_target.home !== null ? ` (${number(row.shots_on_target.home)})` : ""} – ${number(row.shots.away)}${row.shots_on_target.away !== null ? ` (${number(row.shots_on_target.away)})` : ""}`}
                  </td>
                  <td className="px-2 py-2 text-xs text-muted">
                    <span className="block">{row.estadio ?? "sin estadio"}</span>
                    {row.ciudad ? (
                      <span className="block">
                        {row.ciudad}
                        {row.altitude_m !== null && row.altitude_m !== undefined ? ` · ${meters(row.altitude_m)}` : ""}
                      </span>
                    ) : null}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <AdminFootnote rows={rows} />
    </>
  );
}
