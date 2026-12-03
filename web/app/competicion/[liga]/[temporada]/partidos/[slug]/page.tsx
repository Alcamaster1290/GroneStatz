import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import Breadcrumb from "@/components/Breadcrumb";
import ClubLink from "@/components/competitions/ClubLink";
import { CardList, GoalList } from "@/components/competitions/GoalList";
import GapList from "@/components/competitions/GapList";
import MatchLineups from "@/components/competitions/MatchLineups";
import MethodNote from "@/components/MethodNote";
import SeriesCard from "@/components/competitions/SeriesCard";
import { getJson } from "@/lib/api";
import type { CompMatchDetail, SeriesGroup } from "@/lib/competitionTypes";
import { competitionHref, isLiga, LIGA_LABEL, matchesHref, NO_DATA, RATING_SCALE } from "@/lib/competitions";
import { formatDate } from "@/lib/format";

type Props = { params: { liga: string; temporada: string; slug: string } };

export function generateMetadata({ params }: Props): Metadata {
  return { title: `Partido · ${isLiga(params.liga) ? LIGA_LABEL[params.liga] : "Liga"} ${params.temporada}` };
}

export default async function CompetitionMatchPage({ params }: Props) {
  const season = Number(params.temporada);
  if (!isLiga(params.liga) || !Number.isInteger(season)) notFound();
  const liga = params.liga;
  const slug = decodeURIComponent(params.slug);
  const match = await getJson<CompMatchDetail>(`/v1/competiciones/${liga}/${season}/partidos/${encodeURIComponent(slug)}`);
  const label = LIGA_LABEL[liga];
  const home = match.home.club;
  const away = match.away.club;
  const scored = match.home.score !== null && match.away.score !== null;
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
            <p className="mt-1 text-xs text-muted">DT: {match.home.coach?.name ?? NO_DATA}</p>
          </div>
          <p className="num text-3xl font-semibold" aria-label={scored ? `Marcador ${match.home.score} a ${match.away.score}` : "Marcador sin dato"}>
            {scored ? `${match.home.score} – ${match.away.score}` : "– –"}
          </p>
          <div className="min-w-0">
            <ClubLink liga={liga} season={season} club={away} size={32} className="text-base" />
            <p className="mt-1 text-xs text-muted">DT: {match.away.coach?.name ?? NO_DATA}</p>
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
          </p>
        ) : null}
        {!match.has_sheet && !match.walkover ? <p className="mt-3 rounded bg-wash px-3 py-2 text-sm">{NO_DATA}: este partido no tiene hoja, así que faltan goles, alineaciones y tarjetas.</p> : null}
      </section>

      {series ? (
        <section aria-label="Serie" className="mb-6">
          <h2 className="mb-2 text-lg font-semibold">Serie · {match.group?.name}</h2>
          <div className="overflow-hidden rounded-lg border border-line bg-surface">
            <SeriesCard liga={liga} season={season} group={series} />
          </div>
        </section>
      ) : null}

      {match.has_sheet ? (
        <>
          <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
            <section aria-label="Goles">
              <h2 className="mb-2 text-lg font-semibold">Goles</h2>
              {match.goals.length === 0 ? <p className="text-sm text-muted">Sin goles registrados.</p> : <GoalList goals={match.goals} />}
            </section>
            <section aria-label="Tarjetas">
              <h2 className="mb-2 text-lg font-semibold">Tarjetas</h2>
              <CardList cards={match.cards} />
            </section>
          </div>

          <section aria-label="Alineaciones" className="mt-6">
            <h2 className="mb-1 text-lg font-semibold">Alineaciones</h2>
            <p className="mb-3 text-xs text-muted">
              {RATING_SCALE}: de 0 a 20; puede faltar. min (est.): minutos estimados a partir de entradas y salidas.
            </p>
            <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
              <MatchLineups club={home} players={match.lineups.home} />
              <MatchLineups club={away} players={match.lineups.away} />
            </div>
          </section>
        </>
      ) : null}

      <GapList gaps={match.gaps} />

      <MethodNote>
        <p>La nota va de 0 a 20; no todos los jugadores la tienen y, donde falta, se indica «{NO_DATA}».</p>
        <p>Los minutos son una estimación: un titular juega hasta su salida o hasta el 90; un suplente, desde su entrada. No incluyen el tiempo añadido.</p>
      </MethodNote>
    </div>
  );
}
