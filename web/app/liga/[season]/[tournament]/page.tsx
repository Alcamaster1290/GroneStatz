import type { Metadata } from "next";
import { notFound } from "next/navigation";
import ChampionStage from "@/components/ChampionStage";
import MethodNote from "@/components/MethodNote";
import LeagueTable, { leagueParams, type LeagueView } from "@/components/LeagueTable";
import MovementLegend from "@/components/MovementLegend";
import MovementsBlock from "@/components/MovementsBlock";
import Pills from "@/components/Pills";
import PointsRace from "@/components/PointsRace";
import PreviewSeason from "@/components/PreviewSeason";
import QuickLinks from "@/components/QuickLinks";
import TitleOdds from "@/components/TitleOdds";
import { getJson, getJsonSafe } from "@/lib/api";
import { getOptional } from "@/lib/competitions";
import { canonicalName } from "@/lib/format";
import { ALTITUDES, ALTITUDE_HINT, parseAltitude } from "@/lib/altitude";
import { catalogHref } from "@/lib/matches";
import { badgesByClub } from "@/lib/movements";
import { getMovements } from "@/lib/movementsApi";
import { leadersLiga1 } from "@/lib/leaders";
import { podiumLiga1 } from "@/lib/podium";
import { PREVIEW_SEASON, previewFor, seasonTabs } from "@/lib/previewSeason";
import { href } from "@/lib/query";
import { simHref } from "@/lib/simulator";
import type { FinalStageData, LeagueCondition, LeagueTableData, LeagueValues, PlayerLeaders, PointsRaceData, SeasonInfo, Standings, TitleOddsData } from "@/lib/types";

const TOURNAMENTS = ["Apertura", "Clausura", "Acumulada"];
const CONDITIONS: [LeagueCondition, string][] = [["general", "General"], ["local", "Local"], ["visita", "Visitante"]];
const VALUES: [LeagueValues, string][] = [["promedio", "Promedio por partido"], ["total", "Totales acumulados"]];
const SORTS = ["pts", "pj", "eff", "gf", "gc", "dg", "xg", "xga", "possession", "shots", "shots_against", "shots_on_target", "corners", "saves", "fouls", "yellow", "red"];

type Props = {
  params: { season: string; tournament: string };
  searchParams: { fecha?: string; cond?: string; altura?: string; valores?: string; orden?: string; dir?: string };
};

export function generateMetadata({ params }: Props): Metadata {
  return { title: `Liga 1 ${params.season} · ${canonicalName(decodeURIComponent(params.tournament), TOURNAMENTS) ?? params.tournament}` };
}

/** Las temporadas de Liga 1 que la API ya lista; sin respuesta, ninguna (la vista previa de 2027 no depende de la API). */
async function listedSeasons(): Promise<SeasonInfo[]> {
  const listed = await getOptional<{ seasons: SeasonInfo[] }>("/v1/seasons");
  return listed?.seasons ?? [];
}

/** El torneo con el que abre una temporada: el que se mira si lo tiene; si no, el Clausura (o el primero). */
function tournamentFor(item: SeasonInfo, wanted: string): string {
  return item.tournaments.includes(wanted) ? wanted : item.tournaments.includes("Clausura") ? "Clausura" : item.tournaments[0];
}

