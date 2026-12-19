import type { MatchStintsData, Shot, StintChange, StintPlayer } from "./types";

/** El tramo que un jugador estuvo en la cancha, en minutos; `end` es donde acaba el partido (el titular que no salió llega hasta ahí). Sin saber cuándo entró no hay tramo. */
export function stintSpan(player: StintPlayer, end: number): { from: number; to: number } | null {
  if (player.minute_in === null) return null;
  return { from: player.minute_in, to: Math.max(player.minute_out ?? end, player.minute_in) };
}

export interface StintText {
  /** Cuándo entró o salió: «▲ 46'», «▼ 67'», «▲ 45' ▼ 75'» o «■ 88'» (roja); vacío si jugó todo el partido o no se sabe. */
  move: string;
  minutes: string;
  /** Estimado con los minutos de SofaScore: puede errar unos minutos. Los orígenes «sofascore» (incidentes) y «dechalaca» (ficha) son exactos. */
  approx: boolean;
}

/** Lo que se escribe junto a un jugador: sus entradas y salidas, y los minutos que jugó. Un minuto que no se sabe no se inventa. */
export function stintText(player: StintPlayer): StintText {
  const approx = player.source === "estimado";
  const parts: string[] = [];
  if (player.is_starter !== true && player.minute_in !== null && player.minute_in > 0) parts.push(`▲ ${player.minute_in}'`);
  if (player.minute_out !== null) parts.push(player.exit_reason === "expulsion" ? `■ ${player.minute_out}'` : `▼ ${player.minute_out}'`);
  const move = parts.join(" ");
  return { move: approx && move ? `≈ ${move}` : move, minutes: player.minutes === null ? "—" : `${player.minutes} min`, approx };
}

export type MovePart = { kind: "in" | "out" | "red" | "text"; text: string };

/** El texto de entradas y salidas (`stintText().move`) partido en trozos para pintar cada uno: ▲ entra (verde), ▼ sale (rojo), ■ expulsión (rojo); el resto («≈ ») queda como texto. */
export function moveParts(move: string): MovePart[] {
  return move
    .split(/([▲▼■] \d+')/)
    .filter((text) => text !== "")
    .map((text): MovePart => ({ kind: text.startsWith("▲") ? "in" : text.startsWith("▼") ? "out" : text.startsWith("■") ? "red" : "text", text }));
}

/** Las tarjetas de un jugador en el partido: las amarillas (de la ficha de DeChalaca o de los incidentes de SofaScore) y si lo expulsaron. `null` si no hay ninguna que dibujar (sin ficha no se sabe, pero tampoco se inventa un cero). */
export function cardsOf(player: Pick<StintPlayer, "yellows" | "exit_reason" | "reds">): { yellows: number; red: boolean } | null {
  const yellows = player.yellows ?? 0;
  const red = player.exit_reason === "expulsion" || (player.reds ?? 0) > 0; // la roja de un suplente ya salido no cambia su salida, pero es su roja
  return yellows > 0 || red ? { yellows, red } : null;
}

/** El mismo dato dicho con palabras, para el título de la fila y para quien no ve la barra. */
export function stintTitle(player: StintPlayer): string {
  const approx = player.source === "estimado";
  const at = approx ? "hacia el" : "al";
  const parts = [player.name];
  if (player.is_starter === true) parts.push("titular");
  else if (player.is_starter === false) parts.push("suplente");
  const events: string[] = [];
  if (player.is_starter !== true && player.minute_in !== null && player.minute_in > 0) events.push(`entró ${at} ${player.minute_in}'`);
  if (player.minute_out !== null) events.push(player.exit_reason === "expulsion" ? `expulsado ${at} ${player.minute_out}'` : `salió ${at} ${player.minute_out}'`);
  if (events.length) parts.push(events.join(" y "));
  if (player.minutes !== null) parts.push(`${player.minutes} min`);
  if (approx) parts.push("minutos estimados");
  if (player.review) parts.push(player.source === "sofascore" ? "revisar: los incidentes no cuadran con sus minutos" : "revisar: la ficha no cuadra con la otra fuente de datos");
  return parts.join(" · ");
}

/** Un cambio dicho en una línea: «70' · sale Uno, entra Dos»; con «≈» delante si el minuto es estimado. */
export function changeText(change: StintChange, names: Map<number, string>): string {
  const list = (ids: number[]) => ids.map((id) => names.get(id) ?? "jugador").join(" y ");
  const parts = [change.out.length ? `sale ${list(change.out)}` : null, change.in.length ? `entra ${list(change.in)}` : null].filter((part): part is string => part !== null);
  return `${change.approx ? "≈ " : ""}${change.minute}' · ${parts.join(", ")}`;
}

export interface MomentumMarker {
  kind: "goal" | "change" | "red";
  side: "home" | "away";
  minute: number;
  label: string;
}

const KIND_ORDER = { goal: 0, change: 1, red: 2 } as const;

/** Las marcas que se dibujan sobre el impulso: goles (de los tiros), cambios y expulsiones (de los minutos), ordenadas por minuto. Sin minutos de jugadores solo hay goles. */
export function markersFrom(stints: MatchStintsData | null, shots: Shot[]): MomentumMarker[] {
  const markers: MomentumMarker[] = [];
  for (const shot of shots) {
    if (!shot.is_goal || shot.minute === null) continue;
    markers.push({ kind: "goal", side: shot.is_home ? "home" : "away", minute: shot.minute, label: `Gol ${shot.minute}'${shot.player_name ? ` · ${shot.player_name}` : ""}` });
  }
  if (stints) {
    const names = new Map([...stints.players.home, ...stints.players.away].map((item) => [item.player_id, item.name] as [number, string]));
    for (const change of stints.changes) markers.push({ kind: "change", side: change.side, minute: change.minute, label: changeText(change, names) });
    for (const red of stints.reds) markers.push({ kind: "red", side: red.side, minute: red.minute, label: `Roja ${red.minute}' · ${names.get(red.player_id) ?? "jugador"}` });
  }
  return markers.sort((a, b) => a.minute - b.minute || KIND_ORDER[a.kind] - KIND_ORDER[b.kind]);
}

export interface PlacedMarker extends MomentumMarker {
  x: number;
  /** 0 es la fila pegada al borde del gráfico; las marcas que se tocarían en la misma fila pasan a la siguiente. */
  row: number;
}

/** Posición de cada marca: su x en el gráfico y la fila, para que dos marcas del mismo lado a menos de `gap` unidades no se pisen. */
export function stackMarkers(markers: MomentumMarker[], x: (minute: number) => number, gap: number): PlacedMarker[] {
  const last: Record<"home" | "away", number[]> = { home: [], away: [] };
  return markers.map((marker) => {
    const position = x(marker.minute);
    const rows = last[marker.side];
    let row = rows.findIndex((previous) => position - previous >= gap);
    if (row === -1) row = rows.length;
    rows[row] = position;
    return { ...marker, x: position, row };
  });
}
