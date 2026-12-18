import type { ReactNode } from "react";

import { cardsOf, type MovePart, moveParts } from "@/lib/stints";
import type { StintPlayer } from "@/lib/types";

const INK = "#1f2933";
const SIZE = 16;

/** Una pelota de fútbol pequeña: un gol. */
export function BallIcon() {
  return (
    <svg viewBox="0 0 16 16" width={SIZE} height={SIZE} aria-hidden className="inline-block shrink-0 align-[-2px]">
      <circle cx={8} cy={8} r={7.2} fill="#ffffff" stroke={INK} strokeWidth={1.1} />
      <path d="M8 4.6l2.6 1.9-1 3H6.4l-1-3z" fill={INK} />
      <path d="M8 4.6V1.4M10.6 6.5l3-1M9.6 9.5l1.9 2.6M6.4 9.5l-1.9 2.6M5.4 6.5l-3-1" stroke={INK} strokeWidth={1} strokeLinecap="round" fill="none" />
    </svg>
  );
}

/** Una zapatilla (botín) de fútbol del tamaño de la pelota: una asistencia. */
export function BootIcon() {
  return (
    <svg viewBox="0 0 16 16" width={SIZE} height={SIZE} aria-hidden className="inline-block shrink-0 align-[-2px]">
      <path d="M2.5 3h4.2v4.3c0 .9.7 1.6 1.6 1.9l4.6 1.3c1.2.3 2.1 1.2 2.1 2.4v.6H2.5z" fill="#e08a1e" stroke={INK} strokeWidth={0.9} strokeLinejoin="round" />
      <path d="M4.2 13.8v1.4M7.2 13.8v1.4M10.2 13.8v1.4M13.2 13.8v1.4" stroke={INK} strokeWidth={1.2} strokeLinecap="round" />
    </svg>
  );
}

/** Una tarjeta amarilla o roja. */
export function CardIcon({ color }: { color: "yellow" | "red" }) {
  return (
    <svg viewBox="0 0 10 14" width={10} height={14} aria-hidden className="inline-block shrink-0 align-[-2px]">
      <rect x={0.6} y={0.6} width={8.8} height={12.8} rx={1.6} fill={color === "yellow" ? "#f5c518" : "#d62828"} stroke={INK} strokeOpacity={0.7} strokeWidth={0.9} />
    </svg>
  );
}

const MOVE_COLOR: Record<MovePart["kind"], string | undefined> = { in: "var(--win)", out: "var(--loss)", red: "var(--loss)", text: undefined };

/** Entradas y salidas con color: ▲ verde al entrar, ▼ rojo al salir y ■ rojo si lo expulsaron. */
export function MoveText({ move }: { move: string }) {
  return (
    <>
      {moveParts(move).map((part, index) => (
        <span key={index} style={{ color: MOVE_COLOR[part.kind] }} className={part.kind === "text" ? undefined : "font-semibold"}>
          {part.text}
        </span>
      ))}
    </>
  );
}

/** La leyenda de `MoveText`, con sus mismos colores: «▲ entra · ▼ sale · ■ roja». */
export function MoveLegend() {
  return (
    <>
      <span className="font-semibold text-win">▲</span> entra · <span className="font-semibold text-loss">▼</span> sale · <span className="font-semibold text-loss">■</span> roja
    </>
  );
}

/** Repite un icono tantas veces como goles o asistencias; con muchos, uno solo y «×n» (la lista no debe crecer sin fin). */
export function Repeat({ count, label, children }: { count: number; label: string; children: ReactNode }) {
  const text = `${count} ${label}`;
  if (count > 3) {
    return (
      <span className="inline-flex items-center gap-0.5" title={text}>
        {children}
        <span className="num text-xs">×{count}</span>
        <span className="sr-only">{text}</span>
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-0.5" title={text}>
      {Array.from({ length: count }, (_, index) => (
        <span key={index} className="inline-flex">
          {children}
        </span>
      ))}
      <span className="sr-only">{text}</span>
    </span>
  );
}

/** Las tarjetas de un jugador en el partido: tantas amarillas como vio y la roja si lo expulsaron. No dibuja nada si no hay ninguna. */
export function Cards({ player }: { player: Pick<StintPlayer, "yellows" | "exit_reason" | "reds"> | undefined }) {
  const cards = player ? cardsOf(player) : null;
  if (!cards) return null;
  const words = [cards.yellows > 0 ? `${cards.yellows} amarilla${cards.yellows === 1 ? "" : "s"}` : null, cards.red ? "roja" : null].filter(Boolean).join(" y ");
  return (
    <span className="inline-flex shrink-0 items-center gap-0.5" title={words}>
      {Array.from({ length: cards.yellows }, (_, index) => (
        <CardIcon key={index} color="yellow" />
      ))}
      {cards.red ? <CardIcon color="red" /> : null}
      <span className="sr-only">{words}</span>
    </span>
  );
}
