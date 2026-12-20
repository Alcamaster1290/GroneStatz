import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import MethodNote from "@/components/MethodNote";
import AveragePositions from "@/components/AveragePositions";
import Breadcrumb from "@/components/Breadcrumb";
import Crest from "@/components/Crest";
import KeeperSaves from "@/components/KeeperSaves";
import { BallIcon, BootIcon, Cards, MoveText, Repeat } from "@/components/MatchIcons";
import MatchStats from "@/components/MatchStats";
import { ImportanceChip } from "@/components/MatchStrip";
import MomentumChart from "@/components/MomentumChart";
import MatchStretches from "@/components/MatchStretches";
import StintsTimeline from "@/components/StintsTimeline";
import PlayerPhoto from "@/components/PlayerPhoto";
import QuickLinks from "@/components/QuickLinks";
import ShotMap from "@/components/ShotMap";
import { getJson, getJsonSafe } from "@/lib/api";
import type { MatchStretches as MatchStretchesData } from "@/lib/matchStretchesTypes";
import { formatDate, meters, number, pct, slug } from "@/lib/format";
import { POSITION_LABEL } from "@/lib/labels";
import { catalogHref, matchHref } from "@/lib/matches";
import { calendarNotice, noteForMatch } from "@/lib/movements";
import { getMovements } from "@/lib/movementsApi";
import { resultNoteLine } from "@/lib/resultNote";
import { overrideView } from "@/lib/resultOverride";
import AdminFootnote from "@/components/AdminFootnote";
import AdminMark from "@/components/AdminMark";
import OfficialScore from "@/components/OfficialScore";
import { assignColors } from "@/lib/duelColors";
import { colorOutline, type DuelColors, forecastOddsText, keepersOf, MOMENTUM_WIDTH, momentumLayout, penaltiesText, simulateFromMatchHref, titleBeforeAfter, titleChangeText, tvMetrics } from "@/lib/matchView";
import { markersFrom, stintText, stintTitle } from "@/lib/stints";
import type { MatchCatalog, MatchDetail, MatchMomentumData, MatchPositionsData, MatchSide, MatchStatsData, MatchStintsData, StintPlayer } from "@/lib/types";

type Props = { params: { id: string } };

const AWARDED_TEXT = "Resultado de oficio, fijado por la federación.";

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const id = Number(params.id);
  if (!Number.isInteger(id)) return { title: "Partido" };
  const { match } = await getJson<MatchDetail>(`/v1/matches/${id}`);
  return { title: `${match.home.team?.name} ${match.home.score ?? "–"}–${match.away.score ?? "–"} ${match.away.team?.name}` };
}

/** El torneo con que la API rotula los partidos de las llaves de fin de año (semifinales y final): no tienen fecha, tabla ni importancia. */
const KNOCKOUT = "Fase final";

function SideSummary({ side, label, knockout, title }: { side: MatchSide; label: string; knockout: boolean; title: { before: number; after: number | null } | null }) {
  return (
    <div className="rounded-lg border border-line bg-surface p-4">
      <p className="text-xs uppercase tracking-wide text-muted">{label}</p>
      <p className="mt-1 flex items-center gap-2 font-semibold">
        <Crest team={side.team} size={24} />
        {side.team?.name}
      </p>
      <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-sm">
        <dt className="text-muted">Formación declarada</dt>
        <dd className="num">
          {side.formation ?? "—"}
          {side.defenders_ok === false ? (
            <span className="ml-1 text-loss" title="El número de defensas de los 11 titulares no coincide con el de la formación declarada" aria-label="no coincide el número de defensas">
              ⚠
            </span>
          ) : null}
        </dd>
        <dt className="text-muted">xG del partido</dt>
        <dd className="num">{number(side.xg, 2)}</dd>
        {knockout ? null : (
          <>
            <dt className="text-muted">Importancia</dt>
            <dd>
              <ImportanceChip importance={side.importance} />
            </dd>
            {title ? (
              <>
                <dt className="text-muted" title="Probabilidad de ganar el torneo justo antes del partido y justo después">
                  Prob. de título antes → después
                </dt>
                <dd className="num">{titleChangeText(title)}</dd>
              </>
            ) : (
              <>
                <dt className="text-muted">Prob. de título después</dt>
                <dd className="num">{pct(side.p_title_after)}</dd>
              </>
            )}
          </>
        )}
      </dl>
    </div>
  );
}

