import { PitchGround, PitchLines } from "@/components/PitchLines";
import { FULL_PITCH, heatCell } from "@/lib/pitch";

const { width: WIDTH, height: HEIGHT } = FULL_PITCH;

/**
 * Dónde jugó: cuadrícula de los puntos del heatmap sobre la cancha completa, atacando hacia la derecha
 * (en los datos `x` va de 0 en el arco propio a 100 en el rival; `y` = 0 queda abajo, como en la cancha `opta` de Streamlit).
 * La opacidad crece con la raíz de los puntos de cada celda.
 */
export default function Heatmap({ cells, cols, rows, total, matches, caption }: { cells: { ix: number; iy: number; n: number }[]; cols: number; rows: number; total: number; matches: number; caption: string }) {
  const max = Math.max(...cells.map((cell) => cell.n), 1);

  return (
    <figure className="m-0">
      <svg viewBox={`-8 -4 ${WIDTH + 16} ${HEIGHT + 22}`} role="img" aria-label={caption} className="h-auto w-full max-w-[640px]">
        <PitchGround />
        {cells.map((cell) => {
          const rect = heatCell(cell.ix, cell.iy, cols, rows, WIDTH, HEIGHT);
          return (
            <rect key={`${cell.ix}-${cell.iy}`} {...rect} fill="var(--accent)" fillOpacity={Math.min(0.92, Math.sqrt(cell.n / max) * 0.92)}>
              <title>{`${cell.n} puntos`}</title>
            </rect>
          );
        })}
        <PitchLines />
        <text x={WIDTH / 2} y={HEIGHT + 15} textAnchor="middle" fontSize={11} fill="var(--muted)">
          dirección de ataque →
        </text>
      </svg>
      <figcaption className="mt-1 text-xs text-muted">
        {caption} · <span className="num">{total.toLocaleString("es-PE")}</span> puntos de <span className="num">{matches}</span> partidos.
      </figcaption>
    </figure>
  );
}
