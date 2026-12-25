import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import Breadcrumb from "@/components/Breadcrumb";
import ClubLink from "@/components/competitions/ClubLink";
import EstimatedXI from "@/components/EstimatedXI";
import { CardList, GoalList } from "@/components/competitions/GoalList";
import GapList from "@/components/competitions/GapList";
import MatchPlayers from "@/components/competitions/MatchPlayers";
import PensMark from "@/components/competitions/PensMark";
import { MoveLegend } from "@/components/MatchIcons";
import MethodNote from "@/components/MethodNote";
import SeriesCard from "@/components/competitions/SeriesCard";
import SideSummary from "@/components/competitions/SideSummary";
import StintsTimeline from "@/components/StintsTimeline";
import { getJson } from "@/lib/api";
import type { CompMatchDetail, SeriesGroup } from "@/lib/competitionTypes";
import { stintsFromLineups } from "@/lib/competitionStints";
import { competitionHref, getOptional, isLiga, labelWithPens, LIGA_LABEL, matchesHref, matchPens, matchTitle, NO_DATA } from "@/lib/competitions";
import { assignColors } from "@/lib/duelColors";
import { formatDate } from "@/lib/format";
import type { DuelColors } from "@/lib/matchView";
import { calendarNotice, noteForMatch } from "@/lib/movements";
import { getMovements } from "@/lib/movementsApi";
import { resultNoteLine } from "@/lib/resultNote";
import { overrideNoticeFor, overrideView } from "@/lib/resultOverride";
import { xiForMatch } from "@/lib/xi";
import OfficialScore from "@/components/OfficialScore";

type Props = { params: { liga: string; temporada: string; slug: string } };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const season = Number(params.temporada);
  const generic = { title: `Partido · ${isLiga(params.liga) ? LIGA_LABEL[params.liga] : "Liga"} ${params.temporada}` };
  if (!isLiga(params.liga) || !Number.isInteger(season)) return generic; // la página responde 404; la metadata no debe fallar antes
  const match = await getOptional<CompMatchDetail>(`/v1/competiciones/${params.liga}/${season}/partidos/${encodeURIComponent(decodeURIComponent(params.slug))}`); // la misma petición que la página: Next la comparte
  return match ? { title: matchTitle(match, params.liga, season) } : generic;
}

