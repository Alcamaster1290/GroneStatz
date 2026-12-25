import type { Metadata } from "next";
import { notFound } from "next/navigation";
import CompClubsIndex from "@/components/competitions/CompClubsIndex";
import { getJson } from "@/lib/api";
import type { CompClubsView, CompetitionsIndex } from "@/lib/competitionTypes";
import { clubsHref, parseClubsView } from "@/lib/competitionPlayers";
import { getOptional, isLiga, LIGA_LABEL } from "@/lib/competitions";
import type { RawSearch } from "@/lib/players";
import { PREVIEW_SEASON, previewFor, seasonTabs } from "@/lib/previewSeason";

type Props = { params: { liga: string; temporada: string }; searchParams: RawSearch };

export function generateMetadata({ params }: Props): Metadata {
  return { title: `Clubes · ${isLiga(params.liga) ? LIGA_LABEL[params.liga] : "Liga"} ${params.temporada}` };
}

/** Clubes de una temporada de Liga 2 o 3: una tabla, ordenada en el servidor con `?orden=` y `?dir=` (un valor desconocido se ignora). */
export default async function CompetitionClubsPage({ params, searchParams }: Props) {
  const season = Number(params.temporada);
  if (!isLiga(params.liga) || !Number.isInteger(season)) notFound();
  const liga = params.liga;
  const view = parseClubsView(searchParams);
  const index = await getOptional<CompetitionsIndex>("/v1/competiciones");
  const withData = index?.ligas.find((item) => item.liga === liga)?.temporadas.map((item) => item.season) ?? [];
  const comingSoon = season === PREVIEW_SEASON && previewFor(liga, season, withData) !== null;
  // como en Partidos y Estadísticas: las pestañas de año son las temporadas con datos; 2027 (por empezar) solo aparece si se llega a su página por la URL
  const tabs = seasonTabs(liga, withData)
    .filter((tab) => !tab.preview || comingSoon)
    .map((tab) => ({ label: String(tab.season), href: clubsHref(liga, tab.season, view), active: tab.season === season }));
  const latest = withData.length ? Math.max(...withData) : season;
  const data = comingSoon ? null : await getJson<CompClubsView>(`/v1/competiciones/${liga}/${season}/clubes`); // 404 de la API (temporada sin datos): 404 de la página
  return <CompClubsIndex liga={liga} season={season} latest={latest} tabs={tabs} data={data} view={view} />;
}
