import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import MethodNote from "@/components/MethodNote";
import CompareTabs from "@/components/CompareTabs";
import Crest from "@/components/Crest";
import Pills from "@/components/Pills";
import PlayerCompareTable, { SWAPPED_TITLE, playerColors } from "@/components/PlayerCompareTable";
import PlayerPhoto from "@/components/PlayerPhoto";
import RadarChart from "@/components/RadarChart";
import { CompareShortlistLink } from "@/components/Shortlist";
import { getJson, getJsonSafe } from "@/lib/api";
import { MAX_COMPARED, parsePlayerCompare, playerCompareHref, playerCompareParams } from "@/lib/compare";
import { number, slug } from "@/lib/format";
import { POSITION_LABEL, ROLE_SHORT } from "@/lib/labels";
import type { RawSearch } from "@/lib/players";
import { href } from "@/lib/query";
import type { ComparePlayersData, PlayerRow, PlayersData, SeasonInfo } from "@/lib/types";

export const metadata: Metadata = { title: "Comparador de jugadores" };

const BASE = "/comparador/jugadores";

export default async function ComparadorJugadoresPage({ searchParams }: { searchParams: RawSearch }) {
  const { seasons } = await getJson<{ seasons: SeasonInfo[] }>("/v1/seasons");
  const view = parsePlayerCompare(searchParams, seasons[0].season);
  if (!seasons.some((item) => item.season === view.season)) notFound();

  // los jugadores elegidos, en el orden pedido (la API los devuelve por minutos)
  const chosenRows =
    view.ids.length > 0 ? (await getJson<PlayersData>(`/v1/seasons/${view.season}/players?ids=${view.ids.join(",")}&min_minutes=0&limit=${MAX_COMPARED}`)).rows : [];
  const byId = new Map(chosenRows.map((row) => [row.player_id, row]));
  const chosen = view.ids.map((id) => byId.get(id)).filter((row): row is PlayerRow => row !== undefined);
  const missing = view.ids.length - chosen.length;
  const colors = playerColors(chosen);
  const role = chosen[0]?.role ?? null;

  const comparison = chosen.length >= 2 ? await getJsonSafe<ComparePlayersData>(`/v1/seasons/${view.season}/compare/players?ids=${chosen.map((row) => row.player_id).join(",")}`) : null;
  const results =
    view.q && chosen.length < MAX_COMPARED
      ? (await getJson<PlayersData>(`/v1/seasons/${view.season}/players?q=${encodeURIComponent(view.q)}&min_minutes=0&sort=minutes&order=desc&limit=8${role ? `&role=${role}` : ""}`)).rows.filter((row) => !view.ids.includes(row.player_id))
      : null;
  const without = (id: number) => playerCompareHref(view.ids.filter((value) => value !== id), view.season);

  return (
    <div>
      <header className="mb-5">
        <h1 className="text-2xl font-semibold tracking-tight">Comparador · Jugadores {view.season}</h1>
      </header>

      <nav aria-label="Pantallas relacionadas" className="mb-4 flex flex-wrap gap-x-5 gap-y-1 text-sm">
        <Link href={`/jugadores?season=${view.season}`} className="text-muted underline hover:text-ink">
          Todos los jugadores de {view.season}
        </Link>
        <Link href={`/jugadores/lista?season=${view.season}${view.ids.length ? `&ids=${view.ids.join(",")}` : ""}`} className="text-muted underline hover:text-ink">
          Lista corta
        </Link>
        <Link href={`/liga/${view.season}/Acumulada`} className="text-muted underline hover:text-ink">
          Tabla de {view.season}
        </Link>
      </nav>

      <div className="mb-6 space-y-3">
        <CompareTabs active="jugadores" season={view.season} />
        <Pills label="Temporada" items={seasons.map((item) => ({ label: String(item.season), href: href(BASE, playerCompareParams({ season: item.season, ids: [], q: "" })), active: item.season === view.season }))} />
      </div>

      <section aria-label="Jugadores elegidos" className="mb-4">
        {chosen.length > 0 ? (
          <ul className="mb-3 flex flex-wrap gap-3">
            {chosen.map((player) => (
              <li key={player.player_id} title={colors.get(player.player_id)!.swapped ? SWAPPED_TITLE : undefined} className="flex items-center gap-2 rounded-lg border border-line bg-surface py-2 pl-3 pr-2" style={{ borderLeft: `4px solid ${colors.get(player.player_id)!.color}` }}>
                <PlayerPhoto name={player.name} photo={player.photo} color={player.team?.color} size={32} />
                <span className="min-w-0">
                  <Link href={`/jugadores/${slug(player.player_id, player.name)}?season=${view.season}`} className="block text-sm font-medium hover:underline">
                    {player.name}
                  </Link>
                  <span className="flex items-center gap-1 text-xs text-muted">
                    {player.team ? (
                      <Link href={`/equipos/${slug(player.team.team_id, player.team.name)}?season=${view.season}`} className="flex items-center gap-1 hover:underline">
                        <Crest team={player.team} size={12} />
                        {player.team.name}
                      </Link>
                    ) : null}
                    <span>
                      · {player.role ? ROLE_SHORT[player.role] : "—"} · {number(player.minutes)} min
                    </span>
                  </span>
                </span>
                <Link href={without(player.player_id)} aria-label={`Quitar a ${player.name}`} className="ml-1 rounded px-2 py-1 text-lg leading-none text-muted hover:text-ink">
                  ×
                </Link>
              </li>
            ))}
          </ul>
        ) : null}
        {missing > 0 ? <p className="mb-2 text-sm text-muted">{missing === 1 ? "Un jugador de la lista no tiene" : `${missing} jugadores de la lista no tienen`} estadísticas en {view.season} y se dejó fuera.</p> : null}

        {chosen.length < MAX_COMPARED ? (
          <form method="get" action={BASE} className="flex flex-wrap items-end gap-3">
            <input type="hidden" name="season" value={view.season} />
            {view.ids.length > 0 ? <input type="hidden" name="ids" value={view.ids.join(",")} /> : null}
            <label className="flex min-w-[14rem] flex-1 flex-col gap-1 text-xs uppercase tracking-wide text-muted">
              {chosen.length === 0 ? "Buscar un jugador" : `Agregar otro jugador${role ? ` (${POSITION_LABEL[role].toLowerCase()})` : ""}`}
              <input type="search" name="q" defaultValue={view.q} maxLength={80} placeholder="Nombre del jugador" className="field" />
            </label>
            <button type="submit" className="btn btn-primary">
              Buscar
            </button>
            <CompareShortlistLink season={view.season} />
          </form>
        ) : null}

        {results !== null ? (
          results.length === 0 ? (
            <p className="mt-3 text-sm text-muted">
              Ningún jugador{role ? ` de esa posición` : ""} coincide con «{view.q}» en {view.season}.
            </p>
          ) : (
            <ul className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4" aria-label="Resultados de la búsqueda">
              {results.map((player) => (
                <li key={player.player_id}>
                  <Link
                    href={playerCompareHref([...view.ids, player.player_id], view.season)}
                    className="flex items-center gap-2 rounded-lg border border-line bg-surface p-2 hover:border-accent"
                    aria-label={`Agregar a ${player.name} a la comparación`}
                  >
                    <PlayerPhoto name={player.name} photo={player.photo} color={player.team?.color} size={32} />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-medium">{player.name}</span>
                      <span className="flex items-center gap-1 truncate text-xs text-muted">
                        {player.team ? <Crest team={player.team} size={12} /> : null}
                        {player.team?.name} · {player.role ? ROLE_SHORT[player.role] : "—"} · {number(player.minutes)} min
                      </span>
                    </span>
                    <span aria-hidden className="text-lg text-accent">
                      +
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )
        ) : null}
      </section>

      {comparison === null ? (
        <p className="rounded-lg border border-dashed border-line p-6 text-muted">
          {chosen.length === 0 ? "Busca al primer jugador y luego agrega al menos uno más de su misma posición." : "Agrega al menos un jugador más de la misma posición para ver la comparación."}
        </p>
      ) : !comparison.ok ? (
        <p className="rounded-lg border border-dashed border-line p-6 text-muted" role="alert">
          {comparison.detail}
        </p>
      ) : (
        <section aria-label="Comparación">
          <h2 className="mb-2 text-lg font-semibold tracking-tight">Radar</h2>
          <div className="mb-8 rounded-lg border border-line bg-surface p-3">
            <RadarChart data={comparison.data} colors={colors} />
          </div>
          <h2 className="mb-2 text-lg font-semibold tracking-tight">Comparación completa</h2>
          <PlayerCompareTable data={comparison.data} colors={colors} />
          <MethodNote>
            <p>
              Percentil frente a los {comparison.data.role_label.toLowerCase()}s de {comparison.data.season} con al menos {number(comparison.data.min_minutes)} minutos (la raya marca el 50); más alto siempre es mejor, incluso donde menos es mejor. Se resalta al mejor
              de cada fila por percentil.
            </p>
            <p>
              Radar: cada eje va de 0 a 100 y es el promedio de los percentiles de sus métricas frente al mismo grupo. Tiro (goles, xG, tiros), Pase (asistencias, xA, pases clave, pases y su precisión), Regate (regates, conducciones, despojos, faltas recibidas), Defensa (entradas,
              intercepciones, despejes, bloqueos, faltas cometidas) e Intensidad (recuperaciones y duelos ganados). Resistencia es la carga de minutos (minutos totales y por partido jugado), no una medida física: la distancia y los sprints solo se registran por equipo. El polígono punteado es el
              promedio del grupo; un eje sin métricas para la posición no se dibuja.
            </p>
            <p>Quien no llega a los minutos mínimos aparece con sus cifras y sin percentil. Una métrica que la fuente no registró en {comparison.data.season} no aparece.</p>
          </MethodNote>
        </section>
      )}
    </div>
  );
}
