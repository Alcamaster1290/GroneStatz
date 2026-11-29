import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import Leaders from "@/components/Leaders";
import Pills from "@/components/Pills";
import PlayerFilters from "@/components/PlayerFilters";
import PlayersTable from "@/components/PlayersTable";
import { getJson } from "@/lib/api";
import { number, slug } from "@/lib/format";
import { PAGE_SIZE, parsePlayerView, playerParams, type RawSearch } from "@/lib/players";
import { href } from "@/lib/query";
import type { PlayerLeaders, PlayersData, SeasonInfo, Team } from "@/lib/types";

export const metadata: Metadata = { title: "Jugadores" };

const BASE = "/jugadores";

export default async function JugadoresPage({ searchParams }: { searchParams: RawSearch }) {
  const { seasons } = await getJson<{ seasons: SeasonInfo[] }>("/v1/seasons");
  const view = parsePlayerView(searchParams, seasons[0].season);
  if (!seasons.some((item) => item.season === view.season)) notFound();

  const query = new URLSearchParams({
    min_minutes: String(view.min),
    values: view.values,
    sort: view.sort,
    order: view.dir,
    limit: String(PAGE_SIZE),
    offset: String((view.page - 1) * PAGE_SIZE),
  });
  if (view.q) query.set("q", view.q);
  if (view.team !== null) query.set("team_id", String(view.team));
  if (view.role) query.set("role", view.role);
  if (view.ageMin !== null) query.set("age_min", String(view.ageMin));
  if (view.ageMax !== null) query.set("age_max", String(view.ageMax));

  const [players, leaders, { teams }] = await Promise.all([
    getJson<PlayersData>(`/v1/seasons/${view.season}/players?${query}`),
    getJson<PlayerLeaders>(`/v1/seasons/${view.season}/player-leaders?limit=5`),
    getJson<{ teams: Team[] }>(`/v1/teams?season=${view.season}`),
  ]);
  const selectedTeam = teams.find((team) => team.team_id === view.team);
  const pages = Math.max(1, Math.ceil(players.total / PAGE_SIZE));
  const from = players.total === 0 ? 0 : players.offset + 1;
  const to = Math.min(players.offset + players.rows.length, players.total);
  const pageHref = (page: number) => href(BASE, playerParams({ ...view, page }));

  return (
    <div>
      <header className="mb-5">
        <h1 className="text-2xl font-bold tracking-tight">Jugadores · {view.season}</h1>
        <p className="mt-1 max-w-3xl text-sm text-muted">
          Los líderes de la temporada y, debajo, todos los jugadores con filtros y estadísticas de scouting. Entra a la ficha de cualquier jugador para ver su perfil por posición y a quién se parece.
        </p>
      </header>

      <nav aria-label="Pantallas relacionadas" className="mb-4 flex flex-wrap gap-x-5 gap-y-1 text-sm">
        <Link href={`/comparador/jugadores?season=${view.season}`} className="text-muted underline hover:text-ink">
          Comparar jugadores
        </Link>
        <Link href={`/liga/${view.season}/Acumulada`} className="text-muted underline hover:text-ink">
          Tabla de {view.season}
        </Link>
        <Link href={`/partidos?season=${view.season}`} className="text-muted underline hover:text-ink">
          Partidos de {view.season}
        </Link>
        <Link href={`/jugadores/lista?season=${view.season}`} className="text-muted underline hover:text-ink">
          Lista corta
        </Link>
        {selectedTeam ? (
          <Link href={`/equipos/${slug(selectedTeam.team_id, selectedTeam.name)}?season=${view.season}`} className="text-muted underline hover:text-ink">
            Ir a {selectedTeam.name}
          </Link>
        ) : null}
      </nav>

      <div className="mb-6">
        <Pills label="Temporada" items={seasons.map((item) => ({ label: String(item.season), href: href(BASE, playerParams({ ...view, season: item.season, team: null, page: 1 })), active: item.season === view.season }))} />
      </div>

      <section aria-labelledby="lideres" className="mb-10">
        <h2 id="lideres" className="mb-1 text-lg font-semibold">
          Líderes de {view.season}
        </h2>
        <p className="mb-3 text-sm text-muted">Totales de la temporada completa (Apertura y Clausura). La valoración media pide al menos 900 minutos.</p>
        <Leaders categories={leaders.categories} season={view.season} />
      </section>

      <section aria-labelledby="explorar">
        <h2 id="explorar" className="mb-3 text-lg font-semibold">
          Explorar jugadores
        </h2>
        <PlayerFilters view={view} teams={teams} baseHref={BASE} />
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="mb-1 text-xs uppercase tracking-wide text-muted">Valores</p>
            <Pills
              label="Valores"
              items={[
                { label: "Totales de la temporada", href: href(BASE, playerParams({ ...view, values: "totales", page: 1 })), active: view.values === "totales" },
                { label: "Por 90 minutos", href: href(BASE, playerParams({ ...view, values: "por90", page: 1 })), active: view.values === "por90" },
              ]}
            />
          </div>
          <p className="text-sm text-muted" aria-live="polite">
            {players.total === 0 ? "Ningún jugador cumple los filtros" : `${number(from)}–${number(to)} de ${number(players.total)} jugadores`}
          </p>
        </div>

        {players.rows.length > 0 ? (
          <PlayersTable data={players} view={view} baseHref={BASE} />
        ) : (
          <p className="rounded-lg border border-dashed border-line p-6 text-muted">
            No hay jugadores con esos filtros. Prueba con menos minutos mínimos o quita la búsqueda.{" "}
            <Link href={href(BASE, { season: view.season })} className="underline">
              Limpiar filtros
            </Link>
          </p>
        )}

        {pages > 1 ? (
          <nav aria-label="Páginas" className="mt-3 flex items-center justify-between text-sm">
            {view.page > 1 ? (
              <Link href={pageHref(view.page - 1)} className="rounded-md border border-line bg-surface px-3 py-1.5 hover:text-ink">
                ← Anterior
              </Link>
            ) : (
              <span />
            )}
            <span className="text-muted">
              Página {view.page} de {pages}
            </span>
            {view.page < pages ? (
              <Link href={pageHref(view.page + 1)} className="rounded-md border border-line bg-surface px-3 py-1.5 hover:text-ink">
                Siguiente →
              </Link>
            ) : (
              <span />
            )}
          </nav>
        ) : null}

        <p className="mt-3 max-w-4xl text-xs text-muted">
          Estadísticas por jugador de la fuente de datos; el xG es de nuestro modelo (sin autogoles ni tandas de penales). Un guion es una estadística que la fuente no registró esa temporada, no un cero. Por defecto
          se listan los jugadores con al menos {players.filters.min_minutes} minutos; con los mismos minutos se calculan los percentiles de la ficha. La edad es a mitad de temporada y la posición es la
          que tuvo más minutos.
          {players.note ? ` ${players.note}` : ""}
        </p>
      </section>
    </div>
  );
}
