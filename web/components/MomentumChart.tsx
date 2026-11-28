import { dominanceText, momentumLayout } from "@/lib/matchView";
import type { MatchMomentumData } from "@/lib/types";

const WIDTH = 700;
const HEIGHT = 220;
const TICKS = [0, 15, 30, 45, 60, 75, 90];

/**
 * Quién llevó el partido minuto a minuto (impulso de SofaScore): barras hacia arriba cuando domina el local y hacia abajo cuando domina la visita,
 * con la media móvil de 5 puntos encima. Los bloques de descuento (45,5 y 90,5) son las barras angostas junto a los minutos 45 y 90.
 */
export default function MomentumChart({ data, home, away }: { data: MatchMomentumData; home: string; away: string }) {
  const layout = momentumLayout(data.points, data.max_abs ?? 0, WIDTH, HEIGHT);
  const summary = dominanceText(data.dominance, home, away);
  return (
    <figure className="m-0">
      <svg viewBox={`-30 -6 ${WIDTH + 40} ${HEIGHT + 34}`} role="img" aria-label={`Impulso por minuto. ${summary}`} className="h-auto w-full max-w-[760px]">
        <rect x={0} y={0} width={WIDTH} height={HEIGHT} fill="none" stroke="var(--line)" strokeWidth={1} />
        {data.points.length > 0
          ? layout.bars.map((bar) => (
              <rect key={bar.minute} x={bar.x} y={bar.y} width={bar.width} height={bar.height} fill={bar.value >= 0 ? "var(--cmp-1)" : "var(--cmp-2)"} fillOpacity={0.55}>
                <title>{`Minuto ${String(bar.minute).replace(".", ",")} · ${bar.value > 0 ? `domina ${home}` : bar.value < 0 ? `domina ${away}` : "sin dominio"} (${bar.value > 0 ? "+" : ""}${Math.round(bar.value)})`}</title>
              </rect>
            ))
          : null}
        {[45, 90].map((minute) => (
          <line key={minute} x1={layout.x(minute)} x2={layout.x(minute)} y1={0} y2={HEIGHT} stroke="var(--pitch-line)" strokeWidth={1} strokeDasharray="4 4" />
        ))}
        <line x1={0} x2={WIDTH} y1={layout.mid} y2={layout.mid} stroke="var(--muted)" strokeWidth={1} />
        {data.points.length > 1 ? <polyline points={layout.line} fill="none" stroke="var(--ink)" strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" /> : null}
        {TICKS.map((minute) => (
          <text key={minute} x={layout.x(minute)} y={HEIGHT + 16} textAnchor="middle" fontSize={11} fill="var(--muted)">
            {minute}&apos;
          </text>
        ))}
        <text x={-6} y={14} textAnchor="end" fontSize={11} fill="var(--cmp-1)">
          ▲
        </text>
        <text x={-6} y={HEIGHT - 6} textAnchor="end" fontSize={11} fill="var(--cmp-2)">
          ▼
        </text>
      </svg>
      <figcaption className="mt-1 max-w-3xl text-xs text-muted">
        <span className="font-semibold" style={{ color: "var(--cmp-1)" }}>
          ▲ {home}
        </span>{" "}
        arriba ·{" "}
        <span className="font-semibold" style={{ color: "var(--cmp-2)" }}>
          ▼ {away}
        </span>{" "}
        abajo. {summary} La línea es la media móvil de 5 puntos.
      </figcaption>
    </figure>
  );
}
