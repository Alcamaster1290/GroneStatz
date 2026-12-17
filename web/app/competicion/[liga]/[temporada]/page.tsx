import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import Breadcrumb from "@/components/Breadcrumb";
import MethodNote from "@/components/MethodNote";
import MovementsBlock from "@/components/MovementsBlock";
import Pills from "@/components/Pills";
import StatCard from "@/components/StatCard";
import GroupTable from "@/components/competitions/GroupTable";
import SeriesCard from "@/components/competitions/SeriesCard";
import { getJson } from "@/lib/api";
import type { CompetitionsIndex, CompMatchList, CompSeasonView } from "@/lib/competitionTypes";
import { competitionHref, defaultPhase, getOptional, isLiga, LIGA_LABEL, matchesHref, matchHref, NO_DATA } from "@/lib/competitions";
import { formatDate, number } from "@/lib/format";
import { badgesByClubKey } from "@/lib/movements";
import { getMovements } from "@/lib/movementsApi";
import { first, type RawSearch } from "@/lib/players";

type Props = { params: { liga: string; temporada: string }; searchParams: RawSearch };

export function generateMetadata({ params }: Props): Metadata {
  return { title: `${isLiga(params.liga) ? LIGA_LABEL[params.liga] : "Liga"} ${params.temporada}` };
}

export default async function CompetitionSeasonPage({ params, searchParams }: Props) {
  const season = Number(params.temporada);
  if (!isLiga(params.liga) || !Number.isInteger(season)) notFound();
  const liga = params.liga;
  const [view, index, latest, movements] = await Promise.all([
    getJson<CompSeasonView>(`/v1/competiciones/${liga}/${season}`),
    getJson<CompetitionsIndex>("/v1/competiciones"),
    getOptional<CompMatchList>(`/v1/competiciones/${liga}/${season}/partidos?limit=1`),
    getMovements(liga, season), // sin movimientos o con la API caída, la página sigue igual
  ]);
  const last = latest?.rows[0];
  const seasons = index.ligas.find((item) => item.liga === liga)?.temporadas ?? [];
  const info = seasons.find((item) => item.season === season);
  const asked = first(searchParams.fase);
  const phaseKey = view.phases.some((phase) => phase.phase === asked) ? (asked as string) : defaultPhase(view.phases);
  const phase = view.phases.find((item) => item.phase === phaseKey);
  const label = LIGA_LABEL[liga];
  const badges = badgesByClubKey(movements); // el movimiento más grave de cada club, junto a su nombre en las tablas

  return (
    <div>
      <Breadcrumb items={[{ label, href: `/${liga}/${seasons[0]?.season ?? season}` }, { label: String(season) }]} />
      <header className="mb-5">
        <h1 className="text-2xl font-semibold tracking-tight">
          {label} · {season}
        </h1>
        <p className="mt-1 text-sm text-muted">Datos hasta el {formatDate(view.data_as_of)}</p>
        <nav aria-label="Más sobre la temporada" className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-sm">
          <Link href={matchesHref(liga, season)} className="text-muted underline hover:text-ink">
            Todos los partidos
          </Link>
          {phase ? (
            <Link href={matchesHref(liga, season, { fase: phase.phase })} className="text-muted underline hover:text-ink">
              Partidos de {phase.name}
            </Link>
          ) : null}
          {last ? (
            <Link href={matchHref(liga, season, last.slug)} className="text-muted underline hover:text-ink">
              Último partido: {last.home?.name ?? NO_DATA} contra {last.away?.name ?? NO_DATA}
            </Link>
          ) : null}
        </nav>
      </header>

      <MovementsBlock data={movements} season={season} />

      <div className="mb-5 space-y-3">
        <Pills label="Temporada" items={seasons.map((item) => ({ label: String(item.season), href: competitionHref(liga, item.season), active: item.season === season }))} />
        {view.phases.length > 1 ? (
          <Pills label="Fase" items={view.phases.map((item) => ({ label: item.name, href: competitionHref(liga, season, item.phase === defaultPhase(view.phases) ? undefined : item.phase), active: item.phase === phaseKey }))} />
        ) : null}
      </div>

      {info ? (
        <section aria-label="Resumen" className="mb-5 grid grid-cols-3 gap-3">
          <StatCard label="Clubes" value={info.n_clubs === null ? NO_DATA : number(info.n_clubs)} />
          <StatCard label="Partidos" value={info.n_matches === null ? NO_DATA : number(info.n_matches)} hint={info.n_expected !== null ? `de ${number(info.n_expected)} esperados` : undefined} />
          <StatCard label="Con hoja de partido" value={info.n_with_sheet === null ? NO_DATA : number(info.n_with_sheet)} hint="alineaciones, goles y tarjetas" />
        </section>
      ) : null}

      {phase ? (
        <section aria-label={phase.name}>
          <h2 className="mb-3 text-lg font-semibold">{phase.name}</h2>
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
            {phase.groups.map((group) => (
              <article key={group.group} aria-labelledby={`g-${group.group}`} className="min-w-0 overflow-hidden rounded-lg border border-line bg-surface">
                <header className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 border-b border-line px-3 py-2">
                  <h3 id={`g-${group.group}`} className="font-semibold">
                    {group.name}
                  </h3>
                  <p className="text-xs text-muted">
                    <span className="num">{group.n_matches ?? 0}</span> de <span className="num">{group.n_expected ?? 0}</span> partidos
                    {group.gaps > 0 ? (
                      <>
                        {" · "}
                        <span className="num">{group.gaps}</span> {group.gaps === 1 ? "hueco" : "huecos"} en los datos
                      </>
                    ) : null}
                  </p>
                </header>
                {group.kind === "tabla" ? <GroupTable liga={liga} season={season} group={group} badges={badges} /> : <SeriesCard liga={liga} season={season} group={group} movements={movements} />}
              </article>
            ))}
          </div>
        </section>
      ) : (
        <p className="rounded-lg border border-dashed border-line p-6 text-muted">Esta temporada no tiene fases con datos.</p>
      )}

      <MethodNote>
        <p>{view.note}.</p>
        <p>Un ◆ junto a los puntos marca un ajuste (descuento o bonificación); su motivo figura bajo la tabla. Los partidos «de oficio» cuentan 3-0; algunos tienen hoja y otros no.</p>
      </MethodNote>
    </div>
  );
}