export default async function CompetitionMatchPage({ params }: Props) {
  const season = Number(params.temporada);
  if (!isLiga(params.liga) || !Number.isInteger(season)) notFound();
  const liga = params.liga;
  const slug = decodeURIComponent(params.slug);
  const [match, movements] = await Promise.all([
    getJson<CompMatchDetail>(`/v1/competiciones/${liga}/${season}/partidos/${encodeURIComponent(slug)}`),
    getMovements(liga, season), // sin movimientos o con la API caída, la hoja sigue igual
  ]);
  const resultNote = resultNoteLine(match.result_note); // el motivo y la fuente del walkover, si el partido los trae
  const override = overrideView(match.result_override); // el resultado oficial con el de cancha tachado, si una resolución lo cambió (`home.score` sigue siendo el de cancha)
  const overrideText = overrideNoticeFor(override, match.walkover, match.has_sheet); // el aviso de por qué está tachado; un walkover ya tiene el suyo
  const note = resultNote ? null : noteForMatch(movements, match.slug); // el motivo, solo si algún movimiento cita este partido (y la nota propia no lo dice ya)
  const notice = calendarNotice(match.calendar_status, note); // aplazado o anulado; el de oficio ya tiene su texto
  const label = LIGA_LABEL[liga];
  const home = match.home.club;
  const away = match.away.club;
  const scored = match.home.score !== null && match.away.score !== null;
  const pens = matchPens(match);
  const stints = match.has_sheet ? stintsFromLineups(match.lineups.home, match.lineups.away, match.cards, { home: home?.key, away: away?.key }) : null;
  const [homePaint, awayPaint] = assignColors([home?.color, away?.color]);
  const colors: DuelColors = { home: homePaint.color, away: awayPaint.color };
  const xi = xiForMatch(match); // la alineación estimada de cada club (`null` en el club que la ficha no alcanza); `null` entero sin ficha o sin estimación de ningún club: no se pinta la sección ni el enlace
  const lastMinute = stints ? Math.max(90, ...[...stints.players.home, ...stints.players.away].flatMap((player) => [player.minute_in ?? 0, player.minute_out ?? 0])) : 90;
  const series = match.series && match.group ? ({ ...match.series, group: match.group.group, name: match.group.name, kind: "serie", legs: match.series.matches.length, n_expected: match.series.matches.length, n_matches: match.series.matches.length, gaps: 0, clubs: [] } satisfies SeriesGroup) : null;

  return (
    <div>
      <Breadcrumb
        items={[
          { label, href: competitionHref(liga, season) },
          { label: String(season), href: competitionHref(liga, season) },
          { label: "Partidos", href: matchesHref(liga, season) },
          { label: `${home?.name ?? "Local"} – ${away?.name ?? "Visita"}` },
        ]}
      />
      <header className="mb-5">
        <h1 className="text-2xl font-semibold tracking-tight">
          {home?.name ?? NO_DATA} contra {away?.name ?? NO_DATA}
        </h1>
        <p className="mt-1 text-sm text-muted">
          <span className="num">{formatDate(match.date)}</span>
          {match.date_ok === false ? <span className="ml-2 rounded bg-[color:var(--warn)]/15 px-1.5 py-0.5 text-xs font-semibold text-[color:var(--warn)]">Fecha por confirmar</span> : null}
          {" · "}
          <Link href={competitionHref(liga, season, match.phase.phase)} className="underline hover:text-ink">
            {match.phase.name}
          </Link>
          {match.group ? ` · ${match.group.name}` : ""}
        </p>
      </header>

      <section aria-label="Marcador" className="mb-6 rounded-lg border border-line bg-surface px-4 py-4">
        <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-3">
          <div className="min-w-0 text-right">
            <ClubLink liga={liga} season={season} club={home} size={32} className="text-base sm:justify-end sm:text-right" />
          </div>
          {override ? (
            <OfficialScore view={override} scoreClassName="text-3xl" />
          ) : (
            <p className="num text-center text-3xl font-semibold" aria-label={labelWithPens(scored ? `Marcador ${match.home.score} a ${match.away.score}` : "Marcador sin dato", pens?.home, pens?.away)}>
              {scored ? `${match.home.score} – ${match.away.score}` : "– –"}
              <PensMark home={pens?.home} away={pens?.away} className="text-xs" />
            </p>
          )}
          <div className="min-w-0">
            <ClubLink liga={liga} season={season} club={away} size={32} className="text-base" />
          </div>
        </div>
        <dl className="mt-4 grid grid-cols-1 gap-x-6 gap-y-1 border-t border-line pt-3 text-sm sm:grid-cols-2">
          <div className="flex gap-2">
            <dt className="text-muted">Sede:</dt>
            <dd>{match.venue ?? NO_DATA}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="text-muted">Árbitro:</dt>
            <dd>{match.referee ?? NO_DATA}</dd>
          </div>
        </dl>
        {match.walkover ? (
          <p className="mt-3 rounded bg-wash px-3 py-2 text-sm">
            {match.has_sheet ? "Partido adjudicado de oficio (3-0): el resultado se dio por decisión del torneo; se muestran las alineaciones de la hoja que existe." : "Partido adjudicado de oficio (3-0): no tiene hoja, goles ni alineaciones."}
            {note ? ` ${note}` : ""}
          </p>
        ) : null}
        {overrideText ? <p className="mt-3 rounded bg-wash px-3 py-2 text-sm">{overrideText}</p> : null}
        {notice ? <p className="mt-3 rounded bg-wash px-3 py-2 text-sm">{notice}</p> : null}
        {resultNote ? (
          <p className="mt-2 text-xs text-muted">
            <span className="font-semibold">{resultNote.label}:</span> {resultNote.text}
          </p>
        ) : null}
        {!match.has_sheet && !match.walkover && notice === null ? <p className="mt-3 rounded bg-wash px-3 py-2 text-sm">{NO_DATA}: este partido no tiene hoja, así que faltan goles, alineaciones y tarjetas.</p> : null}
      </section>

      {series ? (
        <section aria-label="Serie" className="mb-6">
          <h2 className="mb-2 text-lg font-semibold">Serie · {match.group?.name}</h2>
          <div className="overflow-hidden rounded-lg border border-line bg-surface">
            <SeriesCard liga={liga} season={season} group={series} movements={movements} />
          </div>
        </section>
      ) : null}

      {match.has_sheet && stints ? (
        <>
          <section aria-label="Resumen por club" className="mb-6 grid grid-cols-1 gap-4 md:grid-cols-2">
            <SideSummary liga={liga} season={season} label="Local" club={home} coach={match.home.coach?.name ?? null} score={match.home.score} players={match.lineups.home} />
            <SideSummary liga={liga} season={season} label="Visita" club={away} coach={match.away.coach?.name ?? null} score={match.away.score} players={match.lineups.away} />
          </section>

          <nav aria-label="En esta página" className="mb-6 flex flex-wrap gap-x-4 gap-y-1 border-y border-line py-2 text-sm">
            {[
              ["goles", "Goles y tarjetas"],
              ["minutos", "Minutos en cancha"],
              ["jugadores", "Jugadores"],
              ...(xi ? [["alineacion", "Alineación estimada"]] : []),
            ].map(([anchor, label]) => (
              <a key={anchor} href={`#${anchor}`} className="text-muted underline hover:text-ink">
                {label}
              </a>
            ))}
          </nav>

          <div id="goles" className="grid scroll-mt-4 grid-cols-1 gap-6 md:grid-cols-2">
            <section aria-label="Goles">
              <h2 className="mb-2 text-lg font-semibold">Goles</h2>
              {match.goals.length === 0 ? <p className="text-sm text-muted">Sin goles registrados.</p> : <GoalList goals={match.goals} />}
            </section>
            <section aria-label="Tarjetas">
              <h2 className="mb-2 text-lg font-semibold">Tarjetas</h2>
              <CardList cards={match.cards} />
            </section>
          </div>

          <section id="minutos" aria-label="Minutos en cancha" className="mt-10 scroll-mt-4">
            <div className="max-w-[936px]">
              <StintsTimeline
                data={stints}
                home={home?.name ?? "Local"}
                away={away?.name ?? "Visita"}
                season={season}
                xMax={lastMinute}
                colors={colors}
                playerHref={() => null}
                intro={
                  <>
                    <MoveLegend />. Los minutos salen de las entradas y salidas de la hoja del partido.
                  </>
                }
              />
            </div>
          </section>

          <section id="jugadores" className="mt-10 scroll-mt-4">
            <h2 className="mb-3 text-lg font-semibold">Jugadores</h2>
            <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
              <MatchPlayers club={home} players={match.lineups.home} stints={stints.players.home} />
              <MatchPlayers club={away} players={match.lineups.away} stints={stints.players.away} />
            </div>
          </section>

          {xi ? (
            <section id="alineacion" aria-label="Alineación estimada" className="mt-10 scroll-mt-4">
              <h2 className="mb-2 flex flex-wrap items-center gap-x-2 text-lg font-semibold">
                Alineación estimada
                <span className="rounded border border-line-strong px-1.5 py-0.5 text-xs font-medium text-muted">Estimación</span>
              </h2>
              <EstimatedXI home={{ name: home?.name ?? "Local", xi: xi.home }} away={{ name: away?.name ?? "Visita", xi: xi.away }} colors={colors} />
            </section>
          ) : null}
        </>
      ) : null}

      <GapList gaps={match.gaps} />

      <MethodNote>
        <p>Minutos jugados: un titular juega hasta su salida o hasta el 90; un suplente, desde su entrada. No incluyen el tiempo añadido.</p>
        <p>Los datos del partido (goles, tarjetas, alineaciones y cambios) salen de la hoja del partido; donde falta algo se indica «{NO_DATA}».</p>
      </MethodNote>
    </div>
  );
}
