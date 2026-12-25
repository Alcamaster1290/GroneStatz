import { PitchGround, PitchLines } from "@/components/PitchLines";
import { FULL_PITCH, heatCell, heatColor } from "@/lib/pitch";

const { width: WIDTH, height: HEIGHT } = FULL_PITCH;

type Cell = { ix: number; iy: number; n: number };
type Delta = { ix: number; iy: number; d: number };

/**
 * Heatmap pequeño, suavizado como el grande y sin interacción, para ponerlos uno junto a otro (`uid` distingue los filtros SVG de cada uno): la cancha completa atacando hacia la derecha (como el heatmap grande: `y` = 0 queda abajo y es el carril
 * derecho del que ataca) con la intensidad creciendo con la raíz de los puntos de cada celda. Con `delta` dibuja en cambio la diferencia entre dos jugadores: lo que el
 * primero tiene de más va en el color del acento y lo que tiene de menos, en el segundo color de comparación.
 */
export default function MiniHeat({ cells, delta, cols, rows, label, uid }: { cells?: Cell[]; delta?: Delta[]; cols: number; rows: number; label: string; uid: string }) {
  const max = Math.max(...(cells ?? []).map((cell) => cell.n), 1);
  const maxDelta = Math.max(...(delta ?? []).map((cell) => Math.abs(cell.d)), 1e-9);
  return (
    <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={label} className="h-auto w-full">
      <defs>
        <filter id={`${uid}-blur`} x="-10%" y="-10%" width="120%" height="120%">
          <feGaussianBlur stdDeviation={Math.max(WIDTH / cols, HEIGHT / rows) * 0.62} />
        </filter>
        <clipPath id={`${uid}-clip`}>
          <rect x={0} y={0} width={WIDTH} height={HEIGHT} />
        </clipPath>
      </defs>
      <PitchGround />
      <g clipPath={`url(#${uid}-clip)`}>
        <g filter={`url(#${uid}-blur)`}>
          {cells?.map((cell) => {
            const rect = heatCell(cell.ix, cell.iy, cols, rows, WIDTH, HEIGHT);
            const { color, alpha } = heatColor(Math.sqrt(cell.n / max));
            return <rect key={`${cell.ix}-${cell.iy}`} {...rect} fill={color} fillOpacity={Math.min(1, alpha * 1.25)} />;
          })}
          {delta?.map((cell) => {
            const rect = heatCell(cell.ix, cell.iy, cols, rows, WIDTH, HEIGHT);
            return <rect key={`${cell.ix}-${cell.iy}`} {...rect} fill={cell.d > 0 ? "var(--cmp-1)" : "var(--cmp-2)"} fillOpacity={Math.min(0.95, 0.15 + 0.8 * Math.sqrt(Math.abs(cell.d) / maxDelta))} />;
          })}
        </g>
      </g>
      <PitchLines />
    </svg>
  );
}
