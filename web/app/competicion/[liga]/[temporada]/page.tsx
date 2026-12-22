import type { Metadata } from "next";
import { notFound } from "next/navigation";
import Breadcrumb from "@/components/Breadcrumb";
import ChampionStage from "@/components/ChampionStage";
import MethodNote from "@/components/MethodNote";
import MovementsBlock from "@/components/MovementsBlock";
import Pills, { type PillItem } from "@/components/Pills";
import PreviewSeason from "@/components/PreviewSeason";
import QuickLinks from "@/components/QuickLinks";
import StatCard from "@/components/StatCard";
import GroupTable from "@/components/competitions/GroupTable";
import SeriesCard from "@/components/competitions/SeriesCard";
import { getJson } from "@/lib/api";
import type { CompetitionsIndex, CompKeepers, CompMatchList, CompScorers, CompSeasonView, Liga } from "@/lib/competitionTypes";
import { competitionHref, defaultPhase, getOptional, isLiga, LIGA_LABEL, matchesHref, matchHref, NO_DATA } from "@/lib/competitions";
import { formatDate, number } from "@/lib/format";
import { badgesByClubKey } from "@/lib/movements";
import { getMovements } from "@/lib/movementsApi";
import { LEADERS_SIZE, leadersCompetition } from "@/lib/leaders";
import { podiumCompetition } from "@/lib/podium";
import { PREVIEW_SEASON, previewFor, seasonTabs } from "@/lib/previewSeason";
import { first, type RawSearch } from "@/lib/players";

type Props = { params: { liga: string; temporada: string }; searchParams: RawSearch };

export function generateMetadata({ params }: Props): Metadata {
  return { title: `${isLiga(params.liga) ? LIGA_LABEL[params.liga] : "Liga"} ${params.temporada}` };
}

/** Las temporadas de una liga que la API ya lista; sin respuesta, ninguna (la vista previa de 2027 no depende de la API). */
async function seasonsWithData(liga: string): Promise<number[]> {
  const index = await getOptional<CompetitionsIndex>("/v1/competiciones");
  return index?.ligas.find((item) => item.liga === liga)?.temporadas.map((item) => item.season) ?? [];
}

/** Las pestañas de año de una liga: las temporadas de la API y, mientras esta no la liste, 2027 como una más. */
function seasonItems(liga: Liga, withData: number[], current: number): PillItem[] {
  return seasonTabs(liga, withData).map((tab) => ({ label: String(tab.season), href: competitionHref(liga, tab.season), active: tab.season === current }));
}

export default async function CompetitionSeasonPage({ params, searchParams }: Props) {
  const season = Number(params.temporada);
  if (!isLiga(params.liga) || !Number.isInteger(season)) notFound();
  const liga = params.liga;
  // la temporada que todavía no empieza no tiene datos en la API: se muestra lo que ya se sabe, hasta que la API la liste
  const withData = season === PREVIEW_SEASON ? await seasonsWithData(liga) : [];
  const preview = season === PREVIEW_SEASON ? previewFor(liga, season, withData) : null;
  if (preview) return <PreviewSeason preview={preview} tabs={seasonItems(liga, withData, season)} />;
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
  const podium = podiumCompetition(view, movements); // solo con la final decidida; si no, nada
  const [scorers, keepers] = podium
    ? await Promise.all([getOptional<CompScorers>(`/v1/competiciones/${liga}/${season}/goleadores?limit=5`), getOptional<CompKeepers>(`/v1/competiciones/${liga}/${season}/porterias-a-cero?limit=5`)])
    : [null, null]; // solo con podio; una petición sin respuesta no rompe la página (sin arqueros queda la nota de las asistencias)
  const leaders = leadersCompetition(scorers, LEADERS_SIZE, keepers);

  return (
    <div>
      <Breadcrumb items={[{ label, href: `/${liga}/${seasons[0]?.season ?? season}` }, { label: String(season) }]} />
      <header className="mb-5">
        <h1 className="text-2xl font-semibold tracking-tight">
          {label} · {season}
        </h1>
        <p className="mt-1 text-sm text-muted">Datos hasta el {formatDate(view.data_as_of)}</p>
        <QuickLinks
          label="Más sobre la temporada"
          className="mt-3"
          items={[
            { label: "Todos los partidos", href: matchesHref(liga, season), icon: "partidos" },
            ...(phase ? [{ label: `Partidos de ${phase.name}`, href: matchesHref(liga, season, { fase: phase.phase }), icon: "partidos" as const }] : []),
            ...(last
              ? [{ label: "Último partido", title: `Último partido: ${last.home?.name ?? NO_DATA} contra ${last.away?.name ?? NO_DATA}`, href: matchHref(liga, season, last.slug), icon: "ficha" as const }]
              : []),
          ]}
        />
      </header>

      {podium ? <ChampionStage podium={podium} leaders={leaders} /> : null}

      <MovementsBlock data={movements} season={season} />

      <div className="mb-5 space-y-4">
        <Pills label="Temporada" items={seasonItems(liga, seasons.map((item) => item.season), season)} />
        {view.phases.length > 1 ? (
          <Pills variant="tabs" label="Fase" items={view.phases.map((item) => ({ label: item.name, href: competitionHref(liga, season, item.phase === defaultPhase(view.phases) ? undefined : item.phase), active: item.phase === phaseKey }))} />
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
