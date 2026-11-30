import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import MatchFilters from "@/components/MatchFilters";
import MatchesTable from "@/components/MatchesTable";
import Pills from "@/components/Pills";
import StatCard from "@/components/StatCard";
import { getJson } from "@/lib/api";
import { number, pct, slug } from "@/lib/format";
import { MATCH_PAGE_SIZE, matchParams, parseMatchView } from "@/lib/matches";
import type { RawSearch } from "@/lib/players";
import { href } from "@/lib/query";
import type { MatchCatalog, MatchSummary, SeasonInfo, Team } from "@/lib/types";

export const metadata: Metadata = { title: "Partidos" };

const BASE = "/partidos";

function Summary({ summary, hasTeam }: { summary: MatchSummary; hasTeam: boolean }) {
  if (summary.matches === 0) return null;
  if (hasTeam && summary.team) {
    const { wins, draws, losses, goals_for, goals_against, points } = summary.team;
    return (
      <section aria-label="Resumen" className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <StatCard label="Partidos jugados" value={String(summary.matches)} />
        <StatCard label="Ganó · empató · perdió" value={`${wins} · ${draws} · ${losses}`} hint={`${points} puntos de ${summary.matches * 3}`} />
        <StatCard label="Goles" value={`${goals_for} – ${goals_against}`} hint={`${number(goals_for / summary.matches, 2)} a favor y ${number(goals_against / summary.matches, 2)} en contra por partido`} />
        <StatCard label="xG por partido" value={summary.xg_per_match != null ? number(summary.xg_per_match, 2) : "—"} hint="ambos equipos; modelo propio" />
      </section>
    );
  }
  const total = summary.matches;
  return (
    <section aria-label="Resumen" className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
      <StatCard label="Partidos jugados" value={String(total)} />
      <StatCard label="Goles por partido" value={number(summary.goals_per_match, 2)} />
      <StatCard
        label="Local · empate · visita"
        value={`${summary.home_wins} · ${summary.draws} · ${summary.away_wins}`}
        hint={`${pct((summary.home_wins ?? 0) / total, 0)} · ${pct((summary.draws ?? 0) / total, 0)} · ${pct((summary.away_wins ?? 0) / total, 0)}`}
      />
      <StatCard label="xG por partido" value={summary.xg_per_match != null ? number(summary.xg_per_match, 2) : "—"} hint={summary.xg_matches != null && summary.xg_matches < total ? `n=${summary.xg_matches} partidos con tiros` : "ambos equipos; modelo propio"} />
    </section>
  );
}

