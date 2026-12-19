import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import MethodNote from "@/components/MethodNote";
import AutoSubmit from "@/components/AutoSubmit";
import Breadcrumb from "@/components/Breadcrumb";
import FinalStage from "@/components/FinalStage";
import ScenarioMatches from "@/components/ScenarioMatches";
import ScenarioTeams from "@/components/ScenarioTeams";
import { getJson, getJsonSafe } from "@/lib/api";
import { FINAL_STAGE, FINAL_STAGE_LABEL, finalApiPath, finalHref, parseFinalPicks } from "@/lib/finalStage";
import { catalogHref } from "@/lib/matches";
import { first, type RawSearch } from "@/lib/players";
import { defaultStage, keepFinalStage, LAST_STAGE } from "@/lib/stage";
import { SIM_TOURNAMENTS, apiPath, clearScenario, parseSimView, roundLabel, simHref } from "@/lib/simulator";
import type { FinalStageData, SeasonInfo, SimulatorData } from "@/lib/types";

export const metadata: Metadata = { title: "Simulador del torneo" };

/** El torneo más reciente de una temporada entre los que el simulador admite. */
function latestTournament(info: SeasonInfo): string {
  return [...SIM_TOURNAMENTS].reverse().find((name) => info.tournaments.includes(name)) ?? SIM_TOURNAMENTS[0];
}

