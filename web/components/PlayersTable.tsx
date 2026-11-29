import Link from "next/link";
import Crest from "@/components/Crest";
import PlayerPhoto from "@/components/PlayerPhoto";
import { number, slug } from "@/lib/format";
import { POSITION_LABEL, ROLE_SHORT } from "@/lib/labels";
import { nextPlayerDirection, playerParams, type PlayerView } from "@/lib/players";
import { href, type Params } from "@/lib/query";
import type { PlayerRow, PlayersData } from "@/lib/types";
import { ShortlistToggle } from "@/components/Shortlist";

type Kind = "int" | "count" | "decimal" | "percent";

interface Column {
  key: keyof PlayerRow & string;
  label: string;
  title: string;
  kind: Kind;
  /** Decimales cuando la columna va por 90 y cuando va en total. */
  digits?: [number, number];
}

const SUMMARY: Column[] = [
  { key: "matches", label: "PJ", title: "Partidos con minutos registrados", kind: "int" },
  { key: "minutes", label: "Min", title: "Minutos jugados", kind: "int" },
  { key: "rating", label: "Nota", title: "Valoración media por partido", kind: "decimal", digits: [2, 2] },
];

/** Lo que se ve en una transmisión. */
const TELEVISION: Column[] = [
  { key: "goals", label: "G", title: "Goles", kind: "count", digits: [2, 0] },
  { key: "assists", label: "A", title: "Asistencias", kind: "count", digits: [2, 0] },
  { key: "xg", label: "xG", title: "Goles esperados, con el modelo propio", kind: "count", digits: [2, 1] },
  { key: "shots", label: "Tiros", title: "Tiros", kind: "count", digits: [2, 0] },
  { key: "shots_on_target", label: "Al arco", title: "Tiros al arco", kind: "count", digits: [2, 0] },
  { key: "saves", label: "Atajadas", title: "Atajadas del arquero", kind: "count", digits: [2, 0] },
];

/** Lo que se mira para evaluar a un jugador. */
const SCOUTING: Column[] = [
  { key: "key_passes", label: "P. clave", title: "Pases que terminan en un tiro", kind: "count", digits: [2, 0] },
  { key: "passes", label: "Pases", title: "Pases intentados", kind: "count", digits: [1, 0] },
  { key: "pass_pct", label: "Pase %", title: "Precisión de pases (desde 100 pases)", kind: "percent" },
  { key: "dribbles_won", label: "Regates", title: "Regates ganados", kind: "count", digits: [2, 0] },
  { key: "tackles", label: "Entradas", title: "Entradas", kind: "count", digits: [2, 0] },
  { key: "interceptions", label: "Interc.", title: "Intercepciones", kind: "count", digits: [2, 0] },
  { key: "aerials_won", label: "Aéreos", title: "Duelos aéreos ganados", kind: "count", digits: [2, 0] },
  { key: "duel_pct", label: "Duelos %", title: "Duelos ganados sobre los disputados (desde 30)", kind: "percent" },
];

function format(row: PlayerRow, column: Column, values: string, unavailable: string[]): string {
  if (unavailable.includes(column.key)) return "—";
  if (column.key === "saves" && row.role !== "G") return "—"; // las atajadas son de arqueros: en un jugador de campo no es un cero, es que no aplica
  const value = row[column.key] as number | null;
  if (value === null || value === undefined) return "—";
  if (column.kind === "percent") return `${number(value, 1)} %`;
  if (column.kind === "int") return number(value);
  const [perNinety, total] = column.digits ?? [2, 0];
  return number(value, values === "por90" ? perNinety : total);
}

