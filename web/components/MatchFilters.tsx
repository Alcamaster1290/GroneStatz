import Link from "next/link";
import { ALTITUDES, ALTITUDE_HINT } from "@/lib/altitude";
import type { MatchView } from "@/lib/matches";
import { href } from "@/lib/query";
import type { Team } from "@/lib/types";

const field = "rounded-md border border-line bg-surface px-2 py-1.5 text-sm text-ink placeholder:text-muted";
const label = "flex flex-col gap-1 text-xs uppercase tracking-wide text-muted";

/** Formulario GET: funciona sin JavaScript y deja los filtros en la URL. La condición, el resultado y el rival son del equipo elegido. */
export default function MatchFilters({ view, teams, rounds, baseHref }: { view: MatchView; teams: Pick<Team, "team_id" | "name">[]; rounds: number; baseHref: string }) {
  const resultUrl: Record<string, string> = { win: "ganado", draw: "empatado", loss: "perdido" };
  const stateUrl: Record<string, string> = { all: "todos", played: "jugados", pending: "pendientes" };
  return (
    <form method="get" action={baseHref} className="mb-3 flex flex-wrap items-end gap-x-4 gap-y-3 rounded-lg border border-line bg-surface p-3">
      <input type="hidden" name="season" value={view.season} />
      {view.sort !== "date" ? <input type="hidden" name="orden" value={view.sort === "goals" ? "goles" : view.sort} /> : null}
      {view.dir !== "desc" ? <input type="hidden" name="dir" value={view.dir} /> : null}
      <label className={`${label} min-w-[12rem] flex-1`}>
        Buscar
        <input type="search" name="q" defaultValue={view.q} maxLength={80} placeholder="Equipo, estadio, ciudad o árbitro" className={field} />
      </label>
      <label className={label}>
        Torneo
        <select name="torneo" defaultValue={view.tournament ?? ""} className={field}>
          <option value="">Toda la temporada</option>
          <option value="Apertura">Apertura</option>
          <option value="Clausura">Clausura</option>
        </select>
      </label>
      <label className={label}>
        Fecha
        <select name="fecha" defaultValue={view.round ?? ""} className={field}>
          <option value="">Todas</option>
          {Array.from({ length: rounds }, (_, index) => index + 1).map((round) => (
            <option key={round} value={round}>
              Fecha {round}
            </option>
          ))}
        </select>
      </label>
      <label className={label}>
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
      <label className={label}>
        Contra
        <select name="rival" defaultValue={view.rival ?? ""} className={field} title="Solo con un equipo elegido">
          <option value="">Cualquiera</option>
          {teams.map((team) => (
            <option key={team.team_id} value={team.team_id}>
              {team.name}
            </option>
          ))}
        </select>
      </label>
      <label className={label}>
        Condición
        <select name="cond" defaultValue={view.cond} className={field} title="Solo con un equipo elegido">
          <option value="general">Local y visita</option>
          <option value="local">De local</option>
          <option value="visita">De visita</option>
        </select>
      </label>
      <label className={label}>
        Altura de la sede
        <select name="altura" defaultValue={view.alt} className={field} title={ALTITUDE_HINT}>
          {ALTITUDES.map(([key, name]) => (
            <option key={key} value={key}>
              {name}
            </option>
          ))}
        </select>
      </label>
      <label className={label}>
        Resultado
        <select name="res" defaultValue={view.res ? resultUrl[view.res] : ""} className={field} title="Del equipo elegido">
          <option value="">Cualquiera</option>
          <option value="ganado">Ganó</option>
          <option value="empatado">Empató</option>
          <option value="perdido">Perdió</option>
        </select>
      </label>
      <label className={label}>
        Estado
        <select name="estado" defaultValue={stateUrl[view.state]} className={field}>
          <option value="todos">Todos</option>
          <option value="jugados">Jugados</option>
          <option value="pendientes">Pendientes</option>
        </select>
      </label>
      <label className={label}>
        Desde
        <input type="date" name="desde" defaultValue={view.from} className={field} />
      </label>
      <label className={label}>
        Hasta
        <input type="date" name="hasta" defaultValue={view.to} className={field} />
      </label>
      <div className="flex items-center gap-3">
        <button type="submit" className="rounded-md bg-accent px-4 py-1.5 text-sm font-semibold text-white hover:opacity-90">
          Aplicar
        </button>
        <Link href={href(baseHref, { season: view.season })} className="text-sm text-muted underline hover:text-ink">
          Limpiar
        </Link>
      </div>
      <p className="basis-full text-xs text-muted">La condición, el resultado y «contra» se aplican al equipo elegido. {ALTITUDE_HINT}</p>
    </form>
  );
}
