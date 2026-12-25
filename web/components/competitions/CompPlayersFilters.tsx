import Link from "next/link";
import type { Liga } from "@/lib/competitionTypes";
import { defaultDir, PLAYERS_MIN_OPTIONS, PLAYERS_Q_MAX, playersHref, type PlayersView } from "@/lib/competitionPlayers";

const LABEL = "flex flex-col gap-1 text-xs uppercase tracking-wide text-muted";

const ORDER_LABELS: [PlayersView["orden"], string][] = [
  ["minutos", "Minutos"],
  ["partidos", "Partidos"],
  ["titularidades", "Titularidades"],
  ["goles", "Goles"],
  ["amarillas", "Amarillas"],
  ["rojas", "Rojas"],
  ["nota", "Nota media"],
  ["nombre", "Nombre"],
];

/** Formulario GET de la lista de jugadores (funciona sin JavaScript; con él, `KeepScrollForms` del layout lo envía sin subir al inicio). Cambiar un filtro vuelve a la página 1. */
export default function CompPlayersFilters({ liga, season, view, clubs }: { liga: Liga; season: number; view: PlayersView; clubs: { key: string; name: string }[] }) {
  const minOptions: number[] = [...PLAYERS_MIN_OPTIONS];
  if (!minOptions.includes(view.min)) minOptions.push(view.min); // un mínimo que llegó por la URL sigue elegido
  return (
    <form method="get" action={playersHref(liga, season)} role="search" aria-label="Filtrar jugadores" className="mb-3 flex flex-wrap items-end gap-x-4 gap-y-3 rounded-lg border border-line bg-surface p-3">
      <label className={LABEL}>
        Buscar
        <input type="search" name="q" defaultValue={view.q} maxLength={PLAYERS_Q_MAX} placeholder="Nombre del jugador" className="field" />
      </label>
      <label className={LABEL}>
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
      <label className={LABEL}>
        Minutos mínimos
        <select name="min_minutos" defaultValue={String(view.min)} className="field">
          {minOptions
            .sort((a, b) => a - b)
            .map((value) => (
              <option key={value} value={String(value)}>
                {value === 0 ? "Todos" : `${value} o más`}
              </option>
            ))}
        </select>
      </label>
      <label className={LABEL}>
        Ordenar por
        <select name="orden" defaultValue={view.orden} className="field">
          {ORDER_LABELS.map(([value, text]) => (
            <option key={value} value={value}>
              {text}
            </option>
          ))}
        </select>
      </label>
      <label className={LABEL}>
        Sentido
        <select name="dir" defaultValue={view.dir === defaultDir(view.orden) ? "" : view.dir} className="field">
          <option value="">Según la columna</option>
          <option value="desc">De mayor a menor (Z-A)</option>
          <option value="asc">De menor a mayor (A-Z)</option>
        </select>
      </label>
      <div className="flex items-center gap-3">
        <button type="submit" className="btn btn-primary">
          Aplicar
        </button>
        <Link href={playersHref(liga, season)} scroll={false} className="text-sm text-muted underline hover:text-ink">
          Limpiar
        </Link>
      </div>
    </form>
  );
}
