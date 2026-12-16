import type { Metadata } from "next";
import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import Breadcrumb from "@/components/Breadcrumb";
import Pills from "@/components/Pills";
import CompetitionFilters from "@/components/competitions/CompetitionFilters";
import CompetitionMatchList from "@/components/competitions/CompetitionMatchList";
import { getJson, getJsonSafe } from "@/lib/api";
import type { CompClub, CompMatchList, CompSeasonView, CompetitionsIndex } from "@/lib/competitionTypes";
import { compMatchesParams, competitionHref, isLiga, LIGA_LABEL, matchesHref, parseCompMatchesView } from "@/lib/competitions";
import { number } from "@/lib/format";
import type { MovementsData } from "@/lib/movements";
import { first, type RawSearch } from "@/lib/players";

type Props = { params: { liga: string; temporada: string }; searchParams: RawSearch };

export function generateMetadata({ params }: Props): Metadata {
  return { title: `Partidos · ${isLiga(params.liga) ? LIGA_LABEL[params.liga] : "Liga"} ${params.temporada}` };
}

export default async function CompetitionMatchesPage({ params, searchParams }: Props) {
  const season = Number(params.temporada);
  if (!isLiga(params.liga) || !Number.isInteger(season)) notFound();
  const liga = params.liga;
  const view = parseCompMatchesView(searchParams);
  const [seasonView, index, movementsResult] = await Promise.all([
    getJson<CompSeasonView>(`/v1/competiciones/${liga}/${season}`),
    getJson<CompetitionsIndex>("/v1/competiciones"),
    getJsonSafe<MovementsData>(`/v1/movimientos?liga=${liga}&season=${season}`), // sin movimientos o con la API caída, la lista sigue igual
  ]);
  const movements = movementsResult.ok ? movementsResult.data : null;
  const seasons = index.ligas.find((item) => item.liga === liga)?.temporadas ?? [];

  const query = new URLSearchParams(Object.entries({ fase: view.fase, grupo: view.grupo, club: view.club, desde: view.desde, hasta: view.hasta, pag: String(view.pag) }).filter(([, value]) => value));
  const result = await getJsonSafe<CompMatchList>(`/v1/competiciones/${liga}/${season}/partidos?${query}`);

  const clubs = new Map<string, CompClub>();
  for (const phase of seasonView.phases) for (const group of phase.groups) for (const row of group.kind === "tabla" ? group.table.map((item) => item.club) : group.clubs) if (row) clubs.set(row.key, row);
  const phaseNames = Object.fromEntries(seasonView.phases.map((phase) => [phase.phase, phase.name]));
  const groupNames = Object.fromEntries(seasonView.phases.flatMap((phase) => phase.groups.map((group) => [`${phase.phase}/${group.group}`, group.name])));
  const label = LIGA_LABEL[liga];
  const pageHref = (pag: number) => matchesHref(liga, season, compMatchesParams({ ...view, pag }));
  if (result.ok && result.data.total > 0 && result.data.pag > result.data.paginas) redirect(pageHref(result.data.paginas)); // ?pag=999 lleva a la última página en vez de «39921–39920»
  const rawSince = first(searchParams.desde);
  const rawUntil = first(searchParams.hasta);
  const droppedUntil = Boolean(rawSince && rawUntil && !view.hasta && rawUntil < rawSince); // «hasta» anterior a «desde»: se ignora, y se dice

  return (
    <div>
      <Breadcrumb items={[{ label, href: `/${liga}/${seasons[0]?.season ?? season}` }, { label: String(season), href: competitionHref(liga, season) }, { label: "Partidos" }]} />
      <header className="mb-5">
        <h1 className="text-2xl font-semibold tracking-tight">
          Partidos · {label} {season}
        </h1>
      </header>
      <div className="mb-4">
        <Pills label="Temporada" items={seasons.map((item) => ({ label: String(item.season), href: matchesHref(liga, item.season), active: item.season === season }))} />
      </div>

      <CompetitionFilters liga={liga} season={season} view={view} phases={seasonView.phases} clubs={[...clubs.values()].sort((a, b) => a.name.localeCompare(b.name, "es"))} />

      {droppedUntil ? (
        <p className="mb-3 text-sm text-muted" role="status">
          La fecha «hasta» es anterior a «desde», así que se ignoró.
        </p>
      ) : null}

      {!result.ok ? (
        <p role="alert" className="rounded-lg border border-loss/40 bg-loss/10 px-4 py-3 text-sm">
          Los filtros no son válidos: {result.detail}.{" "}
          <Link href={matchesHref(liga, season)} className="underline">
            Limpiar los filtros
          </Link>
        </p>
      ) : (
        <>
          <p className="mb-3 text-sm text-muted" aria-live="polite">
            {result.data.total === 0
              ? "Ningún partido cumple los filtros"
              : `${number((result.data.pag - 1) * result.data.limit + 1)}–${number((result.data.pag - 1) * result.data.limit + result.data.rows.length)} de ${number(result.data.total)} partidos`}
          </p>
          {result.data.rows.length > 0 ? (
            <CompetitionMatchList liga={liga} season={season} rows={result.data.rows} phaseNames={phaseNames} groupNames={groupNames} movements={movements} />
          ) : (
            <p className="rounded-lg border border-dashed border-line p-6 text-muted">
              No hay partidos con esos filtros. Quita alguno o{" "}
              <Link href={matchesHref(liga, season)} className="underline">
                limpia los filtros
              </Link>
              .
            </p>
          )}
          {result.data.paginas > 1 ? (
            <nav aria-label="Páginas" className="mt-3 flex items-center justify-between text-sm">
              {result.data.pag > 1 ? (
                <Link href={pageHref(result.data.pag - 1)} className="btn btn-secondary">
                  ← Anterior
                </Link>
              ) : (
                <span />
              )}
              <span className="text-muted">
                Página <span className="num">{result.data.pag}</span> de <span className="num">{result.data.paginas}</span>
              </span>
              {result.data.pag < result.data.paginas ? (
                <Link href={pageHref(result.data.pag + 1)} className="btn btn-secondary">
                  Siguiente →
                </Link>
              ) : (
                <span />
              )}
            </nav>
          ) : null}
        </>
      )}
    </div>
  );
}
