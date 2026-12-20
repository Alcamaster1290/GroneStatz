"use client";

import Link from "next/link";
import AdminFootnote from "@/components/AdminFootnote";
import AdminMark from "@/components/AdminMark";
import MethodNote from "@/components/MethodNote";
import { useState } from "react";
import { formatDate, number, pct } from "@/lib/format";
import { matchHref } from "@/lib/matches";
import { REF_PITCH, SPOTS, SPOT_ORDER, gameResult, gameRound, positionsSentence, spotRadius } from "@/lib/positions";
import type { PlayerPositions } from "@/lib/types";

const { width: W, height: H } = REF_PITCH;
const BANDS = 7;
const RESULT_CLASS = { G: "text-win", E: "text-muted", P: "text-loss" } as const;
const RESULT_LABEL = { G: "Ganó", E: "Empató", P: "Perdió" } as const;

/**
 * Posiciones estándar en las que jugó, contadas por partido, sobre una cancha pequeña de referencia con el ataque hacia arriba (su derecha queda a la derecha del dibujo).
 * El tamaño del punto es la parte de sus partidos en esa posición y el borde grueso marca la principal. Se puede ver la temporada o toda su carrera;
 * al pasar el cursor, enfocar con el teclado o recorrer la lista se destaca una posición y se lee su detalle; al pulsar una posición (en la cancha o en la lista)
 * se despliegan los partidos que jugó ahí, cada uno con su enlace a la pantalla del partido. La posición es una estimación con su posición media
 * en cada partido (`gronestats/analysis/positions.py`): la fuente solo dice defensa, mediocampista o delantero.
 */
