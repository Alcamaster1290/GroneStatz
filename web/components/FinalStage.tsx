import Link from "next/link";
import MethodNote from "@/components/MethodNote";
import Crest from "@/components/Crest";
import { aggregateGoals, aggregateSoFar, beforeLegText, beforeTieText, championBeforeVisible, ignoredText, legGoals, legPick, oddsText, purposeLabel, reasonText, stateText } from "@/lib/finalStage";
import { formatDate, formatKickoff, pct, slug } from "@/lib/format";
import ScoreInputs from "@/components/ScoreInputs";
import { PICKS, PICK_LABEL, type Outcome } from "@/lib/simulator";
import type { FinalLeg, FinalStageData, FinalTie, FinalTeam, Team } from "@/lib/types";

const teamLink = (team: Team, season: number) => `/equipos/${slug(team.team_id, team.name)}?season=${season}`;

/** Una opción del selector: un radio (que funciona sin JavaScript en un formulario GET) con aspecto de botón; es el mismo del simulador de los torneos. */
function Option({ name, value, checked, label, title }: { name: string; value: string; checked: boolean; label: string; title: string }) {
  return (
    <label title={title} className="cursor-pointer">
      <input type="radio" name={name} value={value} defaultChecked={checked} className="peer sr-only" />
      <span
        aria-hidden="true"
        className="block min-w-[2.25rem] rounded-md border border-line bg-surface px-2 py-1 text-center text-xs font-semibold text-muted transition-colors hover:text-ink peer-checked:border-accent peer-checked:bg-accent peer-checked:text-white peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent"
      >
        {label}
      </span>
      <span className="sr-only">{title}</span>
    </label>
  );
}

function TeamName({ team, fallback, align }: { team: Team | null; fallback: string | null; align: "right" | "left" }) {
  return (
    <span className={`flex min-w-0 items-center gap-1.5 ${align === "right" ? "justify-end text-right" : ""}`}>
      {align === "left" && team ? <Crest team={team} size={18} /> : null}
      <span className={`break-words ${team ? "" : "text-muted"}`}>{team?.name ?? fallback ?? "Por definir"}</span>
      {align === "right" && team ? <Crest team={team} size={18} /> : null}
    </span>
  );
}

