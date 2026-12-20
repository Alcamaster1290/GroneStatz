"use client";

import { useMemo, useRef, useState } from "react";
import { formatDate, pct } from "@/lib/format";
import { ODDS_VIEW, type LineHit, favouriteAt, fixtureOutcome, hasPending, initialTab, legendAt, markedRound, nearestIndex, nextFixture, nearestLine, oddsAxis, oddsLine, oddsX, oddsY, pendingLabel, roundLabel, tabDescription } from "@/lib/odds";
import type { TitleOddsData } from "@/lib/types";

/** El «*» de un equipo con partidos pendientes: dice cuántos en el `title` y como texto para lectores de pantalla. Sin pendientes no pinta nada. */
export function PendingMark({ count }: { count: number | undefined }) {
  if (!count) return null;
  const label = pendingLabel(count);
  return (
    <abbr title={label} className="no-underline">
      <span aria-hidden="true">*</span>
      <span className="sr-only"> ({label})</span>
    </abbr>
  );
}

const { width: W, height: H, left, right, bottom } = ODDS_VIEW;

/** Los colores de club oscuros (azul marino, negro) desaparecen sobre fondo oscuro: se mezclan con el color del texto del tema. */
const RESULT_CLASS = { G: "text-win", E: "text-muted", P: "text-loss" } as const;
const visible = (color: string | null): string => (color ? `color-mix(in srgb, ${color} 62%, var(--ink))` : "var(--draw)");

/**
 * Probabilidad de campeonar fecha a fecha: pestañas para el Apertura, el Clausura y la acumulada (terminar primero entre los dos torneos). Un equipo se destaca pulsando su nombre;
 * si nadie elige, va destacado el favorito. Al pasar el cursor por una línea se destaca y muestra el equipo, su probabilidad y sus puntos en esa fecha.
 * El cuadro termina con el siguiente partido del equipo tras ese corte (rival, fecha y, si ya se jugó, cómo salió). La fecha del corte se elige pulsando el gráfico o con el deslizador; la leyenda muestra las probabilidades en ese corte. Sin elegir, lee la fecha de la tabla (`viewedRound`)
 * en el torneo que se está viendo y la última fecha en el resto. El estado (pestaña, equipo y corte) vive en el navegador: ordenar la tabla no lo reinicia.
 */