export default function PositionPitch({ season, seasonData, career }: { season: number; seasonData: PlayerPositions | null; career: PlayerPositions | null }) {
  const hasSeason = !!seasonData && seasonData.positions.length > 0;
  const hasCareer = !!career && career.positions.length > 0;
  const canToggle = hasSeason && hasCareer && career!.classified !== seasonData!.classified;
  const [scope, setScope] = useState<"season" | "career">(hasSeason ? "season" : "career");
  const [hover, setHover] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);

  const data = scope === "season" && hasSeason ? seasonData! : hasCareer ? career! : seasonData!;
  const byCode = new Map(data.positions.map((item) => [item.code, item]));
  const active = (hover && byCode.get(hover)) || byCode.get(data.main ?? "") || null;
  const shown = hover ?? null;
  const stripe = H / BANDS;
  const line = "var(--pitch-line)";
  const scopeLabel = data.season === null ? "toda su carrera" : `la temporada ${data.season}`;
  const skipped = data.appearances - data.classified;
  const toggle = (code: string) => setOpen((current) => (current === code ? null : code));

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
                aria-label={`${item.label}: ${item.matches} ${item.matches === 1 ? "partido" : "partidos"}; pulsa para ver ${item.matches === 1 ? "cuál" : "cuáles"}`}
                aria-expanded={open === item.code}
                className="cursor-pointer outline-none motion-safe:transition-opacity"
                style={{ opacity: shown && !on ? 0.35 : 1 }}
                onPointerEnter={() => setHover(code)}
                onFocus={() => setHover(code)}
                onBlur={() => setHover(null)}
                onClick={() => toggle(code)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    toggle(code);
                  }
                }}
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
                  setOpen(null);
                }}
                className={`rounded-md border px-2.5 py-0.5 transition-colors duration-150 ${scope === value ? "border-primary bg-primary font-medium text-primary-ink" : "border-line-strong bg-surface text-muted hover:bg-wash hover:text-ink"}`}
              >
                {label}
              </button>
            ))}
          </div>
        ) : null}
        <p className="num text-base font-semibold">{positionsSentence(data.positions)}</p>
        <p className="mt-0.5 text-xs text-muted">Pulsa una posición para ver los partidos que jugó ahí.</p>
        <ul className="mt-2 flex flex-col gap-1" aria-label={`Posiciones en ${scopeLabel}`}>
          {data.positions.map((item) => {
            const on = active?.code === item.code;
            const expanded = open === item.code;
            return (
              <li key={item.code}>
                <button
                  type="button"
                  aria-expanded={expanded}
                  aria-controls={`partidos-${item.code}`}
                  onClick={() => toggle(item.code)}
                  onPointerEnter={() => setHover(item.code)}
                  onPointerLeave={() => setHover(null)}
                  onFocus={() => setHover(item.code)}
                  onBlur={() => setHover(null)}
                  className={`relative flex w-full cursor-pointer items-center justify-between gap-3 overflow-hidden rounded-md border px-2 py-1 text-left text-xs ${on && hover ? "border-accent" : expanded ? "border-ink" : "border-line"}`}
                >
                  <span aria-hidden className="absolute inset-y-0 left-0 motion-safe:transition-[width]" style={{ width: `${Math.round(item.share * 100)}%`, background: "color-mix(in srgb, var(--accent) 28%, transparent)" }} />
                  <span className={`relative ${item.code === data.main ? "font-semibold" : ""}`}>
                    <span className="num font-semibold">{item.code}</span> {item.label}
                  </span>
                  <span className="num relative whitespace-nowrap">
                    {item.matches} {item.matches === 1 ? "partido" : "partidos"} · {pct(item.share)}
                    <span aria-hidden className="ml-2 inline-block text-muted motion-safe:transition-transform" style={{ transform: expanded ? "rotate(180deg)" : undefined }}>
                      ▾
                    </span>
                  </span>
                </button>
                {expanded ? (
                  <div id={`partidos-${item.code}`} className="mt-1 rounded-md border border-line bg-surface">
                    <p className="px-2 pt-1.5 text-[11px] text-muted">
                      Partidos como {item.label.toLowerCase()} en {scopeLabel}
                    </p>
                    <ul className="max-h-72 overflow-y-auto py-1">
                      {item.games.map((game) => {
                        const result = gameResult(game);
                        const round = gameRound(game);
                        return (
                          <li key={game.match_id}>
                            <Link
                              href={matchHref(game.match_id, game.season ?? season)}
                              className="flex flex-wrap items-baseline gap-x-3 gap-y-0.5 px-2 py-1.5 text-xs hover:bg-[color-mix(in_srgb,var(--accent)_10%,transparent)]"
                            >
                              <span className="num w-[9.5rem] shrink-0 whitespace-nowrap text-muted">{formatDate(game.date)}</span>
                              <span className="min-w-0 flex-1">
                                <span className="font-medium">
                                  {game.home ? "vs" : "en"} {game.rival ?? "rival sin nombre"}
                                </span>
                                {round ? <span className="ml-2 text-muted">{round}</span> : null}
                              </span>
                              <span className={`num whitespace-nowrap font-semibold ${result ? RESULT_CLASS[result] : "text-muted"}`} title={result ? RESULT_LABEL[result] : "Sin marcador"}>
                                {result ? `${result} ${game.goals_for}–${game.goals_against}` : "sin marcador"}
                                {result ? <AdminMark override={game.result_override} side={game.home ? "home" : "away"} /> : null}
                              </span>
                              <span className="num whitespace-nowrap text-muted">
                                {game.minutes} min · {game.starter ? "titular" : "suplente"}
                              </span>
                              <span aria-hidden className="text-muted">
                                →
                              </span>
                            </Link>
                          </li>
                        );
                      })}
                    </ul>
                    <AdminFootnote rows={item.games.filter((game) => gameResult(game))} />
                  </div>
                ) : null}
              </li>
            );
          })}
        </ul>
        <p role="status" className="num mt-2 min-h-[2.5rem] text-xs text-muted">
          {active ? `${active.code} · ${active.label}: ${active.matches} de ${data.classified} partidos, ${number(active.minutes)} min.` : ""}
        </p>
      </div>

      <figcaption className="w-full text-xs text-muted">
        Estimada con su posición promedio en cada partido (desde {data.min_minutes} minutos jugados).
        {skipped > 0 ? ` Se cuentan ${data.classified} de ${data.appearances} partidos en ${scopeLabel}.` : ""}
      </figcaption>
      <MethodNote title="Cómo se estima la posición">
        <p>La fuente de datos solo dice defensa, mediocampista o delantero. Los laterales son los dos defensas más abiertos de su línea, los extremos y los interiores se separan por el carril, y el mediocentro, por qué tan arriba toca el balón.</p>
        {skipped > 0 ? <p>El resto de partidos no tiene posición promedio o fue de muy pocos minutos.</p> : null}
      </MethodNote>
    </figure>
  );
}
