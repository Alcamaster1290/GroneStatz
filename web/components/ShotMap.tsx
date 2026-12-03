"use client";

import { useMemo, useRef, useState } from "react";
import { number } from "@/lib/format";
import { HALF, OPTA, shotToHalfPitch } from "@/lib/pitch";
import { DIMENSIONS, NOTHING_OFF, type Dimension, type Off, countBy, isShown, shotDistance, shotKeys, situationLabel, summarize } from "@/lib/shots";
import { GOAL, GOAL_VIEW, countGoalMouth, goalMouthNote, goalPlacementLabel, goalPoint } from "@/lib/shotsGoal";

export interface ShotPoint {
  goal_mouth_y?: number | null;
  goal_mouth_z?: number | null;
  goal_mouth_zone?: string | null;
  x: number | null;
  y: number | null;
  xg: number | null;
  is_goal: boolean;
  minute?: number | null;
  label?: string | null;
  shot_type?: string | null;
  body_part?: string | null;
  situation?: string | null;
}

const METERS_WIDTH = 68;
const METERS_HALF_LENGTH = 52.5;
const BANDS = 7; // franjas del corte del césped a lo largo de la media cancha

/** Cómo se ve cada resultado: no depende solo del color (lleno, medio, punteado, hueco o gris). */
function marker(result: string) {
  switch (result) {
    case "goal":
      return { fill: "var(--accent)", fillOpacity: 0.95, stroke: "var(--ink)", strokeWidth: 1.6, strokeDasharray: undefined };
    case "save":
      return { fill: "var(--accent)", fillOpacity: 0.38, stroke: "var(--accent)", strokeWidth: 1.2, strokeDasharray: undefined };
    case "post":
      return { fill: "var(--accent)", fillOpacity: 0.2, stroke: "var(--ink)", strokeWidth: 1.4, strokeDasharray: "3 2" };
    case "block":
      return { fill: "var(--muted)", fillOpacity: 0.4, stroke: "var(--muted)", strokeWidth: 1, strokeDasharray: undefined };
    default: // fuera y sin dato
      return { fill: "none", fillOpacity: 1, stroke: "var(--accent)", strokeWidth: 1.2, strokeDasharray: undefined };
  }
}

/**
 * Mapa de tiros sobre la media cancha ofensiva, con el arco arriba. En los datos `x` es la distancia a la línea de fondo del arco
 * que se ataca (igual para local y visita), así que los tiros de un equipo siempre caen sobre el mismo arco. El tamaño es el xG.
 * Es interactivo: cada resultado se dibuja distinto (gol lleno, atajado medio, palo punteado, fuera hueco, bloqueado gris);
 * las fichas de resultado, parte del cuerpo y origen apagan y encienden tiros y el resumen se recalcula; al pasar el cursor, enfocar con el teclado
 * o pulsar un tiro (se fija) aparecen su detalle y la línea hasta el arco. Con el teclado, las flechas recorren los tiros por minuto.
 */