export default async function SimuladorPage({ searchParams }: { searchParams: RawSearch }) {
  const { seasons } = await getJson<{ seasons: SeasonInfo[] }>("/v1/seasons");
  let view = parseSimView(searchParams, seasons[0].season, latestTournament(seasons[0]));
  const info = seasons.find((item) => item.season === view.season);
  if (!info) notFound();
  const tournaments = SIM_TOURNAMENTS.filter((name) => info.tournaments.includes(name));
  const hasFinalStage = tournaments.length === SIM_TOURNAMENTS.length; // las llaves existen cuando la temporada tiene los dos torneos
  const requested = first(searchParams.torneo);
  let finals = hasFinalStage && defaultStage(requested, true) === "finals"; // sin torneo en la URL se abre la última etapa del año: las llaves
  if (!tournaments.includes(view.tournament)) view = { ...view, tournament: latestTournament(info), picks: {} };
  const last = info.rounds[view.tournament];
  if (last !== undefined && view.round !== null && view.round > last) view = { ...view, round: null }; // una fecha de otro torneo no vale en este
  const finalPicks = finals ? parseFinalPicks(searchParams) : {};
  let finalResult = finals ? await getJsonSafe<FinalStageData>(finalApiPath(view.season, finalPicks)) : null;
  if (finalResult && !finalResult.ok && finalResult.status === 404) {
    if (requested === FINAL_STAGE) notFound();
    finals = false; // la última etapa por omisión no existe en esta temporada: se abre el último torneo
    finalResult = null;
  } else if (finalResult && finalResult.ok && !keepFinalStage(requested, finalResult.data.status)) {
    finals = false; // con un torneo todavía en juego las llaves no están armadas: por omisión se abre ese torneo, no una página vacía
    finalResult = null;
  }
  const result = finals ? null : await getJsonSafe<SimulatorData>(apiPath(view));
  if (result && !result.ok && result.status === 404) notFound();

  return (
    <div>
      <Breadcrumb items={[{ label: "Liga 1", href: `/liga/${view.season}/${finals ? "Acumulada" : view.tournament}` }, { label: "Simulador" }]} />
      <header className="mb-5">
        <h1 className="text-2xl font-semibold tracking-tight">
          Simulador · {finals ? FINAL_STAGE_LABEL : view.tournament} {view.season}
        </h1>
        <p className="mt-1 max-w-3xl text-sm text-muted">
          {finals
            ? "Quién clasificó a las llaves de fin de año, sus partidos y la probabilidad de llegar a la final y ser campeón. Elige 1, X o 2, o escribe los goles de un partido, para ver qué cambia."
            : "Elige el resultado de los partidos que faltan (1 gana el local, X empate, 2 la visita); lo demás se simula con el Elo."}
        </p>
      </header>

      <form action="/simulador" method="get" className="space-y-6">
        <div className="flex flex-wrap items-end gap-x-5 gap-y-3 rounded-lg border border-line bg-surface p-4">
          <label className="text-sm">
            <span className="mb-1 block text-xs uppercase tracking-wide text-muted">Temporada</span>
            <select name="season" defaultValue={view.season} className="field">
              {seasons.map((item) => (
                <option key={item.season} value={item.season}>
                  {item.season}
                </option>
              ))}
            </select>
          </label>
          <label className="text-sm">
            <span className="mb-1 block text-xs uppercase tracking-wide text-muted">Torneo</span>
            <select name="torneo" defaultValue={requested === undefined || !(["Apertura", "Clausura", FINAL_STAGE] as string[]).includes(requested) ? LAST_STAGE : finals ? FINAL_STAGE : view.tournament} className="field">
              <option value={LAST_STAGE}>Última etapa</option>
              {tournaments.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
              {tournaments.length === SIM_TOURNAMENTS.length ? <option value={FINAL_STAGE}>{FINAL_STAGE_LABEL}</option> : null}
            </select>
          </label>
          {result && result.ok ? (
            <label className="text-sm">
              <span className="mb-1 block text-xs uppercase tracking-wide text-muted">Desde</span>
              <select name="fecha" defaultValue={result.data.round} key={`fecha-${result.data.season}-${result.data.tournament}-${result.data.round}`} className="field">
                {Array.from({ length: result.data.rounds.last + 1 }, (_, round) => (
                  <option key={round} value={round}>
                    {roundLabel(round)}
                  </option>
                ))}
              </select>
            </label>
          ) : null}
          {result && result.ok && result.data.remaining.some((item) => item.real) ? (
            <label className="flex items-center gap-2 pb-1.5 text-sm" key={`real-${view.real}`}>
              <input type="checkbox" name="real" value="1" defaultChecked={view.real} className="h-4 w-4 accent-[var(--accent)]" />
              Partir de los resultados reales
            </label>
          ) : null}
          <button type="submit" className="btn btn-primary">
            Simular
          </button>
          <Link href={finals ? finalHref(view.season) : simHref(clearScenario(view))} scroll={false} className="pb-1.5 text-sm text-muted underline hover:text-ink">
            Borrar el escenario
          </Link>
          <AutoSubmit action="/simulador" />
        </div>

        {finalResult ? (
          finalResult.ok ? (
            <FinalStage data={finalResult.data} />
          ) : (
            <p role="alert" className="rounded-lg border border-dashed border-loss p-5 text-sm">
              {finalResult.detail}{" "}
              <Link href={finalHref(view.season)} scroll={false} className="underline">
                Quitar los resultados elegidos
              </Link>
            </p>
          )
        ) : result && !result.ok ? (
          <p role="alert" className="rounded-lg border border-dashed border-loss p-5 text-sm">
            {result.detail}{" "}
            <Link href={simHref({ ...view, round: null, picks: {} })} scroll={false} className="underline">
              Volver a la fecha por omisión
            </Link>
          </p>
        ) : result ? (
          <Simulation data={result.data} view={view} />
        ) : null}
      </form>
    </div>
  );
}

function Simulation({ data, view }: { data: SimulatorData; view: ReturnType<typeof parseSimView> }) {
  const open = data.remaining.length;
  const nextRound = data.round + 1;
  return (
    <>
      <section aria-labelledby="resumen-titulo" className="space-y-2">
        <h2 id="resumen-titulo" className="text-lg font-semibold">
          {roundLabel(data.round)} del {data.tournament} {data.season}
        </h2>
        <p className="max-w-3xl text-sm">
          {data.complete ? (
            <>
              El torneo ya terminó: se simulan los <span className="num font-semibold">{open}</span> partidos que faltaban en esa fecha y la última columna es la tabla real.
            </>
          ) : (
            <>
              Faltan <span className="num font-semibold">{open}</span> partidos.
            </>
          )}{" "}
          {data.real && data.hypotheses === 0 ? (
            <>Con el resultado real de cada uno de esos partidos el torneo termina como terminó; las flechas comparan con simular todo con el Elo. Cambia un partido para ver qué habría pasado.</>
          ) : data.hypotheses > 0 ? (
            <>
              {data.real ? "Resultados reales con " : "Escenario con "}
              <span className="num font-semibold">{data.hypotheses}</span> {data.real ? (data.hypotheses === 1 ? "partido cambiado" : "partidos cambiados") : data.hypotheses === 1 ? "resultado elegido" : "resultados elegidos"}: las
              flechas muestran el cambio de la probabilidad de campeonar frente a simular todo con el Elo.
            </>
          ) : (
            <>Sin resultados elegidos: es la probabilidad del modelo.</>
          )}
        </p>
        {data.ignored.length > 0 ? (
          <p role="status" className="text-sm text-muted">
            {data.ignored.length === 1 ? "Se ignoró 1 resultado elegido" : `Se ignoraron ${data.ignored.length} resultados elegidos`} porque esos partidos ya estaban jugados en esta fecha.
          </p>
        ) : null}
      </section>

      <section aria-labelledby="equipos-titulo">
        <h2 id="equipos-titulo" className="sr-only">
          Probabilidades por equipo
        </h2>
        <ScenarioTeams data={data} />
      </section>

      <section aria-labelledby="partidos-titulo">
        <h2 id="partidos-titulo" className="mb-1 text-lg font-semibold">
          {data.complete ? "Partidos que faltaban" : "Partidos que faltan"}
        </h2>
        <p className="mb-4 text-sm text-muted">Elige 1, X o 2, o escribe los goles, para fijar el resultado de un partido; debajo, su probabilidad según el Elo.</p>
        {open === 0 ? (
          <p className="rounded-lg border border-dashed border-line p-5 text-muted">En esta fecha no queda ningún partido por jugar: elige una fecha anterior para simular.</p>
        ) : (
          <ScenarioMatches fixtures={data.remaining} real={data.real} />
        )}
      </section>

      <MethodNote>
        <p>
          Elo con altitud (K {data.model.k}, ventaja de local {data.model.home} y {data.model.altitude} puntos por cada 1.000 m que el estadio supera a la sede habitual del visitante), incertidumbre de rating σ = {data.model.sigma} y{" "}
          {data.model.n_sim.toLocaleString("es-PE")} simulaciones del resto del torneo. Es una estimación, no una predicción: no ve lesiones, plantillas ni suspensiones. Desempata la diferencia de gol; un resultado elegido vale como
          un gol de diferencia (1–0, 0–0 o 0–1).
        </p>
        <p>
          Con los mismos datos, la misma fecha y los mismos resultados elegidos el cálculo da siempre lo mismo, así que puedes compartir el enlace.{" "}
          <Link href={catalogHref({ season: data.season, torneo: data.tournament, fecha: nextRound <= data.rounds.last ? nextRound : undefined })} className="underline hover:text-ink">
            Ver los partidos de la fecha {nextRound <= data.rounds.last ? nextRound : data.rounds.last}
          </Link>{" "}
          ·{" "}
          <Link href={`/liga/${data.season}/${data.tournament}`} className="underline hover:text-ink">
            Tabla del {data.tournament}
          </Link>
        </p>
      </MethodNote>
    </>
  );
}