export default async function LigaPage({ params, searchParams }: Props) {
  const season = Number(params.season);
  const tournament = canonicalName(decodeURIComponent(params.tournament), TOURNAMENTS); // «acumulada» en minúsculas también es la acumulada
  if (!Number.isInteger(season) || tournament === null) notFound();
  // 2027 todavía no empieza: sin tabla ni partidos, pero con quién llega y quién sale y las reglas nuevas, hasta que la API lo liste
  const listed = season === PREVIEW_SEASON ? await listedSeasons() : [];
  const preview = season === PREVIEW_SEASON ? previewFor("liga-1", season, listed.map((item) => item.season)) : null;
  if (preview) {
    const tabs = seasonTabs("liga-1", listed.map((item) => item.season)).map((tab) => {
      const item = listed.find((entry) => entry.season === tab.season);
      return { label: String(tab.season), href: `/liga/${tab.season}/${tab.preview || !item ? "Acumulada" : tournamentFor(item, tournament)}`, active: tab.preview };
    });
    return <PreviewSeason preview={preview} tabs={tabs} />;
  }
  const asked = Number(searchParams.fecha);
  const round = searchParams.fecha !== undefined && Number.isInteger(asked) && asked >= 0 ? asked : undefined; // una fecha mal escrita se ignora: se muestra la tabla vigente
  const view: LeagueView = {
    fecha: round,
    cond: CONDITIONS.some(([key]) => key === searchParams.cond) ? (searchParams.cond as string) : "general",
    altura: parseAltitude(searchParams.altura),
    valores: VALUES.some(([key]) => key === searchParams.valores) ? (searchParams.valores as string) : "promedio",
    orden: SORTS.includes(searchParams.orden ?? "") ? (searchParams.orden as string) : "pts",
    dir: searchParams.dir === "asc" ? "asc" : "desc",
  };

  const showPodium = tournament === "Acumulada" && round === undefined; // el campeón es el de la temporada: va con la tabla acumulada, no con la del Apertura o el Clausura ni con la de una fecha anterior
  const tableQuery = `tournament=${tournament}${round !== undefined ? `&round=${round}` : ""}&condition=${view.cond}${view.altura === "todas" ? "" : `&altitude=${view.altura}`}&values=${view.valores}&sort=${view.orden}&order=${view.dir}`;
  const [standings, table, perMatchTable, { seasons }, pointsRace, odds, movements, finalStage, playerLeaders] = await Promise.all([
    getJson<Standings>(`/v1/seasons/${season}/standings?tournament=${tournament}${round !== undefined ? `&round=${round}` : ""}`),
    getJson<LeagueTableData>(`/v1/seasons/${season}/league-table?${tableQuery}`),
    // con totales, el verde y el rojo se deciden con el promedio por partido de la misma vista
    view.valores === "promedio" ? Promise.resolve(null) : getJson<LeagueTableData>(`/v1/seasons/${season}/league-table?${tableQuery.replace(/values=[a-z]+/, "values=promedio")}`),
    getJson<{ seasons: SeasonInfo[] }>("/v1/seasons"),
    getJson<PointsRaceData>(`/v1/seasons/${season}/points-race?tournament=${tournament}`),
    getJsonSafe<TitleOddsData>(`/v1/seasons/${season}/title-odds`),
    getMovements("liga-1", season), // sin movimientos o con la API caída, la página sigue igual
    showPodium ? getOptional<FinalStageData>(`/v1/seasons/${season}/final-stage?n=500`) : Promise.resolve(null), // solo para el podio: con la temporada cerrada el resultado es un hecho, así que basta la simulación mínima
    showPodium ? getOptional<PlayerLeaders>(`/v1/seasons/${season}/player-leaders?limit=5`) : Promise.resolve(null), // solo para el podio: los 5 goleadores y los 5 asistentes de la temporada
  ]);
  const info = seasons.find((item) => item.season === season);
  const badges = badgesByClub(movements); // el movimiento más grave de cada club, junto a su nombre en la tabla
  const podium = showPodium ? podiumLiga1(finalStage) : null; // el campeón de la temporada terminada
  const leaders = podium ? leadersLiga1(playerLeaders) : null;
  const leader = standings.rows[0];
  const defaultTournament = (item: SeasonInfo) => tournamentFor(item, tournament);
  const rounds = tournament === "Acumulada" ? 0 : standings.rounds;
  const base = `/liga/${season}/${tournament}`;
  const keep = { ...view, fecha: undefined }; // al cambiar de temporada o de torneo se conservan la condición, los valores y el orden

  return (
    <div>
      <header className="mb-5">
        <h1 className="text-2xl font-semibold tracking-tight">
          Liga 1 · {tournament === "Acumulada" ? "Tabla acumulada" : tournament} {season}
        </h1>
        {tournament === "Acumulada" ? null : <p className="mt-1 text-sm text-muted">{`Tabla tras la fecha ${standings.round_number} de ${rounds}`}</p>}
        <QuickLinks
          label="Más sobre la temporada"
          className="mt-3"
          items={[
            {
              label: tournament !== "Acumulada" && round !== undefined ? `Partidos de la fecha ${round}` : "Todos los partidos",
              title: tournament !== "Acumulada" && round !== undefined ? undefined : `Todos los partidos${tournament === "Acumulada" ? "" : ` del ${tournament}`}`,
              href: catalogHref({ season, torneo: tournament === "Acumulada" ? undefined : tournament, fecha: tournament === "Acumulada" || round === undefined ? undefined : round }),
              icon: "partidos",
            },
            { label: `Jugadores de ${season}`, href: `/jugadores?season=${season}`, icon: "jugadores" },
            { label: "Partidos en altura", href: href("/altura", { season, torneo: tournament === "Acumulada" ? undefined : tournament }), icon: "altura" },
            {
              label: tournament === "Acumulada" ? "Simulador del torneo" : `Simular el ${tournament}`,
              title: tournament === "Acumulada" ? undefined : `Simular lo que queda del ${tournament}`,
              href: simHref({ season, tournament: tournament === "Acumulada" ? "Clausura" : tournament, round: tournament === "Acumulada" || round === undefined || !Number.isInteger(round) ? null : round, real: false, picks: {} }),
              icon: "simulador",
            },
            {
              label: "Comparar a los dos primeros",
              href: `/comparador/clubes?season=${season}&a=${leader.team_id}&b=${standings.rows[1]?.team_id ?? ""}${tournament === "Acumulada" ? "" : `&torneo=${tournament}`}`,
              icon: "comparar",
            },
          ]}
        />
      </header>

      {podium ? <ChampionStage podium={podium} leaders={leaders} /> : null}

      <MovementsBlock data={movements} season={season} />

      <div className="mb-6 flex flex-wrap gap-x-8 gap-y-4" aria-label="Filtros de la tabla">
          <div>
            <p className="mb-1 text-xs uppercase tracking-wide text-muted">Temporada</p>
            <Pills
              label="Temporada"
              items={seasonTabs("liga-1", seasons.map((item) => item.season)).map((tab) => {
                const item = seasons.find((entry) => entry.season === tab.season);
                return tab.preview || !item
                  ? { label: String(tab.season), href: `/liga/${tab.season}/Acumulada`, active: false }
                  : { label: String(item.season), href: href(`/liga/${item.season}/${defaultTournament(item)}`, leagueParams(keep)), active: item.season === season };
              })}
            />
          </div>
          {info ? (
            <div>
              <p className="mb-1 text-xs uppercase tracking-wide text-muted">Torneo</p>
              <Pills label="Torneo" items={info.tournaments.map((name) => ({ label: name, href: href(`/liga/${season}/${name}`, leagueParams(keep)), active: name === tournament }))} />
            </div>
          ) : null}
          {rounds > 0 ? (
            <div className="w-full">
              <p className="mb-1 text-xs uppercase tracking-wide text-muted">Tabla tras la fecha</p>
              <Pills
                label="Fecha"
                items={Array.from({ length: rounds }, (_, index) => index + 1).map((value) => ({
                  label: `F${value}`,
                  href: href(base, leagueParams({ ...view, fecha: value === rounds ? undefined : value })),
                  active: value === standings.round_number,
                }))}
              />
            </div>
          ) : null}
          <div>
            <p className="mb-1 text-xs uppercase tracking-wide text-muted">Condición</p>
            <Pills label="Condición" items={CONDITIONS.map(([key, label]) => ({ label, href: href(base, leagueParams({ ...view, cond: key })), active: key === view.cond }))} />
          </div>
          <div>
            <p className="mb-1 text-xs uppercase tracking-wide text-muted" title={ALTITUDE_HINT}>
              Altura de la sede
            </p>
            <Pills label="Altura de la sede" items={ALTITUDES.map(([key, label]) => ({ label, href: href(base, leagueParams({ ...view, altura: key })), active: key === view.altura }))} />
          </div>
          <div>
            <p className="mb-1 text-xs uppercase tracking-wide text-muted">Valores</p>
            <Pills label="Valores" items={VALUES.map(([key, label]) => ({ label, href: href(base, leagueParams({ ...view, valores: key })), active: key === view.valores }))} />
          </div>
      </div>

      <LeagueTable table={table} baseHref={base} view={view} perMatch={perMatchTable?.rows} badges={badges} />
      {Object.keys(badges).length > 0 ? <MovementLegend className="mt-2" /> : null}
      {new Set(table.rows.map((row) => row.pj)).size > 1 ? <p className="mt-2 text-xs text-muted">Los colores comparan por partido jugado.</p> : null}
      {table.note ? <p className="mt-1 text-xs text-muted">{table.note}</p> : null}
      <MethodNote>
        <p>Estadísticas de equipo de la fuente de datos; el xG es de nuestro modelo. Los promedios usan solo los partidos que traen estadísticas (pasa el mouse por una cifra para ver cuántos).</p>
        <p>La columna # es siempre la posición por puntos. Un partido aplazado cuenta en la fecha a la que pertenece.</p>
      </MethodNote>

      <section aria-label="Gráficos del torneo" className="mt-10 grid grid-cols-1 items-start gap-6 lg:grid-cols-2">
        {/* la clave solo cambia con la temporada y el torneo: ordenar la tabla o cambiar un filtro no reinicia la animación ni la pestaña elegida */}
        <PointsRace key={`race-${season}-${tournament}`} data={pointsRace} season={season} />
        {odds.ok ? <TitleOdds key={`odds-${season}-${tournament}`} data={odds.data} viewed={tournament} viewedRound={tournament === "Acumulada" ? undefined : standings.round_number} /> : null}
      </section>
    </div>
  );
}
