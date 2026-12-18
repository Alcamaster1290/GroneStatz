import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import Breadcrumb from "@/components/Breadcrumb";
import CleanSheets from "@/components/CleanSheets";
import Crest from "@/components/Crest";
import Heatmap from "@/components/Heatmap";
import PeerCompare from "@/components/PeerCompare";
import PercentileBars from "@/components/PercentileBars";
import Pills from "@/components/Pills";
import PlayerPhoto from "@/components/PlayerPhoto";
import PositionPitch from "@/components/PositionPitch";
import ShotMap from "@/components/ShotMap";
import SimilarPlayers from "@/components/SimilarPlayers";
import { ShortlistToggle } from "@/components/Shortlist";
import StatCard, { STAT_ROW, STAT_ROW_ITEM, TONE_CLASS } from "@/components/StatCard";
import Teammates from "@/components/Teammates";
import { getJson, getJsonSafe } from "@/lib/api";
import { showsCleanSheets } from "@/lib/cleanSheets";
import { playerCompareHref } from "@/lib/compare";
import { formatDate, idFromSlug, number, signedNumber, signTone, slug } from "@/lib/format";
import { POSITION_LABEL } from "@/lib/labels";
import { catalogHref } from "@/lib/matches";
import { ALL_SEASONS, isAllSeasons, isValidSeasonParam, profileSeasonQuery, seasonPills } from "@/lib/playerSeason";
import type { RawSearch } from "@/lib/players";
import { parseCompanions } from "@/lib/teammates";
import type { Heatmap as HeatmapData, PlayerCleanSheets, PlayerPeers, PlayerPositions, PlayerProfile, PlayersData, PlayerScouting, PlayerShots, PlayerTeammates } from "@/lib/types";

/** Lo que aún no tiene la ficha. «Pases y zonas» salió: no hay redes de pases. Sin pendientes, la sección no se dibuja. */
const COMING_SOON: [string, string][] = [];

type Props = { params: { slug: string }; searchParams: RawSearch & { season?: string } };


export async function generateMetadata({ params, searchParams }: Props): Promise<Metadata> {
  const id = idFromSlug(params.slug);
  if (id === null || !isValidSeasonParam(searchParams.season)) return { title: "Jugador" };
  const profile = await getJson<PlayerProfile>(`/v1/players/${id}${profileSeasonQuery(searchParams.season)}`);
  return { title: profile.player.name };
}