/** `extra` son parámetros fijos de la página (por ejemplo los ids de la lista corta) que los encabezados conservan al ordenar. */
export default function PlayersTable({ data, view, baseHref, extra = {} }: { data: PlayersData; view: PlayerView; baseHref: string; extra?: Params }) {
  const season = data.season;
  const sortHref = (key: string) => href(baseHref, { ...extra, ...playerParams({ ...view, sort: key, dir: nextPlayerDirection(view.sort, key, view.dir), page: 1 }) });
  const header = (column: { key: string; label: string; title: string }, align: "left" | "right" = "right", divider = false, sticky = false) => {
    const sorted = view.sort === column.key;
    return (
      <th
        key={column.key}
        scope="col"
        aria-sort={sorted ? (view.dir === "asc" ? "ascending" : "descending") : undefined}
        className={`py-2 ${align === "left" ? "text-left" : "text-right"} ${sticky ? "sticky left-0 z-10 bg-surface px-3" : "px-1.5"} ${divider ? "border-l border-line" : ""}`}
      >
        <Link href={sortHref(column.key)} title={`${column.title}. Pulsa para ordenar.`} className={`inline-flex items-center gap-0.5 whitespace-nowrap hover:text-ink ${sorted ? "text-ink" : ""}`}>
          {column.label}
          {sorted ? <span aria-hidden>{view.dir === "asc" ? "▲" : "▼"}</span> : null}
        </Link>
      </th>
    );
  };
  const cell = (row: PlayerRow, column: Column, divider = false) => {
    const missing = data.unavailable.includes(column.key);
    return (
      <td
        key={column.key}
        className={`num px-1.5 py-2 text-right ${divider ? "border-l border-line" : ""} ${view.sort === column.key ? "bg-accent/5" : ""} ${missing ? "text-muted" : ""}`}
        title={missing ? "La fuente de datos no registró esta estadística en la temporada" : undefined}
      >
        {format(row, column, data.filters.values, data.unavailable)}
      </td>
    );
  };

  return (
    <div className="overflow-x-auto rounded-lg border border-line bg-surface">
      <table className="w-full min-w-[1240px] border-collapse text-sm">
        <caption className="sr-only">
          Jugadores de {season}, {data.filters.values === "por90" ? "cifras por 90 minutos" : "totales de la temporada"}
        </caption>
        <thead>
          <tr className="text-xs uppercase tracking-wide text-muted">
            <th colSpan={3 + SUMMARY.length} />
            <th colSpan={TELEVISION.length} className="border-l border-line px-2 pt-2 text-left font-semibold">
              En la transmisión
            </th>
            <th colSpan={SCOUTING.length} className="border-l border-line px-2 pt-2 text-left font-semibold">
              Scouting
            </th>
          </tr>
          <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
            <th scope="col" className="w-10 px-3 py-2 text-right">
              #
            </th>
            {header({ key: "name", label: "Jugador", title: "Nombre" }, "left", false, true)}
            {header({ key: "age", label: "Edad", title: "Edad a mitad de temporada (1 de julio)" })}
            {SUMMARY.map((column) => header(column))}
            {TELEVISION.map((column, index) => header(column, "right", index === 0))}
            {SCOUTING.map((column, index) => header(column, "right", index === 0))}
          </tr>
        </thead>
        <tbody>
          {data.rows.map((row, index) => (
            <tr key={row.player_id} className="border-b border-line last:border-0 hover:bg-bg">
              <td className="num px-3 py-2 text-right text-muted">{data.offset + index + 1}</td>
              <td className="sticky left-0 z-10 bg-surface px-3 py-1.5">
                <div className="flex items-center gap-2 whitespace-nowrap">
                  <ShortlistToggle id={row.player_id} name={row.name} />
                  <PlayerPhoto name={row.name} photo={row.photo} color={row.team?.color} size={32} />
                  <div className="min-w-0">
                    <Link href={`/jugadores/${slug(row.player_id, row.name)}?season=${season}`} className="block font-medium hover:underline">
                      {row.name}
                    </Link>
                    <span className="flex items-center gap-1 text-xs text-muted">
                      {row.team ? (
                        <Link href={`/equipos/${slug(row.team.team_id, row.team.name)}?season=${season}`} className="flex items-center gap-1 hover:underline">
                          <Crest team={row.team} size={12} />
                          {row.team.name}
                        </Link>
                      ) : (
                        "—"
                      )}
                      <span aria-hidden>·</span>
                      <abbr title={row.role ? POSITION_LABEL[row.role] : "Sin posición registrada"} className="no-underline">
                        {row.role ? ROLE_SHORT[row.role] : "—"}
                      </abbr>
                    </span>
                  </div>
                </div>
              </td>
              <td className="num px-1.5 py-2 text-right">{number(row.age, 1)}</td>
              {SUMMARY.map((column) => cell(row, column))}
              {TELEVISION.map((column, columnIndex) => cell(row, column, columnIndex === 0))}
              {SCOUTING.map((column, columnIndex) => cell(row, column, columnIndex === 0))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
