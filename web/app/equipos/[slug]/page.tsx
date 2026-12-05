import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import MethodNote from "@/components/MethodNote";
import Breadcrumb from "@/components/Breadcrumb";
import Crest from "@/components/Crest";
import MatchStrip from "@/components/MatchStrip";
import Pills from "@/components/Pills";
import PlayerPhoto from "@/components/PlayerPhoto";
import StatCard from "@/components/StatCard";
import TeamContexts from "@/components/TeamContexts";
import TeamHistory from "@/components/TeamHistory";
import TeamStyle from "@/components/TeamStyle";
import TitleChart from "@/components/TitleChart";
import { ALTITUDE_CAUTION, pctText, recordText } from "@/lib/altitude";
import { getJson, getJsonSafe } from "@/lib/api";
import { idFromSlug, meters, number, pct, slug } from "@/lib/format";
import { BAND_COLORS, BAND_HINTS, BAND_NAMES, POSITION_LABEL } from "@/lib/labels";
import { catalogHref } from "@/lib/matches";
import { href } from "@/lib/query";
import { simHref } from "@/lib/simulator";
import type { SeasonInfo, TeamHistoryData, TeamMatches, TeamPlayers, TeamStyle as TeamStyleData, TitleRace } from "@/lib/types";

type Props = { params: { slug: string }; searchParams: { season?: string; torneo?: string } };

async function loadSeasons(): Promise<SeasonInfo[]> {
  return (await getJson<{ seasons: SeasonInfo[] }>("/v1/seasons")).seasons;
}

export async function generateMetadata({ params, searchParams }: Props): Promise<Metadata> {
  const id = idFromSlug(params.slug);
  if (id === null) return { title: "Equipo" };
  const seasons = await loadSeasons();
  const season = searchParams.season ? Number(searchParams.season) : seasons[0].season;
  const strip = await getJson<TeamMatches>(`/v1/teams/${id}/seasons/${season}/matches`);
  return { title: `${strip.team.name} ${season}` };
}

export default async function TeamPage({ params, searchParams }: Props) {
  const id = idFromSlug(params.slug);
  if (id === null) notFound();
  const seasons = await loadSeasons();
  const season = searchParams.season ? Number(searchParams.season) : seasons[0].season;
  if (!Number.isInteger(season)) notFound();

  const [strip, squad] = await Promise.all([getJson<TeamMatches>(`/v1/teams/${id}/seasons/${season}/matches`), getJson<TeamPlayers>(`/v1/teams/${id}/seasons/${season}/players`)]);
  const team = strip.team;
  const tournaments = Object.keys(strip.tournaments);
  const tournament = searchParams.torneo && tournaments.includes(searchParams.torneo) ? searchParams.torneo : tournaments.includes("Clausura") ? "Clausura" : tournaments[0];
  const [race, style, history] = tournament
    ? await Promise.all([
        getJson<TitleRace>(`/v1/teams/${id}/seasons/${season}/title-race?tournament=${tournament}`),
        getJson<TeamStyleData>(`/v1/teams/${id}/seasons/${season}/style?tournament=${tournament}`),
        getJsonSafe<TeamHistoryData>(`/v1/teams/${id}/history?tournament=${tournament}`), // si falla, la ficha sigue sin el historial
      ])
    : [null, null, null];
  const historySeasons = history?.ok && history.data.seasons.length > 1 ? history.data.seasons : [];
  const historyHref = (value: number) => `/equipos/${slug(team.team_id, team.name)}?season=${value}&torneo=${tournament}`;
  const matches = tournament ? strip.tournaments[tournament] : [];
  const played = matches.filter((match) => match.result !== null && match.status !== "annulled"); // un partido anulado no cuenta en ninguna tabla
  const wins = played.filter((match) => match.result === "G").length;
  const draws = played.filter((match) => match.result === "E").length;
  const goalsFor = played.reduce((sum, match) => sum + (match.goals_for ?? 0), 0);
  const goalsAgainst = played.reduce((sum, match) => sum + (match.goals_against ?? 0), 0);
  const withXg = played.filter((match) => match.xg_for !== null);
  const xgFor = withXg.reduce((sum, match) => sum + (match.xg_for ?? 0), 0);
  const xgAgainst = withXg.reduce((sum, match) => sum + (match.xg_against ?? 0), 0);
  const withCards = played.filter((match) => match.yellow_for !== null);
  const yellows = withCards.reduce((sum, match) => sum + (match.yellow_for ?? 0), 0);
  const reds = withCards.reduce((sum, match) => sum + (match.red_for ?? 0), 0);
  const last = race?.teams.find((item) => item.team_id === id)?.series.at(-1);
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
          <nav aria-label={`Más sobre ${team.name}`} className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-sm">
            <Link href={catalogHref({ season, equipo: team.team_id, torneo: tournament })} className="text-muted underline hover:text-ink">
              Todos los partidos de {team.name}
            </Link>
            <Link href={`/jugadores?season=${season}&equipo=${team.team_id}`} className="text-muted underline hover:text-ink">
              Jugadores de {team.name}
            </Link>
            <Link href={`/comparador/clubes?season=${season}&a=${team.team_id}`} className="text-muted underline hover:text-ink">
              Comparar con otro club
            </Link>
            <Link href={simHref({ season, tournament, round: null, real: false, picks: {} })} className="text-muted underline hover:text-ink">
              Simular el {tournament}
            </Link>
          </nav>
        </div>
      </header>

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
            <StatCard label="G · E · P" value={`${wins}·${draws}·${played.length - wins - draws}`} />
            <StatCard label="Goles" value={`${goalsFor}–${goalsAgainst}`} hint="a favor – en contra" />
            <StatCard label="xG" value={withXg.length ? `${number(xgFor, 1)}–${number(xgAgainst, 1)}` : "—"} hint={withXg.length ? `en ${withXg.length} partidos` : "sin mapa de tiros"} />
            <StatCard label="Tarjetas" value={withCards.length ? `${yellows} · ${reds}` : "—"} hint={withCards.length ? `amarillas · rojas, en ${withCards.length} partidos` : "sin estadísticas de equipo"} />
            <StatCard label="Prob. título" value={pct(last?.p_title)} hint="tras su último partido" />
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
              <p>La importancia dice cuántas derrotas puede permitirse el equipo para seguir llegando a los 40 puntos que suele necesitar el campeón. Un * indica que ya no llegaba a 40 pero sí a 37, el campeón más bajo observado.</p>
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
            <MatchStrip matches={matches} tournament={tournament} season={season} />
          </section>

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