export default async function PlayerPage({ params, searchParams }: Props) {
  const id = idFromSlug(params.slug);
  if (id === null || !isValidSeasonParam(searchParams.season)) notFound();
  const profile = await getJson<PlayerProfile>(`/v1/players/${id}${profileSeasonQuery(searchParams.season)}`);
  const { player, seasons } = profile;
  const all = profile.scope === "career"; // ?season=todas: las temporadas juntas
  const selected = profile.selected_season; // null en «Todas»
  const stats = profile.season_stats;
  const scopeLabel = all ? "· todas las temporadas" : String(selected); // sufijo de los títulos
  const inScope = all ? "en todas las temporadas" : `en ${selected}`;
  const latest = seasons[0]?.season ?? 0; // los componentes que aún piden una temporada concreta (enlaces) usan la más reciente en «Todas»
  const companions = parseCompanions(searchParams);
  const peersQuery = companions.vs === null ? "" : `&vs=${companions.vs.join(",")}`;
  const [shots, heat, scouting, seasonPositions, careerPositions, seasonMates, careerMates, peersResult, cleanResult] =
    stats === null
      ? [null, null, null, null, null, null, null, null, null]
      : all
        ? // «Todas»: tiros, mapa de calor, posiciones, compañeros y vallas son de toda la carrera; el perfil de scouting y los parecidos son por temporada y no se piden
          await Promise.all([
            getJson<PlayerShots>(`/v1/players/${id}/shots?season=${ALL_SEASONS}`),
            getJson<HeatmapData>(`/v1/players/${id}/heatmap?season=${ALL_SEASONS}`),
            null,
            null,
            getJson<PlayerPositions>(`/v1/players/${id}/positions?season=${ALL_SEASONS}`),
            null,
            getJsonSafe<PlayerTeammates>(`/v1/players/${id}/teammates?season=${ALL_SEASONS}`),
            null,
            getJsonSafe<PlayerCleanSheets>(`/v1/players/${id}/clean-sheets?season=${ALL_SEASONS}`),
          ])
        : await Promise.all([
            getJson<PlayerShots>(`/v1/players/${id}/shots?season=${selected}`),
            getJson<HeatmapData>(`/v1/players/${id}/heatmap?season=${selected}`),
            getJson<PlayerScouting>(`/v1/players/${id}/scouting?season=${selected}`),
            getJson<PlayerPositions>(`/v1/players/${id}/positions?season=${selected}`),
            getJson<PlayerPositions>(`/v1/players/${id}/positions`),
            getJsonSafe<PlayerTeammates>(`/v1/players/${id}/teammates?season=${selected}`),
            getJsonSafe<PlayerTeammates>(`/v1/players/${id}/teammates`),
            getJsonSafe<PlayerPeers>(`/v1/players/${id}/peers?season=${selected}${peersQuery}`),
            getJsonSafe<PlayerCleanSheets>(`/v1/players/${id}/clean-sheets?season=${selected}`),
          ]);
  const peers = peersResult && peersResult.ok ? peersResult.data : null;
  const clean = cleanResult && cleanResult.ok ? cleanResult.data : null;
  const cleanRole = clean?.role ?? scouting?.role ?? player.position; // la de la temporada que se mira; la letra del jugador si esa no está
  const showClean = clean !== null && showsCleanSheets(cleanRole);
  const cleanBySeason = new Map((clean?.seasons ?? []).map((item) => [item.season, item.with]));
  const [found, fromList] =
    selected !== null && peers?.available && peers.role
      ? await Promise.all([
          companions.search
            ? getJsonSafe<PlayersData>(`/v1/seasons/${selected}/players?q=${encodeURIComponent(companions.search)}&role=${peers.role}&min_minutes=0&sort=minutes&order=desc&limit=8`)
            : null,
          companions.list.length > 0 ? getJsonSafe<PlayersData>(`/v1/seasons/${selected}/players?ids=${companions.list.join(",")}&role=${peers.role}&min_minutes=0&sort=minutes&order=desc&limit=50`) : null,
        ])
      : [null, null];
  const color = stats?.team?.color ?? player.team?.color ?? null;
  const per90 = (value: number | null | undefined) => (stats && stats.minutes && value !== null && value !== undefined ? number((value / stats.minutes) * 90, 2) : "—");
  const playerHref = `/jugadores/${params.slug}`;
  const club = stats?.team ?? player.team; // el equipo de la temporada que se mira, no el último en el que jugó

  return (
    <div>
      <Breadcrumb
        items={[
          { label: "Jugadores", href: `/jugadores${selected ? `?season=${selected}` : ""}` },
          ...(club ? [{ label: club.name, href: `/equipos/${slug(club.team_id, club.name)}${selected ? `?season=${selected}` : ""}` }] : []),
          { label: player.name },
        ]}
      />
      <header className="mb-5 flex flex-wrap items-center gap-5">
        <PlayerPhoto name={player.name} photo={player.photo} color={color} size={96} />
        <div className="min-w-0">
          <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight">
            {player.name}
            <ShortlistToggle id={player.player_id} name={player.name} />
          </h1>
          <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-muted">
            <span>{scouting?.role_label ?? (player.position ? (POSITION_LABEL[player.position] ?? player.position) : "Posición sin dato")}</span>
            {club ? (
              <>
                <span aria-hidden>·</span>
                <Link href={`/equipos/${slug(club.team_id, club.name)}${selected ? `?season=${selected}` : ""}`} className="flex items-center gap-1.5 hover:underline">
                  <Crest team={club} size={18} />
                  {club.name}
                </Link>
              </>
            ) : null}
          </p>
          {selected !== null ? (
            <nav aria-label={`Más sobre ${player.name}`} className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-sm">
              {scouting?.available ? (
                <Link href={playerCompareHref([id], selected)} className="text-muted underline hover:text-ink">
                  Comparar con otro jugador
                </Link>
              ) : null}
              {club ? (
                <Link href={catalogHref({ season: selected, equipo: club.team_id })} className="text-muted underline hover:text-ink">
                  Partidos de {club.name}
                </Link>
              ) : null}
              {club ? (
                <Link href={`/jugadores?season=${selected}&equipo=${club.team_id}`} className="text-muted underline hover:text-ink">
                  Compañeros de {club.name}
                </Link>
              ) : null}
              <Link href={`/liga/${selected}/Acumulada`} className="text-muted underline hover:text-ink">
                Tabla de {selected}
              </Link>
            </nav>
          ) : null}
        </div>
      </header>

      {seasons.length > 0 ? (
        <div className="mb-6">
          <Pills label="Temporada" items={seasonPills(seasons.map((item) => item.season), playerHref, selected, all)} />
        </div>
      ) : null}

      {stats === null ? (
        <p className="rounded-lg border border-dashed border-line p-6 text-muted">Sin datos de {player.name} en {searchParams.season ?? "ninguna temporada"}. Elige otra temporada.</p>
      ) : (
        <>
          <section aria-label={all ? "Resumen de todas las temporadas" : "Resumen de la temporada"} className={STAT_ROW}>
            <StatCard className={STAT_ROW_ITEM} label="Partidos" value={String(stats.matches)} />
            <StatCard className={STAT_ROW_ITEM} label="Minutos" value={number(stats.minutes)} />
            <StatCard className={STAT_ROW_ITEM} label="Goles" value={number(stats.goals)} hint={`${per90(stats.goals)} por 90`} />
            <StatCard className={STAT_ROW_ITEM} label="Asistencias" value={number(stats.assists)} hint={`${per90(stats.assists)} por 90`} />
            <StatCard className={STAT_ROW_ITEM} label="xG" value={number(stats.xg, 2)} hint={`${stats.shots} tiros`} />
            <StatCard className={STAT_ROW_ITEM} label="Goles − xG" value={signedNumber(stats.goals_minus_xg, 2)} tone={signTone(stats.goals_minus_xg, 2)} hint="sobre lo esperado" />
            <StatCard className={STAT_ROW_ITEM} label="Amarillas" value={stats.yellow_cards === null ? "—" : String(stats.yellow_cards)} hint={stats.yellow_cards === null ? "sin registro" : "registradas"} />
            <StatCard className={STAT_ROW_ITEM} label="Rojas" value={stats.red_cards === null ? "—" : String(stats.red_cards)} hint={stats.red_cards === null ? "sin registro" : "registradas"} />
          </section>

          <section className="mt-10" aria-labelledby="posiciones">
            <h2 id="posiciones" className="mb-1 text-lg font-semibold">
              Posiciones en la cancha
            </h2>
            {seasonPositions?.positions.length || careerPositions?.positions.length ? (
              <PositionPitch season={selected ?? latest} seasonData={seasonPositions} career={careerPositions} />
            ) : (
              <p className="text-muted">Sin posición promedio en esta temporada: la fuente no la trae.</p>
            )}
          </section>

          {scouting ? (
            <section className="mt-10" aria-labelledby="scouting">
              <h2 id="scouting" className="text-lg font-semibold">
                Perfil de scouting {selected}
              </h2>
              {scouting.available ? (
                <>
                  <p className="mb-4 mt-1 text-sm text-muted">
                    {[scouting.role_label ? `${scouting.role_label} (la posición con más minutos en ${scouting.season})` : null, scouting.age != null ? `${number(scouting.age, 0)} años` : null, scouting.height != null ? `${number(scouting.height)} cm` : null, `${number(scouting.minutes)} min`]
                      .filter(Boolean)
                      .join(" · ")}
                  </p>
                  <div className="grid grid-cols-1 gap-8 lg:grid-cols-3">
                    <div className="lg:col-span-2">
                      <PercentileBars scouting={scouting} />
                    </div>
                    <div>
                      <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted">Jugadores parecidos</h3>
                      <p className="mb-2 text-xs text-muted">Misma posición y temporada, perfil por 90 más cercano.</p>
                      <SimilarPlayers players={scouting.similar} season={scouting.season ?? selected!} />
                    </div>
                  </div>
                </>
              ) : (
                <p className="mt-2 text-sm text-muted">
                  {scouting.missing_reason === "no_role" ? "La fuente de datos no registró una posición para este jugador, así que no se calcula su perfil." : "Sin estadísticas de scouting en esta temporada."}
                </p>
              )}
            </section>
          ) : null}

          {all ? (
            <section className="mt-10" aria-labelledby="scouting">
              <h2 id="scouting" className="text-lg font-semibold">
                Perfil de scouting y parecidos
              </h2>
              <p className="mt-2 text-sm text-muted">Los percentiles y los jugadores parecidos se calculan dentro de cada temporada, así que no se suman. Elige una temporada para verlos.</p>
            </section>
          ) : null}

          {showClean && clean ? (
            <section className="mt-10" aria-labelledby="vallas">
              <h2 id="vallas" className="mb-1 text-lg font-semibold">
                Vallas invictas {scopeLabel}
              </h2>
              <CleanSheets data={clean} playerName={player.name} season={selected} />
            </section>
          ) : null}

          <section className="mt-10" aria-labelledby="companeros">
            <h2 id="companeros" className="mb-1 text-lg font-semibold">
              Con quién juega
            </h2>
            {(seasonMates?.ok && seasonMates.data.teammates.length > 0) || (careerMates?.ok && careerMates.data.teammates.length > 0) ? (
              <Teammates
                playerName={player.name}
                season={selected ?? latest}
                seasonData={seasonMates?.ok ? seasonMates.data : null}
                career={careerMates?.ok ? careerMates.data : null}
                initialScope={companions.scope}
              />
            ) : (
              <p className="text-muted">Sin compañeros con minutos en común {all ? "en ninguna temporada" : "esta temporada"}.</p>
            )}
          </section>

          {all ? null : (
            <section className="mt-10" aria-labelledby="parecidos">
              <h2 id="parecidos" className="mb-1 text-lg font-semibold">
                Frente a sus parecidos {selected}
              </h2>
              {peers && peers.available ? (
                <PeerCompare
                  peers={peers}
                  path={playerHref}
                  season={selected!}
                  view={companions}
                  found={found && found.ok ? found.data : null}
                  fromList={fromList && fromList.ok ? fromList.data : null}
                />
              ) : (
                <p className="text-muted">
                  {peers?.missing_reason === "no_role" ? "La fuente de datos no registró una posición para este jugador, así que no se compara." : "Sin estadísticas de scouting en esta temporada para comparar."}
                </p>
              )}
            </section>
          )}

          <section className="mt-10 grid grid-cols-1 gap-8 lg:grid-cols-2">
            <div>
              <h2 className="mb-3 text-lg font-semibold">Mapa de tiros {scopeLabel}</h2>
              {shots && shots.shots.length > 0 ? (
                <ShotMap
                  caption={`Tiros de ${player.name} ${inScope}`}
                  shots={shots.shots.map((shot) => ({ x: shot.x, y: shot.y, xg: shot.xg, is_goal: shot.is_goal, minute: shot.minute, shot_type: shot.shot_type, body_part: shot.body_part, situation: shot.situation, goal_mouth_y: shot.goal_mouth_y, goal_mouth_z: shot.goal_mouth_z, goal_mouth_zone: shot.goal_mouth_zone, label: shot.rival ? `vs ${shot.rival}${shot.date ? ` (${formatDate(shot.date)})` : ""}` : null }))}
                />
              ) : (
                <p className="text-muted">Sin tiros registrados {all ? "en ninguna temporada" : "en esta temporada"} ({shots?.missing_reason ?? "sin dato"}).</p>
              )}
            </div>
            <div>
              <h2 className="mb-3 text-lg font-semibold">Dónde jugó {scopeLabel}</h2>
              {heat && heat.total > 0 ? (
                <Heatmap cells={heat.cells} cols={heat.cols} rows={heat.rows} total={heat.total} matches={heat.matches} caption={`Heatmap de ${player.name} ${inScope}`} />
              ) : (
                <p className="text-muted">Sin heatmap en esta temporada: la fuente no lo trae.</p>
              )}
            </div>
          </section>
        </>
      )}

      {seasons.length > 0 ? (
        <section className="mt-10">
          <h2 className="mb-3 text-lg font-semibold">Por temporada</h2>
          <div className="overflow-x-auto rounded-lg border border-line bg-surface">
            <table className="w-full min-w-[640px] border-collapse text-sm">
              <caption className="sr-only">Estadísticas de {player.name} por temporada</caption>
              <thead>
                <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-muted">
                  <th scope="col" className="px-3 py-2">
                    Temporada
                  </th>
                  <th scope="col" className="px-2 py-2">
                    Equipo
                  </th>
                  {["PJ", "Min", "G", "A", "xG", "G − xG", "Am", "Roj", ...(showClean ? ["Vallas"] : [])].map((heading) => (
                    <th key={heading} scope="col" className="px-2 py-2 text-right">
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {seasons.map((item) => (
                  <tr key={item.season} className={`border-b border-line last:border-0 ${!all && item.season === selected ? "bg-accent/10" : ""}`}>
                    <td className="num px-3 py-2 font-medium">
                      <Link href={`${playerHref}?season=${item.season}`} className="hover:underline">
                        {item.season}
                      </Link>
                    </td>
                    <td className="px-2 py-2">{item.team?.name ?? "—"}</td>
                    <td className="num px-2 py-2 text-right">{item.matches}</td>
                    <td className="num px-2 py-2 text-right">{number(item.minutes)}</td>
                    <td className="num px-2 py-2 text-right">{number(item.goals)}</td>
                    <td className="num px-2 py-2 text-right">{number(item.assists)}</td>
                    <td className="num px-2 py-2 text-right">{number(item.xg, 2)}</td>
                    <td className={`num px-2 py-2 text-right font-medium ${TONE_CLASS[signTone(item.goals_minus_xg, 2) ?? "even"]}`}>{signedNumber(item.goals_minus_xg, 2)}</td>
                    <td className="num px-2 py-2 text-right" title="Amarillas de las fichas de los partidos">{number(item.yellow_cards)}</td>
                    <td className="num px-2 py-2 text-right" title="Rojas de las fichas de los partidos">{number(item.red_cards)}</td>
                    {showClean ? <td className="num px-2 py-2 text-right">{cleanBySeason.has(item.season) ? cleanBySeason.get(item.season)!.clean_sheets : "—"}</td> : null}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}

      {COMING_SOON.length > 0 ? (
        <section className="mt-10" aria-label="Próximamente">
          <h2 className="mb-3 text-lg font-semibold">Próximamente</h2>
          <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {COMING_SOON.map(([title, text]) => (
              <li key={title} className="rounded-lg border border-dashed border-line p-4 text-sm">
                <p className="font-semibold">{title}</p>
                <p className="mt-1 text-muted">{text}</p>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  );
}
