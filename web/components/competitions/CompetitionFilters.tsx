import Link from "next/link";
import type { CompClub, CompPhase, Liga } from "@/lib/competitionTypes";
import type { CompMatchesView } from "@/lib/competitions";
import { matchesHref } from "@/lib/competitions";

const label = "flex flex-col gap-1 text-xs uppercase tracking-wide text-muted";

/** Formulario GET (funciona sin JavaScript y deja los filtros en la URL): fase, grupo de esa fase, club y fechas. El grupo solo vale con una fase elegida. */
export default function CompetitionFilters({ liga, season, view, phases, clubs }: { liga: Liga; season: number; view: CompMatchesView; phases: CompPhase[]; clubs: CompClub[] }) {
  const groups = phases.find((phase) => phase.phase === view.fase)?.groups ?? [];
  return (
    <form method="get" action={matchesHref(liga, season)} className="mb-3 flex flex-wrap items-end gap-x-4 gap-y-3 rounded-lg border border-line bg-surface p-3">
      <label className={label}>
        Fase
        <select name="fase" defaultValue={view.fase} className="field">
          <option value="">Todas</option>
          {phases.map((phase) => (
            <option key={phase.phase} value={phase.phase}>
              {phase.name}
            </option>
          ))}
        </select>
      </label>
      <label className={label}>
        Grupo
        <select name="grupo" defaultValue={view.grupo} className="field" disabled={groups.length === 0} title="Elige una fase y aplica para ver sus grupos">
          <option value="">{groups.length === 0 ? "Elige una fase" : "Todos"}</option>
          {groups.map((group) => (
            <option key={group.group} value={group.group}>
              {group.name}
            </option>
          ))}
        </select>
      </label>
      <label className={label}>
        Club
        <select name="club" defaultValue={view.club} className="field">
          <option value="">Todos</option>
          {clubs.map((club) => (
            <option key={club.key} value={club.key}>
              {club.name}
            </option>
          ))}
        </select>
      </label>
      <label className={label}>
        Desde
        <input type="date" name="desde" defaultValue={view.desde} className="field" />
      </label>
      <label className={label}>
        Hasta
        <input type="date" name="hasta" defaultValue={view.hasta} className="field" />
      </label>
      <div className="flex items-center gap-3">
        <button type="submit" className="btn btn-primary">
          Aplicar
        </button>
        <Link href={matchesHref(liga, season)} scroll={false} className="text-sm text-muted underline hover:text-ink">
          Limpiar
        </Link>
      </div>
    </form>
  );
}
