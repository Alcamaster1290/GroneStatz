import Link from "next/link";
import Crest from "@/components/Crest";
import MovementBadge from "@/components/MovementBadge";
import { altitudeParam } from "@/lib/altitude";
import { number, pct, slug } from "@/lib/format";
import { extremeTeams, perMatchRows, rankingColumn, type ColumnSpec } from "@/lib/leagueBest";
import type { MovementType } from "@/lib/movements";
import { href, nextDirection, type Params } from "@/lib/query";
import type { LeagueRow, LeagueTableData } from "@/lib/types";

interface Column extends ColumnSpec {
  label: string;
  title: string;
}

const RESULTS: Column[] = [
  { key: "pj", label: "PJ", title: "Partidos jugados", kind: "count", better: null },
  { key: "pts", label: "PTS", title: "Puntos", kind: "count", better: "max" },
  { key: "eff", label: "Efec %", title: "Efectividad: puntos obtenidos sobre los posibles (3 por partido)", kind: "percent", better: "max" },
  { key: "gf", label: "GF", title: "Goles a favor", kind: "goals", digits: [2, 0], better: "max" },
  { key: "gc", label: "GC", title: "Goles en contra", kind: "goals", digits: [2, 0], better: "min" },
  { key: "dg", label: "DG", title: "Diferencia de gol (siempre el total)", kind: "signed", better: "max" },
];

const STATS: Column[] = [
  { key: "xg", label: "xG", title: "Goles esperados a favor, con el modelo propio", kind: "decimal", digits: [2, 1], better: "max" },
  { key: "xga", label: "xGC", title: "Goles esperados en contra, con el modelo propio", kind: "decimal", digits: [2, 1], better: "min" },
  { key: "possession", label: "Pos %", title: "Posesión media (un total de porcentajes no tiene sentido)", kind: "decimal", digits: [1, 1], better: "max" },
  { key: "shots", label: "Tiros", title: "Tiros totales", kind: "decimal", digits: [1, 0], better: "max" },
  { key: "shots_against", label: "Tiros rec.", title: "Tiros recibidos: los que hicieron los rivales en esos partidos", kind: "decimal", digits: [1, 0], better: "min" },
  { key: "shots_on_target", label: "Al arco", title: "Tiros al arco", kind: "decimal", digits: [1, 0], better: "max" },
  { key: "corners", label: "Córners", title: "Tiros de esquina", kind: "decimal", digits: [1, 0], better: "max" },
  { key: "saves", label: "Atajadas", title: "Atajadas del arquero", kind: "decimal", digits: [1, 0], better: null }, // atajar más o menos depende de los tiros que se reciben: sin color
  { key: "fouls", label: "Faltas", title: "Faltas cometidas", kind: "decimal", digits: [1, 0], better: "min" },
  { key: "yellow", label: "TA", title: "Tarjetas amarillas", kind: "decimal", digits: [2, 0], better: "min" },
  { key: "red", label: "TR", title: "Tarjetas rojas", kind: "decimal", digits: [2, 0], better: "min" },
];

export interface LeagueView {
  fecha?: number;
  cond: string;
  /** Altura de la sede: todas, llano o altura. */
  altura: string;
  valores: string;
  orden: string;
  dir: "asc" | "desc";
}

/** Parámetros de la URL de la tabla; los valores por defecto se omiten para que las rutas queden limpias. */
export function leagueParams(view: LeagueView): Params {
  return {
    fecha: view.fecha,
    cond: view.cond === "general" ? undefined : view.cond,
    altura: altitudeParam(view.altura),
    valores: view.valores === "promedio" ? undefined : view.valores,
    orden: view.orden === "pts" ? undefined : view.orden,
    dir: view.dir === "desc" ? undefined : view.dir,
  };
}

const BEST_TITLE = "Mejor de la columna";
const WORST_TITLE = "Peor de la columna";

function format(row: LeagueRow, column: Column, values: string): string {
  const value = row[column.key] as number | null;
  if (value === null || value === undefined) return "—";
  if (column.kind === "percent") return pct(value, 1);
  if (column.kind === "signed") return value > 0 ? `+${value}` : String(value).replace("-", "−");
  if (column.kind === "count") return number(value);
  const [average, total] = column.digits ?? [1, 0];
  return number(value, values === "promedio" || column.key === "possession" ? average : total);
}

/** `perMatch` son las filas de la misma vista en promedio por partido: con ellas se deciden el verde y el rojo cuando la tabla muestra totales.
 * `badges` es el movimiento más grave de cada club de la temporada (por `team_id`), que se muestra como insignia junto al nombre. */
