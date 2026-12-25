import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import Breadcrumb from "@/components/Breadcrumb";
import Crest from "@/components/Crest";
import Pills from "@/components/Pills";
import PlayerTables from "@/components/PlayerTables";
import ClubLink from "@/components/competitions/ClubLink";
import { getJson } from "@/lib/api";
import type { CompetitionsIndex, CompScorers, CompTournamentStats, Liga } from "@/lib/competitionTypes";
import { getOptional, isLiga, LIGA_LABEL } from "@/lib/competitions";
import { number } from "@/lib/format";
import { leadersCompetition } from "@/lib/leaders";
import { STATS_LABEL } from "@/lib/nav";
import { hasPlayerTables, PLAYER_TABLES_ANCHOR } from "@/lib/playerTables";
import { getPlayerTables } from "@/lib/playerTablesApi";
import { PREVIEW_SEASON, previewFor, previousSeason, seasonTabs } from "@/lib/previewSeason";
import { clubStatRows, excludedNote, STATS_SCORERS } from "@/lib/tournamentStats";

type Props = { params: { liga: string; temporada: string } };

export function generateMetadata({ params }: Props): Metadata {
  return { title: `${STATS_LABEL} · ${isLiga(params.liga) ? LIGA_LABEL[params.liga] : "Liga"} ${params.temporada}` };
}

const statsHref = (liga: Liga, season: number) => `/${liga}/${season}/estadisticas`;
const HEAD = "px-1.5 py-2 text-right font-medium";
const CELL = "num px-1.5 py-2 text-right";
const LINES_NOTE = "Las líneas (duplas de centrales, de medios y de delanteros) necesitan alineaciones completas partido a partido y por ahora solo existen en la Liga 1.";

