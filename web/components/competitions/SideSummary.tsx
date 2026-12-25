import ClubLink from "@/components/competitions/ClubLink";
import type { CompClub, CompPlayerLine, Liga } from "@/lib/competitionTypes";
import { NO_DATA } from "@/lib/competitions";

function Fact({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="flex justify-between gap-3">
      <dt className="text-muted">{label}</dt>
      <dd className="num font-medium">{value}</dd>
    </div>
  );
}

/** Resumen de un club en el partido, con la misma forma que las tarjetas de Liga 1: DT, goles, tarjetas y cambios, todo de la hoja del partido. */
export default function SideSummary({
  liga, season, label, club, coach, score, players,
}: { liga: Liga; season: number; label: "Local" | "Visita"; club: CompClub | null; coach: string | null; score: number | null; players: CompPlayerLine[] }) {
  const yellow = players.reduce((sum, player) => sum + player.yellow, 0);
  const red = players.reduce((sum, player) => sum + player.red, 0);
  const subsUsed = players.filter((player) => !player.starter && player.played).length;
  const hasSheet = players.length > 0;
  return (
    <div className="rounded-lg border border-line bg-surface px-4 py-3 text-sm">
      <p className="text-xs uppercase tracking-wide text-muted">{label}</p>
      <ClubLink liga={liga} season={season} club={club} size={22} className="mt-1 text-base font-semibold" />
      <dl className="mt-3 space-y-1">
        <Fact label="Director técnico" value={coach ?? NO_DATA} />
        <Fact label="Goles" value={score ?? NO_DATA} />
        <Fact label="Amarillas" value={hasSheet ? yellow : NO_DATA} />
        <Fact label="Rojas" value={hasSheet ? red : NO_DATA} />
        <Fact label="Cambios" value={hasSheet ? subsUsed : NO_DATA} />
      </dl>
    </div>
  );
}
