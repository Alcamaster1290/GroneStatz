import { radarPoint, radarPolygon, radarSeries } from "@/lib/compare";
import type { AssignedColor } from "@/lib/duelColors";
import { shownPercentile } from "@/lib/format";
import type { ComparePlayersData } from "@/lib/types";

const WIDTH = 480;
const HEIGHT = 380;
const CX = WIDTH / 2;
const CY = 192;
const RADIUS = 112;
const RINGS = [25, 50, 75, 100];

const swatch = (color: string): React.CSSProperties => ({ background: color, boxShadow: "0 0 0 1px color-mix(in srgb, var(--ink) 22%, transparent)" });

/**
 * Radar de los ejes del jugador (Tiro, Pase, Regate, Defensa, Intensidad; los que no tienen datos para la posición no se dibujan): un polígono por jugador,
 * los valores de 0 a 100 junto a cada eje y el promedio de la posición como polígono punteado gris. Cada eje es el promedio de los percentiles de sus métricas
 * (`gronestats/analysis/player_axes.py`). Quien no llega a los minutos mínimos no se dibuja.
 */
export default function RadarChart({ data, colors }: { data: ComparePlayersData; colors: Map<number, AssignedColor> }) {
  const radar = radarSeries(data.radar);
  const name = (id: number) => data.players.find((player) => player.player_id === id)?.name ?? `Jugador ${id}`;
  const hidden = data.radar?.axes.filter((axis) => !axis.available) ?? [];
  const drawn = radar.series.map((entry) => ({ ...entry, color: colors.get(entry.player_id)?.color ?? "var(--muted)", name: name(entry.player_id) }));
  const count = radar.axes.length;

  if (count === 0 || drawn.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-line p-4 text-sm text-muted" role="note">
        {count === 0
          ? "No hay suficientes ejes con datos para dibujar el radar de esta posición y temporada."
          : `Sin radar: ${radar.skipped.map(name).join(", ")} no llega${radar.skipped.length === 1 ? "" : "n"} a los ${data.min_minutes} minutos que se piden para tener percentil.`}
      </div>
    );
  }

  const at = (values: number[]) => radar.axes.map((axis, index) => `${axis.label} ${shownPercentile(values[index])}`).join(", ");
  const summary = `Radar de ${radar.axes.map((axis) => axis.label).join(", ")}. ${drawn.map((entry) => `${entry.name}: ${at(entry.values)}`).join(". ")}. ${radar.averageLabel}: ${at(radar.average)}.`;

  return (
    <figure className="m-0">
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={summary} className="mx-auto h-auto w-full max-w-[560px]">
        {RINGS.map((ring) => (
          <polygon key={ring} points={radarPolygon(Array<number>(count).fill(ring), CX, CY, RADIUS)} fill="none" stroke={ring === 50 ? "var(--line-strong)" : "var(--line)"} strokeWidth={1} />
        ))}
        {radar.axes.map((axis, index) => {
          const end = radarPoint(index, count, 100, CX, CY, RADIUS);
          return <line key={axis.key} x1={CX} y1={CY} x2={end.x} y2={end.y} stroke="var(--line)" strokeWidth={1} />;
        })}
        <polygon points={radarPolygon(radar.average, CX, CY, RADIUS)} fill="none" stroke="var(--muted)" strokeWidth={1.75} strokeDasharray="5 4" strokeLinejoin="round" />
        {drawn.map((entry) => (
          <polygon key={entry.player_id} points={radarPolygon(entry.values, CX, CY, RADIUS)} style={{ fill: entry.color, stroke: entry.color }} fillOpacity={0.2} strokeWidth={2} strokeLinejoin="round" />
        ))}
        {radar.axes.map((axis, index) => {
          const anchor = radarPoint(index, count, 100, CX, CY, RADIUS + 14);
          const side = anchor.x - CX;
          const textAnchor = side > 6 ? "start" : side < -6 ? "end" : "middle";
          const above = anchor.y < CY - 6;
          return (
            <text key={axis.key} x={anchor.x} y={above ? anchor.y - 16 : anchor.y + 4} textAnchor={textAnchor} fontSize={13} style={{ fill: "var(--ink)" }}>
              <tspan fontWeight={600}>{axis.label}</tspan>
              <tspan x={anchor.x} dy={15} fontSize={12}>
                {drawn.map((entry, order) => (
                  <tspan key={entry.player_id} style={{ fill: entry.color }} fontWeight={700}>
                    {order > 0 ? " " : ""}
                    {shownPercentile(entry.values[index])}
                  </tspan>
                ))}
              </tspan>
            </text>
          );
        })}
      </svg>

      <figcaption className="mt-2 flex flex-wrap items-center justify-center gap-x-4 gap-y-1 text-xs text-muted">
        {drawn.map((entry) => (
          <span key={entry.player_id} className="flex items-center gap-1.5">
            <span aria-hidden className="inline-block h-2.5 w-2.5 rounded-sm" style={swatch(entry.color)} />
            {entry.name}
          </span>
        ))}
        <span className="flex items-center gap-1.5">
          <span aria-hidden className="inline-block w-5 border-t-2 border-dashed" style={{ borderColor: "var(--muted)" }} />
          {radar.averageLabel}
        </span>
      </figcaption>

      {radar.skipped.length > 0 ? (
        <p className="mt-2 text-center text-xs text-muted" role="note">
          No se dibuja a {radar.skipped.map(name).join(", ")}: sin percentil (menos de {data.min_minutes} minutos) o sin dato en algún eje.
        </p>
      ) : null}
      {hidden.length > 0 ? <p className="mt-1 text-center text-xs text-muted">Sin datos para esta posición: {hidden.map((axis) => axis.label).join(", ")}.</p> : null}

      {/* `sr-only` va en el contenedor: en la tabla no recorta y su ancho mínimo desbordaba la página en pantallas estrechas */}
      <div className="sr-only">
        <table>
          <caption>Valores del radar, de 0 a 100</caption>
          <thead>
            <tr>
              <th scope="col">Eje</th>
              {drawn.map((entry) => (
                <th key={entry.player_id} scope="col">
                  {entry.name}
                </th>
              ))}
              <th scope="col">{radar.averageLabel}</th>
            </tr>
          </thead>
          <tbody>
            {radar.axes.map((axis, index) => (
              <tr key={axis.key}>
                <th scope="row">{axis.label}</th>
                {drawn.map((entry) => (
                  <td key={entry.player_id}>{shownPercentile(entry.values[index])}</td>
                ))}
                <td>{shownPercentile(radar.average[index])}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </figure>
  );
}
