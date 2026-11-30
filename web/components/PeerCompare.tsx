import Link from "next/link";
import Crest from "@/components/Crest";
import MiniHeat from "@/components/MiniHeat";
import PlayerCompareTable from "@/components/PlayerCompareTable";
import PlayerPhoto from "@/components/PlayerPhoto";
import ShortlistPeers from "@/components/ShortlistPeers";
import { number, pct, slug } from "@/lib/format";
import { type CompanionView, peersHref, toggledVs } from "@/lib/teammates";
import type { PeerPlayer, PlayerPeers, PlayersData } from "@/lib/types";

const COLORS = ["var(--cmp-1)", "var(--cmp-2)", "var(--cmp-3)", "var(--cmp-4)", "var(--cmp-1)", "var(--cmp-2)"];
const REASON: Record<string, string> = {
  unknown: "no existe en los datos",
  no_data_for_season: "no tiene estadísticas en esta temporada",
  other_role: "juega en otra posición (solo se compara con jugadores de la misma)",
  too_many: "ya hay el máximo de jugadores a la vez",
};

/** Un jugador de la lista de candidatos, con el enlace que lo agrega (o el motivo por el que no se puede). */
function Candidate({ row, season, href, chosen, full }: { row: PlayersData["rows"][number]; season: number; href: string; chosen: boolean; full: boolean }) {
  return (
    <li className="flex items-center gap-3 border-t border-line py-2 first:border-0">
      <PlayerPhoto name={row.name} photo={row.photo} color={row.team?.color} size={32} />
      <div className="min-w-0 flex-1">
        <Link href={`/jugadores/${slug(row.player_id, row.name)}?season=${season}`} className="block truncate text-sm font-medium hover:underline">
          {row.name}
        </Link>
        <span className="flex items-center gap-1 truncate text-xs text-muted">
          {row.team ? <Crest team={row.team} size={12} /> : null}
          {row.team?.name ?? "—"} · <span className="num">{number(row.minutes)}</span> min
        </span>
      </div>
      {chosen ? (
        <span className="text-xs text-muted">ya está</span>
      ) : full ? (
        <span className="text-xs text-muted">máximo</span>
      ) : (
        <Link href={href} className="rounded-md border border-line px-2 py-1 text-xs hover:border-accent hover:text-ink" aria-label={`Comparar con ${row.name}`}>
          Comparar
        </Link>
      )}
    </li>
  );
}

function HeatCard({ player, index, season, removeHref }: { player: PeerPlayer; index: number; season: number; removeHref: string | null }) {
  return (
    <figure className="m-0 min-w-0">
      <span className="mb-1 block h-1 rounded-full" style={{ background: COLORS[index] }} aria-hidden />
      <MiniHeat uid={`mini-${player.player_id}`} cells={player.heat.cells} cols={player.heat.cols} rows={player.heat.rows} label={`Heatmap de ${player.name} en ${season}`} />
      <figcaption className="mt-1 text-xs">
        <span className="flex items-center gap-1.5">
          <PlayerPhoto name={player.name} photo={player.photo} color={player.team?.color} size={22} />
          {player.is_self ? (
            <span className="truncate font-semibold">{player.name}</span>
          ) : (
            <Link href={`/jugadores/${slug(player.player_id, player.name)}?season=${season}`} className="truncate font-semibold hover:underline">
              {player.name}
            </Link>
          )}
        </span>
        <span className="num mt-0.5 block text-muted">
          {player.heat.total > 0 ? (
            <>
              {player.is_self ? "su heatmap" : player.heat_similarity !== null ? `zona parecida: ${pct(player.heat_similarity, 0)}` : "sin heatmap"}
              {player.profile_similarity !== null ? ` · perfil ${number(player.profile_similarity, 0)}` : ""}
            </>
          ) : (
            "sin heatmap en la temporada"
          )}
        </span>
        {removeHref ? (
          <Link href={removeHref} className="text-muted underline hover:text-ink" aria-label={`Quitar a ${player.name} de la comparación`}>
            Quitar
          </Link>
        ) : null}
      </figcaption>
    </figure>
  );
}

