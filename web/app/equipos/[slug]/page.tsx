import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import MethodNote from "@/components/MethodNote";
import Breadcrumb from "@/components/Breadcrumb";
import ClubTrajectory from "@/components/ClubTrajectory";
import Crest from "@/components/Crest";
import MatchStrip from "@/components/MatchStrip";
import Pills from "@/components/Pills";
import PlayerPhoto from "@/components/PlayerPhoto";
import QuickLinks from "@/components/QuickLinks";
import StatCard from "@/components/StatCard";
import SeasonCompare from "@/components/SeasonCompare";
import SeasonCompareForm from "@/components/SeasonCompareForm";
import TeamCoaches from "@/components/TeamCoaches";
import TeamContexts from "@/components/TeamContexts";
import TeamHistory from "@/components/TeamHistory";
import TeamKeepers from "@/components/TeamKeepers";
import TeamStyle from "@/components/TeamStyle";
import TitleChart from "@/components/TitleChart";
import { ADMIN_SUMMARY_HINT, hasAdminResult, officialOutcome } from "@/lib/adminResult";
import { ALTITUDE_CAUTION, pctText, recordText } from "@/lib/altitude";
import { getJson, getJsonSafe } from "@/lib/api";
import { canonicalName, idFromSlug, meters, number, pct, slug } from "@/lib/format";
import { BAND_COLORS, BAND_HINTS, BAND_NAMES, POSITION_LABEL } from "@/lib/labels";
import { catalogHref } from "@/lib/matches";
import { getClubTrajectory, getMovements } from "@/lib/movementsApi";
import { href } from "@/lib/query";
import { compareSelection } from "@/lib/seasonCompare";
import { lastMatchTitleBefore } from "@/lib/matchView";
import { simHref } from "@/lib/simulator";
import type { SeasonCompare as SeasonCompareData, SeasonInfo, TeamCoaches as TeamCoachesData, TeamHistoryData, TeamKeepers as TeamKeepersData, TeamMatches, TeamPlayers, TeamStyle as TeamStyleData, TitleRace } from "@/lib/types";

type Props = { params: { slug: string }; searchParams: { season?: string; torneo?: string; objetivo?: string; referencia?: string | string[] } };

async function loadSeasons(): Promise<SeasonInfo[]> {
  return (await getJson<{ seasons: SeasonInfo[] }>("/v1/seasons")).seasons;
}

export async function generateMetadata({ params, searchParams }: Props): Promise<Metadata> {
  const id = idFromSlug(params.slug);
  if (id === null) return { title: "Equipo" };
  const seasons = await loadSeasons();
  const season = searchParams.season ? Number(searchParams.season) : seasons[0].season;
  if (!Number.isInteger(season)) return { title: "Equipo" }; // la página responde 404; la metadata no debe fallar antes
  const strip = await getJson<TeamMatches>(`/v1/teams/${id}/seasons/${season}/matches`);
  return { title: `${strip.team.name} ${season}` };
}

