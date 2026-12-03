import { COLOR_OUTLINE, colorOutline, DEFAULT_DUEL_COLORS, type DuelColors, dominanceText, inkOn, isDarkFill, MOMENTUM_WIDTH, momentumLayout } from "@/lib/matchView";
import { type MomentumMarker, stackMarkers } from "@/lib/stints";
import type { MatchMomentumData } from "@/lib/types";

const WIDTH = MOMENTUM_WIDTH;
const HEIGHT = 220;
const TICKS = [0, 15, 30, 45, 60, 75, 90];

/**
 * Quién llevó el partido minuto a minuto (impulso de SofaScore): barras hacia arriba cuando domina el local y hacia abajo cuando domina la visita, cada uno con el color de su club,
 * con la media móvil de 5 puntos encima. Los bloques de descuento (45,5 y 90,5) son las barras angostas junto a los minutos 45 y 90.
 */
export default function MomentumChart({ data, home, away, markers = [], colors = DEFAULT_DUEL_COLORS }: { data: MatchMomentumData; home: string; away: string; markers?: MomentumMarker[]; colors?: DuelColors }) {
  const layout = momentumLayout(data.points, data.max_abs ?? 0, WIDTH, HEIGHT);
  const summary = dominanceText(data.dominance, home, away);
  const placed = stackMarkers(markers, layout.x, 17);
  return (
    <figure className="m-0">
      <svg viewBox={`-30 -6 ${WIDTH + 40} ${HEIGHT + 34}`} role="img" aria-label={`Impulso por minuto. ${summary}`} className="h-auto w-full max-w-[760px]">
        <rect x={0} y={0} width={WIDTH} height={HEIGHT} fill="none" stroke="var(--line)" strokeWidth={1} />
        {data.points.length > 0
          ? layout.bars.map((bar) => (
              <rect key={bar.minute} x={bar.x} y={bar.y} width={bar.width} height={bar.height} fill={bar.value >= 0 ? colors.home : colors.away} fillOpacity={0.55} stroke={isDarkFill(bar.value >= 0 ? colors.home : colors.away) ? "#ffffff" : "var(--ink)"} strokeOpacity={isDarkFill(bar.value >= 0 ? colors.home : colors.away) ? 0.9 : 0.18} strokeWidth={0.5}>
                <title>{`Minuto ${String(bar.minute).replace(".", ",")} · ${bar.value > 0 ? `domina ${home}` : bar.value < 0 ? `domina ${away}` : "sin dominio"} (${bar.value > 0 ? "+" : ""}${Math.round(bar.value)})`}</title>
              </rect>
            ))
          : null}
        {[45, 90].map((minute) => (
          <line key={minute} x1={layout.x(minute)} x2={layout.x(minute)} y1={0} y2={HEIGHT} stroke="var(--pitch-line)" strokeWidth={1} strokeDasharray="4 4" />
        ))}
        <line x1={0} x2={WIDTH} y1={layout.mid} y2={layout.mid} stroke="var(--muted)" strokeWidth={1} />
        {data.points.length > 1 ? <polyline points={layout.line} fill="none" stroke="var(--ink)" strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" /> : null}
        {placed.map((marker, index) => {
          const top = marker.side === "home";
          const y = top ? 11 + marker.row * 16 : HEIGHT - 11 - marker.row * 16;
          const color = top ? colors.home : colors.away;
          return (
            <g key={index}>
              <title>{marker.label}</title>
              <line x1={marker.x} x2={marker.x} y1={y} y2={layout.mid} stroke={color} strokeOpacity={0.35} strokeWidth={1} strokeDasharray="2 3" />
              {marker.kind === "goal" ? (
                <g>
                  <circle cx={marker.x} cy={y} r={8.2} fill="var(--surface)" stroke={COLOR_OUTLINE} strokeWidth={1} />
                  <circle cx={marker.x} cy={y} r={7} fill="var(--surface)" stroke={color} strokeWidth={2} />
                  <circle cx={marker.x} cy={y} r={2.6} fill="var(--ink)" />
                </g>
              ) : marker.kind === "red" ? (
                <rect x={marker.x - 4.5} y={y - 6.5} width={9} height={13} rx={1.5} fill="var(--loss)" stroke="var(--surface)" strokeWidth={1.2} />
              ) : (
                <g>
                  <rect x={marker.x - 8} y={y - 7} width={16} height={14} rx={3} fill={color} stroke={colorOutline(color)} strokeWidth={1} />
                  <path d={`M ${marker.x - 3.5} ${y + 3} L ${marker.x - 3.5} ${y - 3} M ${marker.x - 5.7} ${y - 0.8} L ${marker.x - 3.5} ${y - 3.2} L ${marker.x - 1.3} ${y - 0.8}`} stroke={inkOn(color)} strokeWidth={1.4} fill="none" strokeLinecap="round" strokeLinejoin="round" />
                  <path d={`M ${marker.x + 3.5} ${y - 3} L ${marker.x + 3.5} ${y + 3} M ${marker.x + 1.3} ${y + 0.8} L ${marker.x + 3.5} ${y + 3.2} L ${marker.x + 5.7} ${y + 0.8}`} stroke={inkOn(color)} strokeWidth={1.4} fill="none" strokeLinecap="round" strokeLinejoin="round" />
                </g>
              )}
            </g>
          );
        })}
        {TICKS.map((minute) => (
          <text key={minute} x={layout.x(minute)} y={HEIGHT + 16} textAnchor="middle" fontSize={11} fill="var(--muted)">
            {minute}&apos;
          </text>
        ))}
        <text x={-6} y={14} textAnchor="end" fontSize={11} fill={colors.home} stroke={colorOutline(colors.home)} strokeWidth={0.8} paintOrder="stroke">
          ▲
        </text>
        <text x={-6} y={HEIGHT - 6} textAnchor="end" fontSize={11} fill={colors.away} stroke={colorOutline(colors.away)} strokeWidth={0.8} paintOrder="stroke">
          ▼
        </text>
      </svg>
      <figcaption className="mt-1 max-w-3xl text-xs text-muted">
        <span className="font-semibold text-ink">
          <span aria-hidden className="inline-block h-2 w-2 rounded-full align-baseline" style={{ background: colors.home, boxShadow: `0 0 0 1px ${colorOutline(colors.home)}` }} /> ▲ {home}
        </span>{" "}
        arriba ·{" "}
        <span className="font-semibold text-ink">
          <span aria-hidden className="inline-block h-2 w-2 rounded-full align-baseline" style={{ background: colors.away, boxShadow: `0 0 0 1px ${colorOutline(colors.away)}` }} /> ▼ {away}
        </span>{" "}
        abajo. {summary} La línea es la media móvil de 5 puntos.{markers.length > 0 ? " ◉ gol · ⇅ cambio · ▮ roja." : ""}
      </figcaption>
    </figure>
  );
}
