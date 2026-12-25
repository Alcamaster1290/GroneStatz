import Link from "next/link";
import { recordText } from "@/lib/altitude";
import { cellText, historyRows, type HistoryBlock } from "@/lib/history";
import type { AltitudeSplit, TeamHistorySeason } from "@/lib/types";

const BLOCKS: Record<HistoryBlock, { title: string; first: string; what: string }> = {
  altitud: { title: "Por temporada · altitud de la sede", first: "Sede", what: "en sedes de llano y de altura" },
  rival: { title: "Por temporada · nivel del rival", first: "Rival", what: "contra cada nivel de rival" },
  importancia: { title: "Por temporada · importancia del partido", first: "Importancia", what: "en cada banda de importancia" },
};

const detail = (record: AltitudeSplit | null): string | undefined => (record && record.played > 0 ? `${recordText(record)} · ${record.points} puntos · goles ${record.goals_for}–${record.goals_against}` : undefined);

/**
 * El historial de un equipo en un bloque (altitud, nivel del rival o importancia): un grupo por fila, una temporada por columna y el total de todas.
 * Sirve para ver si una cifra de la temporada se sostiene en el tiempo; el Total suma los partidos de todas las temporadas.
 */
export default function TeamHistory({ block, seasons, current, team, hrefFor }: { block: HistoryBlock; seasons: TeamHistorySeason[]; current: number; team: string; hrefFor: (season: number) => string }) {
  const rows = historyRows(block, seasons);
  if (rows.length === 0 || seasons.length === 0) return null;
  const { title, first, what } = BLOCKS[block];
  return (
    <div className="min-w-0">
      <h3 className="mb-1 text-sm font-semibold">{title}</h3>
      <div className="overflow-x-auto rounded-lg border border-line bg-surface">
        <table className="w-full min-w-[420px] border-collapse text-sm">
          <caption className="sr-only">
            % de puntos de {team} {what}, temporada por temporada y en total
          </caption>
          <thead>
            <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
              <th scope="col" className="px-3 py-2 text-left">
                {first}
              </th>
              {seasons.map((item) => (
                <th key={item.season} scope="col" className="px-2 py-2 text-right">
                  <Link href={hrefFor(item.season)} scroll={false} aria-current={item.season === current ? "page" : undefined} className={`hover:text-ink ${item.season === current ? "font-semibold text-ink underline decoration-accent decoration-2 underline-offset-4" : ""}`}>
                    {item.season}
                  </Link>
                </th>
              ))}
              <th scope="col" className="border-l border-line px-3 py-2 text-right">
                Total
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => {
              const total = cellText(row.total);
              return (
                <tr key={row.key} className="border-b border-line last:border-0">
                  <th scope="row" className="px-3 py-2 text-left font-medium">
                    {row.label}
                  </th>
                  {row.cells.map((cell) => {
                    const text = cellText(cell.record);
                    return (
                      <td key={cell.season} className={`num px-2 py-2 text-right ${cell.season === current ? "bg-accent/5" : ""}`} title={detail(cell.record)}>
                        <span className={`block ${text.sub ? "" : "text-muted"}`}>{text.main}</span>
                        {text.sub ? <span className="block font-sans text-xs text-muted">{text.sub}</span> : null}
                      </td>
                    );
                  })}
                  <td className="num border-l border-line px-3 py-2 text-right font-semibold" title={detail(row.total)}>
                    <span className="block">{total.main}</span>
                    {total.sub ? <span className="block font-sans text-xs font-normal text-muted">{total.sub}</span> : null}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