export default function TitleOdds({ data, viewed, viewedRound }: { data: TitleOddsData; viewed: string; viewedRound?: number }) {
  const schedule = data.schedule;
  const [tab, setTab] = useState(() => initialTab(data.tournaments, viewed));
  const [focus, setFocus] = useState<number | null>(null);
  const [picked, setPicked] = useState<number | null>(null); // fecha del corte elegida en el gráfico
  const [hover, setHover] = useState<LineHit | null>(null);
  const svgRef = useRef<SVGSVGElement>(null);
  const current = data.tournaments.find((item) => item.tournament === tab) ?? data.tournaments[0];
  const tableRound = current ? markedRound(current.tournament, viewed, viewedRound) : undefined;
  const chosen = current && picked !== null && current.rounds.includes(picked) ? picked : undefined;
  const round = chosen ?? tableRound;
  const { yMax, ticks } = useMemo(() => oddsAxis(current?.teams ?? []), [current]);
  const rows = useMemo(() => (current ? legendAt(current, round) : []), [current, round]);
  if (!current) return null;

  const hovered = hover ? current.teams.find((item) => item.team.team_id === hover.teamId) : undefined;
  const upcoming = hovered && hover ? nextFixture(schedule, current, hovered.team.team_id, current.rounds[hover.index]) : null;
  const upcomingOutcome = upcoming ? fixtureOutcome(upcoming.fixture) : null;
  const highlighted = hovered ? hovered.team.team_id : focus !== null && current.teams.some((item) => item.team.team_id === focus) ? focus : favouriteAt(current, round);
  const last = current.rounds[current.rounds.length - 1];
  const ordered = [...current.teams].sort((a, b) => Number(a.team.team_id === highlighted) - Number(b.team.team_id === highlighted)); // el destacado se dibuja encima
  const shown = round ?? last;
  const marks = [0, Math.round(last / 2), last].filter((value, index, all) => all.indexOf(value) === index);
  const sliderIndex = current.rounds.indexOf(round ?? last);

  /** Pasa del cursor a las coordenadas del dibujo (el SVG se escala al ancho de la tarjeta). */
  const toView = (event: React.PointerEvent<SVGSVGElement>) => {
    const box = svgRef.current?.getBoundingClientRect();
    if (!box || box.width === 0) return null;
    return { x: ((event.clientX - box.left) / box.width) * W, y: ((event.clientY - box.top) / box.height) * H };
  };
  const onMove = (event: React.PointerEvent<SVGSVGElement>) => {
    const point = toView(event);
    setHover(point ? nearestLine(current.teams, current.rounds, yMax, point.x, point.y) : null);
  };
  const onPick = (event: React.PointerEvent<SVGSVGElement>) => {
    const point = toView(event);
    if (!point) return;
    setPicked(current.rounds[nearestIndex(current.rounds, point.x)]);
    const line = nearestLine(current.teams, current.rounds, yMax, point.x, point.y);
    if (line) setFocus(line.teamId); // pulsar una línea además fija ese equipo; pulsar en un hueco solo mueve el corte
  };
  const pickTab = (name: string) => {
    setTab(name);
    setPicked(null); // las fechas cambian de una pestaña a otra
    setHover(null);
  };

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
            onClick={() => pickTab(item.tournament)}
            className={`rounded-md border px-3 py-1 text-sm transition-colors ${
              item.tournament === current.tournament ? "border-primary bg-primary font-medium text-primary-ink" : "border-line-strong bg-surface text-muted hover:bg-wash hover:text-ink"
            }`}
          >
            {item.tournament === "Acumulada" ? "Acumulado" : item.tournament}
          </button>
        ))}
      </div>
      <p className="mb-3 mt-2 text-sm text-muted">{tabDescription(current.tournament)}</p>

      <div className="relative">
        <svg
          ref={svgRef}
          viewBox={`0 0 ${W} ${H}`}
          role="img"
          aria-label={`Probabilidad de campeonar de cada equipo tras cada fecha, ${current.tournament === "Acumulada" ? "acumulado" : current.tournament}`}
          className="h-auto w-full cursor-crosshair touch-pan-y"
          onPointerMove={onMove}
          onPointerDown={(event) => {
            onMove(event);
            onPick(event);
          }}
          onPointerLeave={() => setHover(null)}
        >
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
            <line x1={oddsX(round, current.rounds)} x2={oddsX(round, current.rounds)} y1={ODDS_VIEW.top} y2={H - bottom} stroke={chosen !== undefined ? "var(--accent)" : "var(--ink)"} strokeWidth={chosen !== undefined ? 1.5 : 1} strokeDasharray={chosen !== undefined ? undefined : "2 3"} opacity={chosen !== undefined ? 0.9 : 0.6} />
            <text x={oddsX(round, current.rounds)} y={ODDS_VIEW.top + 9} textAnchor={round > last / 2 ? "end" : "start"} dx={round > last / 2 ? -4 : 4} fontSize={10} fill="var(--ink)">
              {chosen !== undefined ? `corte: ${roundLabel(current, round)}` : `tabla tras la fecha ${round}`}
            </text>
          </g>
        ) : null}
        {hover && hovered ? (
          <g pointerEvents="none">
            <line x1={oddsX(current.rounds[hover.index], current.rounds)} x2={oddsX(current.rounds[hover.index], current.rounds)} y1={ODDS_VIEW.top} y2={H - bottom} stroke="var(--muted)" strokeWidth={1} opacity={0.5} />
            <circle cx={oddsX(current.rounds[hover.index], current.rounds)} cy={oddsY(hovered.p[hover.index], yMax)} r={4.5} strokeWidth={2} style={{ fill: "var(--surface)", stroke: visible(hovered.team.color) }} />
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
      {hover && hovered ? (
        <div
          role="status"
          className="pointer-events-none absolute z-10 w-max max-w-[16rem] rounded-md border border-line bg-surface px-2.5 py-1.5 text-xs shadow-md"
          style={{
            left: `${(oddsX(current.rounds[hover.index], current.rounds) / W) * 100}%`,
            top: `${(oddsY(hovered.p[hover.index], yMax) / H) * 100}%`,
            transform: `translate(${oddsX(current.rounds[hover.index], current.rounds) > W / 2 ? "calc(-100% - 10px)" : "10px"}, -50%)`,
          }}
        >
          <p className="flex items-center gap-1.5 font-semibold">
            <span aria-hidden className="inline-block h-2.5 w-2.5 shrink-0 rounded-sm" style={{ background: visible(hovered.team.color) }} />
            {hovered.team.name}
          </p>
          <p className="num mt-0.5">{pct(hovered.p[hover.index])} de campeonar</p>
          <p className="num text-muted">
            {hovered.points[hover.index]} pts<PendingMark count={hovered.pending?.[hover.index]} /> · {roundLabel(current, current.rounds[hover.index])}
          </p>
          {upcoming && upcomingOutcome ? (
            <div className="mt-1 border-t border-line pt-1">
              <p className="font-semibold">
                Siguiente: {upcoming.fixture.home ? "vs" : "en"} {upcoming.fixture.rival ?? "rival sin nombre"}
              </p>
              <p className="num flex flex-wrap items-baseline justify-between gap-x-2 text-muted">
                <span>
                  {upcoming.cut !== null ? roundLabel(current, upcoming.cut) : "sin fecha asignada"}
                  {upcoming.fixture.date ? ` · ${formatDate(upcoming.fixture.date)}` : ""}
                </span>
                <span className={`font-semibold ${upcomingOutcome.result ? RESULT_CLASS[upcomingOutcome.result] : ""}`}>{upcomingOutcome.text}</span>
              </p>
            </div>
          ) : schedule ? (
            <p className="mt-1 border-t border-line pt-1 text-muted">Sin más partidos en este torneo</p>
          ) : null}
        </div>
      ) : null}
      </div>

      <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
        <label htmlFor="corte-fecha" className="text-muted">
          Corte
        </label>
        <input
          id="corte-fecha"
          type="range"
          min={0}
          max={current.rounds.length - 1}
          step={1}
          value={Math.max(sliderIndex, 0)}
          onChange={(event) => setPicked(current.rounds[Number(event.target.value)])}
          aria-valuetext={roundLabel(current, round ?? last)}
          className="min-w-0 flex-1 accent-[var(--accent)]"
        />
        <span className="num w-36 text-right">{roundLabel(current, round ?? last)}</span>
        {chosen !== undefined ? (
          <button type="button" onClick={() => setPicked(null)} className="btn btn-secondary px-2 py-0.5 text-xs">
            Quitar corte
          </button>
        ) : null}
      </div>

      <p className="num mb-1 mt-3 text-xs text-muted">
        {chosen !== undefined ? `Probabilidades en el corte: ${roundLabel(current, chosen)}` : round !== undefined ? `Tras la fecha ${round}` : `Tras la fecha ${shown}${current.complete ? " (final)" : ""}`}
      </p>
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
                <span className="min-w-0 flex-1 break-words leading-tight">{row.team.name}</span>
                <span className="num text-xs text-muted">
                  {row.points} pts
                  <PendingMark count={row.pending} />
                </span>
                <span className="num w-14 text-right">{pct(row.p)}</span>
              </button>
            </li>
          );
        })}
      </ol>
      {hasPending(current) ? (
        <p className="mt-2 text-xs text-muted">
          <span aria-hidden="true">* </span>Un equipo con asterisco tiene uno o más partidos pendientes: un partido aplazado suma en la fecha más cercana a la que se jugó y, hasta
          entonces, el equipo lleva menos partidos que los demás.
        </p>
      ) : null}
    </section>
  );
}
