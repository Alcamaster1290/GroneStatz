"use client";

import { useMemo, useState } from "react";
import { PitchGround, PitchLines } from "@/components/PitchLines";
import { POSITION_LABEL } from "@/lib/labels";
import { colorOutline, DEFAULT_DUEL_COLORS, type DuelColors, strategyText } from "@/lib/matchView";
import { FULL_PITCH, aheadOfRoleNote, averagePositionToPitch, behindDefenseNote, convexHull } from "@/lib/pitch";
import type { MatchPositionsData, PositionPlayer } from "@/lib/types";

const { width: WIDTH, height: HEIGHT } = FULL_PITCH;
const VIEW = { x: -8, y: -4, width: WIDTH + 16, height: HEIGHT + 22 };
const DOT = 10;

type Key = "home" | "away";
type View = "both" | Key;

/** Apellido para la etiqueta del dibujo: la última palabra del nombre (los nombres de una sola palabra quedan igual). */
function surname(name: string | null): string {
  const parts = (name ?? "").trim().split(/\s+/).filter(Boolean);
  return parts.length > 0 ? parts[parts.length - 1] : "—";
}

/**
 * Posición media de los jugadores en el partido sobre la cancha completa: el local ataca hacia la derecha y la visita hacia la izquierda, cada uno con el color de su club.
 * Es el dibujo de Streamlit (el local crudo y la visita reflejada) girado un cuarto de vuelta, sin espejo (`lib/pitch.ts`).
 * Es interactivo: se puede ver un equipo o los dos, ver su forma (envolvente de los jugadores de campo), cambiar el número por el apellido,
 * y destacar a un jugador desde el dibujo o desde la lista de abajo (al pasar el cursor, con el teclado o al pulsar para fijarlo).
 */
