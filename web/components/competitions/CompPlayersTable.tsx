import Link from "next/link";
import ClubLink from "@/components/competitions/ClubLink";
import PlayerAvatar from "@/components/competitions/PlayerAvatar";
import type { CompPlayerRow, CompPlayersOrder, Liga } from "@/lib/competitionTypes";
import { nextDir, playerHref, playersHref, ratingWithN, type PlayersView } from "@/lib/competitionPlayers";
import { minutesLabel } from "@/lib/competitions";

const NUM = "num px-1.5 py-1.5 text-right";

type Column = { orden: CompPlayersOrder; label: string; title: string; show: (row: CompPlayerRow) => string };

const COLUMNS: Column[] = [
  { orden: "partidos", label: "PJ", title: "Partidos jugados", show: (row) => String(row.matches) },
  { orden: "titularidades", label: "Tit.", title: "Partidos como titular", show: (row) => String(row.starts) },
  { orden: "minutos", label: "Min.", title: "Minutos jugados (estimados con la hoja del partido)", show: (row) => minutesLabel(row.minutes) },
  { orden: "goles", label: "Goles", title: "Goles, sin autogoles", show: (row) => String(row.goals) },
  { orden: "amarillas", label: "TA", title: "Tarjetas amarillas", show: (row) => String(row.yellow) },
  { orden: "rojas", label: "TR", title: "Tarjetas rojas", show: (row) => String(row.red) },
  { orden: "nota", label: "Nota", title: "Nota media y, entre paréntesis, en cuántos partidos se calculó", show: (row) => ratingWithN(row.rating_avg, row.rating_n) },
];

/** Lista de jugadores de una temporada: una fila por jugador-club, ya ordenada y paginada por la API. `offset` es cuántos van antes de esta página (para la columna #). */
export default function CompPlayersTable({ liga, season, rows, view, offset }: { liga: Liga; season: number; rows: CompPlayerRow[]; view: PlayersView; offset: number }) {
  const sortHref = (orden: CompPlayersOrder) => playersHref(liga, season, { ...view, orden, dir: nextDir(view.orden, orden, view.dir), page: 1 });
  const header = (orden: CompPlayersOrder, label: string, title: string, align: "left" | "right" = "right") => {
    const sorted = view.orden === orden;
    return (
      <th key={orden} scope="col" aria-sort={sorted ? (view.dir === "asc" ? "ascending" : "descending") : undefined} className={`px-1.5 py-2 font-medium ${align === "left" ? "text-left" : "text-right"}`}>
        <Link href={sortHref(orden)} scroll={false} title={`${title}. Pulsa para ordenar.`} className={`inline-flex items-center gap-0.5 whitespace-nowrap hover:text-ink ${sorted ? "text-ink" : ""}`}>
          {label}
          {sorted ? <span aria-hidden>{view.dir === "asc" ? "▲" : "▼"}</span> : null}
        </Link>
      </th>
    );
  };

  return (
    <div className="overflow-x-auto rounded-lg border border-line bg-surface">
      <table className="w-full border-collapse text-sm">
        <caption className="sr-only">Jugadores de la temporada {season} con partidos, titularidades, minutos, goles, tarjetas y nota media</caption>
        <thead>
          <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
            <th scope="col" className="w-8 py-2 pl-3 pr-1 text-right font-medium">
              #
            </th>
            {header("nombre", "Jugador", "Nombre del jugador", "left")}
            <th scope="col" className="px-1.5 py-2 text-left font-medium">
              Club
            </th>
            {COLUMNS.map((column) => header(column.orden, column.label, column.title))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={`${row.club.key}/${row.key}`} className="border-b border-line last:border-0">
              <td className="num py-1.5 pl-3 pr-1 text-right text-muted">{offset + index + 1}</td>
              <th scope="row" className="px-1.5 py-1.5 text-left font-normal">
                <span className="inline-flex min-w-0 items-center gap-2">
                  <PlayerAvatar name={row.name} shirt={row.shirt} club={row.club} size={26} photo={row.photo} />
                  <Link href={playerHref(liga, season, row.club.key, row.key)} className="min-w-0 break-words font-medium hover:underline">
                    {row.name}
                  </Link>
                </span>
              </th>
              <td className="px-1.5 py-1.5">
                <ClubLink liga={liga} season={season} club={row.club} size={18} className="font-normal" />
              </td>
              {COLUMNS.map((column) => (
                <td key={column.orden} className={`${NUM} ${view.orden === column.orden ? "font-semibold" : ""}`}>
                  {column.show(row)}
                  {column.orden === "nota" && row.rating_avg === null ? <span className="sr-only">sin nota</span> : null}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