const SWAPPED_NOTE = "color distinto al de su club para no confundirlo con el rival";

/** Quién es cada color en las barras, el impulso y las posiciones: el del club en el Excel base, o uno distinto si se confundía con el rival. El color nunca es lo único que lo dice: van el escudo y el nombre. */
function DuelLegend({ home, away, colors, awaySwapped }: { home: MatchSide; away: MatchSide; colors: DuelColors; awaySwapped: boolean }) {
  const dot = (color: string) => <span aria-hidden className="inline-block h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: color, boxShadow: `0 0 0 1px ${colorOutline(color)}` }} />;
  return (
    <p className="mb-2 flex flex-wrap items-center gap-x-5 gap-y-1 text-sm">
      <span className="flex items-center gap-1.5 font-semibold">
        {dot(colors.home)} <Crest team={home.team} size={18} />
        <span className="text-ink">{home.team?.name}</span> <span className="text-xs font-normal text-muted">local</span>
      </span>
      <span className="flex items-center gap-1.5 font-semibold" title={awaySwapped ? SWAPPED_NOTE : undefined}>
        {dot(colors.away)} <Crest team={away.team} size={18} />
        <span className="text-ink">{away.team?.name}</span> <span className="text-xs font-normal text-muted">visita</span>
        {awaySwapped ? <span className="text-xs font-normal text-muted"> · {SWAPPED_NOTE}</span> : null}
      </span>
    </p>
  );
}

function Empty({ children }: { children: React.ReactNode }) {
  return <p className="rounded-lg border border-dashed border-line p-5 text-muted">{children}</p>;
}

