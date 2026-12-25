import type { Metadata } from "next";
import Link from "next/link";
import Breadcrumb from "@/components/Breadcrumb";
import LinesMethod from "@/components/LinesMethod";
import LinesRanking from "@/components/LinesRanking";
import Pills from "@/components/Pills";
import PlayerTables from "@/components/PlayerTables";
import { getJson } from "@/lib/api";
import { comboRows, DEFAULT_MINIMUM, emptyText, LINE_KEYS, LINE_LABEL, LINE_TITLE, linesParams, parseLinesView, type RawSearch, lineNotice, scopeLabel } from "@/lib/lines";
import type { LinesData } from "@/lib/linesTypes";
import { STATS_LABEL } from "@/lib/nav";
import { hasPlayerTables, PLAYER_TABLES_ANCHOR, playerTablesSeason, playerTablesSubtitle } from "@/lib/playerTables";
import { getPlayerTables } from "@/lib/playerTablesApi";
import { href } from "@/lib/query";
import type { SeasonInfo } from "@/lib/types";

export const metadata: Metadata = { title: STATS_LABEL };

const BASE = "/estadisticas";
const LIMIT = 20;
/** Pastillas de al menos 44 px de alto sin tocar el componente compartido. */
const TALL_PILLS = "[&_a]:inline-flex [&_a]:min-h-[44px] [&_a]:items-center";

/** Estadísticas de Torneo de Liga 1: las líneas (duplas de centrales, duplas y tríos de medios, duplas de delanteros) ordenadas por su puntaje encogido hacia el promedio. */
export default async function EstadisticasPage({ searchParams }: { searchParams: RawSearch }) {
  const { seasons: seasonInfo } = await getJson<{ seasons: SeasonInfo[] }>("/v1/seasons");
  const seasons = seasonInfo.map((item) => item.season);
  const view = parseLinesView(searchParams, seasons);
  // `?min=` solo llega de un enlace antiguo de /lineas: se respeta (sube el mínimo) y se dice en el subtítulo
  const tablesSeason = playerTablesSeason(view.season, seasons); // en la carrera, las tablas de jugadores son las de la temporada más reciente
  const [data, playerTables] = await Promise.all([
    getJson<LinesData>(`/v1/lines?line=${view.line}&season=${view.season}&limit=${LIMIT}${view.min ? `&min_matches=${view.min}` : ""}`),
    getPlayerTables("liga-1", tablesSeason), // con una API anterior (sin la ruta) o caída, la sección «Jugadores» no aparece y la página sigue igual
  ]);

  const rows = comboRows(data.rows, view.line);
  const scope = scopeLabel(view.season, seasons);
  const warning = lineNotice(data); // solo en una línea sin señal
  const minimum = Math.max(data.minimums?.[view.line] ?? DEFAULT_MINIMUM[view.line], view.min ?? 0);

  return (
    <div>
      <Breadcrumb items={[{ label: "Liga 1", href: seasons.length ? `/liga/${seasons[0]}/Acumulada` : "/" }, { label: STATS_LABEL }]} />
      <header className="mb-5">
        <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">{STATS_LABEL}</h1>
        <p className="mt-1 text-sm text-muted">
          {LINE_TITLE[view.line]} · {scope} · ordenadas por puntaje · mínimo {minimum} partidos juntos como titulares
        </p>
        {hasPlayerTables(playerTables) ? (
          <p className="mt-1 text-sm">
            <a href={`#${PLAYER_TABLES_ANCHOR}`} className="inline-flex min-h-[44px] items-center underline">
              Ir a las tablas de jugadores
            </a>
          </p>
        ) : null}
      </header>

      <div className="mb-6 space-y-3">
        <div>
          <p className="mb-1 text-xs uppercase tracking-wide text-muted">Línea</p>
          <div className={TALL_PILLS}>
            <Pills label="Línea" items={LINE_KEYS.map((line) => ({ label: LINE_LABEL[line], href: href(BASE, linesParams({ ...view, line })), active: line === view.line }))} />
          </div>
        </div>
        <div>
          <p className="mb-1 text-xs uppercase tracking-wide text-muted">Alcance</p>
          <div className={TALL_PILLS}>
            <Pills
              label="Alcance"
              items={[0, ...seasons].map((season) => ({ label: scopeLabel(season, seasons), href: href(BASE, linesParams({ ...view, season })), active: season === view.season }))}
            />
          </div>
        </div>
      </div>

      <h2 className="mb-2 text-lg font-semibold">{LINE_TITLE[view.line]}</h2>
      {warning ? <p data-line-notice="" className="mb-3 max-w-prose rounded-md border border-line bg-wash px-3 py-2 text-sm text-muted">{warning}</p> : null}
      {rows.length > 0 ? (
        <LinesRanking rows={rows} season={view.season} line={view.line} weights={data.weights} />
      ) : (
        <div className="rounded-lg border border-dashed border-line p-6 text-muted">
          <p>{emptyText(minimum, scope, view.line)}</p>
          {view.season !== 0 ? (
            <p className="mt-2">
              <Link href={href(BASE, linesParams({ ...view, season: 0 }))} scroll={false} className="inline-flex min-h-[44px] items-center underline">
                Ver la carrera {scopeLabel(0, seasons).replace("Carrera ", "")}
              </Link>
            </p>
          ) : null}
        </div>
      )}

      <LinesMethod note={data.note} weights={data.weights} model={data.model} metric={data.metric} />

      <PlayerTables data={playerTables} subtitle={playerTablesSubtitle(view.season, tablesSeason)} />
    </div>
  );
}
