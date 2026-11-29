"use client";

import { useMemo, useState } from "react";
import { pct } from "@/lib/format";
import { ODDS_VIEW, favouriteAt, initialTab, legendAt, markedRound, oddsAxis, oddsLine, oddsX, oddsY, tabDescription } from "@/lib/odds";
import type { TitleOddsData } from "@/lib/types";

const { width: W, height: H, left, right, bottom } = ODDS_VIEW;

/** Los colores de club oscuros (azul marino, negro) desaparecen sobre fondo oscuro: se mezclan con el color del texto del tema. */
const visible = (color: string | null): string => (color ? `color-mix(in srgb, ${color} 62%, var(--ink))` : "var(--draw)");

/**
 * Probabilidad de campeonar fecha a fecha: pestañas para el Apertura, el Clausura y la acumulada (terminar primero entre los dos torneos). Un equipo se destaca pulsando su nombre;
 * si nadie elige, va destacado el favorito. La leyenda lee la fecha de la tabla (`viewedRound`) en el torneo que se está viendo y la última fecha en el resto.
 * El estado (pestaña y equipo elegido) vive en el navegador: ordenar la tabla no lo reinicia.
 */
export default function TitleOdds({ data, viewed, viewedRound }: { data: TitleOddsData; viewed: string; viewedRound?: number }) {
  const [tab, setTab] = useState(() => initialTab(data.tournaments, viewed));
  const [focus, setFocus] = useState<number | null>(null);
  const current = data.tournaments.find((item) => item.tournament === tab) ?? data.tournaments[0];
  const round = current ? markedRound(current.tournament, viewed, viewedRound) : undefined;
  const { yMax, ticks } = useMemo(() => oddsAxis(current?.teams ?? []), [current]);
  const rows = useMemo(() => (current ? legendAt(current, round) : []), [current, round]);
  if (!current) return null;

  const highlighted = focus !== null && current.teams.some((item) => item.team.team_id === focus) ? focus : favouriteAt(current, round);
  const last = current.rounds[current.rounds.length - 1];
  const ordered = [...current.teams].sort((a, b) => Number(a.team.team_id === highlighted) - Number(b.team.team_id === highlighted)); // el destacado se dibuja encima
  const shown = round ?? last;
  const marks = [0, Math.round(last / 2), last].filter((value, index, all) => all.indexOf(value) === index);

  return (
    <section aria-label="Probabilidad de campeonar" className="rounded-lg border border-line bg-surface p-4">
      <h2 className="text-lg font-semibold">Probabilidad de campeonar</h2>
      <div role="tablist" aria-label="Torneo del gráfico" className="mt-2 flex flex-wrap gap-1.5">
        {data.tournaments.map((item) => (
          <button
            key={item.tournament}
            type="button"
            role="tab"
            aria-selected={item.tournament === current.tournament}
            onClick={() => setTab(item.tournament)}
            className={`rounded-full border px-3 py-1 text-sm transition-colors ${
              item.tournament === current.tournament ? "border-accent bg-accent font-semibold text-white" : "border-line bg-surface text-muted hover:text-ink"
            }`}
          >
            {item.tournament === "Acumulada" ? "Acumulado" : item.tournament}
          </button>
        ))}
      </div>
      <p className="mb-3 mt-2 text-sm text-muted">{tabDescription(current.tournament)}</p>

      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Probabilidad de campeonar de cada equipo tras cada fecha, ${current.tournament === "Acumulada" ? "acumulado" : current.tournament}`} className="h-auto w-full">
        {ticks.map((tick) => (
          <g key={tick}>
            <line x1={left} x2={W - right} y1={oddsY(tick, yMax)} y2={oddsY(tick, yMax)} stroke="var(--line)" strokeWidth={1} />
            <text x={left - 8} y={oddsY(tick, yMax) + 4} textAnchor="end" fontSize={11} fill="var(--muted)">
              {Math.round(tick * 100)} %
            </text>
          </g>
        ))}
        {marks.map((value) => (
          <text key={value} x={oddsX(value, current.rounds)} y={H - bottom + 18} textAnchor={value === current.rounds[0] ? "start" : value === last ? "end" : "middle"} fontSize={11} fill="var(--muted)">
            {value === 0 ? "inicio" : `fecha ${value}`}
          </text>
        ))}
        {current.split !== null && current.rounds.includes(current.split) ? (
          <g>
            <line x1={oddsX(current.split, current.rounds)} x2={oddsX(current.split, current.rounds)} y1={ODDS_VIEW.top} y2={H - bottom} stroke="var(--pitch-line)" strokeWidth={1} strokeDasharray="4 4" />
            <text x={oddsX(current.split, current.rounds) + 4} y={ODDS_VIEW.top + 10} fontSize={10} fill="var(--muted)">
              Clausura →
            </text>
          </g>
        ) : null}
        {round !== undefined ? (
          <g>
            <line x1={oddsX(round, current.rounds)} x2={oddsX(round, current.rounds)} y1={ODDS_VIEW.top} y2={H - bottom} stroke="var(--ink)" strokeWidth={1} strokeDasharray="2 3" opacity={0.6} />
            <text x={oddsX(round, current.rounds)} y={ODDS_VIEW.top + 9} textAnchor={round > last / 2 ? "end" : "start"} dx={round > last / 2 ? -4 : 4} fontSize={10} fill="var(--ink)">
              tabla tras la fecha {round}
            </text>
          </g>
        ) : null}
        {ordered.map((item) => {
          const active = item.team.team_id === highlighted;
          return (
            <polyline key={item.team.team_id} points={oddsLine(item, current.rounds, yMax)} fill="none" style={{ stroke: visible(item.team.color) }} strokeWidth={active ? 3.2 : 1.4} strokeLinejoin="round" strokeLinecap="round" opacity={active ? 1 : 0.35}>
              <title>{item.team.name}</title>
            </polyline>
          );
        })}
      </svg>

      <p className="num mb-1 mt-3 text-xs text-muted">{round !== undefined ? `Tras la fecha ${round}` : `Tras la fecha ${shown}${current.complete ? " (final)" : ""}`} · pulsa un equipo para destacarlo</p>
      <ol className="grid grid-cols-1 gap-x-6 text-sm sm:grid-cols-2">
        {rows.map((row) => {
          const active = row.team.team_id === highlighted;
          return (
            <li key={row.team.team_id}>
              <button
                type="button"
                onClick={() => setFocus(focus === row.team.team_id ? null : row.team.team_id)}
                aria-pressed={focus === row.team.team_id}
                className={`flex w-full items-center gap-2 rounded px-1 py-0.5 text-left hover:bg-line/50 ${active ? "font-semibold" : ""}`}
              >
                <span aria-hidden className="inline-block h-2.5 w-2.5 shrink-0 rounded-sm" style={{ background: visible(row.team.color) }} />
                <span className="min-w-0 flex-1 truncate">{row.team.name}</span>
                <span className="num text-xs text-muted">{row.points} pts</span>
                <span className="num w-14 text-right">{pct(row.p)}</span>
              </button>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
