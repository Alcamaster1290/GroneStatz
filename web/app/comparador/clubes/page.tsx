import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import MethodNote from "@/components/MethodNote";
import ClubDuel from "@/components/ClubDuel";
import CompareTabs from "@/components/CompareTabs";
import Crest from "@/components/Crest";
import Pills from "@/components/Pills";
import { getJson, getJsonSafe } from "@/lib/api";
import { ALTITUDES } from "@/lib/altitude";
import { assignColors } from "@/lib/duelColors";
import { clubParams, contextLabel, parseClubView, type ClubView } from "@/lib/compare";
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
const RING = "0 0 0 1px color-mix(in srgb, var(--ink) 28%, transparent)"; // filo fino: un color claro se ve sobre el fondo claro
const SWAPPED_NOTE = "Color distinto al de su club para no confundirlo con el rival";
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
      ? await getJsonSafe<CompareClubsData>(`/v1/seasons/${view.season}/compare/clubs?a=${view.a}&b=${view.b}&tournament=${view.tournament}&condition_a=${view.condA}&condition_b=${view.condB}&altitude_a=${view.altA}&altitude_b=${view.altB}&side=${view.side}`)
      : null;
  const data = result?.ok ? result.data : null;
  const swap = view.a !== null && view.b !== null ? href(BASE, clubParams({ ...view, a: view.b, b: view.a, condA: view.condB, condB: view.condA, altA: view.altB, altB: view.altA })) : null;
  const differs = view.condA !== view.condB || view.altA !== view.altB;
  // el color de cada club es el que tiene en el Excel base; solo si se confunden con el rival, el segundo pasa a uno de respaldo
  const colors = assignColors([view.a, view.b].map((id) => teams.find((team) => team.team_id === id)?.color));
  const withContext = (next: Partial<ClubView>) => href(BASE, clubParams({ ...view, ...next }));

  return (
    <div>
      <header className="mb-5">
        <h1 className="text-2xl font-semibold tracking-tight">Comparador · Clubes {view.season}</h1>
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
        {Object.entries(clubParams({ ...view, a: null, b: null }))
          .filter(([, value]) => value !== undefined)
          .map(([name, value]) => (
            <input key={name} type="hidden" name={name} value={String(value)} />
          ))}
        {(["a", "b"] as const).map((slot, index) => (
          <label key={slot} className="flex flex-col gap-1 text-xs uppercase tracking-wide text-muted">
            <span className="flex items-center gap-1.5">
              <span aria-hidden className="inline-block h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: colors[index].color, boxShadow: RING }} title={colors[index].swapped ? SWAPPED_NOTE : undefined} />
              Club {slot.toUpperCase()}
            </span>
            <select name={slot} defaultValue={view[slot] ?? ""} className="field">
              <option value="">Elegir…</option>
              {teams.map((team) => (
                <option key={team.team_id} value={team.team_id}>
                  {team.name}
                </option>
              ))}
            </select>
          </label>
        ))}
        <button type="submit" className="btn btn-primary">
          Comparar
        </button>
        {swap ? (
          <Link href={swap} className="text-sm text-muted underline hover:text-ink">
            Intercambiar
          </Link>
        ) : null}
      </form>

      <div className="mb-4 flex flex-wrap items-end gap-x-8 gap-y-3">
        <div>
          <p className="mb-1 text-xs uppercase tracking-wide text-muted">Torneo</p>
          <Pills label="Torneo" items={TOURNAMENTS.map(([key, label]) => ({ label, href: href(BASE, clubParams({ ...view, tournament: key })), active: key === view.tournament }))} />
        </div>
        <div>
          <p className="mb-1 text-xs uppercase tracking-wide text-muted">Qué se mide</p>
          <Pills label="Qué se mide" items={SIDES.map(([key, label]) => ({ label, href: href(BASE, clubParams({ ...view, side: key })), active: key === view.side }))} />
        </div>
      </div>

      <div className="mb-2 grid grid-cols-1 gap-3 md:grid-cols-2">
        {(["a", "b"] as const).map((slot, index) => (
          <fieldset key={slot} className="min-w-0 rounded-lg border border-line bg-surface p-3">
            <legend className="flex items-center gap-1.5 px-1 text-xs uppercase tracking-wide text-muted">
              <span aria-hidden className="inline-block h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: colors[index].color, boxShadow: RING }} title={colors[index].swapped ? SWAPPED_NOTE : undefined} />
              {teams.find((team) => team.team_id === view[slot])?.name ?? `Club ${slot.toUpperCase()}`}
            </legend>
            <div className="flex flex-wrap gap-x-6 gap-y-3">
              <div>
                <p className="mb-1 text-xs uppercase tracking-wide text-muted">Condición</p>
                <Pills label={`Condición del club ${slot.toUpperCase()}`} items={CONDITIONS.map(([key, label]) => ({ label, href: withContext(slot === "a" ? { condA: key } : { condB: key }), active: key === (slot === "a" ? view.condA : view.condB) }))} />
              </div>
              <div>
                <p className="mb-1 text-xs uppercase tracking-wide text-muted">Altura de la sede</p>
                <Pills label={`Altura de la sede del club ${slot.toUpperCase()}`} items={ALTITUDES.map(([key, label]) => ({ label, href: withContext(slot === "a" ? { altA: key } : { altB: key }), active: key === (slot === "a" ? view.altA : view.altB) }))} />
              </div>
            </div>
          </fieldset>
        ))}
      </div>
      <p className="mb-6 flex flex-wrap gap-x-5 gap-y-1 text-sm">
        <Link href={withContext({ condA: "local", condB: "visita" })} className="text-muted underline hover:text-ink">
          Local contra visita
        </Link>
        {differs ? (
          <Link href={withContext({ condB: view.condA, altB: view.altA })} className="text-muted underline hover:text-ink">
            Mismo contexto en los dos
          </Link>
        ) : null}
      </p>

      {result === null ? (
        <p className="rounded-lg border border-dashed border-line p-6 text-muted">Elige dos clubes para compararlos.</p>
      ) : !result.ok ? (
        <p className="rounded-lg border border-dashed border-line p-6 text-muted" role="alert">
          {result.detail}
        </p>
      ) : (
        <section aria-label="Comparación">
          <div className="mb-5 grid grid-cols-2 items-center gap-4 rounded-lg border border-line bg-surface p-4">
            {([["a", "right"], ["b", "left"]] as const).map(([slot, align], index) => {
              const team = data!.teams[slot];
              const assigned = colors[index];
              return (
                <div key={slot} className={`flex items-center gap-3 ${align === "right" ? "flex-row-reverse text-right" : ""}`}>
                  <Crest team={team} size={48} />
                  <div className="min-w-0">
                    <Link href={`/equipos/${slug(team.team_id, team.name)}?season=${view.season}`} className="block break-words text-base font-semibold hover:underline sm:text-lg">
                      {team.name}
                    </Link>
                    <p className="flex items-start gap-1.5 text-xs text-muted" style={{ justifyContent: align === "right" ? "flex-end" : "flex-start" }}>
                      <span aria-hidden className="mt-0.5 inline-block h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: assigned.color, boxShadow: RING }} />
                      {data!.matches[slot]} partidos con estadísticas
                    </p>
                    {assigned.swapped ? <p className="text-xs text-muted">{SWAPPED_NOTE}</p> : null}
                    <p className="text-xs text-muted">{contextLabel(data!.contexts[slot].condition, data!.contexts[slot].altitude)}</p>
                  </div>
                </div>
              );
            })}
          </div>

          {data!.note ? <p className="mb-4 rounded-md border border-line bg-surface px-3 py-2 text-sm text-muted">{data!.note}</p> : null}

          {data!.groups.length === 0 ? (
            <p className="rounded-lg border border-dashed border-line p-6 text-muted">Con estos filtros ninguno de los dos clubes tiene estadísticas de equipo. Prueba con otro torneo o condición.</p>
          ) : (
            <ClubDuel data={data!} colors={[colors[0].color, colors[1].color]} />
          )}

          {data!.unavailable.length > 0 ? <p className="mt-6 text-xs text-muted">La fuente no registró en {view.season}, con estos filtros: {data!.unavailable.join(", ")}.</p> : null}
          <MethodNote>
            <p>Promedio por partido de las estadísticas de equipo de la fuente de datos; el puesto es entre los clubes de la liga (#1 es el mejor). Los porcentajes con aciertos e intentos se suman, no se promedian, y el xG es de nuestro modelo.</p>
            <p>La fuente omite las estadísticas en cero: se cuentan como 0 solo en los partidos con estadísticas detalladas. Una cifra con n menor que los partidos del club solo existe en esos partidos. Si menos es mejor (faltas, tarjetas, pérdidas), la barra más corta gana.</p>
            <p>Cada club se mide en su propio contexto (condición y altura de la sede): el puesto y el promedio de liga de cada lado son frente a los clubes que jugaron en ese mismo contexto, y el n de cada lado puede ser distinto.</p>
          </MethodNote>
        </section>
      )}
    </div>
  );
}