function Leg({ tie, leg, season }: { tie: FinalTie; leg: FinalLeg; season: number }) {
  const pick = legPick(leg);
  const name = `k_${tie.id}_${leg.number}`;
  const played = leg.score !== null && leg.source === "real";
  const baseLabel = played ? "Real" : "Elo";
  const baseTitle = played ? `Resultado real (${leg.score!.home}–${leg.score!.away})` : "Simular con el Elo";
  const title = `${leg.number === 1 ? "Ida" : "Vuelta"}`;
  const odds = oddsText(leg);
  const before = played ? beforeLegText(leg) : null;
  return (
    <li className={`rounded-lg border px-3 py-2 ${pick || legGoals(leg) ? "border-accent bg-accent/5" : "border-line bg-surface"}`}>
      <p className="mb-1 flex flex-wrap items-baseline justify-between gap-x-3 text-xs text-muted">
        <span className="font-semibold uppercase tracking-wide">{title}</span>
        <span className="num">
          {leg.date ? formatDate(leg.date) : (formatKickoff(leg.kickoff, leg.kickoff_time_confirmed ?? true) ?? "fecha por definir")}
          {leg.kickoff_status === "inprogress" && !leg.date ? " · en juego" : ""}
          {leg.status === "postponed" || (!leg.date && leg.kickoff_status === "postponed") ? " · aplazado" : ""}
          {leg.source === "hipotesis" ? " · resultado elegido" : ""}
        </span>
      </p>
      <fieldset>
        <legend className="sr-only">
          {title} de la llave {tie.stage}: {leg.home?.name ?? "local por definir"} contra {leg.away?.name ?? "visita por definir"}
        </legend>
        <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-2 text-sm">
          <TeamName team={leg.home} fallback={null} align="right" />
          <span className="num min-w-[3.5rem] text-center text-base font-semibold">{leg.score ? `${leg.score.home}–${leg.score.away}` : "vs"}</span>
          <TeamName team={leg.away} fallback={null} align="left" />
        </div>
        {played && leg.match_id !== null ? (
          <p className="mt-0.5 text-center text-xs">
            <Link href={`/partidos/${leg.match_id}?season=${season}`} className="text-muted underline hover:text-ink">
              Ver el partido
            </Link>
          </p>
        ) : null}
        {leg.pens ? (
          <p className="num mt-0.5 text-center text-xs text-muted">
            Penales {leg.pens.home}–{leg.pens.away}
          </p>
        ) : null}
        {leg.pickable ? (
          <div className="mt-2 flex flex-wrap items-center justify-center gap-1" role="presentation">
            <Option name={name} value="" checked={pick === null && legGoals(leg) === null} label={baseLabel} title={baseTitle} />
            {PICKS.map((choice: Outcome) => (
              <Option key={choice} name={name} value={choice} checked={pick === choice} label={PICK_LABEL[choice].short} title={PICK_LABEL[choice].long} />
            ))}
            <span className="ml-2">
              <ScoreInputs name={name} home={leg.home?.name ?? "Local"} away={leg.away?.name ?? "Visita"} goals={legGoals(leg)} />
            </span>
          </div>
        ) : played ? (
          <p className="mt-1 text-center text-xs text-muted" title={baseTitle}>
            Real · lo jugado no se puede cambiar
          </p>
        ) : (
          <p className="mt-1 text-center text-xs text-muted">Los equipos se conocen cuando termine la llave anterior.</p>
        )}
        {odds ? (
          <p className="num mt-1 text-center text-xs text-muted" title={played ? "Lo que daba el Elo antes de jugarse el partido" : undefined}>
            {odds}
          </p>
        ) : null}
        {before ? <p className="num mt-0.5 text-center text-xs text-muted">{before}</p> : null}
      </fieldset>
    </li>
  );
}

function Tie({ tie, season }: { tie: FinalTie; season: number }) {
  const total = aggregateGoals(tie);
  const sofar = aggregateSoFar(tie);
  const decided = tie.winner !== null;
  const before = beforeTieText(tie);
  return (
    <article className="rounded-lg border border-line bg-surface p-4" aria-label={`${tie.stage} ${purposeLabel(tie)}`}>
      <header className="mb-3">
        <h3 className="text-base font-semibold">
          {tie.stage} <span className="text-sm font-normal text-muted">{purposeLabel(tie)}</span>
        </h3>
        <div className="mt-2 grid grid-cols-[1fr_auto_1fr] items-center gap-2 text-sm font-medium">
          <TeamName team={tie.a} fallback={tie.a_from} align="right" />
          <span className="num min-w-[3.5rem] text-center text-xs text-muted">
            {sofar ? (
              <>
                <span className="block text-base font-semibold text-ink">
                  {sofar.a}–{sofar.b}
                </span>
                {total ? "global" : "tras la ida"}
              </>
            ) : (
              "global"
            )}
          </span>
          <TeamName team={tie.b} fallback={tie.b_from} align="left" />
        </div>
        {decided ? (
          <p className="mt-2 text-center text-sm">
            Pasa{" "}
            <Link href={teamLink(tie.winner!, season)} className="font-semibold hover:underline">
              {tie.winner!.name}
            </Link>{" "}
            <span className="text-muted">por {reasonText(tie)}</span>
          </p>
        ) : tie.advance.length > 0 ? (
          <p className="num mt-2 text-center text-xs text-muted">
            Probabilidad de pasar: {tie.advance.map((item) => `${item.team?.name ?? "—"} ${pct(item.p, 0)}`).join(" · ")}
          </p>
        ) : null}
        {before ? (
          <p className="num mt-1 text-center text-xs text-muted" title="Probabilidad previa de pasar, antes de la ida">
            {before}
          </p>
        ) : null}
      </header>
      <ol className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        {tie.legs.map((leg) => (
          <Leg key={leg.number} tie={tie} leg={leg} season={season} />
        ))}
      </ol>
    </article>
  );
}