/**
 * El jugador frente a otros de su posición: sus parecidos aparecen primero como sugeridos (se pueden quitar y volver a poner), y además se puede elegir a otros del buscador general
 * o de la lista corta. Compara los heatmaps (con cuánto se parece la zona de cada uno y un mapa de lo que el jugador tiene de más o de menos frente al promedio de los demás) y las
 * estadísticas por 90 con su percentil. La elección vive en la URL (`vs`, `buscar`, `lista`), así que funciona sin JavaScript y se puede compartir.
 */
export default function PeerCompare({
  peers,
  path,
  season,
  view,
  found,
  fromList,
}: {
  peers: PlayerPeers;
  path: string;
  season: number;
  view: CompanionView;
  found: PlayersData | null;
  fromList: PlayersData | null;
}) {
  const suggestedIds = peers.suggested.map((item) => item.player_id);
  const comparedIds = peers.compared.filter((item) => !item.is_self).map((item) => item.player_id);
  const next = (id: number) => peersHref(path, season, { ...view, vs: toggledVs(view.vs, suggestedIds, id) });
  const only = (ids: number[] | null) => peersHref(path, season, { ...view, vs: ids });
  const full = comparedIds.length >= peers.max_peers;
  const self = peers.compared.find((item) => item.is_self);
  const others = peers.compared.filter((item) => !item.is_self);
  const candidates = (rows: PlayersData["rows"]) => rows.filter((row) => row.player_id !== peers.player_id);

  return (
    <div className="space-y-6">
      <div>
        <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted">Con quién comparar</h3>
        <p className="mb-2 text-xs text-muted">
          Los sugeridos son los {peers.role_label?.toLowerCase()}s de la temporada con el perfil por 90 más cercano. Pulsa uno para quitarlo o ponerlo; hasta {peers.max_peers} a la vez.
        </p>
        {peers.suggested.length > 0 ? (
          <ul className="flex flex-wrap gap-2" aria-label="Jugadores parecidos sugeridos">
            {peers.suggested.map((item) => {
              const on = comparedIds.includes(item.player_id);
              return (
                <li key={item.player_id}>
                  <Link
                    href={next(item.player_id)}
                    aria-current={on ? "true" : undefined}
                    title={on ? "En la comparación: pulsa para quitarlo" : "Pulsa para agregarlo a la comparación"}
                    className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs ${on ? "border-accent bg-accent/10 font-semibold" : "border-line text-muted hover:text-ink"}`}
                  >
                    <span className="num text-muted">{item.rank}</span>
                    {item.name}
                    <span className="num text-muted">· {number(item.similarity, 0)}</span>
                  </Link>
                </li>
              );
            })}
          </ul>
        ) : (
          <p className="text-sm text-muted">Sin parecidos sugeridos: se buscan solo entre quienes tienen minutos suficientes en su posición. Igual puedes elegir a otros abajo.</p>
        )}
        <p className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs">
          <Link href={only(null)} className="text-muted underline hover:text-ink">
            Volver a los sugeridos
          </Link>
          {comparedIds.length > 0 ? (
            <Link href={only([])} className="text-muted underline hover:text-ink">
              Quitar a todos
            </Link>
          ) : null}
        </p>
        {peers.rejected.length > 0 ? (
          <ul role="status" className="mt-2 space-y-0.5 text-xs text-muted">
            {peers.rejected.map((item) => (
              <li key={item.player_id}>
                No se comparó con {item.name ?? `el jugador ${item.player_id}`}: {REASON[item.reason] ?? item.reason}.
              </li>
            ))}
          </ul>
        ) : null}
      </div>

      {others.length === 0 ? (
        <p className="rounded-lg border border-dashed border-line p-5 text-sm text-muted">No hay con quién comparar todavía: elige a alguien de los sugeridos o agrega a otro jugador abajo.</p>
      ) : (
        <>
          <section aria-labelledby="parecidos-zona">
            <h3 id="parecidos-zona" className="mb-2 text-sm font-semibold">
              Dónde juegan
            </h3>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {peers.compared.map((player, index) => (
                <HeatCard key={player.player_id} player={player} index={index} season={season} removeHref={player.is_self ? null : next(player.player_id)} />
              ))}
              {peers.difference.length > 0 ? (
                <figure className="m-0 min-w-0">
                  <span className="mb-1 block h-1 rounded-full" style={{ background: "linear-gradient(to right, var(--cmp-1), var(--cmp-2))" }} aria-hidden />
                  <MiniHeat uid="mini-diff" delta={peers.difference} cols={self?.heat.cols ?? 20} rows={self?.heat.rows ?? 20} label={`Diferencia entre el heatmap de ${self?.name} y el promedio de los demás`} />
                  <figcaption className="mt-1 text-xs">
                    <span className="block font-semibold">Diferencia</span>
                    <span className="block text-muted">
                      <span className="font-medium" style={{ color: "var(--cmp-1)" }}>
                        Azul
                      </span>
                      : donde {self?.name} toca más que el promedio de los demás.{" "}
                      <span className="font-medium" style={{ color: "var(--cmp-2)" }}>
                        Naranja
                      </span>
                      : donde tocan más ellos. Cada heatmap se mide como parte de sus propios toques.
                    </span>
                  </figcaption>
                </figure>
              ) : null}
            </div>
          </section>

          {peers.stats ? (
            <section aria-labelledby="parecidos-stats">
              <h3 id="parecidos-stats" className="mb-2 text-sm font-semibold">
                Estadísticas por 90
              </h3>
              <PlayerCompareTable data={peers.stats} removeHref={(id) => (id === peers.player_id ? null : next(id))} />
              <p className="mt-2 text-xs text-muted">
                El percentil es frente a su propia posición en la temporada ({peers.stats.min_minutes}+ minutos). El mejor de cada fila va resaltado.{" "}
                <Link href={`/comparador/jugadores?season=${season}&ids=${[peers.player_id, ...comparedIds].slice(0, 4).join(",")}`} className="underline hover:text-ink">
                  Abrir en el comparador
                </Link>
              </p>
            </section>
          ) : null}
        </>
      )}

      <section aria-labelledby="parecidos-agregar" className="rounded-lg border border-line bg-surface p-4">
        <h3 id="parecidos-agregar" className="text-sm font-semibold">
          Comparar con otro jugador
        </h3>
        <p className="mb-3 mt-1 text-xs text-muted">Busca a cualquier {peers.role_label?.toLowerCase()} de la temporada o elige de tu lista corta. Solo se compara con jugadores de la misma posición.</p>
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
          <div>
            <form method="get" action={path} className="flex flex-wrap items-end gap-2">
              <input type="hidden" name="season" value={season} />
              {view.scope === "temporada" ? <input type="hidden" name="alcance" value="temporada" /> : null}
              {view.vs !== null ? <input type="hidden" name="vs" value={view.vs.length > 0 ? view.vs.join(",") : "-"} /> : null}
              <label className="min-w-0 flex-1 text-sm">
                <span className="mb-1 block text-xs uppercase tracking-wide text-muted">Buscar por nombre</span>
                <input name="buscar" defaultValue={view.search} placeholder="Nombre del jugador" maxLength={60} className="w-full rounded-md border border-line bg-surface px-2 py-1.5 text-sm text-ink" />
              </label>
              <button type="submit" className="rounded-md bg-accent px-3 py-1.5 text-sm font-semibold text-white hover:opacity-90">
                Buscar
              </button>
            </form>
            {view.search ? (
              found && candidates(found.rows).length > 0 ? (
                <ul className="mt-2" aria-label={`Resultados de «${view.search}»`}>
                  {candidates(found.rows).map((row) => (
                    <Candidate key={row.player_id} row={row} season={season} href={next(row.player_id)} chosen={comparedIds.includes(row.player_id)} full={full} />
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-sm text-muted">Nadie llamado «{view.search}» de esa posición con minutos en {season}.</p>
              )
            ) : null}
          </div>
          <div>
            <ShortlistPeers path={path} season={season} view={view} />
            {view.list.length > 0 ? (
              fromList && candidates(fromList.rows).length > 0 ? (
                <ul className="mt-2" aria-label="De tu lista corta">
                  {candidates(fromList.rows).map((row) => (
                    <Candidate key={row.player_id} row={row} season={season} href={next(row.player_id)} chosen={comparedIds.includes(row.player_id)} full={full} />
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-sm text-muted">Nadie de tu lista corta es de esa posición con estadísticas en {season}.</p>
              )
            ) : null}
          </div>
        </div>
      </section>
    </div>
  );
}