export default function LeagueTable({ table, baseHref, view, perMatch, badges }: { table: LeagueTableData; baseHref: string; view: LeagueView; perMatch?: LeagueRow[]; badges?: Record<string, MovementType> }) {
  const season = table.season;
  // el mejor (verde) y el peor (rojo) de cada columna, siempre por partido jugado: un club no es peor por haber jugado menos partidos
  const ranked = perMatchRows(perMatch ?? table.rows);
  const extremes = new Map([...RESULTS, ...STATS].map((column) => [column.key, extremeTeams(ranked, rankingColumn(column), "promedio")]));
  const isBest = (column: Column, row: LeagueRow) => extremes.get(column.key)?.best.has(row.team_id) ?? false;
  const isWorst = (column: Column, row: LeagueRow) => extremes.get(column.key)?.worst.has(row.team_id) ?? false;
  /** Clase, atributo y título de una celda según sea la mejor o la peor de su columna. */
  const mark = (column: Column, row: LeagueRow, fallback: string, note?: string) => {
    const top = isBest(column, row);
    const bottom = !top && isWorst(column, row);
    const label = top ? BEST_TITLE : bottom ? WORST_TITLE : undefined;
    return {
      className: top ? "cell-best" : bottom ? "cell-worst" : fallback,
      "data-best": top ? "true" : undefined,
      "data-worst": bottom ? "true" : undefined,
      title: [label, note].filter(Boolean).join(" · ") || undefined,
    };
  };
  const query = table.tournament === "Acumulada" ? `?season=${season}` : `?season=${season}&torneo=${table.tournament}`;
  const sortHref = (key: string) => href(baseHref, leagueParams({ ...view, orden: key, dir: nextDirection(view.orden, key, view.dir) }));
  const header = (column: Column, divider = false) => {
    const sorted = view.orden === column.key;
    return (
      <th key={column.key} scope="col" aria-sort={sorted ? (view.dir === "asc" ? "ascending" : "descending") : undefined} className={`px-2 py-2 text-right ${divider ? "border-l border-line" : ""}`}>
        <Link href={sortHref(column.key)} scroll={false} title={`${column.title}. Pulsa para ordenar.`} className={`inline-flex items-center gap-0.5 whitespace-nowrap hover:text-ink ${sorted ? "text-ink" : ""}`}>
          {column.label}
          {sorted ? <span aria-hidden>{view.dir === "asc" ? "▲" : "▼"}</span> : null}
        </Link>
      </th>
    );
  };

  return (
    <div className="overflow-x-auto rounded-lg border border-line bg-surface">
      <table className="w-full min-w-[1180px] border-collapse text-sm">
        <caption className="sr-only">
          Tabla de liga {table.tournament} {season}, {table.condition}, {table.values === "promedio" ? "promedio por partido" : "totales acumulados"}
        </caption>
        <thead>
          <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
            <th scope="col" className="w-10 px-3 py-2 text-right">
              #
            </th>
            <th scope="col" className="sticky left-0 z-10 bg-surface px-3 py-2 text-left">
              Equipo
            </th>
            {RESULTS.map((column) => header(column))}
            {STATS.map((column, index) => header(column, index === 0))}
          </tr>
        </thead>
        <tbody>
          {table.rows.map((row) => (
            <tr key={row.team_id} className="border-b border-line last:border-0 hover:bg-bg">
              <td className="num px-3 py-2 text-right text-muted">{row.pos}</td>
              <td className="sticky left-0 z-10 bg-surface px-3 py-2">
                <div className="flex items-center gap-2">
                  <Link href={`/equipos/${slug(row.team_id, row.name ?? String(row.team_id))}${query}`} className="flex items-center gap-2 whitespace-nowrap font-medium hover:underline">
                    <Crest team={{ name: row.name ?? "", color: row.color, crest: row.crest }} size={24} />
                    {row.name}
                  </Link>
                  {badges?.[String(row.team_id)] ? <MovementBadge tipo={badges[String(row.team_id)]} /> : null}
                </div>
              </td>
              {RESULTS.map((column) => {
                const { className, ...attributes } = mark(column, row, column.key === "pts" ? "bg-accent/10 font-semibold" : view.orden === column.key ? "bg-accent/5" : "");
                return (
                  <td key={column.key} className={`num px-2 py-2 text-right ${className}`} {...attributes}>
                    {format(row, column, table.values)}
                  </td>
                );
              })}
              {STATS.map((column, index) => {
                const partial = column.key === "possession" || row.n_stats < row.pj ? `${row.n_stats} de ${row.pj} partidos con estadísticas de equipo` : undefined;
                const { className, ...attributes } = mark(column, row, view.orden === column.key ? "bg-accent/5" : "", partial);
                return (
                  <td key={column.key} className={`num px-2 py-2 text-right ${index === 0 ? "border-l border-line" : ""} ${className}`} {...attributes}>
                    {format(row, column, table.values)}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
