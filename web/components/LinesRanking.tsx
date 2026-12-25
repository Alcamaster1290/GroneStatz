import Link from "next/link";
import Crest from "@/components/Crest";
import PlayerPhoto from "@/components/PlayerPhoto";
import { slug } from "@/lib/format";
import { comboName, improveShown, LINE_NOUN, lineStats, linkSeason, rankText, scoreText, seasonsText, type StatView } from "@/lib/lines";
import type { LineKey, LineRow, LineWeight } from "@/lib/linesTypes";
import { href } from "@/lib/query";

/** Fotos de la combinación: 2 y 3 solapadas en fila. */
function Photos({ item, query }: { item: LineRow; query: { season: number | undefined } }) {
  const size = item.players.length === 2 ? 48 : 44;
  const layout = item.players.length === 3 ? "flex items-center -space-x-1" : "flex items-center -space-x-2";
  return (
    <div className={layout}>
      {item.players.map((player) => (
        <Link
          key={player.player_id}
          href={href(`/jugadores/${slug(player.player_id, player.name)}`, query)}
          aria-label={`Ficha de ${player.name}`}
          className="rounded-full ring-2 ring-[color:var(--surface)] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2"
        >
          <PlayerPhoto name={player.name} photo={player.photo} color={item.team.color} size={size} />
        </Link>
      ))}
    </div>
  );
}

/** Una variable con su cifra, su contexto y su percentil frente a las demás combinaciones: la barra acompaña al número, nunca lo reemplaza. */
function Stat({ stat }: { stat: StatView }) {
  return (
    <li className="min-w-0 rounded-md bg-wash px-2.5 py-2">
      <p className="text-[11px] leading-tight text-muted">{stat.label}</p>
      <p className="num mt-0.5 text-sm font-semibold leading-tight">{stat.value}</p>
      {stat.detail ? <p className="num mt-0.5 text-[11px] leading-tight text-muted">{stat.detail}</p> : null}
      {stat.pct !== null ? (
        <div className="mt-1.5 flex items-center gap-1.5">
          <span aria-hidden className="h-1.5 flex-1 overflow-hidden rounded-full bg-line">
            <span className="block h-full rounded-full bg-accent" style={{ width: `${stat.pct}%` }} />
          </span>
          <span className="num shrink-0 text-[11px] font-medium text-ink">Percentil {stat.pct}</span>
        </div>
      ) : (
        <p className="mt-1.5 text-[11px] text-muted">Percentil sin dato</p>
      )}
    </li>
  );
}

function Row({ item, season, line, weights }: { item: LineRow; season: number; line: LineKey; weights: LineWeight[] | undefined }) {
  const name = comboName(item.players) ?? "";
  const target = linkSeason(item, season);
  const query = { season: target ?? undefined };
  const seasons = season === 0 ? seasonsText(item.seasons) : "";
  const stats = lineStats(item, line, weights);
  const improves = improveShown(item); // null cuando la API no lo publica en esta línea: no se muestra
  return (
    <li className="rounded-lg border border-line bg-surface p-3 sm:p-4">
      <article aria-label={`Puesto ${rankText(item.rank)}: ${name}, ${item.team.name}`}>
        <div className="grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-x-3 gap-y-2 sm:grid-cols-[auto_auto_minmax(0,1fr)_auto] sm:gap-x-4">
          <div className="num col-start-1 row-start-1 flex h-11 w-11 items-center justify-center rounded-md bg-primary text-lg font-semibold text-primary-ink">
            <span className="sr-only">Puesto </span>
            {rankText(item.rank)}
          </div>
          <div className="col-start-2 row-start-1">
            <Photos item={item} query={query} />
          </div>
          <div className="col-span-3 row-start-2 min-w-0 sm:col-span-1 sm:col-start-3 sm:row-start-1">
            <h3 className="break-words text-base font-semibold leading-snug sm:text-lg">{name}</h3>
            <p className="flex flex-wrap items-center gap-x-1.5 text-sm text-muted">
              <Link href={href(`/equipos/${slug(item.team.team_id, item.team.name)}`, query)} className="inline-flex min-h-[44px] items-center gap-1.5 text-ink underline-offset-2 hover:underline">
                <Crest team={item.team} size={20} />
                {item.team.name}
              </Link>
              {seasons ? <span>· {seasons}</span> : null}
              <span className="num whitespace-nowrap">· {item.matches} partidos juntos</span>
            </p>
          </div>
          <dl className="col-start-3 row-start-1 flex gap-2 sm:col-start-4">
            <div className="rounded-md bg-wash px-3 py-2 text-right">
              <dt className="text-[11px] leading-tight text-muted">Puntaje</dt>
              <dd className="num text-2xl font-semibold leading-none">{scoreText(item.score_shrunk)}</dd>
              <dd className="mt-1 max-w-[8rem] text-[11px] leading-tight text-muted">pts/partido sobre el promedio</dd>
            </div>
            {improves ? (
              <div className="hidden rounded-md bg-wash px-3 py-2 text-right sm:block">
                <dt className="text-[11px] leading-tight text-muted">Mejora a su equipo</dt>
                <dd className="num text-2xl font-semibold leading-none">{improves}</dd>
                <dd className="mt-1 max-w-[8rem] text-[11px] leading-tight text-muted">probabilidad de que rinda más con ellos</dd>
              </div>
            ) : null}
          </dl>
        </div>
        {improves ? (
          <p className="num mt-2 text-sm sm:hidden">
            <span className="text-muted">Mejora a su equipo: </span>
            <span className="font-semibold">{improves}</span>
          </p>
        ) : null}
        <ul className="mt-3 grid grid-cols-2 gap-2 lg:grid-cols-5" aria-label={`Cifras de ${name}`}>
          {stats.map((stat) => (
            <Stat key={stat.key} stat={stat} />
          ))}
        </ul>
      </article>
    </li>
  );
}

/** Ranking de combinaciones por puntaje encogido hacia el promedio: puesto, fotos, equipo, puntaje, % de mejora a su equipo y las cifras de la línea con su percentil. */
export default function LinesRanking({ rows, season, line, weights }: { rows: LineRow[]; season: number; line: LineKey; weights?: LineWeight[] }) {
  const noun = LINE_NOUN[line];
  return (
    <>
      <p className="mb-2 text-xs text-muted">
        Percentil: posición frente a las demás {noun.many} del alcance (99 = la mejor en esa cifra; en goles, xG y tiros en contra, recibir menos es mejor).
      </p>
      <ol role="list" className="space-y-2.5">
        {rows.map((item) => (
          <Row key={`${item.order ?? ""}-${item.team.team_id}-${item.players.map((player) => player.player_id).join("-")}`} item={item} season={season} line={line} weights={weights} />
        ))}
      </ol>
    </>
  );
}
