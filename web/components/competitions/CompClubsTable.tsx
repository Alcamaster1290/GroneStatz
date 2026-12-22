import Link from "next/link";
import ClubLink from "@/components/competitions/ClubLink";
import type { CompClubsRow, Liga } from "@/lib/competitionTypes";
import { clubsHref, groupPositionLabel, nextDir, playerHref, type ClubsOrder, type ClubsView } from "@/lib/competitionPlayers";

const NUM = "num px-2 py-2 text-right";

/** Cabeceras ordenables: la clave de `?orden=` y su explicación. Las demás columnas no se ordenan. */
const SORTABLE: Record<ClubsOrder, { label: string; title: string }> = {
  nombre: { label: "Club", title: "Nombre del club" },
  pts: { label: "Pts", title: "Puntos de la temporada (suma de sus partidos, sin ajustes)" },
  gf: { label: "GF", title: "Goles a favor" },
  gc: { label: "GC", title: "Goles en contra" },
  jugadores: { label: "Jugadores", title: "Jugadores que usó en la temporada" },
  amarillas: { label: "TA", title: "Tarjetas amarillas" },
};

/** Índice de los clubes de una temporada de Liga 2 o 3: una fila por club (ya ordenadas por `sortClubs`) con su posición en cada grupo, su campaña, cuántos jugadores usó, su goleador y
 * sus tarjetas. Las cabeceras ordenables son enlaces (orden en el servidor) con `aria-sort`. */
export default function CompClubsTable({ liga, season, rows, view }: { liga: Liga; season: number; rows: CompClubsRow[]; view: ClubsView }) {
  const sortHref = (key: ClubsOrder) => clubsHref(liga, season, { orden: key, dir: nextDir(view.orden, key, view.dir) });
  const header = (key: ClubsOrder, align: "left" | "right" = "right") => {
    const sorted = view.orden === key;
    return (
      <th scope="col" aria-sort={sorted ? (view.dir === "asc" ? "ascending" : "descending") : undefined} className={`px-2 py-2 font-medium ${align === "left" ? "text-left" : "text-right"}`}>
        <Link href={sortHref(key)} scroll={false} title={`${SORTABLE[key].title}. Pulsa para ordenar.`} className={`inline-flex items-center gap-0.5 whitespace-nowrap hover:text-ink ${sorted ? "text-ink" : ""}`}>
          {SORTABLE[key].label}
          {sorted ? <span aria-hidden>{view.dir === "asc" ? "▲" : "▼"}</span> : null}
        </Link>
      </th>
    );
  };
  const plainHeader = (label: string, title: string, align: "left" | "right" = "right") => (
    <th scope="col" title={title} className={`px-2 py-2 font-medium ${align === "left" ? "text-left" : "text-right"}`}>
      {label}
    </th>
  );

  return (
    <div className="overflow-x-auto rounded-lg border border-line bg-surface">
      <table className="w-full border-collapse text-sm">
        <caption className="sr-only">
          Clubes de la temporada {season}: posición por grupo, partidos, goles, puntos, jugadores usados, goleador y tarjetas
        </caption>
        <thead>
          <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
            {header("nombre", "left")}
            {plainHeader("Posición", "Posición en cada grupo que jugó", "left")}
            {plainHeader("PJ", "Partidos jugados")}
            {plainHeader("G-E-P", "Ganados, empatados y perdidos")}
            {header("gf")}
            {header("gc")}
            {header("pts")}
            {header("jugadores")}
            {plainHeader("Goleador", "Máximo goleador del club, sin autogoles", "left")}
            {header("amarillas")}
            {plainHeader("TR", "Tarjetas rojas")}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.club.key} className="border-b border-line last:border-0">
              <th scope="row" className="px-2 py-2 text-left font-normal">
                <ClubLink liga={liga} season={season} club={row.club} />
              </th>
              <td className="px-2 py-2">
                {row.groups.length === 0 ? (
                  <span className="text-muted">—</span>
                ) : (
                  <ul className="space-y-0.5">
                    {row.groups.map((group) => (
                      <li key={`${group.phase}-${group.group}`} className="whitespace-nowrap">
                        <span className="num">{groupPositionLabel(group)}</span>
                        {/* con varias fases, cada posición dice de cuál es */}
                        {row.groups.length > 1 ? <span className="text-xs text-muted"> · {group.phase_name}</span> : null}
                      </li>
                    ))}
                  </ul>
                )}
              </td>
              <td className={NUM}>{row.record.pj}</td>
              <td className={`${NUM} whitespace-nowrap`}>
                {row.record.g}-{row.record.e}-{row.record.p}
              </td>
              <td className={NUM}>{row.record.gf}</td>
              <td className={NUM}>{row.record.gc}</td>
              <td className={`${NUM} font-semibold`}>{row.record.pts}</td>
              <td className={NUM}>{row.players_used}</td>
              <td className="px-2 py-2">
                {row.top_scorer ? (
                  <span className="whitespace-nowrap">
                    <Link href={playerHref(liga, season, row.club.key, row.top_scorer.player_key)} className="hover:underline">
                      {row.top_scorer.player}
                    </Link>{" "}
                    <span className="num text-muted">
                      ({row.top_scorer.goals} <span className="sr-only">goles</span>
                      <span aria-hidden>g</span>)
                    </span>
                  </span>
                ) : (
                  <span className="text-muted">Sin goles</span>
                )}
              </td>
              <td className={NUM}>{row.yellow}</td>
              <td className={NUM}>{row.red}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
