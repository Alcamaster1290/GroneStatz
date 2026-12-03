import Crest from "@/components/Crest";
import type { CompClub, CompPlayerLine } from "@/lib/competitionTypes";
import { minutesLabel, NO_DATA, RATING_SCALE, ratingLabel } from "@/lib/competitions";

const TH = "px-1.5 py-2 text-right font-medium";
const TD = "num px-1.5 py-1.5 text-right";

function Row({ player }: { player: CompPlayerLine }) {
  const rest = !player.played; // suplente que no entró
  return (
    <tr className={`border-b border-line last:border-0 ${rest ? "text-muted" : ""}`}>
      <td className={`${TD} w-8 pl-3 text-muted`}>{player.shirt ?? "—"}</td>
      <td className="px-2 py-1.5">{player.player}</td>
      <td className={`${TD} hidden sm:table-cell`}>{player.minute_in ?? "—"}</td>
      <td className={`${TD} hidden sm:table-cell`}>{player.minute_out ?? "—"}</td>
      <td className={TD}>{rest ? <span className="text-xs">No jugó</span> : player.minutes === null ? <span className="text-xs text-muted">{NO_DATA}</span> : minutesLabel(player.minutes)}</td>
      <td className={TD}>{rest ? "—" : player.rating === null ? <span className="text-xs text-muted">{NO_DATA}</span> : ratingLabel(player.rating)}</td>
      <td className={TD}>{player.goals + player.own_goals > 0 ? `${player.goals}${player.own_goals ? ` (+${player.own_goals} ag)` : ""}` : "—"}</td>
      <td className={`${TD} pr-3`}>
        {player.yellow + player.red > 0 ? (
          <>
            {player.yellow > 0 ? <span title="Amarillas">{player.yellow}A</span> : null}
            {player.yellow > 0 && player.red > 0 ? " " : ""}
            {player.red > 0 ? (
              <span title="Roja" className="font-semibold text-loss">
                {player.red}R
              </span>
            ) : null}
          </>
        ) : (
          "—"
        )}
      </td>
    </tr>
  );
}

/** Alineación de un club: titulares y suplentes por dorsal. Los minutos son una estimación (min (est.)) y la nota es la de DeChalaca, de 0 a 20. */
export default function MatchLineups({ club, players }: { club: CompClub | null; players: CompPlayerLine[] }) {
  const starters = players.filter((player) => player.starter);
  const subs = players.filter((player) => !player.starter);
  return (
    <section aria-label={`Alineación de ${club?.name ?? "club"}`} className="min-w-0 overflow-hidden rounded-lg border border-line bg-surface">
      <h3 className="flex items-center gap-2 border-b border-line px-3 py-2 font-semibold">
        <Crest team={{ name: club?.name ?? "?", color: club?.color ?? "var(--draw)", crest: null }} size={22} />
        {club?.name ?? NO_DATA}
      </h3>
      {players.length === 0 ? (
        <p className="px-3 py-3 text-sm text-muted">{NO_DATA}: no hay alineación de este club.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-sm">
            <caption className="sr-only">Alineación de {club?.name}</caption>
            <thead>
              <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
                <th scope="col" className={`${TH} pl-3`} title="Dorsal">
                  #
                </th>
                <th scope="col" className="px-2 py-2 text-left font-medium">
                  Jugador
                </th>
                <th scope="col" className={`${TH} hidden sm:table-cell`} title="Minuto en que entró">
                  Entró
                </th>
                <th scope="col" className={`${TH} hidden sm:table-cell`} title="Minuto en que salió">
                  Salió
                </th>
                <th scope="col" className={TH} title="Minutos estimados: titular, hasta su salida o el 90; suplente, desde que entró">
                  min (est.)
                </th>
                <th scope="col" className={TH} title={RATING_SCALE}>
                  Nota
                </th>
                <th scope="col" className={TH} title="Goles (ag: autogoles)">
                  Goles
                </th>
                <th scope="col" className={`${TH} pr-3`} title="Tarjetas amarillas (A) y rojas (R)">
                  Tarj.
                </th>
              </tr>
            </thead>
            <tbody>
              <tr className="bg-wash text-xs font-medium uppercase tracking-wide text-muted">
                <th scope="rowgroup" colSpan={8} className="px-3 py-1 text-left font-medium">
                  Titulares
                </th>
              </tr>
              {starters.map((player) => (
                <Row key={player.player_key} player={player} />
              ))}
              {subs.length > 0 ? (
                <>
                  <tr className="bg-wash text-xs font-medium uppercase tracking-wide text-muted">
                    <th scope="rowgroup" colSpan={8} className="px-3 py-1 text-left font-medium">
                      Suplentes
                    </th>
                  </tr>
                  {subs.map((player) => (
                    <Row key={player.player_key} player={player} />
                  ))}
                </>
              ) : null}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