export default async function PartidosPage({ searchParams }: { searchParams: RawSearch }) {
  const { seasons } = await getJson<{ seasons: SeasonInfo[] }>("/v1/seasons");
  const view = parseMatchView(searchParams, seasons[0].season);
  const info = seasons.find((item) => item.season === view.season);
  if (!info) notFound();

  const query = new URLSearchParams({ sort: view.sort, order: view.dir, state: view.state, condition: view.cond, limit: String(MATCH_PAGE_SIZE), offset: String((view.page - 1) * MATCH_PAGE_SIZE) });
  if (view.tournament) query.set("tournament", view.tournament);
  if (view.round !== null) query.set("round", String(view.round));
  if (view.team !== null) query.set("team_id", String(view.team));
  if (view.rival !== null) query.set("opponent_id", String(view.rival));
  if (view.res) query.set("result", view.res);
  if (view.alt !== "todas") query.set("altitude", view.alt);
  if (view.q) query.set("q", view.q);
  if (view.from) query.set("date_from", view.from);
  if (view.to) query.set("date_to", view.to);

  const [catalog, { teams }] = await Promise.all([getJson<MatchCatalog>(`/v1/seasons/${view.season}/matches?${query}`), getJson<{ teams: Team[] }>(`/v1/teams?season=${view.season}`)]);
  const rounds = Math.max(0, ...Object.values(info.rounds));
  const pages = Math.max(1, Math.ceil(catalog.total / MATCH_PAGE_SIZE));
  const from = catalog.total === 0 ? 0 : catalog.offset + 1;
  const to = Math.min(catalog.offset + catalog.rows.length, catalog.total);
  const team = teams.find((item) => item.team_id === view.team);
  const rival = teams.find((item) => item.team_id === view.rival);
  const tournamentForLinks = view.tournament ?? "Acumulada";
  const pageHref = (page: number) => href(BASE, matchParams({ ...view, page }));

  return (
    <div>
      <header className="mb-5">
        <h1 className="text-2xl font-bold tracking-tight">Partidos · {view.season}</h1>
        <p className="mt-1 max-w-3xl text-sm text-muted">
          Todos los partidos de la temporada con su marcador, xG, posesión y tiros. Filtra por torneo, fecha, equipo (y su rival, condición y resultado) o busca por equipo, estadio, ciudad y árbitro. El marcador lleva al detalle del partido.
        </p>
      </header>

      <div className="mb-6 space-y-3">
        <Pills label="Temporada" items={seasons.map((item) => ({ label: String(item.season), href: href(BASE, matchParams({ ...view, season: item.season, round: null, team: null, rival: null, cond: "general", res: null, page: 1 })), active: item.season === view.season }))} />
        <nav aria-label="Pantallas relacionadas" className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
          <Link href={`/liga/${view.season}/${tournamentForLinks}`} className="text-muted underline hover:text-ink">
            Tabla de {tournamentForLinks === "Acumulada" ? "la temporada" : tournamentForLinks} {view.season}
          </Link>
          {team ? (
            <>
              <Link href={`/equipos/${slug(team.team_id, team.name)}?season=${view.season}${view.tournament ? `&torneo=${view.tournament}` : ""}`} className="text-muted underline hover:text-ink">
                Ir a {team.name}
              </Link>
              <Link href={`/jugadores?season=${view.season}&equipo=${team.team_id}`} className="text-muted underline hover:text-ink">
                Jugadores de {team.name}
              </Link>
              <Link href={`/comparador/clubes?season=${view.season}&a=${team.team_id}${rival ? `&b=${rival.team_id}` : ""}`} className="text-muted underline hover:text-ink">
                {rival ? `Comparar ${team.name} con ${rival.name}` : `Comparar ${team.name} con otro club`}
              </Link>
            </>
          ) : (
            <>
              <Link href={`/jugadores?season=${view.season}`} className="text-muted underline hover:text-ink">
                Jugadores de {view.season}
              </Link>
              <Link href={`/comparador/clubes?season=${view.season}`} className="text-muted underline hover:text-ink">
                Comparar clubes
              </Link>
            </>
          )}
        </nav>
      </div>

      <MatchFilters view={view} teams={teams} rounds={rounds} baseHref={BASE} />
      <Summary summary={catalog.summary} hasTeam={view.team !== null} />

      <p className="mb-3 text-sm text-muted" aria-live="polite">
        {catalog.total === 0 ? "Ningún partido cumple los filtros" : `${number(from)}–${number(to)} de ${number(catalog.total)} partidos`}
      </p>

      {catalog.rows.length > 0 ? (
        <MatchesTable rows={catalog.rows} view={view} baseHref={BASE} offset={catalog.offset} />
      ) : (
        <p className="rounded-lg border border-dashed border-line p-6 text-muted">
          No hay partidos con esos filtros. Quita alguno o{" "}
          <Link href={href(BASE, { season: view.season })} className="underline">
            limpia los filtros
          </Link>
          .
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
        El xG es de nuestro modelo (suma de los tiros de cada equipo); la posesión y los tiros vienen de las estadísticas de equipo de la fuente de datos y un guion es un partido que no las trae. Los aplazados no tienen marcador; los anulados se
        muestran atenuados y no cuentan en el resumen. Un partido aplazado figura en la fecha a la que pertenece.
      </p>
    </div>
  );
}
