import Link from "next/link";
import Breadcrumb from "@/components/Breadcrumb";
import Pills, { type PillItem } from "@/components/Pills";
import CompClubsTable from "@/components/competitions/CompClubsTable";
import type { CompClubsView, Liga } from "@/lib/competitionTypes";
import { clubsHref, sortClubs, type ClubsView } from "@/lib/competitionPlayers";
import { LIGA_LABEL } from "@/lib/competitions";
import { previousSeason } from "@/lib/previewSeason";

/** Cuerpo de `/liga-2/{temporada}/clubes`: migas, título, pestañas de año y la tabla de clubes. `data` en `null` es la temporada que todavía no empieza (la vista previa de 2027). */
export default function CompClubsIndex({ liga, season, latest, tabs, data, view }: { liga: Liga; season: number; latest: number; tabs: PillItem[]; data: CompClubsView | null; view: ClubsView }) {
  const label = LIGA_LABEL[liga];
  const rows = data ? sortClubs(data.clubs, view) : [];
  return (
    <div>
      <Breadcrumb items={[{ label, href: `/${liga}/${latest}` }, { label: String(season), href: `/${liga}/${season}` }, { label: "Clubes" }]} />
      <header className="mb-5">
        <h1 className="text-2xl font-semibold tracking-tight">
          Clubes · {label} {season}
        </h1>
        {data && rows.length > 0 ? <p className="mt-1 text-sm text-muted">{rows.length === 1 ? "1 club" : `${rows.length} clubes`} en la temporada. Pulsa un club para ver su campaña y su plantel.</p> : null}
      </header>
      {tabs.length > 0 ? (
        <div className="mb-5">
          <Pills label="Temporada" items={tabs} />
        </div>
      ) : null}

      {data === null ? (
        <p className="rounded-lg border border-dashed border-line p-6 text-muted">
          {`Todavía no hay clubes de ${label} ${season} con partidos: la temporada no ha empezado. `}
          <Link href={clubsHref(liga, previousSeason())} className="underline">
            Ver los de {previousSeason()}
          </Link>
          .
        </p>
      ) : rows.length === 0 ? (
        <p className="rounded-lg border border-dashed border-line p-6 text-muted">{`Todavía no hay clubes con partidos en ${label} ${season}.`}</p>
      ) : (
        <>
          <CompClubsTable liga={liga} season={season} rows={rows} view={view} />
          <p className="mt-3 text-xs text-muted">
            PJ, G-E-P, goles y puntos suman todos sus partidos de la temporada, sin ajustes de puntos; la posición es la de la tabla de cada grupo. El goleador no cuenta autogoles. TA y TR son
            las tarjetas amarillas y rojas del club en toda la temporada, también las de quien no figuraba en la alineación del partido; por eso pueden superar la suma de las de sus jugadores.
          </p>
        </>
      )}
    </div>
  );
}
