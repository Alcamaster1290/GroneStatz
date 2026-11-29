"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import Crest from "@/components/Crest";
import { slug } from "@/lib/format";
import { matchHref } from "@/lib/matches";
import { barWidth, frameLabel, gainText, leaderAt, moveText, nextFrame, summarize } from "@/lib/race";
import type { PointsRaceData, RaceTeam } from "@/lib/types";

const ROW = 30; // alto de cada fila en píxeles
const SPEEDS = [0.5, 1, 2, 4];
const STEP_MS = 1100; // lo que dura una jornada a velocidad 1×

const visible = (color: string | null): string => (color ? `color-mix(in srgb, ${color} 80%, var(--ink))` : "var(--draw)");

/**
 * Carrera de barras de la evolución de los puntos: cada barra es un equipo y sube o baja de puesto a medida que gana o deja puntos jornada a jornada.
 * Arranca detenida en la tabla final (así se ve sin JavaScript); con ▶ se reproduce desde la primera jornada, y la barra deslizante permite recorrerla.
 */
export default function PointsRace({ data, season }: { data: PointsRaceData; season: number }) {
  const total = data.frames;
  const [frame, setFrame] = useState(total);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [focus, setFocus] = useState<number | null>(null);
  const [reduced, setReduced] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    setReduced(window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }, []);

  useEffect(() => {
    if (!playing) return;
    timer.current = setTimeout(() => {
      const next = nextFrame(frame, total);
      setFrame(next.frame);
      if (next.done) setPlaying(false);
    }, STEP_MS / speed);
    return () => {
      if (timer.current) clearTimeout(timer.current);
    };
  }, [playing, frame, speed, total]);

  const maxPoints = useMemo(() => Math.max(1, ...data.teams.map((team) => Math.max(...team.points))), [data]);
  const transition = reduced ? "none" : `transform ${Math.round(700 / speed)}ms ease`;
  const widthTransition = reduced ? "none" : `width ${Math.round(700 / speed)}ms ease`;
  const focused: RaceTeam | undefined = data.teams.find((team) => team.team_id === focus);
  const leader = leaderAt(data, frame);
  const focusedGame = focused?.games[frame - 1] ?? null;

  const toggle = () => {
    if (playing) return setPlaying(false);
    if (frame >= total) setFrame(1); // al terminar, ▶ vuelve a empezar
    setPlaying(true);
  };

  return (
    <section aria-label="Evolución de los puntos por jornada" className="rounded-lg border border-line bg-surface p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold">Evolución de los puntos</h2>
          <p className="num text-sm text-muted" aria-live={playing ? "off" : "polite"}>
            {frameLabel(frame, total, data.phase_split, data.tournament)}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={toggle}
            className="rounded-md bg-accent px-3 py-1.5 text-sm font-semibold text-white hover:opacity-90"
            aria-label={playing ? "Pausar la animación" : frame >= total ? "Reproducir la animación desde la primera jornada" : "Reproducir la animación"}
          >
            {playing ? "❚❚ Pausa" : frame >= total ? "▶ Reproducir" : "▶ Seguir"}
          </button>
          <button
            type="button"
            onClick={() => {
              setPlaying(false);
              setFrame(1);
            }}
            className="rounded-md border border-line px-3 py-1.5 text-sm text-muted hover:text-ink"
            aria-label="Volver a la primera jornada"
          >
            ⏮ Inicio
          </button>
          <label className="flex items-center gap-1 text-xs text-muted">
            Velocidad
            <select value={speed} onChange={(event) => setSpeed(Number(event.target.value))} className="rounded-md border border-line bg-surface px-1.5 py-1 text-sm text-ink">
              {SPEEDS.map((value) => (
                <option key={value} value={value}>
                  {value}×
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>

      <div className="relative" style={{ height: data.teams.length * ROW }} role="list" aria-label={`Posiciones tras la jornada ${frame}`}>
        {data.teams.map((team) => {
          const index = frame - 1;
          const points = team.points[index];
          const move = moveText(team, frame);
          const game = team.games[index];
          const dim = focus !== null && focus !== team.team_id;
          return (
            <div
              key={team.team_id}
              role="listitem"
              className="absolute left-0 right-0 top-0"
              style={{ height: ROW, transform: `translateY(${(team.pos[index] - 1) * ROW}px)`, transition, opacity: dim ? 0.45 : 1, zIndex: focus === team.team_id ? 2 : 1 }}
            >
              <button
                type="button"
                onClick={() => setFocus(focus === team.team_id ? null : team.team_id)}
                aria-pressed={focus === team.team_id}
                aria-label={`${team.name}: puesto ${team.pos[index]}, ${points} puntos. ${focus === team.team_id ? "Quitar el resalte" : "Resaltar"}`}
                className="flex h-full w-full items-center gap-2 px-1 text-left"
              >
                <span className="num w-5 shrink-0 text-right text-xs text-muted">{team.pos[index]}</span>
                <Crest team={team} size={20} />
                <span className="w-24 shrink-0 truncate text-xs font-medium sm:w-44 sm:text-sm">{team.name}</span>
                <span className="relative flex h-5 min-w-0 flex-1 items-center">
                  <span
                    className="block h-full rounded-r-sm"
                    style={{ width: `${barWidth(points, maxPoints)}%`, minWidth: 2, background: visible(team.color), transition: widthTransition, outline: focus === team.team_id ? "2px solid var(--ink)" : "none", outlineOffset: 1 }}
                  />
                  <span className="num ml-1.5 shrink-0 text-xs font-bold sm:text-sm">{points}</span>
                  {game ? (
                    <span className={`num ml-1.5 shrink-0 rounded px-1 text-[11px] ${game.pts === 3 ? "bg-win/15 text-win" : game.pts === 1 ? "bg-draw/15 text-muted" : "bg-loss/15 text-loss"}`} title={summarize(data, team, frame)}>
                      {gainText(game)}
                    </span>
                  ) : null}
                  {move.kind !== "same" ? (
                    <span className={`num ml-1 shrink-0 text-[11px] ${move.kind === "up" ? "text-win" : "text-loss"}`} aria-label={move.kind === "up" ? `subió ${move.text.slice(1)} puestos` : `bajó ${move.text.slice(1)} puestos`}>
                      {move.text}
                    </span>
                  ) : null}
                </span>
              </button>
            </div>
          );
        })}
      </div>

      <div className="mt-3">
        <input
          type="range"
          min={1}
          max={total}
          value={frame}
          onChange={(event) => {
            setPlaying(false);
            setFrame(Number(event.target.value));
          }}
          aria-label="Jornada"
          aria-valuetext={frameLabel(frame, total, data.phase_split, data.tournament)}
          className="w-full accent-[var(--accent)]"
        />
        <div className="num flex justify-between text-xs text-muted" aria-hidden>
          <span>1</span>
          {data.phase_split !== null && data.phase_split < total ? <span>{data.phase_split} · inicia el Clausura</span> : null}
          <span>{total}</span>
        </div>
      </div>

      <p className="mt-3 min-h-[2.5rem] text-sm" aria-live={playing ? "off" : "polite"}>
        {focused ? (
          <>
            {summarize(data, focused, frame)}{" "}
            {focusedGame ? (
              <Link href={matchHref(focusedGame.m, season)} className="underline">
                Ver el partido
              </Link>
            ) : null}{" "}
            <Link href={`/equipos/${slug(focused.team_id, focused.name)}?season=${season}${data.tournament === "Acumulada" ? "" : `&torneo=${data.tournament}`}`} className="text-muted underline">
              Ir a {focused.name}
            </Link>
          </>
        ) : leader ? (
          <span className="text-muted">
            Líder tras la jornada {frame}: <strong className="text-ink">{leader.name}</strong> con {leader.points[frame - 1]} puntos. Pulsa un equipo para seguirlo.
          </span>
        ) : null}
      </p>
      <p className="mt-1 text-xs text-muted">
        {data.note} Los puestos desempatan por diferencia de gol y goles a favor; el último cuadro es la tabla oficial.
      </p>
    </section>
  );
}
