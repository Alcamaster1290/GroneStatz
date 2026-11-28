import { PitchGround, PitchLines } from "@/components/PitchLines";
import { POSITION_LABEL } from "@/lib/labels";
import { strategyText } from "@/lib/matchView";
import { FULL_PITCH, averagePositionToPitch } from "@/lib/pitch";
import type { MatchPositionsData } from "@/lib/types";

const { width: WIDTH, height: HEIGHT } = FULL_PITCH;
const DOT = 10;

/**
 * Posición media de los jugadores en el partido sobre la cancha completa: el local (azul) ataca hacia la derecha y la visita (naranja) hacia la izquierda.
 * Es el dibujo de Streamlit (el local crudo y la visita reflejada) girado un cuarto de vuelta, sin espejo (`lib/pitch.ts`). El número es la camiseta.
 */
export default function AveragePositions({ data, home, away }: { data: MatchPositionsData; home: string; away: string }) {
  const sides = [
    { key: "home" as const, name: home, color: "var(--cmp-1)", side: data.home },
    { key: "away" as const, name: away, color: "var(--cmp-2)", side: data.away },
  ];
  return (
    <figure className="m-0">
      <svg viewBox={`-8 -4 ${WIDTH + 16} ${HEIGHT + 22}`} role="img" aria-label={`Posiciones promedio de ${home} y ${away}`} className="h-auto w-full max-w-[760px]">
        <PitchGround />
        <PitchLines />
        {sides.map(({ key, color, side }) =>
          side.players.map((player) => {
            const { cx, cy } = averagePositionToPitch(key, player.x, player.y, WIDTH, HEIGHT);
            const role = player.position ? (POSITION_LABEL[player.position] ?? player.position) : null;
            const detail = [player.name ?? "Jugador sin nombre", role, player.points_count !== null ? `${player.points_count} toques` : null].filter(Boolean).join(" · ");
            return (
              <g key={`${key}-${player.player_id}`}>
                <circle cx={cx} cy={cy} r={DOT} fill={color} fillOpacity={0.92} stroke="var(--surface)" strokeWidth={1.5}>
                  <title>{detail}</title>
                </circle>
                {player.shirt_number !== null ? (
                  <text x={cx} y={cy + 3.6} textAnchor="middle" fontSize={10} fontWeight={700} fill="#fff" stroke="rgba(0,0,0,0.55)" strokeWidth={2.2} paintOrder="stroke" pointerEvents="none">
                    {player.shirt_number}
                  </text>
                ) : null}
              </g>
            );
          }),
        )}
        <text x={WIDTH / 2 - 12} y={HEIGHT + 15} textAnchor="end" fontSize={11} fill="var(--muted)">
          ← ataca {away}
        </text>
        <text x={WIDTH / 2 + 12} y={HEIGHT + 15} textAnchor="start" fontSize={11} fill="var(--muted)">
          ataca {home} →
        </text>
      </svg>
      <figcaption className="mt-1 max-w-3xl text-xs text-muted">
        {sides.map(({ key, name, color, side }, index) => (
          <span key={key}>
            {index > 0 ? " · " : ""}
            <span className="font-semibold" style={{ color }}>
              ● {name}
            </span>{" "}
            ({strategyText(side.strategy)})
          </span>
        ))}
        . Posición media de todos sus toques con el balón, no una formación fija; cada equipo va hacia el arco que ataca.
      </figcaption>
    </figure>
  );
}