export default function ShotMap({ shots, width = 340, caption, keeperImage }: { shots: ShotPoint[]; width?: number; caption: string; keeperImage?: string }) {
  const svgRef = useRef<SVGSVGElement>(null);
  const [off, setOff] = useState<Off>(NOTHING_OFF);
  const [hover, setHover] = useState<number | null>(null);
  const [pinned, setPinned] = useState<number | null>(null);

  const height = (width * METERS_HALF_LENGTH) / METERS_WIDTH;
  const ky = width / 100;
  const kx = height / HALF;
  const line = "var(--pitch-line)";
  const cx = 50 * ky;
  const arcRadius = (9.15 * width) / METERS_WIDTH;
  const boxBottom = OPTA.box.depth * kx;
  const spotY = OPTA.spot * kx;
  const halfChord = Math.sqrt(Math.max(arcRadius ** 2 - (boxBottom - spotY) ** 2, 0));
  const corner = width / METERS_WIDTH; // el arco de esquina mide 1 m
  const view = { x: -6, y: -12, width: width + 12, height: height + 18 };

  const plotted = useMemo(
    () =>
      shots.flatMap((shot, index) => {
        if (shot.x === null || shot.y === null) return [];
        const { cx: px, cy: py } = shotToHalfPitch(shot.x, shot.y, width, height);
        const keys = shotKeys(shot);
        return [{ shot, index, px, py, keys, radius: 3 + 13 * Math.sqrt(Math.min(shot.xg ?? 0.04, 1)), meters: shotDistance(shot.x, shot.y) }];
      }),
    [shots, width, height],
  );
  const visible = plotted.filter((item) => isShown(item.shot, off));
  const drawn = useMemo(() => [...plotted].sort((a, b) => b.radius - a.radius), [plotted]); // los chicos quedan encima de los grandes
  const byMinute = [...visible].sort((a, b) => (a.shot.minute ?? 1e9) - (b.shot.minute ?? 1e9) || a.index - b.index);
  const totals = summarize(visible.map((item) => item.shot));
  const filtered = visible.length !== plotted.length;

  // Portería vista de frente: se dibuja en metros (S px por metro) con el origen en el centro del arco, sobre el piso.
  const hasGoalData = plotted.some((item) => item.shot.goal_mouth_y != null || item.shot.goal_mouth_zone != null);
  const goalCounts = countGoalMouth(visible.map((item) => item.shot));
  const goalNote = goalMouthNote(goalCounts);
  const S = 20;
  const goalW = GOAL_VIEW.halfWidthM * 2 * S;
  const goalH = GOAL_VIEW.heightM * S;
  const goalDots = visible
    .flatMap((item) => {
      const point = goalPoint(item.shot.goal_mouth_y, item.shot.goal_mouth_z);
      return point ? [{ ...item, gx: point.h * S, gy: -point.v * S, gr: 2.5 + 6.5 * Math.sqrt(Math.min(item.shot.xg ?? 0.04, 1)) }] : [];
    })
    .sort((a, b) => b.gr - a.gr);
  const placementOf = (shot: ShotPoint) => goalPlacementLabel(shot.goal_mouth_y, shot.goal_mouth_z, shot.shot_type, shot.goal_mouth_zone);

  const wanted = hover ?? pinned;
  const active = visible.find((item) => item.index === wanted) ?? null;
  const activePlacement = active ? placementOf(active.shot) : null;
  const roving = active ? active.index : (byMinute[0]?.index ?? -1);

  const toggle = (dim: Dimension, key: string) => {
    setOff((current) => ({ ...current, [dim]: current[dim].includes(key) ? current[dim].filter((value) => value !== key) : [...current[dim], key] }));
  };
  const pin = (index: number) => setPinned((current) => (current === index ? null : index));
  const focusShot = (index: number | undefined) => {
    if (index === undefined) return;
    svgRef.current?.querySelector<SVGGElement>(`[data-shot="${index}"]`)?.focus();
  };
  const onKey = (event: React.KeyboardEvent, index: number) => {
    const at = byMinute.findIndex((item) => item.index === index);
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      pin(index);
    } else if (event.key === "Escape") {
      setPinned(null);
      setHover(null);
    } else if (event.key === "ArrowRight" || event.key === "ArrowDown") {
      event.preventDefault();
      focusShot(byMinute[Math.min(at + 1, byMinute.length - 1)]?.index);
    } else if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
      event.preventDefault();
      focusShot(byMinute[Math.max(at - 1, 0)]?.index);
    } else if (event.key === "Home") {
      event.preventDefault();
      focusShot(byMinute[0]?.index);
    } else if (event.key === "End") {
      event.preventDefault();
      focusShot(byMinute[byMinute.length - 1]?.index);
    }
  };

  const rows = DIMENSIONS.map((item) => ({ ...item, counts: countBy(plotted.map((entry) => entry.shot), item.dim) })).filter((item) => item.counts.size > 1);
  const turnedOff = (Object.values(off) as string[][]).some((values) => values.length > 0);
  const detail = active
    ? [
        active.shot.label ?? null,
        `${active.shot.minute !== null && active.shot.minute !== undefined ? `Min ${active.shot.minute} · ` : ""}${DIMENSIONS[0].label[active.keys.result]}`,
        `xG ${number(active.shot.xg, 2)}`,
        [DIMENSIONS[1].label[active.keys.part], situationLabel(active.shot.situation)].filter((part) => part && part !== "Sin dato").join(" · "),
        `A ${Math.round(active.meters)} m del arco`,
        hasGoalData ? (activePlacement && active.keys.result !== "block" ? `En la portería: ${activePlacement.toLowerCase()}` : "Sin ubicación en la portería") : null,
      ].filter(Boolean)
    : [];

  return (
    <figure className="m-0 max-w-[420px]">
      {rows.length > 0 ? (
        <div className="mb-2 flex flex-col gap-1.5 text-xs">
          {rows.map(({ dim, title, order, label, counts }) => (
            <div key={dim} role="group" aria-label={title} className="flex flex-wrap items-center gap-1">
              <span className="w-[4.2rem] shrink-0 text-muted">{title}</span>
              {order
                .filter((key) => counts.has(key))
                .map((key) => {
                  const hidden = off[dim].includes(key);
                  const look = marker(key);
                  return (
                    <button
                      key={key}
                      type="button"
                      aria-pressed={!hidden}
                      onClick={() => toggle(dim, key)}
                      className={`flex items-center gap-1 rounded-full border px-2 py-0.5 ${hidden ? "border-line bg-surface text-muted line-through opacity-70" : "border-accent text-ink"}`}
                      style={hidden ? undefined : { background: "color-mix(in srgb, var(--accent) 14%, var(--surface))" }}
                    >
                      {dim === "result" ? (
                        <svg width={12} height={12} viewBox="-7 -7 14 14" aria-hidden>
                          <circle r={4.5} {...look} />
                        </svg>
                      ) : null}
                      {label[key]} <span className="num text-muted">{counts.get(key)}</span>
                    </button>
                  );
                })}
            </div>
          ))}
        </div>
      ) : null}

      <div className="relative">
        <svg
          ref={svgRef}
          viewBox={`${view.x} ${view.y} ${view.width} ${view.height}`}
          role="group"
          aria-label={caption}
          className="h-auto w-full"
          onPointerLeave={() => setHover(null)}
        >
          <rect x={0} y={0} width={width} height={height} fill="var(--pitch)" onClick={() => setPinned(null)} />
          {Array.from({ length: BANDS }, (_, index) =>
            index % 2 === 1 ? <rect key={index} x={0} y={(index * height) / BANDS} width={width} height={height / BANDS} fill="var(--pitch-stripe)" pointerEvents="none" /> : null,
          )}
          <g pointerEvents="none">
            <rect x={0} y={0} width={width} height={height} fill="none" stroke={line} strokeWidth={1.5} />
            <rect x={OPTA.box.y0 * ky} y={0} width={(OPTA.box.y1 - OPTA.box.y0) * ky} height={boxBottom} fill="none" stroke={line} strokeWidth={1.5} />
            <rect x={OPTA.six.y0 * ky} y={0} width={(OPTA.six.y1 - OPTA.six.y0) * ky} height={OPTA.six.depth * kx} fill="none" stroke={line} strokeWidth={1.5} />
            <line x1={OPTA.goal.y0 * ky} x2={OPTA.goal.y1 * ky} y1={-3} y2={-3} stroke="var(--ink)" strokeWidth={4} strokeLinecap="round" />
            <circle cx={cx} cy={spotY} r={2} fill={line} />
            <path d={`M ${cx - halfChord} ${boxBottom} A ${arcRadius} ${arcRadius} 0 0 0 ${cx + halfChord} ${boxBottom}`} fill="none" stroke={line} strokeWidth={1.5} />
            <path d={`M ${cx - arcRadius} ${height} A ${arcRadius} ${arcRadius} 0 0 1 ${cx + arcRadius} ${height}`} fill="none" stroke={line} strokeWidth={1.5} />
            <path d={`M 0 ${corner} A ${corner} ${corner} 0 0 0 ${corner} 0`} fill="none" stroke={line} strokeWidth={1.2} />
            <path d={`M ${width - corner} 0 A ${corner} ${corner} 0 0 0 ${width} ${corner}`} fill="none" stroke={line} strokeWidth={1.2} />
          </g>

          {active ? (
            <g pointerEvents="none">
              <line x1={active.px} y1={active.py} x2={cx} y2={0} stroke="var(--ink)" strokeWidth={1.2} strokeDasharray="4 3" opacity={0.7} />
              <circle cx={active.px} cy={active.py} r={active.radius + 5} fill="none" stroke="var(--ink)" strokeWidth={pinned === active.index ? 2.4 : 1.4} />
            </g>
          ) : null}

          {drawn.map((item) => {
            const shown = visible.includes(item);
            const on = active?.index === item.index;
            const dim = active !== null && !on;
            const look = marker(item.keys.result);
            return (
              <g
                key={item.index}
                data-shot={item.index}
                role="button"
                tabIndex={shown && item.index === roving ? 0 : -1}
                aria-hidden={shown ? undefined : true}
                aria-pressed={pinned === item.index}
                aria-label={`${item.shot.label ? `${item.shot.label}, ` : ""}${item.shot.minute !== null && item.shot.minute !== undefined ? `minuto ${item.shot.minute}, ` : ""}${DIMENSIONS[0].label[item.keys.result].toLowerCase()}, xG ${number(item.shot.xg, 2)}${hasGoalData ? `, ${placementOf(item.shot)?.toLowerCase() ?? "sin ubicación en la portería"}` : ""}`}
                className="cursor-pointer outline-none motion-safe:transition-opacity"
                style={{ opacity: shown ? (dim ? 0.28 : 1) : 0, pointerEvents: shown ? "auto" : "none" }}
                onPointerEnter={() => setHover(item.index)}
                onFocus={() => setHover(item.index)}
                onBlur={() => setHover(null)}
                onClick={() => pin(item.index)}
                onKeyDown={(event) => onKey(event, item.index)}
              >
                <circle cx={item.px} cy={item.py} r={Math.max(item.radius, 9)} fill="transparent" />
                <circle cx={item.px} cy={item.py} r={shown ? item.radius : item.radius * 0.4} {...look} className="motion-safe:transition-[r]" />
              </g>
            );
          })}
        </svg>
        {active ? (
          <div
            role="status"
            className="pointer-events-none absolute z-10 w-max max-w-[13rem] rounded-md border border-line bg-surface px-2.5 py-1.5 text-xs shadow-md"
            style={{
              left: `${((active.px - view.x) / view.width) * 100}%`,
              top: `${((active.py - view.y) / view.height) * 100}%`,
              transform: `translate(${active.px > width / 2 ? "calc(-100% - 14px)" : "14px"}, ${active.py < height * 0.2 ? "-15%" : active.py > height * 0.8 ? "-85%" : "-50%"})`,
            }}
          >
            {detail.map((text, index) => (
              <p key={index} className={index === 0 && active.shot.label ? "font-semibold" : "num text-muted"}>
                {text}
              </p>
            ))}
          </div>
        ) : null}
      </div>

      {hasGoalData ? (
        <div className="mt-3" data-testid="goal-view">
          <p className="mb-1 text-xs font-semibold text-ink">En qué parte de la portería fue</p>
          <svg
            viewBox={`${-goalW / 2 - 4} ${-goalH - 6} ${goalW + 8} ${goalH + 14}`}
            role="group"
            aria-label={`Portería vista de frente, a escala real de ${GOAL.widthM.toString().replace(".", ",")} por ${GOAL.heightM.toString().replace(".", ",")} metros: ${goalCounts.drawn} ${goalCounts.drawn === 1 ? "tiro ubicado" : "tiros ubicados"}`}
            className="h-auto w-full"
            onPointerLeave={() => setHover(null)}
          >
            <rect x={-goalW / 2 - 4} y={-goalH - 6} width={goalW + 8} height={goalH + 14} fill="none" onClick={() => setPinned(null)} pointerEvents="all" />
            <g pointerEvents="none">
              <line x1={-goalW / 2} x2={goalW / 2} y1={0} y2={0} stroke="var(--muted)" strokeWidth={1} opacity={0.6} />
              <rect x={(-GOAL.widthM / 2) * S} y={-GOAL.heightM * S} width={GOAL.widthM * S} height={GOAL.heightM * S} fill="var(--pitch)" fillOpacity={0.22} />
              {[-1, 1].map((side) => (
                <line key={side} x1={(side * GOAL.widthM * S) / 6} x2={(side * GOAL.widthM * S) / 6} y1={-GOAL.heightM * S} y2={0} stroke="var(--muted)" strokeWidth={0.8} strokeDasharray="2 3" opacity={0.55} />
              ))}
              <line x1={(-GOAL.widthM / 2) * S} x2={(GOAL.widthM / 2) * S} y1={(-GOAL.heightM * S) / 2} y2={(-GOAL.heightM * S) / 2} stroke="var(--muted)" strokeWidth={0.8} strokeDasharray="2 3" opacity={0.55} />
              <path d={`M ${(-GOAL.widthM / 2) * S} 0 V ${-GOAL.heightM * S} H ${(GOAL.widthM / 2) * S} V 0`} fill="none" stroke="var(--ink)" strokeWidth={3} strokeLinejoin="round" />
              {keeperImage ? <image href={keeperImage} x={-14} y={-GOAL.heightM * S + 2} width={28} height={GOAL.heightM * S - 2} preserveAspectRatio="xMidYMax meet" opacity={0.85} /> : null}
            </g>
            {active && goalDots.some((dot) => dot.index === active.index) ? (
              <circle
                cx={goalDots.find((dot) => dot.index === active.index)!.gx}
                cy={goalDots.find((dot) => dot.index === active.index)!.gy}
                r={goalDots.find((dot) => dot.index === active.index)!.gr + 4}
                fill="none"
                stroke="var(--ink)"
                strokeWidth={pinned === active.index ? 2.4 : 1.4}
                pointerEvents="none"
              />
            ) : null}
            {goalDots.map((dot) => {
              const look = marker(dot.keys.result);
              const on = active?.index === dot.index;
              const text = `${dot.shot.label ? `${dot.shot.label}, ` : ""}${dot.shot.minute !== null && dot.shot.minute !== undefined ? `minuto ${dot.shot.minute}, ` : ""}${DIMENSIONS[0].label[dot.keys.result].toLowerCase()}, xG ${number(dot.shot.xg, 2)}, ${placementOf(dot.shot)?.toLowerCase() ?? "en la portería"}`;
              return (
                <g
                  key={dot.index}
                  data-goal-shot={dot.index}
                  role="button"
                  tabIndex={-1}
                  aria-label={text}
                  aria-pressed={pinned === dot.index}
                  className="cursor-pointer outline-none"
                  style={{ opacity: active && !on ? 0.28 : 1 }}
                  onPointerEnter={() => setHover(dot.index)}
                  onClick={() => pin(dot.index)}
                >
                  <title>{text}</title>
                  <circle cx={dot.gx} cy={dot.gy} r={Math.max(dot.gr, 8)} fill="transparent" />
                  <circle cx={dot.gx} cy={dot.gy} r={dot.gr} {...look} />
                </g>
              );
            })}
          </svg>
          <p className="mt-1 min-h-[1.25rem] text-xs text-muted" aria-hidden>
            {active ? [active.shot.label, activePlacement ? `${activePlacement}` : "sin ubicación en la portería"].filter(Boolean).join(" · ") : "Pasa el cursor o toca un tiro: se resalta en la cancha y en la portería."}
          </p>
          <p className="text-xs text-muted">
            Arco visto de frente, a escala real (7,32 m × 2,44 m); las líneas punteadas marcan los tercios. Mismo color y forma que en la cancha.
            {goalNote ? <span className="block">{goalNote}</span> : null}
          </p>
        </div>
      ) : null}

      <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted" aria-hidden>
        <span className="flex items-center gap-1.5">
          tamaño = xG
          <svg width={52} height={20} viewBox="0 0 52 20">
            {[0.05, 0.2, 0.5].map((value, index) => (
              <circle key={value} cx={7 + index * 18} cy={10} r={3 + 13 * Math.sqrt(value) * 0.55} fill="none" stroke="var(--muted)" strokeWidth={1} />
            ))}
          </svg>
        </span>
        <span>0,05 · 0,2 · 0,5</span>
      </div>
      <figcaption className="mt-1 text-xs text-muted" aria-live="polite">
        {caption} · <span className="num">{totals.count}</span> {totals.count === 1 ? "tiro" : "tiros"}
        {filtered ? (
          <>
            {" "}
            de <span className="num">{plotted.length}</span>
          </>
        ) : null}{" "}
        · <span className="num">{totals.goals}</span> {totals.goals === 1 ? "gol" : "goles"} · xG <span className="num">{number(totals.xg, 2)}</span>
        {totals.count > 0 ? (
          <>
            {" "}
            · goles menos xG <span className="num">{`${totals.goals - totals.xg >= 0 ? "+" : "−"}${number(Math.abs(totals.goals - totals.xg), 2)}`}</span>
          </>
        ) : null}
        . Círculo lleno = gol; tamaño = xG.
        {turnedOff ? (
          <button type="button" onClick={() => setOff(NOTHING_OFF)} className="btn btn-secondary ml-2 px-2 py-0.5 text-xs">
            Mostrar todos
          </button>
        ) : null}
        {totals.count === 0 && plotted.length > 0 ? <span className="block">Ningún tiro con estos filtros.</span> : null}
      </figcaption>
    </figure>
  );
}
