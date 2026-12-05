import type { CompCard, CompPlayerLine } from "@/lib/competitionTypes";
import type { MatchStintsData, StintChange, StintPlayer, StintRed } from "@/lib/types";

/** Ids que se inventan para la línea de minutos: la ficha de DeChalaca no trae ids de jugador; local 1xx y visita 2xx, sin repetirse entre equipos. */
const HOME_BASE = 100;
const AWAY_BASE = 200;

function playersOf(lines: CompPlayerLine[], side: "home" | "away", cards: CompCard[], clubKey: string | undefined): StintPlayer[] {
  const redMinute = new Map<string, number | null>();
  for (const card of cards) if (card.kind === "roja" && card.player_key && (clubKey === undefined || card.club?.key === clubKey)) redMinute.set(card.player_key, card.minute);
  const base = side === "home" ? HOME_BASE : AWAY_BASE;
  const teamId = side === "home" ? 1 : 2;
  return lines
    .filter((line) => line.played)
    .map((line, index): StintPlayer => {
      const sentOff = line.red > 0;
      const redAt = sentOff ? (redMinute.get(line.player_key) ?? null) : null;
      const minuteOut = line.minute_out ?? redAt;
      return {
        player_id: base + index, name: line.player, short_name: null, photo: null, team_id: teamId, shirt_number: line.shirt, is_starter: line.starter,
        minute_in: line.starter ? 0 : line.minute_in, minute_out: minuteOut, minutes: line.minutes,
        exit_reason: sentOff ? "expulsion" : minuteOut !== null ? "cambio" : null,
        source: "dechalaca", review: false, yellows: line.yellow, reds: line.red, position: null, rating: null,
      };
    });
}

function changesOf(players: StintPlayer[], side: "home" | "away"): StintChange[] {
  const byMinute = new Map<number, StintChange>();
  const at = (minute: number): StintChange => {
    const found = byMinute.get(minute) ?? { minute, side, approx: false, in: [], out: [] };
    byMinute.set(minute, found);
    return found;
  };
  for (const player of players) {
    if (player.is_starter !== true && player.minute_in !== null && player.minute_in > 0) at(player.minute_in).in.push(player.player_id);
    if (player.minute_out !== null && player.exit_reason === "cambio") at(player.minute_out).out.push(player.player_id);
  }
  return [...byMinute.values()];
}

/**
 * La línea de minutos en cancha de un partido de DeChalaca (Liga 2 y 3) con la misma forma que la de Liga 1, para dibujarla con los mismos componentes.
 * Solo entran quienes jugaron; un titular entra al 0 y, sin salida, llega hasta el final. Los minutos son los de la ficha: no hay estimados.
 * `clubs` (claves de club) limita cada tarjeta roja al club del jugador: dos clubes pueden tener un jugador con el mismo nombre.
 */
export function stintsFromLineups(home: CompPlayerLine[], away: CompPlayerLine[], cards: CompCard[], clubs: { home?: string; away?: string } = {}): MatchStintsData {
  const homePlayers = playersOf(home, "home", cards, clubs.home);
  const awayPlayers = playersOf(away, "away", cards, clubs.away);
  const reds: StintRed[] = [];
  for (const [side, players] of [["home", homePlayers], ["away", awayPlayers]] as const) {
    for (const player of players) {
      if (player.exit_reason === "expulsion" && player.minute_out !== null) reds.push({ minute: player.minute_out, side, player_id: player.player_id });
    }
  }
  const changes = [...changesOf(homePlayers, "home"), ...changesOf(awayPlayers, "away")].sort((a, b) => a.minute - b.minute || a.side.localeCompare(b.side));
  const total = homePlayers.length + awayPlayers.length;
  return {
    release_id: "", match_id: 0, teams: { home: null, away: null }, available: true, missing_reason: null,
    sources: { sofascore: 0, dechalaca: total, estimado: 0, review: 0 }, players: { home: homePlayers, away: awayPlayers }, changes, reds,
  };
}
