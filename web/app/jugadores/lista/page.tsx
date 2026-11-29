import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import Pills from "@/components/Pills";
import PlayersTable from "@/components/PlayersTable";
import { getJson } from "@/lib/api";
import { MAX_COMPARED, playerCompareHref } from "@/lib/compare";
import { MAX_SHORTLIST, parsePlayerView, playerParams, type RawSearch } from "@/lib/players";
import { href } from "@/lib/query";
import { parseIds } from "@/lib/shortlist";
import type { PlayersData, SeasonInfo } from "@/lib/types";

export const metadata: Metadata = { title: "Lista corta" };

const BASE = "/jugadores/lista";

/** Los jugadores marcados con ★. La lista vive en el navegador y viaja en la URL (`?ids=`), así que se puede compartir. */
export default async function ListaPage({ searchParams }: { searchParams: RawSearch }) {
  const { seasons } = await getJson<{ seasons: SeasonInfo[] }>("/v1/seasons");
  const view = parsePlayerView(searchParams, seasons[0].season);
  if (!seasons.some((item) => item.season === view.season)) notFound();
  const ids = parseIds(Array.isArray(searchParams.ids) ? searchParams.ids[0] : searchParams.ids);
  const extra = { ids: ids.join(",") };

  const data =
    ids.length > 0
      ? await getJson<PlayersData>(
          `/v1/seasons/${view.season}/players?${new URLSearchParams({ ids: ids.join(","), min_minutes: "0", values: view.values, sort: view.sort, order: view.dir, limit: String(MAX_SHORTLIST) })}`,
        )
      : null;
  const missing = data ? ids.length - data.rows.length : 0;
  const pageHref = (params: Partial<typeof view>) => href(BASE, { ...extra, ...playerParams({ ...view, ...params }) });

  return (
    <div>
      <header className="mb-5">
        <h1 className="text-2xl font-bold tracking-tight">Lista corta · {view.season}</h1>
        <p className="mt-1 max-w-3xl text-sm text-muted">
          Los jugadores que marcaste con ★. La lista se guarda en este navegador; la dirección de esta página lleva los jugadores, así que puedes copiarla y compartirla.
        </p>
        <nav aria-label="Pantallas relacionadas" className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-sm">
          <Link href={`/jugadores?season=${view.season}`} className="text-muted underline hover:text-ink">
            Todos los jugadores de {view.season}
          </Link>
          <Link href={`/comparador/jugadores?season=${view.season}`} className="text-muted underline hover:text-ink">
            Comparador de jugadores
          </Link>
        </nav>
      </header>

      {data === null ? (
        <div className="rounded-lg border border-dashed border-line p-6 text-muted">
          <p>Todavía no marcaste a nadie.</p>
          <p className="mt-1 text-sm">
            Pulsa ☆ junto al nombre de un jugador, en{" "}
            <Link href={`/jugadores?season=${view.season}`} className="underline">
              la tabla de jugadores
            </Link>{" "}
            o en su ficha.
          </p>
        </div>
      ) : (
        <>
          <div className="mb-4 flex flex-wrap items-end gap-x-8 gap-y-3">
            <div>
              <p className="mb-1 text-xs uppercase tracking-wide text-muted">Temporada</p>
              <Pills label="Temporada" items={seasons.map((item) => ({ label: String(item.season), href: pageHref({ season: item.season }), active: item.season === view.season }))} />
            </div>
            <div>
              <p className="mb-1 text-xs uppercase tracking-wide text-muted">Valores</p>
              <Pills
                label="Valores"
                items={[
                  { label: "Totales de la temporada", href: pageHref({ values: "totales" }), active: view.values === "totales" },
                  { label: "Por 90 minutos", href: pageHref({ values: "por90" }), active: view.values === "por90" },
                ]}
              />
            </div>
          </div>
          {data.rows.length >= 2 ? (
            <p className="mb-3 text-sm">
              <Link href={playerCompareHref(data.rows.slice(0, MAX_COMPARED).map((row) => row.player_id), view.season)} className="rounded-md border border-line bg-surface px-3 py-1.5 hover:text-ink">
                Comparar {Math.min(data.rows.length, MAX_COMPARED)} jugadores
              </Link>
              <span className="ml-2 text-xs text-muted">Hay que elegir jugadores de la misma posición.</span>
            </p>
          ) : null}
          {data.rows.length > 0 ? <PlayersTable data={data} view={view} baseHref={BASE} extra={extra} /> : <p className="rounded-lg border border-dashed border-line p-6 text-muted">Ninguno de los jugadores marcados tiene estadísticas en {view.season}.</p>}
          {missing > 0 && data.rows.length > 0 ? (
            <p className="mt-3 text-sm text-muted">
              {missing === 1 ? "1 jugador marcado no tiene" : `${missing} jugadores marcados no tienen`} estadísticas en {view.season}; prueba con otra temporada.
            </p>
          ) : null}
          <p className="mt-3 max-w-4xl text-xs text-muted">Un guion es una estadística que la fuente no registró esa temporada, no un cero. Para ver el perfil por posición de cada uno, entra a su ficha.</p>
        </>
      )}
    </div>
  );
}
