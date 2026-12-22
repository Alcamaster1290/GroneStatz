import Link from "next/link";
import Breadcrumb from "@/components/Breadcrumb";
import Pagination from "@/components/Pagination";
import Pills, { type PillItem } from "@/components/Pills";
import CompPlayersFilters from "@/components/competitions/CompPlayersFilters";
import CompPlayersTable from "@/components/competitions/CompPlayersTable";
import type { ApiResult } from "@/lib/api";
import type { CompPlayersView, Liga } from "@/lib/competitionTypes";
import { pageRange, playersCount, playersHref, PLAYERS_DEFAULT, scaleSentence, type PlayersView } from "@/lib/competitionPlayers";
import { LIGA_LABEL, scrub } from "@/lib/competitions";
import { number } from "@/lib/format";
import { previousSeason } from "@/lib/previewSeason";

const EMPTY_BOX = "rounded-lg border border-dashed border-line p-6 text-muted";

/** Cuerpo de `/liga-2/{temporada}/jugadores`: filtros, cuenta, tabla, paginación y notas. `result` en `null` es la temporada que todavía no empieza (la vista previa de 2027); un error de la API
 * (un filtro que rechaza o un club que no jugó esa temporada) se dice con un enlace para limpiar los filtros. */
export default function CompPlayersIndex({ liga, season, latest, tabs, view, result }: { liga: Liga; season: number; latest: number; tabs: PillItem[]; view: PlayersView; result: ApiResult<CompPlayersView> | null }) {
  const label = LIGA_LABEL[liga];
  const clear = playersHref(liga, season);
  const filtered = view.q !== PLAYERS_DEFAULT.q || view.club !== PLAYERS_DEFAULT.club || view.min !== PLAYERS_DEFAULT.min;

  let body: JSX.Element;
  if (result === null) {
    body = (
      <p className={EMPTY_BOX}>
        {`Todavía no hay jugadores de ${label} ${season}: la temporada no ha empezado. `}
        <Link href={playersHref(liga, previousSeason())} className="underline">
          Ver los de {previousSeason()}
        </Link>
        .
      </p>
    );
  } else if (!result.ok) {
    body = (
      <p role="alert" className="rounded-lg border border-loss/40 bg-loss/10 px-4 py-3 text-sm">
        {result.status === 404 && view.club ? "Ese club no jugó esta temporada." : `Los filtros no son válidos: ${scrub(result.detail).replace(/\.$/, "")}.`}{" "}
        <Link href={clear} scroll={false} className="underline">
          Limpiar los filtros
        </Link>
      </p>
    );
  } else {
    const data = result.data;
    const { from, to } = pageRange(data.page, data.players.length);
    const pageHref = (page: number) => playersHref(liga, season, { ...view, page });
    body = (
      <>
        <CompPlayersFilters liga={liga} season={season} view={view} clubs={data.clubs} />
        <p className="mb-3 text-sm text-muted" aria-live="polite">
          {data.page.total === 0 ? "Ningún jugador coincide con los filtros" : `${number(from)}–${number(to)} de ${playersCount(data.page.total)}`}
        </p>
        {data.players.length > 0 ? (
          <CompPlayersTable liga={liga} season={season} rows={data.players} view={view} offset={from - 1} />
        ) : (
          <p className={EMPTY_BOX}>
            {filtered ? "Ningún jugador coincide con esa búsqueda y esos filtros. Prueba con menos minutos mínimos, otro club o quita la búsqueda. " : `Todavía no hay jugadores con partidos en ${label} ${season}. `}
            {filtered ? (
              <Link href={clear} scroll={false} className="underline">
                Limpiar los filtros
              </Link>
            ) : null}
          </p>
        )}
        <Pagination page={data.page.page} pages={data.page.pages} hrefFor={pageHref} />
        {data.page.pages > 1 ? <p className="mt-1 text-right text-xs text-muted">{playersCount(data.page.total)} en total</p> : null}
        <div className="mt-4 space-y-1 text-xs text-muted">
          <p>{scaleSentence(data.nota_escala)} La media usa solo los partidos que la traen; entre paréntesis, en cuántos. Un guion es que ningún partido suyo la trae, no un cero.</p>
          {data.notes.map((note) => (
            <p key={note}>{scrub(note)}</p>
          ))}
        </div>
      </>
    );
  }

  return (
    <div>
      <Breadcrumb items={[{ label, href: `/${liga}/${latest}` }, { label: String(season), href: `/${liga}/${season}` }, { label: "Jugadores" }]} />
      <header className="mb-5">
        <h1 className="text-2xl font-semibold tracking-tight">
          Jugadores · {label} {season}
        </h1>
        <p className="mt-1 text-sm text-muted">Quien jugó al menos un partido en la temporada. Un jugador es la pareja jugador-club: si cambió de club, aparece una vez por cada uno.</p>
      </header>
      {tabs.length > 0 ? (
        <div className="mb-5">
          <Pills label="Temporada" items={tabs} />
        </div>
      ) : null}
      {body}
    </div>
  );
}