export default async function TeamPage({ params, searchParams }: Props) {
  const id = idFromSlug(params.slug);
  if (id === null) notFound();
  const seasons = await loadSeasons();
  const season = searchParams.season ? Number(searchParams.season) : seasons[0].season;
  if (!Number.isInteger(season)) notFound();

  const [strip, squad, movements] = await Promise.all([
    getJson<TeamMatches>(`/v1/teams/${id}/seasons/${season}/matches`),
    getJson<TeamPlayers>(`/v1/teams/${id}/seasons/${season}/players`),
    getMovements("liga-1", season), // sin movimientos o con la API caída, la ficha sigue igual
  ]);
  const team = strip.team;
  const shortTournaments = Object.keys(strip.tournaments);
  const tournaments = shortTournaments.length > 1 ? [...shortTournaments, "Acumulada"] : shortTournaments; // la acumulada junta los partidos de los dos torneos de la temporada
  const tournament = (searchParams.torneo ? canonicalName(searchParams.torneo, tournaments) : null) ?? (tournaments.includes("Clausura") ? "Clausura" : tournaments[0]);
  const [race, style, history] = tournament
    ? await Promise.all([
        getJson<TitleRace>(`/v1/teams/${id}/seasons/${season}/title-race?tournament=${tournament}`),
        getJson<TeamStyleData>(`/v1/teams/${id}/seasons/${season}/style?tournament=${tournament}`),
        getJsonSafe<TeamHistoryData>(`/v1/teams/${id}/history?tournament=${tournament}`), // si falla, la ficha sigue sin el historial
      ])
    : [null, null, null];
  // Comparar temporadas: el objetivo es la temporada de la ficha salvo que se elija otra; la referencia, las tres anteriores salvo que se elija
  const pick = compareSelection({
    clubSeasons: history?.ok ? history.data.seasons.map((item) => item.season) : [], // solo las temporadas que el club jugó
    leagueSeasons: seasons.map((item) => item.season),
    pageSeason: season,
    objetivo: searchParams.objetivo,
    referencia: searchParams.referencia,
  });
  const { options: allSeasons, target, reference: compareReference } = pick;
  const [coaches, keepers, trajectory, compare] = await Promise.all([
    getJsonSafe<TeamCoachesData>(`/v1/teams/${id}/seasons/${season}/coaches`),
    getJsonSafe<TeamKeepersData>(`/v1/teams/${id}/seasons/${season}/goalkeepers`),
    getClubTrajectory(team.team_id), // si falla o el club no está, la ficha sigue sin la trayectoria
    compareReference.length > 0 ? getJsonSafe<SeasonCompareData>(`/v1/teams/${id}/compare-seasons?target=${target}&reference=${compareReference.join(",")}&n_boot=6000`) : null,
  ]);
  const historySeasons = history?.ok && history.data.seasons.length > 1 ? history.data.seasons : [];
  const historyHref = (value: number) => `/equipos/${slug(team.team_id, team.name)}?season=${value}&torneo=${tournament}`;
  const matches = !tournament ? [] : tournament === "Acumulada" ? Object.values(strip.tournaments).flat().sort((a, b) => (a.date ?? "").localeCompare(b.date ?? "") || a.match_id - b.match_id) : strip.tournaments[tournament];
  const played = matches.filter((match) => match.result !== null && match.status !== "annulled"); // un partido anulado no cuenta en ninguna tabla
  const official = played.map(officialOutcome); // las filas muestran lo jugado; las tarjetas (G·E·P, goles, puntos) cuentan el oficial, como la tabla
  const wins = official.filter((match) => match.result === "G").length;
  const draws = official.filter((match) => match.result === "E").length;
  const goalsFor = official.reduce((sum, match) => sum + (match.goalsFor ?? 0), 0);
  const goalsAgainst = official.reduce((sum, match) => sum + (match.goalsAgainst ?? 0), 0);
  const withXg = played.filter((match) => match.xg_for !== null);
  const xgFor = withXg.reduce((sum, match) => sum + (match.xg_for ?? 0), 0);
  const xgAgainst = withXg.reduce((sum, match) => sum + (match.xg_against ?? 0), 0);
  const withCards = played.filter((match) => match.yellow_for !== null);
  const yellows = withCards.reduce((sum, match) => sum + (match.yellow_for ?? 0), 0);
  const reds = withCards.reduce((sum, match) => sum + (match.red_for ?? 0), 0);
  const last = race?.teams.find((item) => item.team_id === id)?.series.at(-1);
  const lastBefore = lastMatchTitleBefore(matches); // en un torneo terminado el «tras» es 100 % o 0 %: lo de antes del último partido dice cuánto estaba en juego
  const query = (value: string) => `?season=${season}&torneo=${value}`;
  const split = tournament ? strip.altitude?.tournaments[tournament] : undefined;
  const contexts = tournament ? strip.contexts?.tournaments[tournament] : undefined;
  const thousands = (value: number) => number(value, 0).replace(/\B(?=(\d{3})+(?!\d))/g, ".");

  return (
    <div>
      <Breadcrumb items={[{ label: "Liga 1", href: `/liga/${season}/${tournament ?? "Acumulada"}` }, { label: `${tournament ?? "Acumulada"} ${season}`, href: `/liga/${season}/${tournament ?? "Acumulada"}` }, { label: team.name }]} />
      <header className="mb-5 flex flex-wrap items-center gap-4">
        <Crest team={team} size={64} />
        <div className="min-w-0">
          <h1 className="text-2xl font-semibold tracking-tight" style={{ borderBottom: `3px solid ${team.color ?? "var(--accent)"}`, display: "inline-block" }}>
            {team.name}
          </h1>
          <p className="mt-1 text-sm text-muted">
            {strip.team_level ? `Nivel ${strip.team_level} en ${season} · ` : ""}
            {team.stadium ?? "sin estadio"}
            {strip.base_altitude_m !== null && strip.base_altitude_m !== undefined ? ` · local a ${meters(strip.base_altitude_m)}` : ""}
          </p>
          <QuickLinks
            label={`Más sobre ${team.name}`}
            className="mt-3"
            items={[
              { label: "Todos los partidos", title: `Todos los partidos de ${team.name}`, href: catalogHref({ season, equipo: team.team_id, torneo: tournament }), icon: "partidos" },
              { label: "Jugadores", title: `Jugadores de ${team.name}`, href: `/jugadores?season=${season}&equipo=${team.team_id}`, icon: "jugadores" },
              { label: "Comparar con otro club", href: `/comparador/clubes?season=${season}&a=${team.team_id}`, icon: "comparar" },
              { label: `Simular el ${tournament}`, href: simHref({ season, tournament, round: null, real: false, picks: {} }), icon: "simulador" },
            ]}
          />
        </div>
      </header>

      <ClubTrajectory data={trajectory} />

      <div className="mb-6 space-y-3">
        <Pills label="Temporada" items={seasons.map((item) => ({ label: String(item.season), href: `/equipos/${params.slug}?season=${item.season}`, active: item.season === season }))} />
        {tournaments.length > 1 ? <Pills label="Torneo" items={tournaments.map((name) => ({ label: name, href: `/equipos/${params.slug}${query(name)}`, active: name === tournament }))} /> : null}
      </div>

      {strip.missing_reason === "team_not_in_season" || !tournament ? (
        <p className="rounded-lg border border-dashed border-line p-6 text-muted">{team.name} no jugó el Apertura ni el Clausura de {season}. Elige otra temporada.</p>
      ) : (
        <>
          <section aria-label="Resumen del torneo" className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
            <StatCard label="Partidos" value={String(played.length)} hint="jugados" />
            <StatCard label="G · E · P" value={`${wins}·${draws}·${played.length - wins - draws}`} hint={hasAdminResult(played) ? ADMIN_SUMMARY_HINT : undefined} />
            <StatCard label="Goles" value={`${goalsFor}–${goalsAgainst}`} hint="a favor – en contra" />
            <StatCard label="xG" value={withXg.length ? `${number(xgFor, 1)}–${number(xgAgainst, 1)}` : "—"} hint={withXg.length ? `en ${withXg.length} partidos` : "sin mapa de tiros"} />
            <StatCard label="Tarjetas" value={withCards.length ? `${yellows} · ${reds}` : "—"} hint={withCards.length ? `amarillas · rojas, en ${withCards.length} partidos` : "sin estadísticas de equipo"} />
            <StatCard
              label="Prob. título"
              value={pct(last?.p_title)}
              hint={tournament !== "Acumulada" && lastBefore !== null ? `tras su último partido · antes de él: ${pct(lastBefore)}` : "tras su último partido"}
            />
            <StatCard label="Puntos" value={String(wins * 3 + draws)} hint="sin sanciones" />
          </section>

          {split ? (
            <section className="mt-10" aria-labelledby="por-altura">
              <h2 id="por-altura" className="mb-1 text-lg font-semibold">
                Según la altitud de la sede · {tournament}
              </h2>
              <div className="mb-3" />
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {([["llano", "En el llano"], ["altura", "En la altura"]] as const).map(([band, label]) => {
                  const there = split[band];
                  return (
                    <div key={band} className={`rounded-lg border border-line bg-surface px-4 py-3 ${there.played === 0 ? "opacity-60" : ""}`}>
                      <p className="text-xs uppercase tracking-wide text-muted">{label}</p>
                      <p className="num mt-1 text-2xl font-semibold leading-none">{there.played === 0 ? "—" : pctText(there.pct)}</p>
                      <p className="mt-1 text-xs text-muted">
                        {there.played === 0 ? "sin partidos" : `${recordText(there)} en ${there.played} ${there.played === 1 ? "partido" : "partidos"} · ${there.points} puntos · goles ${there.goals_for}–${there.goals_against}`}
                      </p>
                      {there.played > 0 ? (
                        <p className="mt-2 text-xs">
                          <Link href={catalogHref({ season, equipo: team.team_id, torneo: tournament, altura: band })} className="text-muted underline hover:text-ink">
                            Ver esos partidos
                          </Link>
                        </p>
                      ) : null}
                    </div>
                  );
                })}
              </div>
              <p className="mt-2 text-xs">
                <Link href={href("/altura", { season, torneo: tournament })} className="text-muted underline hover:text-ink">
                  Ver el ranking de altura
                </Link>
              </p>
              {historySeasons.length > 0 ? (
                <div className="mt-4">
                  <TeamHistory block="altitud" seasons={historySeasons} current={season} team={team.name} hrefFor={historyHref} />
                </div>
              ) : null}
              <MethodNote>
                <p>{ALTITUDE_CAUTION}</p>
                <p>
                  Llano: menos de {thousands(strip.altitude?.cuts.llano_max_m ?? 1500)} m. Altura: {thousands(strip.altitude?.cuts.altura_min_m ?? 2000)} m o más.
                  {split.unknown > 0 ? ` ${split.unknown} ${split.unknown === 1 ? "partido jugado no tiene" : "partidos jugados no tienen"} altitud de la sede y no ${split.unknown === 1 ? "entra" : "entran"} en ninguno de los dos.` : ""}
                </p>
              </MethodNote>
            </section>
          ) : null}

          {contexts ? (
            <section className="mt-10" aria-labelledby="contextos">
              <h2 id="contextos" className="mb-1 text-lg font-semibold">
                Según el rival y la importancia · {tournament}
              </h2>
              <div className="mb-3" />
              <TeamContexts team={team.name} rivalLevel={contexts.rival_level} importance={contexts.importance} unknownLevel={contexts.unknown_level} unknownImportance={contexts.unknown_importance}>
                {historySeasons.length > 0 ? (
                  <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-2">
                    <TeamHistory block="rival" seasons={historySeasons} current={season} team={team.name} hrefFor={historyHref} />
                    <TeamHistory block="importancia" seasons={historySeasons} current={season} team={team.name} hrefFor={historyHref} />
                  </div>
                ) : null}
              </TeamContexts>
            </section>
          ) : null}

          {style && style.blocks.length > 0 ? (
            <section className="mt-10" aria-labelledby="estilo">
              <h2 id="estilo" className="mb-1 text-lg font-semibold">
                Estilo de juego · {tournament}
              </h2>
              <div className="mb-3" />
              <TeamStyle data={style} season={season} />
            </section>
          ) : null}

          <section className="mt-10">
            <h2 className="mb-3 text-lg font-semibold">Probabilidad de campeonar · {tournament}</h2>
            {race && race.teams.length > 0 ? (
              <div className="rounded-lg border border-line bg-surface p-4">
                <TitleChart teams={race.teams} highlightId={id} />
              </div>
            ) : (
              <p className="text-muted">Sin datos de probabilidad para este torneo.</p>
            )}
          </section>

          <section className="mt-10">
            <h2 className="mb-1 text-lg font-semibold">Partido a partido · {tournament}</h2>
            <MethodNote title="Qué significan la importancia y las marcas">
              <p>La importancia dice cuántas derrotas puede permitirse el equipo para seguir llegando a los 40 puntos que suele necesitar el campeón. Un * junto a la etiqueta de importancia indica que ya no llegaba a 40 pero sí a 37, el campeón más bajo observado. Un * junto a un marcador es otra cosa: el resultado cambió administrativamente (lo explica el pie bajo la lista).</p>
              <p>⚠ marca la formación declarada cuando el número de defensas de los 11 titulares no coincide con ella.</p>
            </MethodNote>
            <ul className="mb-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted" aria-label="Bandas de importancia">
              {BAND_NAMES.map((name, index) => (
                <li key={name} className="flex items-center gap-1.5">
                  <span aria-hidden className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: BAND_COLORS[index] }} />
                  {name} ({BAND_HINTS[index]})
                </li>
              ))}
            </ul>
            <MatchStrip matches={matches} tournament={tournament} season={season} movements={movements} />
          </section>

          <section className="mt-10" aria-labelledby="comparar-temporadas">
            <h2 id="comparar-temporadas" className="mb-1 text-lg font-semibold">¿Jugó peor que en otras temporadas?</h2>
            <p className="mb-3 text-sm text-muted">Compara {team.name} de {target} con las temporadas que elijas, partido a partido y frente a su propia liga.</p>
            <SeasonCompareForm seasons={allSeasons} target={[target]} reference={compareReference} action={`/equipos/${slug(team.team_id, team.name)}`} hidden={{ season: String(season), ...(tournament ? { torneo: tournament } : {}) }} />
            {pick.usedDefault && searchParams.referencia !== undefined ? (
              <p className="mt-2 text-xs text-muted">{pick.emptiedByTarget ? "La referencia elegida era la misma temporada objetivo: se comparó con las anteriores." : "La referencia elegida no tiene temporadas que el club haya jugado: se comparó con las anteriores."}</p>
            ) : null}
            <div className="mt-4">
              {compare === null ? (
                <p className="text-sm text-muted">No hay otra temporada con la que comparar.</p>
              ) : compare.ok ? (
                <SeasonCompare data={compare.data} />
              ) : (
                <p className="rounded-lg border border-line bg-surface p-4 text-sm text-muted">{compare.detail}</p>
              )}
            </div>
          </section>

          {coaches.ok ? (
            <section className="mt-10" aria-labelledby="entrenadores">
              <h2 id="entrenadores" className="mb-3 text-lg font-semibold">Entrenadores {season}</h2>
              <TeamCoaches data={coaches.data} season={season} />
            </section>
          ) : null}

          {keepers.ok ? (
            <section className="mt-10" aria-labelledby="arqueros">
              <h2 id="arqueros" className="mb-3 text-lg font-semibold">Arqueros {season}</h2>
              <TeamKeepers data={keepers.data} season={season} hrefFor={(playerId, name) => `/jugadores/${slug(playerId, name ?? "jugador")}?season=${season}`} />
            </section>
          ) : null}

          <section className="mt-10">
            <h2 className="mb-3 text-lg font-semibold">Plantel {season}</h2>
            {squad.players.length === 0 ? (
              <p className="text-muted">Sin datos de jugadores en esta temporada.</p>
            ) : (
              <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {squad.players.map((player) => (
                  <li key={player.player_id}>
                    <Link href={`/jugadores/${slug(player.player_id, player.name)}?season=${season}`} className="flex items-center gap-3 rounded-lg border border-line bg-surface p-3 hover:border-accent">
                      <PlayerPhoto name={player.name} photo={player.photo} color={team.color} size={48} />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate font-medium">{player.name}</span>
                        <span className="block text-xs text-muted">
                          {player.position ? (POSITION_LABEL[player.position] ?? player.position) : "—"} · <span className="num">{player.matches}</span> partidos · <span className="num">{number(player.minutes)}</span> min
                        </span>
                      </span>
                      <span className="num text-right text-sm">
                        <span className="block font-semibold">{number(player.goals)} G</span>
                        <span className="block text-xs text-muted">xG {number(player.xg, 1)}</span>
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="mt-10" aria-label="Próximamente">
            <h2 className="mb-3 text-lg font-semibold">Próximamente</h2>
            <ul className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              {[
                ["Compañeros", "Sinergia entre jugadores y posiciones equivalentes entre clubes."],
              ].map(([title, text]) => (
                <li key={title} className="rounded-lg border border-dashed border-line p-4 text-sm">
                  <p className="font-semibold">{title}</p>
                  <p className="mt-1 text-muted">{text}</p>
                </li>
              ))}
            </ul>
          </section>
        </>
      )}
    </div>
  );
}