/** Estadísticas de Torneo de Liga 2 y Liga 3: goleadores y, por club, goles a favor y en contra y porterías a cero, solo con partidos jugados. */
export default async function CompetitionStatsPage({ params }: Props) {
  const season = Number(params.temporada);
  if (!isLiga(params.liga) || !Number.isInteger(season)) notFound();
  const liga = params.liga;
  const label = LIGA_LABEL[liga];
  const index = await getOptional<CompetitionsIndex>("/v1/competiciones");
  const withData = index?.ligas.find((item) => item.liga === liga)?.temporadas.map((item) => item.season) ?? [];
  const comingSoon = season === PREVIEW_SEASON && previewFor(liga, season, withData) !== null;
  // las pestañas de año de las estadísticas, como las de Partidos, son las temporadas con datos: 2027 (por empezar) solo es pestaña de la tabla. Quien llega a su página por la URL la ve activa.
  const tabs = seasonTabs(liga, withData)
    .filter((tab) => !tab.preview || comingSoon)
    .map((tab) => ({ label: String(tab.season), href: statsHref(liga, tab.season), active: tab.season === season }));
  const latest = withData.length ? Math.max(...withData) : season;
  const crumbs = [{ label, href: `/${liga}/${latest}` }, { label: String(season), href: `/${liga}/${season}` }, { label: STATS_LABEL }];

  // la temporada que todavía no empieza (2027) no tiene partidos: la página lo dice, sin romperse
  if (comingSoon) {
    return (
      <div>
        <Breadcrumb items={crumbs} />
        <header className="mb-5">
          <h1 className="text-2xl font-semibold tracking-tight">
            {STATS_LABEL} · {label} {season}
          </h1>
        </header>
        <div className="mb-5">
          <Pills label="Temporada" items={tabs} />
        </div>
        <p className="rounded-lg border border-dashed border-line p-6 text-muted">
          {`Todavía no hay estadísticas de ${label} ${season}: la temporada no ha empezado. `}
          <Link href={statsHref(liga, previousSeason())} className="underline">
            Ver las de {previousSeason()}
          </Link>
          .
        </p>
      </div>
    );
  }
  if (!withData.includes(season)) notFound();

  const [stats, scorersData, playerTables] = await Promise.all([
    getJson<CompTournamentStats>(`/v1/competiciones/${liga}/${season}/estadisticas`),
    getOptional<CompScorers>(`/v1/competiciones/${liga}/${season}/goleadores?limit=${STATS_SCORERS}`),
    getPlayerTables(liga, season), // con una API anterior (sin la ruta) o caída, la sección «Jugadores» no aparece y la página sigue igual
  ]);
  const clubs = clubStatRows(stats.clubs);
  const scorers = leadersCompetition(scorersData, STATS_SCORERS)?.scorers ?? [];

  return (
    <div>
      <Breadcrumb items={crumbs} />
      <header className="mb-5">
        <h1 className="text-2xl font-semibold tracking-tight">
          {STATS_LABEL} · {label} {season}
        </h1>
        <p className="mt-1 text-sm text-muted">{LINES_NOTE}</p>
        {hasPlayerTables(playerTables) ? (
          <p className="mt-1 text-sm">
            <a href={`#${PLAYER_TABLES_ANCHOR}`} className="inline-flex min-h-[44px] items-center underline">
              Ir a las tablas de jugadores
            </a>
          </p>
        ) : null}
      </header>
      <div className="mb-5">
        <Pills label="Temporada" items={tabs} />
      </div>

      {clubs.length === 0 && scorers.length === 0 ? (
        <p className="rounded-lg border border-dashed border-line p-6 text-muted">{`Todavía no hay estadísticas de ${label} ${season}: no hay partidos jugados con marcador.`}</p>
      ) : (
        <div className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
          <section aria-labelledby="por-club" className="min-w-0 overflow-hidden rounded-lg border border-line bg-surface">
            <header className="border-b border-line px-3 py-2">
              <h2 id="por-club" className="font-semibold">
                Porterías a cero y goles por club
              </h2>
              <p className="text-xs text-muted">Ordenados por porterías a cero; a igualdad, por menos goles en contra por partido.</p>
            </header>
            {clubs.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-sm">
                  <caption className="sr-only">Porterías a cero y goles por club, {label} {season}</caption>
                  <thead>
                    <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
                      <th scope="col" className="w-8 py-2 pl-3 pr-1 text-right font-medium">
                        #
                      </th>
                      <th scope="col" className="px-2 py-2 text-left font-medium">
                        Club
                      </th>
                      <th scope="col" className={HEAD} title="Partidos jugados">
                        PJ
                      </th>
                      <th scope="col" className={HEAD} title="Porterías a cero: partidos sin recibir gol">
                        Cero
                      </th>
                      <th scope="col" className={HEAD} title="Porterías a cero sobre sus partidos jugados">
                        % PJ
                      </th>
                      <th scope="col" className={HEAD} title="Goles a favor">
                        GF
                      </th>
                      <th scope="col" className={HEAD} title="Goles en contra">
                        GC
                      </th>
                      <th scope="col" className={HEAD} title="Goles a favor por partido">
                        GF/PJ
                      </th>
                      <th scope="col" className="py-2 pl-1.5 pr-3 text-right font-medium" title="Goles en contra por partido">
                        GC/PJ
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {clubs.map((row) => (
                      <tr key={row.key} className="border-b border-line last:border-0">
                        <td className="num py-2 pl-3 pr-1 text-right text-muted">{row.pos}</td>
                        <td className="px-2 py-2">
                          <ClubLink liga={liga} season={season} club={row.club} />
                        </td>
                        <td className={CELL}>{row.played}</td>
                        <td className={`${CELL} font-semibold`}>{row.cleanSheets}</td>
                        <td className={CELL}>{row.cleanShare}</td>
                        <td className={CELL}>{row.gf}</td>
                        <td className={CELL}>{row.ga}</td>
                        <td className={CELL}>{row.gfPg}</td>
                        <td className="num py-2 pl-1.5 pr-3 text-right">{row.gaPg}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="p-4 text-sm text-muted">No hay partidos jugados con marcador.</p>
            )}
            <p className="border-t border-line px-3 py-2 text-xs text-muted">{excludedNote(stats.excluded)} Cero = partidos sin recibir gol; % PJ = sobre sus partidos jugados.</p>
          </section>

          <section aria-labelledby="goleadores" className="min-w-0 rounded-lg border border-line bg-surface">
            <header className="border-b border-line px-3 py-2">
              <h2 id="goleadores" className="font-semibold">
                Goleadores
              </h2>
              <p className="text-xs text-muted">Los {STATS_SCORERS} primeros de la temporada, todas las fases. Sin autogoles; las asistencias no se registran en esta liga.</p>
            </header>
            {scorers.length > 0 ? (
              <ol>
                {scorers.map((row) => (
                  <li key={`${row.rank}-${row.name}`} className="flex items-center gap-2 border-b border-line px-3 py-1.5 last:border-0">
                    <span className="num w-5 shrink-0 text-right text-xs text-muted">{row.rank}</span>
                    <div className="min-w-0 flex-1">
                      <p className={`break-words text-sm leading-tight ${row.rank === 1 ? "font-semibold" : ""}`}>{row.name}</p>
                      {row.clubName ? (
                        <p className="flex items-center gap-1 text-xs text-muted">
                          <Crest team={{ name: row.clubName, color: null, crest: row.clubCrest }} size={12} />
                          {row.clubName}
                        </p>
                      ) : null}
                    </div>
                    <span className="num shrink-0 text-sm font-semibold">
                      {number(row.value)} <span className="sr-only">goles</span>
                    </span>
                  </li>
                ))}
              </ol>
            ) : (
              <p className="p-4 text-sm text-muted">No hay goles registrados con autor en esta temporada.</p>
            )}
          </section>
        </div>
      )}

      <PlayerTables data={playerTables} subtitle={`${label} ${season}`} />
    </div>
  );
}