export default function AveragePositions({ data, home, away, colors = DEFAULT_DUEL_COLORS }: { data: MatchPositionsData; home: string; away: string; colors?: DuelColors }) {
  const [view, setView] = useState<View>("both");
  const [shape, setShape] = useState(true);
  const [names, setNames] = useState(false);
  const [hover, setHover] = useState<string | null>(null);
  const [pinned, setPinned] = useState<string | null>(null);

  const sides = [
    { key: "home" as const, name: home, color: colors.home, side: data.home },
    { key: "away" as const, name: away, color: colors.away, side: data.away },
  ];
  const shown = sides.filter((item) => view === "both" || item.key === view);
  const idOf = (key: Key, player: PositionPlayer) => `${key}-${player.player_id}`;
  const active = hover ?? pinned;

  const placed = useMemo(
    () =>
      sides.map(({ key, side }) =>
        side.players.map((player) => ({ player, id: idOf(key, player), ...averagePositionToPitch(key, player.x, player.y, WIDTH, HEIGHT) })),
      ),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [data],
  );
  const hulls = useMemo(
    () => placed.map((list) => convexHull(list.filter((item) => item.player.position !== "G").map((item) => ({ x: item.cx, y: item.cy })))),
    [placed],
  );
  const focused = placed.flat().find((item) => item.id === active) ?? null;
  const focusedSide = focused ? (focused.id.startsWith("home") ? sides[0] : sides[1]) : null;

  const toggle = (id: string) => setPinned((current) => (current === id ? null : id));

  return (
    <figure className="m-0 max-w-[760px]">
      <div className="mb-2 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs">
        <div role="group" aria-label="Equipos a mostrar" className="flex flex-wrap gap-1">
          {(
            [
              ["both", "Los dos"],
              ["home", home],
              ["away", away],
            ] as [View, string][]
          ).map(([value, label]) => (
            <button
              key={value}
              type="button"
              aria-pressed={view === value}
              onClick={() => {
                setView(value);
                setPinned(null);
              }}
              className={`rounded-md border px-2.5 py-0.5 transition-colors duration-150 ${view === value ? "border-primary bg-primary font-medium text-primary-ink" : "border-line-strong bg-surface text-muted hover:bg-wash hover:text-ink"}`}
            >
              {label}
            </button>
          ))}
        </div>
        <label className="flex cursor-pointer items-center gap-1.5 text-muted">
          <input type="checkbox" checked={shape} onChange={(event) => setShape(event.target.checked)} className="accent-[var(--accent)]" />
          Forma del equipo
        </label>
        <label className="flex cursor-pointer items-center gap-1.5 text-muted">
          <input type="checkbox" checked={names} onChange={(event) => setNames(event.target.checked)} className="accent-[var(--accent)]" />
          Apellidos
        </label>
      </div>

      <div className="relative">
        <svg viewBox={`${VIEW.x} ${VIEW.y} ${VIEW.width} ${VIEW.height}`} role="group" aria-label={`Posiciones promedio de ${home} y ${away}`} className="h-auto w-full" onPointerLeave={() => setHover(null)}>
          <PitchGround />
          <PitchLines />
          {sides.map(({ key, color }, index) =>
            shape && shown.some((item) => item.key === key) && hulls[index].length >= 3 ? (
              <polygon
                key={`hull-${key}`}
                points={hulls[index].map((point) => `${point.x.toFixed(1)},${point.y.toFixed(1)}`).join(" ")}
                fill={color}
                fillOpacity={0.1}
                stroke={color}
                strokeOpacity={0.45}
                strokeWidth={1.2}
                strokeDasharray="5 4"
                strokeLinejoin="round"
                pointerEvents="none"
              />
            ) : null,
          )}
          {sides.map(({ key, color }, index) =>
            shown.some((item) => item.key === key)
              ? placed[index].map(({ player, id, cx, cy }) => {
                  const on = id === active;
                  const dim = active !== null && !on;
                  const label = names ? surname(player.name) : null;
                  return (
                    <g
                      key={id}
                      tabIndex={0}
                      role="button"
                      aria-pressed={pinned === id}
                      aria-label={`${player.name ?? "Jugador"}${player.shirt_number !== null ? `, camiseta ${player.shirt_number}` : ""}`}
                      className="cursor-pointer outline-none motion-safe:transition-opacity"
                      style={{ opacity: dim ? 0.3 : 1 }}
                      onPointerEnter={() => setHover(id)}
                      onFocus={() => setHover(id)}
                      onBlur={() => setHover(null)}
                      onClick={() => toggle(id)}
                      onKeyDown={(event) => {
                        if (event.key === "Enter" || event.key === " ") {
                          event.preventDefault();
                          toggle(id);
                        }
                      }}
                    >
                      <circle cx={cx} cy={cy} r={DOT + 6} fill={color} fillOpacity={on ? 0.28 : 0} className="motion-safe:transition-[fill-opacity]" />
                      {player.ahead_of_role || player.behind_defense ? <circle cx={cx} cy={cy} r={DOT + 4} fill="none" stroke="var(--ink)" strokeWidth={1.4} strokeDasharray="2.5 2" pointerEvents="none" /> : null}
                      <circle cx={cx} cy={cy} r={on ? DOT + 2 : DOT} fill={color} fillOpacity={0.94} stroke="var(--ink)" strokeOpacity={pinned === id ? 1 : 0.4} strokeWidth={pinned === id ? 2.4 : 1.2} className="motion-safe:transition-[r]" />
                      {player.shirt_number !== null ? (
                        <text x={cx} y={cy + 3.6} textAnchor="middle" fontSize={10} fontWeight={700} fill="#fff" stroke="rgba(0,0,0,0.55)" strokeWidth={2.2} paintOrder="stroke" pointerEvents="none">
                          {player.shirt_number}
                        </text>
                      ) : null}
                      {player.ahead_of_role || player.behind_defense ? (
                        <text x={cx + DOT} y={cy - DOT + 1} textAnchor="middle" fontSize={11} fontWeight={800} fill="var(--ink)" stroke="var(--pitch)" strokeWidth={3} paintOrder="stroke" pointerEvents="none">
                          {player.ahead_of_role ? "↑" : "↓"}
                        </text>
                      ) : null}
                      {label ? (
                        <text x={cx} y={cy + DOT + 12} textAnchor="middle" fontSize={9.5} fontWeight={600} fill="var(--ink)" stroke="var(--pitch)" strokeWidth={3} paintOrder="stroke" pointerEvents="none">
                          {label}
                        </text>
                      ) : null}
                    </g>
                  );
                })
              : null,
          )}
          <text x={WIDTH / 2 - 12} y={HEIGHT + 15} textAnchor="end" fontSize={11} fill="var(--muted)">
            ← ataca {away}
          </text>
          <text x={WIDTH / 2 + 12} y={HEIGHT + 15} textAnchor="start" fontSize={11} fill="var(--muted)">
            ataca {home} →
          </text>
        </svg>
        {focused && focusedSide ? (
          <div
            role="status"
            className="pointer-events-none absolute z-10 w-max max-w-[14rem] rounded-md border border-line bg-surface px-2.5 py-1.5 text-xs shadow-md"
            style={{
              left: `${((focused.cx - VIEW.x) / VIEW.width) * 100}%`,
              top: `${((focused.cy - VIEW.y) / VIEW.height) * 100}%`,
              transform: `translate(${focused.cx > WIDTH / 2 ? "calc(-100% - 18px)" : "18px"}, -50%)`,
            }}
          >
            <p className="flex items-center gap-1.5 font-semibold">
              <span aria-hidden className="inline-block h-2.5 w-2.5 shrink-0 rounded-sm" style={{ background: focusedSide.color, boxShadow: `0 0 0 1px ${colorOutline(focusedSide.color)}` }} />
              {focused.player.name ?? "Jugador sin nombre"}
            </p>
            <p className="num mt-0.5 text-muted">
              {[focusedSide.name, focused.player.shirt_number !== null ? `camiseta ${focused.player.shirt_number}` : null, focused.player.position ? (POSITION_LABEL[focused.player.position] ?? focused.player.position) : null].filter(Boolean).join(" · ")}
            </p>
            {aheadOfRoleNote(focused.player) ? <p className="mt-0.5 font-medium">↑ {aheadOfRoleNote(focused.player)}</p> : null}
            {behindDefenseNote(focused.player) ? <p className="mt-0.5 font-medium">↓ {behindDefenseNote(focused.player)}</p> : null}
            <p className="num text-muted">{[focused.player.points_count !== null ? `${focused.player.points_count} toques` : null, focused.player.minutes !== null ? `${focused.player.minutes} min` : null].filter(Boolean).join(" · ") || "Sin más datos"}</p>
          </div>
        ) : null}
      </div>

      <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
        {sides.map(({ key, name, color, side }, index) =>
          shown.some((item) => item.key === key) ? (
            <div key={key}>
              <p className="mb-1 text-xs">
                <span className="font-semibold">
                  <span aria-hidden className="inline-block h-2.5 w-2.5 rounded-full align-baseline" style={{ background: color, boxShadow: `0 0 0 1px ${colorOutline(color)}` }} /> {name}
                </span>{" "}
                <span className="text-muted">({strategyText(side.strategy)})</span>
              </p>
              <ul className="flex flex-wrap gap-1" aria-label={`Jugadores de ${name}`}>
                {placed[index].map(({ player, id }) => (
                  <li key={id}>
                    <button
                      type="button"
                      aria-pressed={pinned === id}
                      onPointerEnter={() => setHover(id)}
                      onPointerLeave={() => setHover(null)}
                      onFocus={() => setHover(id)}
                      onBlur={() => setHover(null)}
                      onClick={() => toggle(id)}
                      className={`rounded-md border px-1.5 py-0.5 text-xs ${active === id ? "border-accent font-semibold" : "border-line bg-surface text-muted hover:text-ink"}`}
                      style={active === id ? { background: "color-mix(in srgb, var(--accent) 22%, var(--surface))" } : undefined}
                    >
                      <span className="num">{player.shirt_number ?? "–"}</span> {surname(player.name)}
                      {player.ahead_of_role || player.behind_defense ? (
                        <span aria-label={aheadOfRoleNote(player) ?? behindDefenseNote(player) ?? undefined} title={aheadOfRoleNote(player) ?? behindDefenseNote(player) ?? undefined}>
                          {" "}
                          {player.ahead_of_role ? "↑" : "↓"}
                        </span>
                      ) : null}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ) : null,
        )}
      </div>
      <figcaption className="mt-2 max-w-3xl text-xs text-muted">
        Posición media de sus toques con el balón, no una formación fija; cada equipo ataca hacia su arco. La zona punteada es la forma del equipo, sin el arquero.
        {sides.some(({ side }) => side.players.some((player) => player.ahead_of_role)) ? " ↑ Defensa declarado que fue el punto más adelantado de su equipo: jugó de atacante como mínimo." : ""}
        {sides.some(({ side }) => side.players.some((player) => player.behind_defense)) ? " ↓ Delantero declarado que quedó por detrás de su línea de defensas: falso 9, mediocentro ofensivo o posición declarada dudosa." : ""}
      </figcaption>
    </figure>
  );
}