export default async function MatchPage({ params }: Props) {
  const id = Number(params.id);
  if (!Number.isInteger(id)) notFound();
  const { match, shots, players } = await getJson<MatchDetail>(`/v1/matches/${id}`);
  const { home, away } = match;
  const knockout = match.tournament === KNOCKOUT;
  const tournamentParam = knockout ? "" : `&torneo=${match.tournament}`; // la fase final no es un torneo de la tabla: sin filtro
  const teamLink = (team: MatchSide["team"]) => (team ? `/equipos/${slug(team.team_id, team.name)}?season=${match.season}${tournamentParam}` : "#");
  // los demás partidos de la misma fecha, para pasar de uno a otro sin volver al catálogo
  const [round, statsResult, momentumResult, positionsResult, stintsResult, stretchesResult, movements] = await Promise.all([
    match.round_number !== null && !knockout
      ? getJson<MatchCatalog>(`/v1/seasons/${match.season}/matches?tournament=${match.tournament}&round=${match.round_number}&sort=date&order=asc&limit=30`)
      : Promise.resolve(null),
    getJsonSafe<MatchStatsData>(`/v1/matches/${id}/stats`),
    getJsonSafe<MatchMomentumData>(`/v1/matches/${id}/momentum`),
    getJsonSafe<MatchPositionsData>(`/v1/matches/${id}/positions`),
    getJsonSafe<MatchStintsData>(`/v1/matches/${id}/stints`), // si falla o el partido no trae minutos, la ficha sigue sin esa parte
    getJsonSafe<MatchStretchesData>(`/v1/matches/${id}/stretches`), // idem para la banda de tramos
    getMovements("liga-1", match.season), // sin movimientos o con la API caída, la ficha sigue igual
  ]);
  const resultNote = resultNoteLine(match.result_note); // el motivo y la fuente del resultado administrativo, si el partido los trae
  const override = overrideView(match.result_override); // el resultado oficial con el de cancha tachado, si una resolución lo cambió (el marcador guardado ya es el oficial)
  const notice = calendarNotice(match.calendar_status, resultNote ? null : noteForMatch(movements, String(match.match_id)), AWARDED_TEXT); // anulado, aplazado o de oficio, con el motivo si un movimiento lo cita (y la nota propia no lo dice ya)
  const stats = statsResult.ok && statsResult.data.available ? statsResult.data : null;
  const momentum = momentumResult.ok && momentumResult.data.available ? momentumResult.data : null;
  const positions = positionsResult.ok && positionsResult.data.available ? positionsResult.data : null;
  const stints = stintsResult.ok && stintsResult.data.available ? stintsResult.data : null;
  const stretches = stretchesResult.ok && stretchesResult.data.available ? stretchesResult.data : null;
  const stintOf = new Map((stints ? [...stints.players.home, ...stints.players.away] : []).map((item) => [item.player_id, item] as [number, StintPlayer]));
  const markers = markersFrom(stints, shots);
  const momentumScale = momentum ? momentumLayout(momentum.points, momentum.max_abs ?? 0, MOMENTUM_WIDTH, 220).xMax : 91;
  const homeId = home.team?.team_id;
  const awayId = away.team?.team_id;
  const [homePaint, awayPaint] = assignColors([home.team?.color, away.team?.color]);
  const colors: DuelColors = { home: homePaint.color, away: awayPaint.color };
  const homeName = home.team?.name ?? "Local";
  const awayName = away.team?.name ?? "Visita";
  const headline = stats ? tvMetrics(stats.groups) : [];
  const odds = knockout ? null : forecastOddsText(match.forecast); // lo que decía el modelo antes del partido; sin predicción (o con una API anterior) no se muestra nada
  const simulateHref = knockout ? null : simulateFromMatchHref(match);

  return (
    <div>
      <Breadcrumb
        items={
          knockout
            ? [
                { label: "Liga 1", href: `/liga/${match.season}/Clausura` },
                { label: `Llaves finales ${match.season}`, href: `/simulador?season=${match.season}&torneo=Llaves` },
                { label: `${home.team?.name} contra ${away.team?.name}` },
              ]
            : [
                { label: "Liga 1", href: `/liga/${match.season}/${match.tournament}` },
                { label: `${match.tournament} ${match.season}`, href: `/liga/${match.season}/${match.tournament}` },
                { label: match.round_number !== null ? `Fecha ${match.round_number}` : "Partidos", href: catalogHref({ season: match.season, torneo: match.tournament, fecha: match.round_number ?? undefined }) },
                { label: `${home.team?.name} contra ${away.team?.name}` },
              ]
        }
      />
      <p className="text-sm text-muted">
        {knockout ? `Liga 1 · Llaves finales ${match.season}` : `Liga 1 · ${match.tournament} ${match.season} · fecha ${match.round_number ?? "—"}`} · {formatDate(match.date)}
      </p>
      <h1 className="sr-only">
        {home.team?.name} contra {away.team?.name}
      </h1>
      <div className="my-4 grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-2 rounded-lg border border-line bg-surface p-3 sm:gap-4 sm:p-5">
        <Link href={teamLink(home.team)} className="flex min-w-0 flex-col-reverse items-center gap-2 text-center text-base font-semibold hover:underline sm:flex-row sm:justify-end sm:gap-3 sm:text-right sm:text-2xl">
          <span className="min-w-0 break-words">{home.team?.name}</span>
          <Crest team={home.team} size={48} />
        </Link>
        {override ? (
          <OfficialScore view={override} scoreClassName="text-3xl sm:text-4xl" />
        ) : (
          <p className="num text-3xl font-semibold sm:text-4xl" aria-label={`Marcador ${home.score ?? "sin dato"} a ${away.score ?? "sin dato"}`}>
            {home.score ?? "–"} – {away.score ?? "–"}
            {penaltiesText(match.penalties) ? <span className="num mt-1 block text-center text-xs font-normal text-muted">{penaltiesText(match.penalties)}</span> : null}
          </p>
        )}
        <Link href={teamLink(away.team)} className="flex min-w-0 flex-col items-center gap-2 text-center text-base font-semibold hover:underline sm:flex-row sm:gap-3 sm:text-left sm:text-2xl">
          <Crest team={away.team} size={48} />
          <span className="min-w-0 break-words">{away.team?.name}</span>
        </Link>
      </div>
      {odds ? (
        <p className="num mb-2 text-center text-sm text-muted" title="Probabilidades del Elo con lo jugado hasta justo antes del partido: 1 gana el local, X empate, 2 gana la visita. No es el resultado.">
          {odds}
          {match.forecast?.as_of_estimated ? " · fecha estimada" : ""}
        </p>
      ) : null}
      <p className="text-sm text-muted">
        {match.estadio ?? "Estadio sin dato"}
        {match.ciudad ? `, ${match.ciudad}` : ""} · {match.altitude_m !== null ? `a ${meters(match.altitude_m)}` : "altitud sin dato"} · árbitro: {match.arbitro ?? "sin dato"}
      </p>
      {notice ? (
        <p role="note" className="mt-2 rounded bg-wash px-3 py-2 text-sm">
          {notice}
          {match.calendar_status === "annulled" ? <span className="block text-muted">No cuenta en ninguna tabla.</span> : null}
        </p>
      ) : null}
      {resultNote ? (
        <p className="mt-2 text-xs text-muted">
          <span className="font-semibold">{resultNote.label}:</span> {resultNote.text}
        </p>
      ) : null}

      {homeId !== undefined && awayId !== undefined ? (
        <QuickLinks
          label="Más partidos de estos equipos"
          className="mt-3"
          items={[
            { label: "Partidos entre ambos", title: `Los partidos entre ambos en ${match.season}`, href: catalogHref({ season: match.season, equipo: homeId, rival: awayId }), icon: "partidos" },
            { label: `Partidos de ${home.team?.name}`, title: `Todos los de ${home.team?.name}`, href: catalogHref({ season: match.season, equipo: homeId }), icon: "partidos" },
            { label: `Partidos de ${away.team?.name}`, title: `Todos los de ${away.team?.name}`, href: catalogHref({ season: match.season, equipo: awayId }), icon: "partidos" },
            { label: "Comparar a los dos clubes", href: `/comparador/clubes?season=${match.season}&a=${homeId}&b=${awayId}${tournamentParam}`, icon: "comparar" },
            ...(knockout
              ? [{ label: "Ver las llaves finales", href: `/simulador?season=${match.season}&torneo=Llaves`, icon: "llaves" as const }]
              : simulateHref
                ? [
                    {
                      label: "Simular desde este partido",
                      title: "Simular el torneo desde la fecha anterior a este partido, sin fijar los resultados reales",
                      href: simulateHref,
                      icon: "simulador" as const,
                    },
                  ]
                : []),
          ]}
        />
      ) : null}

      <section className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-2">
        <SideSummary side={home} label="Local" knockout={knockout} title={titleBeforeAfter(match.forecast, "home")} />
        <SideSummary side={away} label="Visita" knockout={knockout} title={titleBeforeAfter(match.forecast, "away")} />
      </section>

      <nav aria-label="En esta página" className="mt-6 flex flex-wrap gap-x-4 gap-y-1 border-y border-line py-2 text-sm">
        {[
          ["transmision", "En la transmisión"],
          ["impulso", "Impulso"],
          ["tiros", "Tiros y xG"],
          ["posiciones", "Posiciones"],
          ["estadisticas", "Todas las estadísticas"],
          ["arqueros", "Arqueros"],
          ["jugadores", "Jugadores"],
          ...(round && round.rows.length > 1 ? [["fecha", `Fecha ${match.round_number}`]] : []),
        ].map(([anchor, label]) => (
          <a key={anchor} href={`#${anchor}`} className="text-muted underline hover:text-ink">
            {label}
          </a>
        ))}
      </nav>

      <section className="mt-8 scroll-mt-4" id="transmision" aria-labelledby="transmision-titulo">
        <h2 id="transmision-titulo" className="mb-1 text-lg font-semibold">
          En la transmisión
        </h2>
        {stats && headline.length > 0 ? (
          <div className="max-w-3xl">
            <DuelLegend home={home} away={away} colors={colors} awaySwapped={awayPaint.swapped} />
            <MatchStats metrics={headline} label="Estadísticas de la transmisión" colors={colors} />
            {!stats.detailed ? <p className="mt-2 text-xs text-muted">Solo estadísticas básicas: faltan atajadas, pases, duelos y defensa.</p> : null}
          </div>
        ) : (
          <Empty>Este partido no tiene estadísticas de equipo en el origen.</Empty>
        )}
      </section>

      <section className="mt-10 scroll-mt-4" id="impulso" aria-labelledby="impulso-titulo">
        <h2 id="impulso-titulo" className="mb-1 text-lg font-semibold">
          Quién llevó el partido
        </h2>
        <div className="max-w-[936px]">
          {momentum ? (
            <div className="sm:pl-[11rem]">
              <MomentumChart data={momentum} home={homeName} away={awayName} markers={markers} colors={colors} />
            </div>
          ) : (
            <Empty>Este partido no tiene curva de impulso en el origen.</Empty>
          )}
          {stints ? <StintsTimeline data={stints} home={homeName} away={awayName} season={match.season} xMax={momentumScale} colors={colors} /> : null}
          {stretches ? <MatchStretches data={stretches} xMax={momentumScale} colors={colors} home={homeName} away={awayName} /> : null}
        </div>
      </section>

      <section className="mt-10 scroll-mt-4" id="tiros">
        <h2 className="mb-3 text-lg font-semibold">Tiros y xG</h2>
        {shots.length === 0 ? (
          <p className="text-muted">Este partido no tiene mapa de tiros en el origen.</p>
        ) : (
          <div className="grid grid-cols-1 gap-8 md:grid-cols-2">
            {([true, false] as const).map((isHome) => (
              <ShotMap
                key={String(isHome)}
                caption={`Tiros de ${(isHome ? home : away).team?.name}`}
                shots={shots.filter((shot) => shot.is_home === isHome).map((shot) => ({ x: shot.x, y: shot.y, xg: shot.xg, is_goal: shot.is_goal, minute: shot.minute, label: shot.player_name, shot_type: shot.shot_type, body_part: shot.body_part, situation: shot.situation, goal_mouth_y: shot.goal_mouth_y, goal_mouth_z: shot.goal_mouth_z, goal_mouth_zone: shot.goal_mouth_zone }))}
              />
            ))}
          </div>
        )}
      </section>

      <section className="mt-10 scroll-mt-4" id="posiciones" aria-labelledby="posiciones-titulo">
        <h2 id="posiciones-titulo" className="mb-1 text-lg font-semibold">
          Posiciones promedio
        </h2>
        <p className="mb-3 text-sm text-muted">Dónde jugó cada uno en promedio, con el número de su camiseta.</p>
        {positions ? (
          <>
            <DuelLegend home={home} away={away} colors={colors} awaySwapped={awayPaint.swapped} />
            <AveragePositions data={positions} home={homeName} away={awayName} colors={colors} />
          </>
        ) : (
          <Empty>Este partido no tiene posiciones promedio en el origen.</Empty>
        )}
      </section>

      <section className="mt-10 scroll-mt-4" id="estadisticas" aria-labelledby="estadisticas-titulo">
        <h2 id="estadisticas-titulo" className="mb-1 text-lg font-semibold">
          Todas las estadísticas
        </h2>
        <MethodNote>
          <p>Estadísticas de equipo de la fuente de datos por grupo y xG de nuestro modelo. Un guion es que el partido no trae ese dato.</p>
          <p>La fuente omite lo que vale cero; aquí se cuenta como 0 solo en los partidos con estadísticas detalladas. Si menos es mejor (faltas, tarjetas, pérdidas), la barra más corta gana.</p>
        </MethodNote>
        {stats ? (
          <>
            <DuelLegend home={home} away={away} colors={colors} awaySwapped={awayPaint.swapped} />
            <div className="lg:columns-2 lg:gap-x-12">
              {stats.groups.map((group) => (
                <section key={group.group} aria-label={group.group} className="mb-6 break-inside-avoid">
                  <h3 className="border-b border-line pb-1 text-xs font-semibold uppercase tracking-wide text-muted">{group.group}</h3>
                  <MatchStats metrics={group.metrics} label={group.group} colors={colors} />
                </section>
              ))}
            </div>
          </>
        ) : (
          <Empty>Este partido no tiene estadísticas de equipo en el origen.</Empty>
        )}
      </section>

      <section className="mt-10 scroll-mt-4" id="arqueros" aria-labelledby="arqueros-titulo">
        <h2 id="arqueros-titulo" className="mb-3 text-lg font-semibold">
          Arqueros
        </h2>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <KeeperSaves team={home.team} keepers={keepersOf(players, homeId)} season={match.season} />
          <KeeperSaves team={away.team} keepers={keepersOf(players, awayId)} season={match.season} />
        </div>
      </section>

      <section className="mt-10 scroll-mt-4" id="jugadores">
        <h2 className="mb-3 text-lg font-semibold">Jugadores</h2>
        {players.length === 0 ? (
          <p className="text-muted">Este partido no tiene estadísticas de jugadores en el origen.</p>
        ) : (
          <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
            {[home, away].map((side) => (
              <div key={side.team?.team_id} className="relative overflow-x-auto rounded-lg border border-line bg-surface">
                <table className="w-full min-w-[420px] border-collapse text-sm">
                  <caption className="px-3 py-2 text-left font-semibold">{side.team?.name}</caption>
                  <thead>
                    <tr className="border-y border-line text-left text-xs uppercase tracking-wide text-muted">
                      <th scope="col" className="px-3 py-1.5">
                        Jugador
                      </th>
                      {["Min", ...(stints ? ["Entró/Salió"] : []), "G", "A"].map((heading) => (
                        <th key={heading} scope="col" className="px-2 py-1.5 text-right">
                          {heading}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {players
                      .filter((player) => player.team_id === side.team?.team_id)
                      .map((player) => (
                        <tr key={player.player_id} className="border-b border-line last:border-0">
                          <td className="px-3 py-1.5">
                            <Link href={`/jugadores/${slug(player.player_id, player.name)}?season=${match.season}`} className="flex items-center gap-2 hover:underline">
                              <PlayerPhoto name={player.name} photo={player.photo} color={side.team?.color} size={26} />
                              <span className="break-words">{player.name}</span>
                              <span className="text-xs text-muted">{player.position ? (POSITION_LABEL[player.position] ?? player.position) : ""}</span>
                              <Cards player={stintOf.get(player.player_id)} />
                            </Link>
                          </td>
                          <td className="num px-2 py-1.5 text-right">{number(player.minutesplayed)}</td>
                          {stints ? (
                            <td className="num px-2 py-1.5 text-right text-xs" title={stintOf.has(player.player_id) ? stintTitle(stintOf.get(player.player_id)!) : undefined}>
                              {stintOf.has(player.player_id) && stintText(stintOf.get(player.player_id)!).move ? <MoveText move={stintText(stintOf.get(player.player_id)!).move} /> : "—"}
                            </td>
                          ) : null}
                          {/* quien no entró no tiene goles ni asistencias que mostrar: un 0 sería un dato inventado */}
                          <td className="num px-2 py-1.5 text-right">
                            {(player.minutesplayed ?? 0) > 0 ? (player.goals ?? 0) > 0 ? <Repeat count={player.goals!} label={player.goals === 1 ? "gol" : "goles"}><BallIcon /></Repeat> : <span className="text-muted">{number(player.goals)}</span> : "—"}
                          </td>
                          <td className="num px-2 py-1.5 text-right">
                            {(player.minutesplayed ?? 0) > 0 ? (player.assists ?? 0) > 0 ? <Repeat count={player.assists!} label={player.assists === 1 ? "asistencia" : "asistencias"}><BootIcon /></Repeat> : <span className="text-muted">{number(player.assists)}</span> : "—"}
                          </td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
            ))}
          </div>
        )}
      </section>

      {round && round.rows.length > 1 ? (
        <section className="mt-10 scroll-mt-4" id="fecha" aria-labelledby="fecha-titulo">
          <h2 id="fecha-titulo" className="mb-3 text-lg font-semibold">
            Fecha {match.round_number} del {match.tournament}
          </h2>
          <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {round.rows.map((other) => (
              <li key={other.match_id}>
                <Link
                  href={matchHref(other.match_id, match.season)}
                  aria-current={other.match_id === id ? "page" : undefined}
                  className={`flex items-center justify-between gap-2 rounded-lg border px-3 py-2 text-sm hover:border-accent ${other.match_id === id ? "border-accent bg-accent/10 font-semibold" : "border-line bg-surface"}`}
                >
                  <span className="flex min-w-0 items-center gap-1.5">
                    <Crest team={other.home} size={18} />
                    <span className="break-words">{other.home.name}</span>
                  </span>
                  <span className="num shrink-0 font-semibold">
                    {other.home_score !== null && other.away_score !== null ? `${other.home_score} – ${other.away_score}` : "vs"}
                    <AdminMark override={other.result_override} />
                  </span>
                  <span className="flex min-w-0 items-center justify-end gap-1.5">
                    <span className="break-words">{other.away.name}</span>
                    <Crest team={other.away} size={18} />
                  </span>
                </Link>
              </li>
            ))}
          </ul>
          <AdminFootnote rows={round.rows} />
        </section>
      ) : null}
    </div>
  );
}
