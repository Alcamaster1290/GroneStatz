"use client";

import { useState } from "react";
import { number, pct } from "@/lib/format";
import { REF_PITCH, SPOTS, SPOT_ORDER, positionsSentence, spotRadius } from "@/lib/positions";
import type { PlayerPositions } from "@/lib/types";

const { width: W, height: H } = REF_PITCH;
const BANDS = 7;

/**
 * Posiciones estándar en las que jugó, contadas por partido, sobre una cancha pequeña de referencia con el ataque hacia arriba (su derecha queda a la derecha del dibujo).
 * El tamaño del punto es la parte de sus partidos en esa posición y el borde grueso marca la principal. Se puede ver la temporada o toda su carrera;
 * al pasar el cursor, enfocar con el teclado o recorrer la lista se destaca una posición y se lee su detalle. La posición es una estimación con su posición media
 * en cada partido (`gronestats/analysis/positions.py`): la fuente solo dice defensa, mediocampista o delantero.
 */
export default function PositionPitch({ season, seasonData, career }: { season: number; seasonData: PlayerPositions | null; career: PlayerPositions | null }) {
  const hasSeason = !!seasonData && seasonData.positions.length > 0;
  const hasCareer = !!career && career.positions.length > 0;
  const canToggle = hasSeason && hasCareer && career!.classified !== seasonData!.classified;
  const [scope, setScope] = useState<"season" | "career">(hasSeason ? "season" : "career");
  const [hover, setHover] = useState<string | null>(null);

  const data = scope === "season" && hasSeason ? seasonData! : hasCareer ? career! : seasonData!;
  const byCode = new Map(data.positions.map((item) => [item.code, item]));
  const active = (hover && byCode.get(hover)) || byCode.get(data.main ?? "") || null;
  const shown = hover ?? null;
  const stripe = H / BANDS;
  const line = "var(--pitch-line)";
  const scopeLabel = data.season === null ? "toda su carrera" : `la temporada ${data.season}`;
  const skipped = data.appearances - data.classified;

  return (
    <figure className="m-0 flex flex-wrap items-start gap-x-8 gap-y-4">
      <div className="w-full max-w-[230px]">
        <svg viewBox={`-4 -4 ${W + 8} ${H + 8}`} role="group" aria-label={`Posiciones de referencia: ${positionsSentence(data.positions)}`} className="h-auto w-full" onPointerLeave={() => setHover(null)}>
          <rect x={0} y={0} width={W} height={H} fill="var(--pitch)" />
          {Array.from({ length: BANDS }, (_, index) => (index % 2 === 1 ? <rect key={index} x={0} y={index * stripe} width={W} height={stripe} fill="var(--pitch-stripe)" /> : null))}
          <g fill="none" stroke={line} strokeWidth={1.2}>
            <rect x={0} y={0} width={W} height={H} />
            <line x1={0} x2={W} y1={H / 2} y2={H / 2} />
            <circle cx={W / 2} cy={H / 2} r={18.3} />
            <rect x={27.7} y={0} width={80.6} height={33} />
            <rect x={49.7} y={0} width={36.6} height={11} />
            <rect x={27.7} y={H - 33} width={80.6} height={33} />
            <rect x={49.7} y={H - 11} width={36.6} height={11} />
          </g>
          {SPOT_ORDER.map((code) => {
            const spot = SPOTS[code];
            const cx = spot.fx * W;
            const cy = spot.fy * H;
            const item = byCode.get(code);
            if (!item) {
              return (
                <g key={code} pointerEvents="none" opacity={shown ? 0.4 : 0.9}>
                  <circle cx={cx} cy={cy} r={2.6} fill="none" stroke={line} strokeWidth={1} />
                  <text x={cx} y={cy + 10} textAnchor="middle" fontSize={7} fill="var(--pitch-line)">
                    {code}
                  </text>
                </g>
              );
            }
            const r = spotRadius(item.share);
            const main = code === data.main;
            const on = active?.code === code;
            return (
              <g
                key={code}
                tabIndex={0}
                role="button"
                aria-label={`${item.label}: ${item.matches} ${item.matches === 1 ? "partido" : "partidos"}`}
                className="cursor-pointer outline-none motion-safe:transition-opacity"
                style={{ opacity: shown && !on ? 0.35 : 1 }}
                onPointerEnter={() => setHover(code)}
                onFocus={() => setHover(code)}
                onBlur={() => setHover(null)}
              >
                <circle cx={cx} cy={cy} r={r + 5} fill="var(--accent)" fillOpacity={on ? 0.28 : 0} className="motion-safe:transition-[fill-opacity]" />
                <circle cx={cx} cy={cy} r={r} fill="var(--accent)" fillOpacity={0.92} stroke={main ? "var(--ink)" : "var(--surface)"} strokeWidth={main ? 2.4 : 1.4} />
                <text x={cx} y={cy + 3} textAnchor="middle" fontSize={8.5} fontWeight={700} fill="#fff" stroke="rgba(0,0,0,0.55)" strokeWidth={2} paintOrder="stroke" pointerEvents="none">
                  {code}
                </text>
                <text x={spot.fx > 0.6 ? cx - r - 3 : cx + r + 3} y={cy + 3.5} textAnchor={spot.fx > 0.6 ? "end" : "start"} fontSize={10} fontWeight={700} fill="var(--ink)" stroke="var(--pitch)" strokeWidth={3} paintOrder="stroke" pointerEvents="none">
                  {item.matches}
                </text>
              </g>
            );
          })}
        </svg>
        <p className="mt-1 text-center text-[11px] text-muted" aria-hidden>
          ↑ ataque
        </p>
      </div>

      <div className="min-w-0 flex-1 basis-64">
        {canToggle ? (
          <div role="group" aria-label="Periodo" className="mb-3 flex flex-wrap gap-1 text-xs">
            {(
              [
                ["season", `Temporada ${season}`],
                ["career", "Toda su carrera"],
              ] as const
            ).map(([value, label]) => (
              <button
                key={value}
                type="button"
                aria-pressed={scope === value}
                onClick={() => {
                  setScope(value);
                  setHover(null);
                }}
                className={`rounded-full border px-2.5 py-0.5 ${scope === value ? "border-accent bg-accent font-semibold text-white" : "border-line bg-surface text-muted hover:text-ink"}`}
              >
                {label}
              </button>
            ))}
          </div>
        ) : null}
        <p className="num text-base font-semibold">{positionsSentence(data.positions)}</p>
        <ul className="mt-2 flex flex-col gap-1" aria-label={`Posiciones en ${scopeLabel}`}>
          {data.positions.map((item) => {
            const on = active?.code === item.code;
            return (
              <li key={item.code}>
                <button
                  type="button"
                  onPointerEnter={() => setHover(item.code)}
                  onPointerLeave={() => setHover(null)}
                  onFocus={() => setHover(item.code)}
                  onBlur={() => setHover(null)}
                  className={`relative flex w-full items-center justify-between gap-3 overflow-hidden rounded-md border px-2 py-1 text-left text-xs ${on && hover ? "border-accent" : "border-line"}`}
                >
                  <span aria-hidden className="absolute inset-y-0 left-0 motion-safe:transition-[width]" style={{ width: `${Math.round(item.share * 100)}%`, background: "color-mix(in srgb, var(--accent) 28%, transparent)" }} />
                  <span className={`relative ${item.code === data.main ? "font-semibold" : ""}`}>
                    <span className="num font-semibold">{item.code}</span> {item.label}
                  </span>
                  <span className="num relative whitespace-nowrap">
                    {item.matches} {item.matches === 1 ? "partido" : "partidos"} · {pct(item.share)}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
        <p role="status" className="num mt-2 min-h-[2.5rem] text-xs text-muted">
          {active ? `${active.code} · ${active.label}: ${active.matches} de ${data.classified} partidos, ${number(active.minutes)} min.` : ""}
        </p>
      </div>

      <figcaption className="w-full text-xs text-muted">
        Estimada con su posición promedio en cada partido (desde {data.min_minutes} minutos jugados): la fuente de datos solo dice defensa, mediocampista o delantero.
        {skipped > 0 ? ` Se cuentan ${data.classified} de ${data.appearances} partidos en ${scopeLabel}; el resto no tiene posición promedio o fue de muy pocos minutos.` : ""} Los laterales son los dos defensas más
        abiertos de su línea, los extremos y los interiores se separan por el carril, y el mediocentro, por qué tan arriba toca el balón.
      </figcaption>
    </figure>
  );
}
