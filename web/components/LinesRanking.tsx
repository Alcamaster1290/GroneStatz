import Link from "next/link";
import Crest from "@/components/Crest";
import PlayerPhoto from "@/components/PlayerPhoto";
import { slug } from "@/lib/format";
import { BOX_LABEL, ciText, comboName, contextFacts, contrastText, linkSeason, metricText, minutesText, rowTags, seasonsText, type RowTag } from "@/lib/lines";
import type { LineRow } from "@/lib/linesTypes";
import { href } from "@/lib/query";

const TAG_CLASS: Record<RowTag["tone"], string> = {
  win: "border-win/40 bg-win/10 text-win",
  loss: "border-loss/40 bg-loss/10 text-loss",
  warn: "border-[color:var(--warn)] text-[color:var(--warn)]",
  neutral: "border-line-strong text-muted",
};
const TAG_MARK: Record<RowTag["tone"], string> = { win: "✓ ", loss: "✗ ", warn: "", neutral: "" };

/** Fotos de la combinación: 2 y 3 solapadas en fila, 4 en una rejilla de 2 × 2 para no desbordar a 390 px. */
function Photos({ item, query }: { item: LineRow; query: { season: number | undefined } }) {
  const count = item.players.length;
  const size = count === 2 ? 48 : 44;
  const layout = count === 4 ? "grid grid-cols-2 gap-1" : count === 3 ? "flex items-center -space-x-1" : "flex items-center -space-x-2";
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

function Row({ item, season }: { item: LineRow; season: number }) {
  const name = comboName(item.players) ?? "";
  const target = linkSeason(item, season);
  const query = { season: target ?? undefined };
  const ci = ciText(item.ci_low, item.ci_high);
  const facts = contextFacts(item);
  const seasons = season === 0 ? seasonsText(item.seasons) : "";
  const minutes = minutesText(item);
  return (
    <li className="rounded-lg border border-line bg-surface p-3 sm:p-4">
      <article aria-label={`Puesto ${item.rank}: ${name}, ${item.team.name}`} className="grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-x-3 gap-y-2 sm:grid-cols-[auto_auto_minmax(0,1fr)_auto] sm:gap-x-4">
        <div className="num col-start-1 row-start-1 flex h-11 w-11 items-center justify-center rounded-md bg-primary text-lg font-semibold text-primary-ink">
          <span className="sr-only">Puesto </span>
          {item.rank}
        </div>

        <div className="col-start-2 row-start-1 sm:col-start-2">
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
            {facts.map((fact) => (
              <span key={fact} className="whitespace-nowrap">
                · {fact}
              </span>
            ))}
          </p>
          <p className="num mt-1 text-sm">{contrastText(item)}</p>
          {minutes ? (
            <p className="num mt-1 break-words text-xs leading-relaxed text-muted">
              <span className="font-medium text-ink">Por minutos en cancha: </span>
              {minutes}
            </p>
          ) : null}
          <ul className="mt-2 flex flex-wrap gap-1.5" aria-label="Lectura de la fila">
            {rowTags(item).map((tag) => (
              <li key={tag.key} className={`rounded-md border px-2 py-0.5 text-xs font-medium ${TAG_CLASS[tag.tone]}`}>
                {TAG_MARK[tag.tone]}
                {tag.text}
              </li>
            ))}
          </ul>
        </div>

        <div className="col-start-3 row-start-1 rounded-md bg-wash px-3 py-2 text-right sm:col-start-4">
          <p className="num text-2xl font-semibold leading-none sm:text-3xl">{metricText(item.value)}</p>
          <p className="mt-1 max-w-[9rem] text-[11px] leading-tight text-muted">{BOX_LABEL[item.line]}</p>
          {ci ? <p className="num mt-0.5 whitespace-nowrap text-[11px] text-muted">{ci}</p> : null}
        </div>
      </article>
    </li>
  );
}

/** Ranking de combinaciones al estilo de la infografía: puesto, fotos, nombres, equipo y contexto, la métrica que ordena con su IC95, el contraste con el equipo sin ellos, el contraste por minutos y la evidencia graduada. */
export default function LinesRanking({ rows, season }: { rows: LineRow[]; season: number }) {
  return (
    <ol role="list" className="space-y-2.5">
      {rows.map((item) => (
        <Row key={`${item.team.team_id}-${item.players.map((player) => player.player_id).join("-")}`} item={item} season={season} />
      ))}
    </ol>
  );
}
