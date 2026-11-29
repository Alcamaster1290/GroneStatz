import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import ClubDuel from "@/components/ClubDuel";
import CompareTabs from "@/components/CompareTabs";
import Crest from "@/components/Crest";
import Pills from "@/components/Pills";
import { getJson, getJsonSafe } from "@/lib/api";
import { clubParams, parseClubView } from "@/lib/compare";
import { slug } from "@/lib/format";
import { catalogHref } from "@/lib/matches";
import type { RawSearch } from "@/lib/players";
import { href } from "@/lib/query";
import type { CompareClubsData, SeasonInfo, Standings, Team } from "@/lib/types";

export const metadata: Metadata = { title: "Comparador de clubes" };

const BASE = "/comparador/clubes";
const TOURNAMENTS: [string, string][] = [["Acumulada", "Toda la temporada"], ["Apertura", "Apertura"], ["Clausura", "Clausura"]];
const CONDITIONS: [string, string][] = [["general", "General"], ["local", "De local"], ["visita", "De visita"]];
const SIDES: [string, string][] = [["favor", "Lo que hace"], ["contra", "Lo que le hacen"]];
const field = "rounded-md border border-line bg-surface px-2 py-1.5 text-sm text-ink";

export default async function ComparadorClubesPage({ searchParams }: { searchParams: RawSearch }) {
  const { seasons } = await getJson<{ seasons: SeasonInfo[] }>("/v1/seasons");
  let view = parseClubView(searchParams, seasons[0].season);
  if (!seasons.some((item) => item.season === view.season)) notFound();
  const { teams } = await getJson<{ teams: Team[] }>(`/v1/teams?season=${view.season}`);
  if (view.a === null && view.b === null) {
    // sin clubes elegidos: los dos primeros de la tabla de la temporada, para que la pantalla no llegue vacía
    const standings = await getJson<Standings>(`/v1/seasons/${view.season}/standings?tournament=Acumulada`);
    view = { ...view, a: standings.rows[0]?.team_id ?? null, b: standings.rows[1]?.team_id ?? null };
  }
  const result =
    view.a !== null && view.b !== null
      ? await getJsonSafe<CompareClubsData>(`/v1/seasons/${view.season}/compare/clubs?a=${view.a}&b=${view.b}&tournament=${view.tournament}&condition=${view.condition}&side=${view.side}`)
      : null;
  const data = result?.ok ? result.data : null;
  const swap = view.a !== null && view.b !== null ? href(BASE, clubParams({ ...view, a: view.b, b: view.a })) : null;

  return (
    <div>
      <header className="mb-5">
        <h1 className="text-2xl font-bold tracking-tight">Comparador · Clubes {view.season}</h1>
        <p className="mt-1 max-w-3xl text-sm text-muted">
          Dos clubes frente a frente con las estadísticas de equipo de la temporada: el promedio por partido de cada uno, su puesto entre los clubes de la liga (#1 es el mejor) y el promedio de la liga.
        </p>
      </header>

      <nav aria-label="Pantallas relacionadas" className="mb-4 flex flex-wrap gap-x-5 gap-y-1 text-sm">
        <Link href={`/liga/${view.season}/${view.tournament}`} className="text-muted underline hover:text-ink">
          Tabla de {view.tournament === "Acumulada" ? "la temporada" : view.tournament} {view.season}
        </Link>
        {view.a !== null && view.b !== null ? (
          <Link href={catalogHref({ season: view.season, equipo: view.a, rival: view.b })} className="text-muted underline hover:text-ink">
            Los partidos entre ambos en {view.season}
          </Link>
        ) : null}
        <Link href={`/jugadores?season=${view.season}`} className="text-muted underline hover:text-ink">
          Jugadores de {view.season}
        </Link>
      </nav>

      <div className="mb-6 space-y-3">
        <CompareTabs active="clubes" season={view.season} />
        <Pills label="Temporada" items={seasons.map((item) => ({ label: String(item.season), href: href(BASE, clubParams({ ...view, season: item.season, a: null, b: null })), active: item.season === view.season }))} />
      </div>

      <form method="get" action={BASE} className="mb-4 flex flex-wrap items-end gap-x-4 gap-y-3 rounded-lg border border-line bg-surface p-3">
        <input type="hidden" name="season" value={view.season} />
        {view.tournament !== "Acumulada" ? <input type="hidden" name="torneo" value={view.tournament} /> : null}
        {view.condition !== "general" ? <input type="hidden" name="cond" value={view.condition} /> : null}
        {view.side !== "favor" ? <input type="hidden" name="lado" value={view.side} /> : null}
        {(["a", "b"] as const).map((slot, index) => (
          <label key={slot} className="flex flex-col gap-1 text-xs uppercase tracking-wide text-muted">
            <span className="flex items-center gap-1.5">
              <span aria-hidden className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: index === 0 ? "var(--cmp-1)" : "var(--cmp-2)" }} />
              Club {slot.toUpperCase()}
            </span>
            <select name={slot} defaultValue={view[slot] ?? ""} className={field}>
              <option value="">Elegir…</option>
              {teams.map((team) => (
                <option key={team.team_id} value={team.team_id}>
                  {team.name}
                </option>
              ))}
            </select>
          </label>
        ))}
        <button type="submit" className="rounded-md bg-accent px-4 py-1.5 text-sm font-semibold text-white hover:opacity-90">
          Comparar
        </button>
        {swap ? (
          <Link href={swap} className="text-sm text-muted underline hover:text-ink">
            Intercambiar
          </Link>
        ) : null}
      </form>

      <div className="mb-6 flex flex-wrap items-end gap-x-8 gap-y-3">
        <div>
          <p className="mb-1 text-xs uppercase tracking-wide text-muted">Torneo</p>
          <Pills label="Torneo" items={TOURNAMENTS.map(([key, label]) => ({ label, href: href(BASE, clubParams({ ...view, tournament: key })), active: key === view.tournament }))} />
        </div>
        <div>
          <p className="mb-1 text-xs uppercase tracking-wide text-muted">Condición</p>
          <Pills label="Condición" items={CONDITIONS.map(([key, label]) => ({ label, href: href(BASE, clubParams({ ...view, condition: key })), active: key === view.condition }))} />
        </div>
        <div>
          <p className="mb-1 text-xs uppercase tracking-wide text-muted">Qué se mide</p>
          <Pills label="Qué se mide" items={SIDES.map(([key, label]) => ({ label, href: href(BASE, clubParams({ ...view, side: key })), active: key === view.side }))} />
        </div>
      </div>

      {result === null ? (
        <p className="rounded-lg border border-dashed border-line p-6 text-muted">Elige dos clubes para compararlos.</p>
      ) : !result.ok ? (
        <p className="rounded-lg border border-dashed border-line p-6 text-muted" role="alert">
          {result.detail}
        </p>
      ) : (
        <section aria-label="Comparación">
          <div className="mb-5 grid grid-cols-2 items-center gap-4 rounded-lg border border-line bg-surface p-4">
            {([["a", "var(--cmp-1)", "right"], ["b", "var(--cmp-2)", "left"]] as const).map(([slot, color, align]) => {
              const team = data!.teams[slot];
              return (
                <div key={slot} className={`flex items-center gap-3 ${align === "right" ? "flex-row-reverse text-right" : ""}`}>
                  <Crest team={team} size={48} />
                  <div className="min-w-0">
                    <Link href={`/equipos/${slug(team.team_id, team.name)}?season=${view.season}`} className="block truncate text-lg font-bold hover:underline">
                      {team.name}
                    </Link>
                    <p className="flex items-center gap-1.5 text-xs text-muted" style={{ justifyContent: align === "right" ? "flex-end" : "flex-start" }}>
                      <span aria-hidden className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: color }} />
                      {data!.matches[slot]} partidos con estadísticas
                    </p>
                  </div>
                </div>
              );
            })}
          </div>

          {data!.note ? <p className="mb-4 rounded-md border border-line bg-surface px-3 py-2 text-sm text-muted">{data!.note}</p> : null}

          {data!.groups.length === 0 ? (
            <p className="rounded-lg border border-dashed border-line p-6 text-muted">Con estos filtros ninguno de los dos clubes tiene estadísticas de equipo. Prueba con otro torneo o condición.</p>
          ) : (
            <ClubDuel data={data!} />
          )}

          <div className="mt-6 max-w-4xl space-y-1 text-xs text-muted">
            <p>
              Promedio por partido de las estadísticas de equipo de la fuente de datos; los porcentajes con aciertos e intentos se suman (no se promedian) y el xG es de nuestro modelo. La fuente omite las estadísticas en cero: se cuentan como 0
              solo en los partidos con estadísticas detalladas. Una cifra con n menor que los partidos del club solo existe en esos partidos. Si menos es mejor (faltas, tarjetas, pérdidas), la barra más corta gana.
            </p>
            {data!.unavailable.length > 0 ? <p>La fuente no registró en {view.season}, con estos filtros: {data!.unavailable.join(", ")}.</p> : null}
          </div>
        </section>
      )}
    </div>
  );
}
