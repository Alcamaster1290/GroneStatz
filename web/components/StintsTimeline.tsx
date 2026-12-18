import Link from "next/link";
import { Fragment, type ReactNode } from "react";
import { MoveLegend, MoveText } from "@/components/MatchIcons";
import { colorOutline, DEFAULT_DUEL_COLORS, type DuelColors, isDarkFill, MOMENTUM_WIDTH } from "@/lib/matchView";
import { slug } from "@/lib/format";
import { stintSpan, stintText, stintTitle } from "@/lib/stints";
import type { MatchStintsData, StintPlayer } from "@/lib/types";

const ROW_HEIGHT = 14;

/** Una barra con el tiempo del jugador en cancha, en la misma escala de minutos y con los mismos márgenes que el gráfico de impulso. */
function Bar({ player, side, xMax, colors }: { player: StintPlayer; side: "home" | "away"; xMax: number; colors: DuelColors }) {
  const x = (minute: number) => (minute / xMax) * MOMENTUM_WIDTH;
  const span = stintSpan(player, xMax);
  const approx = player.source === "estimado";
  const color = colors[side];
  return (
    <svg viewBox={`-30 0 ${MOMENTUM_WIDTH + 40} ${ROW_HEIGHT}`} aria-hidden className="block h-auto w-full">
      <rect x={0} y={3} width={MOMENTUM_WIDTH} height={ROW_HEIGHT - 6} rx={2} fill="var(--line)" />
      {[45, 90].map((minute) => (
        <line key={minute} x1={x(minute)} x2={x(minute)} y1={0} y2={ROW_HEIGHT} stroke="var(--pitch-line)" strokeWidth={1} strokeDasharray="3 3" />
      ))}
      {span ? (
        <>
          <rect x={x(span.from)} y={2} width={Math.max(x(span.to) - x(span.from), 2)} height={ROW_HEIGHT - 4} rx={2} fill={color} fillOpacity={approx ? 0.5 : 1} stroke={isDarkFill(color) ? "#ffffff" : "var(--ink)"} strokeOpacity={isDarkFill(color) ? (approx ? 0.7 : 0.9) : approx ? 0.45 : 0.22} strokeWidth={0.8} strokeDasharray={approx ? "3 2" : undefined} />
          {span.from > 0 ? <line x1={x(span.from)} x2={x(span.from)} y1={0} y2={ROW_HEIGHT} stroke="var(--ink)" strokeWidth={1.5} /> : null}
          {player.minute_out !== null ? (
            player.exit_reason === "expulsion" ? (
              <rect x={x(span.to) - 3.5} y={ROW_HEIGHT / 2 - 3.5} width={7} height={7} fill="var(--loss)" stroke="var(--surface)" strokeWidth={1} />
            ) : (
              <line x1={x(span.to)} x2={x(span.to)} y1={0} y2={ROW_HEIGHT} stroke="var(--ink)" strokeWidth={1.5} />
            )
          ) : null}
        </>
      ) : null}
    </svg>
  );
}

type PlayerHref = (player: StintPlayer) => string | null;

function Team({ name, side, players, season, xMax, colors, playerHref }: { name: string; side: "home" | "away"; players: StintPlayer[]; season: number; xMax: number; colors: DuelColors; playerHref?: PlayerHref }) {
  if (players.length === 0) return null;
  return (
    <div className="mt-4">
      <h4 className="mb-1 flex items-center gap-1.5 text-sm font-semibold">
        <span aria-hidden className="inline-block h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: colors[side], boxShadow: `0 0 0 1px ${colorOutline(colors[side])}` }} />
        {name}
      </h4>
      <ul className="divide-y divide-line">
        {players.map((player) => {
          const text = stintText(player);
          const href = playerHref ? playerHref(player) : `/jugadores/${slug(player.player_id, player.name)}?season=${season}`;
          return (
            <li key={player.player_id} title={stintTitle(player)} className="grid grid-cols-1 items-center gap-y-0.5 py-1 sm:grid-cols-[11rem_1fr]">
              {/* sin hueco entre columnas: la barra tiene que medir lo mismo que el gráfico de impulso para que los minutos queden alineados */}
              <div className="min-w-0 sm:pr-3">
                {href ? (
                  <Link href={href} className="block break-words text-sm leading-tight hover:underline">
                    {player.name}
                  </Link>
                ) : (
                  <span className="block break-words text-sm leading-tight">{player.name}</span>
                )}
                <span className="num block text-xs text-muted">
                  {/* cada dato es indivisible: si no cabe todo en una línea, se parte entre datos y no deja «min» solo */}
                  {[player.shirt_number !== null ? `#${player.shirt_number}` : null, text.move ? <MoveText move={text.move} /> : null, text.minutes, player.review ? "revisar" : null]
                    .filter((part): part is string | JSX.Element => part !== null)
                    .map((part, index) => (
                      <Fragment key={index}>
                        {index > 0 ? " · " : ""}
                        <span className="whitespace-nowrap">{part}</span>
                      </Fragment>
                    ))}
                </span>
              </div>
              <Bar player={player} side={side} xMax={xMax} colors={colors} />
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/**
 * El XI y los cambios de cada equipo: una barra por jugador con su tiempo en cancha, a la misma escala de minutos que el impulso, para leer una sobre otra.
 * Una barra punteada es un minuto estimado con los de SofaScore; la raya negra marca cuándo entró o salió y el cuadrado rojo, una expulsión.
 */
export default function StintsTimeline({ data, home, away, season, xMax, colors = DEFAULT_DUEL_COLORS, playerHref, intro }: { data: MatchStintsData; home: string; away: string; season: number; xMax: number; colors?: DuelColors; playerHref?: PlayerHref; intro?: ReactNode }) {
  const exact = data.sources.sofascore + data.sources.dechalaca;  // «sofascore» (incidentes) y «dechalaca» (ficha) son minutos exactos
  const total = exact + data.sources.estimado;
  return (
    <div className="mt-6">
      <h3 className="text-sm font-semibold">Minutos en cancha</h3>
      <p className="mt-0.5 text-xs text-muted">
        {intro ?? (
          <>
            Mismo eje de minutos que el impulso. <MoveLegend /> · ≈ estimado.{" "}
            {exact === 0 ? "Minutos estimados." : data.sources.estimado > 0 ? `${data.sources.estimado} de ${total} estimados.` : ""}
          </>
        )}
      </p>
      <Team name={home} side="home" players={data.players.home} season={season} xMax={xMax} colors={colors} playerHref={playerHref} />
      <Team name={away} side="away" players={data.players.away} season={season} xMax={xMax} colors={colors} playerHref={playerHref} />
    </div>
  );
}
