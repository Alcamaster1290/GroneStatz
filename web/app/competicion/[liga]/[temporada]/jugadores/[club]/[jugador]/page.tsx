import type { Metadata } from "next";
import { notFound } from "next/navigation";
import CompPlayerProfile from "@/components/competitions/CompPlayerProfile";
import { getJson } from "@/lib/api";
import type { CompetitionsIndex, CompPlayerView } from "@/lib/competitionTypes";
import { decodeSegment, playerApiPath } from "@/lib/competitionPlayers";
import { getOptional, isLiga, LIGA_LABEL } from "@/lib/competitions";

type Props = { params: { liga: string; temporada: string; club: string; jugador: string } };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const season = Number(params.temporada);
  const generic = { title: `Jugador · ${isLiga(params.liga) ? LIGA_LABEL[params.liga] : "Liga"} ${params.temporada}` };
  if (!isLiga(params.liga) || !Number.isInteger(season)) return generic; // la página responde 404; la metadata no debe fallar antes
  const view = await getOptional<CompPlayerView>(playerApiPath(params.liga, season, decodeSegment(params.club), decodeSegment(params.jugador))); // la misma petición que la página: Next la comparte
  return view ? { title: `${view.player.name} · ${view.club.name} · ${LIGA_LABEL[params.liga]} ${season}` } : generic;
}

/** Ficha de un jugador (la pareja jugador-club) en una temporada de Liga 2 o 3. `{jugador}` es el `player_key` codificado en la URL (lleva espacios). 404 si no jugó esa temporada. */
export default async function CompetitionPlayerPage({ params }: Props) {
  const season = Number(params.temporada);
  if (!isLiga(params.liga) || !Number.isInteger(season)) notFound();
  const liga = params.liga;
  const [data, index] = await Promise.all([
    getJson<CompPlayerView>(playerApiPath(liga, season, decodeSegment(params.club), decodeSegment(params.jugador))),
    getOptional<CompetitionsIndex>("/v1/competiciones"),
  ]);
  const withData = index?.ligas.find((item) => item.liga === liga)?.temporadas.map((item) => item.season) ?? [];
  return <CompPlayerProfile liga={liga} season={season} data={data} latest={withData.length ? Math.max(...withData) : season} />;
}
