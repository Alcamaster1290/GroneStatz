import { pctText, recordText } from "@/lib/altitude";
import { bandHint, CONTEXT_CAUTION, isSmall, unknownNote } from "@/lib/contexts";
import type { ContextRow } from "@/lib/types";

function Table({ title, caption, rows, hint, firstColumn }: { title: string; caption: string; rows: ContextRow[]; hint?: (key: string) => string | null; firstColumn: string }) {
  return (
    <div className="min-w-0">
      <h3 className="mb-1 text-sm font-semibold">{title}</h3>
      <div className="overflow-x-auto rounded-lg border border-line bg-surface">
        <table className="w-full min-w-[420px] border-collapse text-sm">
          <caption className="sr-only">{caption}</caption>
          <thead>
            <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-muted">
              <th scope="col" className="px-3 py-2">{firstColumn}</th>
              <th scope="col" className="px-2 py-2 text-right">PJ</th>
              <th scope="col" className="px-2 py-2 text-right">G-E-P</th>
              <th scope="col" className="px-2 py-2 text-right">Pts</th>
              <th scope="col" className="px-2 py-2 text-right">% pts</th>
              <th scope="col" className="px-2 py-2 text-right">Goles</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => {
              const note = hint?.(row.key);
              return (
                <tr key={row.key} className={`border-b border-line last:border-0 ${row.played === 0 || isSmall(row.played) ? "text-muted" : ""}`}>
                  <th scope="row" className="px-3 py-2 text-left font-medium">
                    {row.key}
                    {note ? <span className="block text-xs font-normal text-muted">{note}</span> : null}
                  </th>
                  <td className="num px-2 py-2 text-right">
                    {row.played}
                    {isSmall(row.played) ? <span className="block text-xs">muestra chica</span> : null}
                  </td>
                  <td className="num px-2 py-2 text-right">{row.played === 0 ? "—" : recordText(row)}</td>
                  <td className="num px-2 py-2 text-right">{row.played === 0 ? "—" : row.points}</td>
                  <td className="num px-2 py-2 text-right font-semibold">{row.played === 0 ? "—" : pctText(row.pct)}</td>
                  <td className="num px-2 py-2 text-right">{row.played === 0 ? "—" : `${row.goals_for}–${row.goals_against}`}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/** Cómo le fue al equipo según el nivel del rival y la importancia del partido para él. */
export default function TeamContexts({
  team,
  rivalLevel,
  importance,
  unknownLevel,
  unknownImportance,
}: {
  team: string;
  rivalLevel: ContextRow[];
  importance: ContextRow[];
  unknownLevel: number;
  unknownImportance: number;
}) {
  const notes = [unknownNote(unknownLevel, "nivel del rival"), unknownNote(unknownImportance, "banda de importancia")].filter(Boolean);
  return (
    <div>
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Table title="Según el nivel del rival" caption={`Récord de ${team} contra cada nivel de rival`} rows={rivalLevel} firstColumn="Rival" />
        <Table title="Según la importancia del partido" caption={`Récord de ${team} en cada banda de importancia`} rows={importance} hint={bandHint} firstColumn="Importancia" />
      </div>
      <p className="mt-2 max-w-3xl text-xs text-muted">
        {CONTEXT_CAUTION}
        {notes.length ? ` ${notes.join(" ")}` : ""}
      </p>
    </div>
  );
}