function Bar({ value, label }: { value: number; label: string }) {
  return (
    <div className="flex items-center gap-2">
      <span role="img" aria-label={`${label} ${pct(value)}`} className="block h-2 w-24 shrink-0 overflow-hidden rounded-full bg-line">
        <span className="block h-full rounded-full" style={{ width: `${Math.max(value * 100, value > 0 ? 2 : 0)}%`, background: "var(--accent)" }} />
      </span>
      <span className="num w-16 shrink-0 whitespace-nowrap text-right">{pct(value)}</span>
    </div>
  );
}

function Probabilities({ teams, season, decided, champion, showBefore }: { teams: FinalTeam[]; season: number; decided: boolean; champion: Team | null; showBefore: boolean }) {
  const titleOpen = teams.some((row) => row.p_final > 0);
  return (
    <div className="overflow-x-auto rounded-lg border border-line bg-surface">
      <table className="w-full min-w-[560px] border-collapse text-sm">
        <caption className="sr-only">{decided ? "Resultado final" : "Probabilidad de cada equipo"}</caption>
        <thead>
          <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-muted">
            <th scope="col" className="px-3 py-2">
              Equipo
            </th>
            <th scope="col" className="px-2 py-2">
              Cómo llegó
            </th>
            {titleOpen ? (
              <th scope="col" className="px-2 py-2">
                A la final
              </th>
            ) : null}
            <th scope="col" className="px-2 py-2">
              Campeón
            </th>
            {showBefore ? (
              <th scope="col" className="px-2 py-2" title="Probabilidad previa, antes del primer partido de las llaves">
                Campeón antes de la fase final
              </th>
            ) : null}
            <th scope="col" className="px-2 py-2">
              Subcampeón
            </th>
          </tr>
        </thead>
        <tbody>
          {teams.map((row) => (
            <tr key={row.team?.team_id} className={`border-b border-line last:border-0 ${champion && row.team?.team_id === champion.team_id ? "bg-accent/10" : ""}`}>
              <td className="px-3 py-2">
                {row.team ? (
                  <Link href={teamLink(row.team, season)} className="flex items-center gap-2 hover:underline">
                    <Crest team={row.team} size={22} />
                    <span className="truncate font-medium">{row.team.name}</span>
                  </Link>
                ) : (
                  "—"
                )}
              </td>
              <td className="px-2 py-2 text-xs text-muted">
                {row.reason}
                {row.rank !== null && !row.reason.includes("acumulada") ? `, ${row.rank}.º de la acumulada` : ""}
                {row.points !== null ? <span className="num"> · {row.points} pts</span> : null}
              </td>
              {titleOpen ? (
                <td className="px-2 py-2">
                  <Bar value={row.p_final} label="Llega a la final" />
                </td>
              ) : null}
              <td className="px-2 py-2">
                <Bar value={row.p_champion} label="Campeón" />
              </td>
              {showBefore ? (
                <td className="px-2 py-2">
                  <Bar value={row.p_champion_before ?? 0} label="Campeón, probabilidad antes de la fase final" />
                </td>
              ) : null}
              <td className="px-2 py-2">
                <Bar value={row.p_runner_up} label="Subcampeón" />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Texto de cómo se juega la fase final ese año, con las reglas que tuvo. */
function rulesText(data: FinalStageData): string {
  const { winner_top: top, runner_up_playoff: parallel } = data.rules;
  const parts = [
    `El campeón es quien gana el Apertura y el Clausura; si son equipos distintos, lo deciden llaves a ida y vuelta entre los ganadores de cada torneo (solo si terminaron entre los ${top} primeros de la acumulada) y los dos mejores de la acumulada.`,
    "Un ganador de torneo que además es uno de los dos mejores de la acumulada pasa directo a la final. Cada llave la gana quien suma más goles en los dos partidos y, si sigue igual, los penales.",
  ];
  if (parallel) parts.push("Si un mismo equipo gana los dos torneos, igual se juega una llave por el subcampeonato y los cupos a la Libertadores: tercero contra cuarto de la acumulada y el ganador contra el segundo.");
  return parts.join(" ");
}

export default function FinalStage({ data }: { data: FinalStageData }) {
  const decided = data.state === "complete";
  const champion = data.champion ?? null;
  const picked = data.picks ?? 0;
  const ignored = ignoredText(data.ignored ?? [], data.ties);
  return (
    <>
      <section aria-labelledby="llaves-resumen" className="space-y-2">
        <h2 id="llaves-resumen" className="text-lg font-semibold">
          Llaves finales {data.season}
        </h2>
        <p className="max-w-3xl text-sm">{stateText(data)}</p>
        {data.status === "ok" && champion ? (
          <p className="flex items-center gap-2 text-base font-semibold">
            <Crest team={champion} size={26} />
            Campeón nacional {data.season}: {champion.name}
          </p>
        ) : null}
        {picked > 0 ? (
          <p role="status" className="text-sm text-muted">
            {picked === 1 ? "1 resultado elegido" : `${picked} resultados elegidos`}.
          </p>
        ) : null}
        {ignored ? (
          <p role="status" className="text-sm text-muted">
            {ignored}
          </p>
        ) : null}
        {data.status === "pending" ? (
          <p className="text-sm text-muted">
            Apertura {data.finished.Apertura ? "terminado" : "en juego"} · Clausura {data.finished.Clausura ? "terminado" : "en juego"}.
          </p>
        ) : null}
      </section>

      {data.status === "ok" && data.teams.length > 0 ? (
        <section aria-labelledby="llaves-equipos" className="space-y-2">
          <h2 id="llaves-equipos" className="text-lg font-semibold">
            {data.outcome === "same_winner" ? "Campeón y subcampeón" : "Quién clasificó"}
          </h2>
          <Probabilities teams={data.teams} season={data.season} decided={decided} champion={champion} showBefore={championBeforeVisible(data)} />
        </section>
      ) : null}

      {data.ties.length > 0 ? (
        <section aria-labelledby="llaves-cruces">
          <h2 id="llaves-cruces" className="mb-1 text-lg font-semibold">
            Las llaves
          </h2>
          <p className="mb-4 text-sm text-muted">El mejor ubicado en la acumulada juega la vuelta en casa. Elige 1, X o 2, o escribe los goles, para fijar un resultado.</p>
          <div className="space-y-4">
            {data.ties.map((tie) => (
              <Tie key={tie.id} tie={tie} season={data.season} />
            ))}
          </div>
        </section>
      ) : null}

      <MethodNote title="Cómo se define el campeonato">
        <p>{rulesText(data)}</p>
        {data.rules.note ? <p>Nota sobre las bases de {data.season}: {data.rules.note}.</p> : null}
        {data.model ? (
          <p>
            Lo que falta se simula con el Elo con altitud de los torneos (K {data.model.k}, ventaja de local {data.model.home}, σ = {data.model.sigma}) y {data.model.n_sim.toLocaleString("es-PE")} simulaciones; un resultado elegido vale como un gol de diferencia. Es una
            estimación: no ve lesiones ni suspensiones. En lo ya jugado se conserva la predicción previa: el «Elo previo» de cada partido y las probabilidades «antes» se calculan con los
            ratings del final del Clausura y solo con los partidos anteriores, sin ver el resultado.
          </p>
        ) : null}
      </MethodNote>
    </>
  );
}
