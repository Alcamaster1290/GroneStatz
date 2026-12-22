import type { Metadata } from "next";
import { notFound, redirect } from "next/navigation";
import CompPlayersIndex from "@/components/competitions/CompPlayersIndex";
import { getJsonSafe } from "@/lib/api";
import type { CompetitionsIndex, CompPlayersView } from "@/lib/competitionTypes";
import { parsePlayersView, playersApiQuery, playersHref } from "@/lib/competitionPlayers";
import { getOptional, isLiga, LIGA_LABEL } from "@/lib/competitions";
import type { RawSearch } from "@/lib/players";
import { PREVIEW_SEASON, previewFor, seasonTabs } from "@/lib/previewSeason";

type Props = { params: { liga: string; temporada: string }; searchParams: RawSearch };

export function generateMetadata({ params }: Props): Metadata {
  return { title: `Jugadores · ${isLiga(params.liga) ? LIGA_LABEL[params.liga] : "Liga"} ${params.temporada}` };
}

/** Jugadores de una temporada de Liga 2 o 3: búsqueda, club, minutos mínimos y orden por la URL (formulario GET), resultado renderizado en el servidor. */
export default async function CompetitionPlayersPage({ params, searchParams }: Props) {
  const season = Number(params.temporada);
  if (!isLiga(params.liga) || !Number.isInteger(season)) notFound();
  const liga = params.liga;
  const view = parsePlayersView(searchParams);
  const index = await getOptional<CompetitionsIndex>("/v1/competiciones");
  const withData = index?.ligas.find((item) => item.liga === liga)?.temporadas.map((item) => item.season) ?? [];
  const comingSoon = season === PREVIEW_SEASON && previewFor(liga, season, withData) !== null;
  // cambiar de año conserva la búsqueda y el orden, pero no el club (otra temporada tiene otros clubes) ni la página
  const tabs = seasonTabs(liga, withData)
    .filter((tab) => !tab.preview || comingSoon)
    .map((tab) => ({ label: String(tab.season), href: playersHref(liga, tab.season, { ...view, club: "", page: 1 }), active: tab.season === season }));
  const latest = withData.length ? Math.max(...withData) : season;

  const result = comingSoon ? null : await getJsonSafe<CompPlayersView>(`/v1/competiciones/${liga}/${season}/jugadores?${playersApiQuery(view)}`);
  if (result && !result.ok && result.status === 404 && !view.club) notFound(); // sin filtro de club, un 404 es que la temporada no existe
  if (result?.ok && result.data.page.total > 0 && result.data.page.page > result.data.page.pages) redirect(playersHref(liga, season, { ...view, page: result.data.page.pages })); // ?pagina=999: la última
  return <CompPlayersIndex liga={liga} season={season} latest={latest} tabs={tabs} view={view} result={result} />;
}
