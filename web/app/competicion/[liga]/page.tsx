import { notFound, redirect } from "next/navigation";
import type { CompetitionsIndex } from "@/lib/competitionTypes";
import { competitionHref, getOptional, isLiga } from "@/lib/competitions";
import { defaultSeason } from "@/lib/previewSeason";

/** `/liga-2` y `/liga-3` a secas llevan a la temporada por defecto: 2027 (por empezar) mientras la API no la liste; después, la última (la URL pública es la de siempre: el rewrite la mapea aquí). */
export default async function LeagueRoot({ params }: { params: { liga: string } }) {
  if (!isLiga(params.liga)) notFound();
  const index = await getOptional<CompetitionsIndex>("/v1/competiciones");
  const season = defaultSeason(params.liga, index?.ligas.find((item) => item.liga === params.liga)?.temporadas.map((item) => item.season) ?? []);
  if (season === null) notFound();
  redirect(competitionHref(params.liga, season));
}
