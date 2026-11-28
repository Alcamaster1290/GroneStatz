import Link from "next/link";
import { POSITION_LABEL } from "@/lib/labels";
import { MIN_MINUTES_OPTIONS, ROLES, type PlayerView } from "@/lib/players";
import { href } from "@/lib/query";
import type { Team } from "@/lib/types";

const field = "rounded-md border border-line bg-surface px-2 py-1.5 text-sm text-ink placeholder:text-muted";

/** Formulario GET: funciona sin JavaScript y deja los filtros en la URL para compartir la vista. */
export default function PlayerFilters({ view, teams, baseHref }: { view: PlayerView; teams: Pick<Team, "team_id" | "name">[]; baseHref: string }) {
  const clear = href(baseHref, { season: view.season, valores: view.values === "totales" ? undefined : view.values });
  return (
    <form method="get" action={baseHref} className="mb-3 flex flex-wrap items-end gap-x-4 gap-y-3 rounded-lg border border-line bg-surface p-3">
      <input type="hidden" name="season" value={view.season} />
      {view.values !== "totales" ? <input type="hidden" name="valores" value={view.values} /> : null}
      {view.sort !== "goals" ? <input type="hidden" name="orden" value={view.sort} /> : null}
      {view.dir !== "desc" ? <input type="hidden" name="dir" value={view.dir} /> : null}
      <label className="flex min-w-[12rem] flex-1 flex-col gap-1 text-xs uppercase tracking-wide text-muted">
        Buscar
        <input type="search" name="q" defaultValue={view.q} maxLength={80} placeholder="Nombre del jugador" className={field} />
      </label>
      <label className="flex flex-col gap-1 text-xs uppercase tracking-wide text-muted">
        Equipo
        <select name="equipo" defaultValue={view.team ?? ""} className={field}>
          <option value="">Todos</option>
          {teams.map((team) => (
            <option key={team.team_id} value={team.team_id}>
              {team.name}
            </option>
          ))}
        </select>
      </label>
      <label className="flex flex-col gap-1 text-xs uppercase tracking-wide text-muted">
        Posición
        <select name="rol" defaultValue={view.role ?? ""} className={field}>
          <option value="">Todas</option>
          {ROLES.map((role) => (
            <option key={role} value={role}>
              {POSITION_LABEL[role]}
            </option>
          ))}
        </select>
      </label>
      <label className="flex flex-col gap-1 text-xs uppercase tracking-wide text-muted">
        Minutos mínimos
        <select name="min" defaultValue={view.min} className={field}>
          {[...new Set([...MIN_MINUTES_OPTIONS, view.min])].sort((a, b) => a - b).map((minutes) => (
            <option key={minutes} value={minutes}>
              {minutes === 0 ? "Sin mínimo" : `${minutes} min`}
            </option>
          ))}
        </select>
      </label>
      <fieldset className="flex flex-col gap-1 text-xs uppercase tracking-wide text-muted">
        <legend className="mb-1 p-0">Edad</legend>
        <span className="flex items-center gap-1.5 normal-case">
          <input type="number" name="edad_min" aria-label="Edad mínima" defaultValue={view.ageMin ?? ""} min={14} max={60} step={1} placeholder="desde" className={`${field} w-20`} />
          <span aria-hidden>a</span>
          <input type="number" name="edad_max" aria-label="Edad máxima" defaultValue={view.ageMax ?? ""} min={14} max={60} step={1} placeholder="hasta" className={`${field} w-20`} />
        </span>
      </fieldset>
      <div className="flex items-center gap-3">
        <button type="submit" className="rounded-md bg-accent px-4 py-1.5 text-sm font-semibold text-white hover:opacity-90">
          Aplicar
        </button>
        <Link href={clear} className="text-sm text-muted underline hover:text-ink">
          Limpiar
        </Link>
      </div>
    </form>
  );
}
