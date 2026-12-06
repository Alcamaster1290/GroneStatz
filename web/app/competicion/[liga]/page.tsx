import { notFound, redirect } from "next/navigation";
import type { CompetitionsIndex } from "@/lib/competitionTypes";
import { competitionHref, getOptional, isLiga, latestSeason } from "@/lib/competitions";

/** `/liga-2` y `/liga-3` a secas llevan a la última temporada de la liga (la URL pública es la de siempre: el rewrite la mapea aquí). */
export default async function LeagueRoot({ params }: { params: { liga: string } }) {
  if (!isLiga(params.liga)) notFound();
  const index = await getOptional<CompetitionsIndex>("/v1/competiciones");
  const season = index ? latestSeason(index, params.liga) : null;
  if (season === null) notFound();
  redirect(competitionHref(params.liga, season));
}
