"use client";

import { useId, useMemo, useRef, useState } from "react";
import MethodNote from "@/components/MethodNote";
import { PitchGround, PitchLines } from "@/components/PitchLines";
import { pct } from "@/lib/format";
import { FULL_PITCH, LANES, THIRDS, bandRange, heatCell, heatColor, zoneOf, zoneShares } from "@/lib/pitch";

const { width: WIDTH, height: HEIGHT } = FULL_PITCH;
const VIEW = { x: -8, y: -4, width: WIDTH + 16, height: HEIGHT + 22 };

type Band = { axis: "third" | "lane"; index: number };
type Cell = { ix: number; iy: number };

/**
 * Dónde jugó: los puntos del heatmap sobre la cancha completa, atacando hacia la derecha
 * (en los datos `x` va de 0 en el arco propio a 100 en el rival; `y` = 0 queda abajo, como en la cancha `opta` de Streamlit, y es el carril derecho del que ataca).
 * Dos vistas: suavizada (mancha de calor) y por celdas (la cuadrícula tal cual). Al pasar el cursor se ve la zona y su parte de los toques;
 * las barras de tercios y carriles resaltan su franja en la cancha. La intensidad crece con la raíz de los puntos de cada celda.
 */
export default function Heatmap({ cells, cols, rows, total, matches, caption }: { cells: { ix: number; iy: number; n: number }[]; cols: number; rows: number; total: number; matches: number; caption: string }) {
  const uid = useId().replace(/:/g, "");
  const svgRef = useRef<SVGSVGElement>(null);
  const [smooth, setSmooth] = useState(true);
  const [hover, setHover] = useState<Cell | null>(null);
  const [band, setBand] = useState<Band | null>(null);
  const max = Math.max(...cells.map((cell) => cell.n), 1);
  const counts = useMemo(() => new Map(cells.map((cell) => [cell.ix * rows + cell.iy, cell.n])), [cells, rows]);
  const shares = useMemo(() => zoneShares(cells, cols, rows), [cells, cols, rows]);
  const cellW = WIDTH / cols;
  const cellH = HEIGHT / rows;

  const onMove = (event: React.PointerEvent<SVGSVGElement>) => {
    const box = svgRef.current?.getBoundingClientRect();
    if (!box || box.width === 0) return;
    const x = VIEW.x + ((event.clientX - box.left) / box.width) * VIEW.width;
    const y = VIEW.y + ((event.clientY - box.top) / box.height) * VIEW.height;
    const ix = Math.floor(x / cellW);
    const row = Math.floor(y / cellH);
    setHover(ix >= 0 && ix < cols && row >= 0 && row < rows ? { ix, iy: rows - 1 - row } : null);
  };

  const hovered = hover ? { ...hover, n: counts.get(hover.ix * rows + hover.iy) ?? 0, zone: zoneOf(hover.ix, hover.iy, cols, rows) } : null;
  const hoveredRect = hover ? heatCell(hover.ix, hover.iy, cols, rows, WIDTH, HEIGHT) : null;

  /** Rectángulo del dibujo que abarca una franja; el resto de la cancha se atenúa para destacarla. */
  const bandRect = (item: Band) => {
    if (item.axis === "third") {
      const { start, end } = bandRange(item.index, cols);
      return { x: start * cellW, y: 0, width: (end - start) * cellW, height: HEIGHT };
    }
    const { start, end } = bandRange(item.index, rows);
    return { x: 0, y: (rows - end) * cellH, width: WIDTH, height: (end - start) * cellH };
  };
  const focus = band ? bandRect(band) : null;

  return (
    <figure className="m-0 max-w-[640px]">
      <div className="mb-2 flex flex-wrap items-center gap-2 text-xs">
        <span id={`${uid}-vista`} className="text-muted">
          Vista
        </span>
        <div role="group" aria-labelledby={`${uid}-vista`} className="flex gap-1">
          {[
            [true, "Suavizada"],
            [false, "Por celdas"],
          ].map(([value, label]) => (
            <button
              key={String(label)}
              type="button"
              aria-pressed={smooth === value}
              onClick={() => setSmooth(value as boolean)}
              className={`rounded-md border px-2.5 py-0.5 transition-colors duration-150 ${smooth === value ? "border-primary bg-primary font-medium text-primary-ink" : "border-line-strong bg-surface text-muted hover:bg-wash hover:text-ink"}`}
            >
              {label as string}
            </button>
          ))}
        </div>
      </div>

      <div className="relative">
        <svg
          ref={svgRef}
          viewBox={`${VIEW.x} ${VIEW.y} ${VIEW.width} ${VIEW.height}`}
          role="img"
          aria-label={caption}
          className="h-auto w-full cursor-crosshair touch-pan-y"
          onPointerMove={onMove}
          onPointerDown={onMove}
          onPointerLeave={() => setHover(null)}
        >
          <defs>
            <filter id={`${uid}-blur`} x="-10%" y="-10%" width="120%" height="120%">
              <feGaussianBlur stdDeviation={Math.max(cellW, cellH) * 0.62} />
            </filter>
            <clipPath id={`${uid}-clip`}>
              <rect x={0} y={0} width={WIDTH} height={HEIGHT} />
            </clipPath>
          </defs>
          <PitchGround />
          <g clipPath={`url(#${uid}-clip)`}>
            <g filter={smooth ? `url(#${uid}-blur)` : undefined} className="motion-safe:transition-opacity" opacity={smooth ? 1 : 0.95}>
              {cells.map((cell) => {
                const rect = heatCell(cell.ix, cell.iy, cols, rows, WIDTH, HEIGHT);
                const { color, alpha } = heatColor(Math.sqrt(cell.n / max));
                const inset = smooth ? 0 : 0.6; // por celdas se deja una rendija para ver la cuadrícula
                return <rect key={`${cell.ix}-${cell.iy}`} x={rect.x + inset} y={rect.y + inset} width={rect.width - inset * 2} height={rect.height - inset * 2} fill={color} fillOpacity={smooth ? Math.min(1, alpha * 1.25) : alpha} rx={smooth ? 0 : 2} />;
              })}
            </g>
          </g>
          {focus ? (
            <g pointerEvents="none">
              {[
                { x: 0, y: 0, width: WIDTH, height: focus.y },
                { x: 0, y: focus.y + focus.height, width: WIDTH, height: HEIGHT - focus.y - focus.height },
                { x: 0, y: focus.y, width: focus.x, height: focus.height },
                { x: focus.x + focus.width, y: focus.y, width: WIDTH - focus.x - focus.width, height: focus.height },
              ].map((rect, index) => (
                <rect key={index} {...rect} fill="var(--pitch)" fillOpacity={0.72} />
              ))}
              <rect {...focus} fill="none" stroke="var(--ink)" strokeWidth={1.2} strokeDasharray="5 4" />
            </g>
          ) : null}
          <PitchLines />
          {hoveredRect ? <rect {...hoveredRect} fill="none" stroke="var(--ink)" strokeWidth={1.6} pointerEvents="none" /> : null}
          <text x={WIDTH / 2} y={HEIGHT + 15} textAnchor="middle" fontSize={11} fill="var(--muted)">
            dirección de ataque →
          </text>
        </svg>
        {hovered ? (
          <div
            role="status"
            className="pointer-events-none absolute z-10 w-max max-w-[13rem] rounded-md border border-line bg-surface px-2.5 py-1.5 text-xs shadow-md"
            style={{
              left: `${(((hovered.ix + 0.5) * cellW - VIEW.x) / VIEW.width) * 100}%`,
              top: `${(((rows - 1 - hovered.iy + 0.5) * cellH - VIEW.y) / VIEW.height) * 100}%`,
              transform: `translate(${hovered.ix >= cols / 2 ? "calc(-100% - 14px)" : "14px"}, -50%)`,
            }}
          >
            <p className="font-semibold">
              {THIRDS[hovered.zone.third]} · {LANES[hovered.zone.lane].toLowerCase()}
            </p>
            <p className="num mt-0.5">{hovered.n > 0 ? `${pct(hovered.n / total)} de sus toques aquí` : "Sin toques en esta celda"}</p>
            {hovered.n > 0 ? <p className="num text-muted">{hovered.n} puntos</p> : null}
          </div>
        ) : null}
      </div>

      <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
        {(
          [
            ["third", "Por tercios", THIRDS, shares.thirds],
            ["lane", "Por carriles", LANES, shares.lanes],
          ] as const
        ).map(([axis, title, names, values]) => (
          <div key={axis}>
            <p className="mb-1 text-xs text-muted">{title}</p>
            <ul className="flex flex-col gap-1">
              {names.map((name, index) => {
                const active = band?.axis === axis && band.index === index;
                const top = values.indexOf(Math.max(...values)) === index;
                return (
                  <li key={name}>
                    <button
                      type="button"
                      aria-pressed={active}
                      onPointerEnter={() => setBand({ axis, index })}
                      onPointerLeave={() => setBand(null)}
                      onFocus={() => setBand({ axis, index })}
                      onBlur={() => setBand(null)}
                      className={`relative flex w-full items-center justify-between overflow-hidden rounded-md border px-2 py-1 text-left text-xs ${active ? "border-accent" : "border-line"}`}
                    >
                      <span aria-hidden className="absolute inset-y-0 left-0 motion-safe:transition-[width]" style={{ width: `${Math.round(values[index] * 100)}%`, background: "color-mix(in srgb, var(--accent) 32%, transparent)" }} />
                      <span className={`relative ${top ? "font-semibold" : ""}`}>{name}</span>
                      <span className="num relative">{pct(values[index])}</span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </div>

      <div className="mt-3 flex items-center gap-2 text-xs text-muted" aria-hidden>
        <span>menos</span>
        <span className="h-2 w-28 rounded-full" style={{ background: `linear-gradient(to right, ${[0.05, 0.25, 0.5, 0.75, 1].map((t) => `${heatColor(t).color}`).join(", ")})` }} />
        <span>más toques</span>
      </div>
      <figcaption className="mt-1 text-xs text-muted">
        {caption} · <span className="num">{total.toLocaleString("es-PE")}</span> puntos de <span className="num">{matches}</span> partidos.
      </figcaption>
      <MethodNote title="Cómo leer el mapa">
        <p>Los tercios y carriles siguen la cuadrícula; el carril derecho es el del jugador que ataca hacia la derecha.</p>
      </MethodNote>
    </figure>
  );
}
