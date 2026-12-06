import type { Metadata } from "next";
import Link from "next/link";
import LinesRanking from "@/components/LinesRanking";
import MethodNote from "@/components/MethodNote";
import Pills from "@/components/Pills";
import { getJson } from "@/lib/api";
import { coverageSummary, distinguishSummary, emptyText, LINE_KEYS, LINE_LABEL, linesParams, METRIC_LABEL, pairRows, parseLinesView, type RawSearch, scopeLabel } from "@/lib/lines";
import type { LinesData } from "@/lib/linesTypes";
import { href } from "@/lib/query";
import type { SeasonInfo } from "@/lib/types";

export const metadata: Metadata = { title: "Mejores líneas" };

const BASE = "/lineas";
const LIMIT = 20;
/** Pastillas de al menos 44 px de alto sin tocar el componente compartido. */
const TALL_PILLS = "[&_a]:inline-flex [&_a]:min-h-[44px] [&_a]:items-center";

export default async function LineasPage({ searchParams }: { searchParams: RawSearch }) {
  const { seasons: seasonInfo } = await getJson<{ seasons: SeasonInfo[] }>("/v1/seasons");
  const seasons = seasonInfo.map((item) => item.season);
  const view = parseLinesView(searchParams, seasons);
  const data = await getJson<LinesData>(`/v1/lines?line=${view.line}&season=${view.season}&limit=${LIMIT}`);

  const rows = pairRows(data.rows);
  const scope = scopeLabel(view.season, seasons);
  const minimum = data.minimums[view.line];
  const coverage = coverageSummary(data.coverage);
  const distinct = distinguishSummary(rows);
  const order = data.lower_is_better ? "menos es mejor" : "más es mejor";

  return (
    <div>
      <header className="mb-5">
        <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">Mejores {LINE_LABEL[view.line].toLowerCase()}</h1>
        <p className="mt-1 text-sm text-muted">
          {scope} · por {METRIC_LABEL[view.line]} del equipo ({order}) · mínimo {minimum} partidos juntos como titulares
        </p>
      </header>

      <div className="mb-6 space-y-3">
        <div>
          <p className="mb-1 text-xs uppercase tracking-wide text-muted">Línea</p>
          <div className={TALL_PILLS}>
            <Pills label="Línea" items={LINE_KEYS.map((line) => ({ label: line === "centrales" ? "Centrales" : "Delanteros", href: href(BASE, linesParams({ ...view, line })), active: line === view.line }))} />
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

      <section aria-label="Cómo leer esta lista" className="mb-5 space-y-2 rounded-lg border border-line-strong bg-surface p-4 text-sm">
        <p role="note">
          <strong className="font-semibold">{data.note}</strong>
        </p>
        <p className="text-muted">
          Mínimos: {data.minimums.centrales} partidos juntos como titulares para centrales y {data.minimums.delanteros} para delanteros.
          {coverage ? ` ${coverage}` : ""}
        </p>
        {distinct ? <p className="font-medium">{distinct}</p> : null}
      </section>

      {rows.length > 0 ? (
        <LinesRanking rows={rows} season={view.season} />
      ) : (
        <div className="rounded-lg border border-dashed border-line p-6 text-muted">
          <p>{emptyText(minimum, scope)}</p>
          {view.season !== 0 ? (
            <p className="mt-2">
              <Link href={href(BASE, linesParams({ ...view, season: 0 }))} className="inline-flex min-h-[44px] items-center underline">
                Ver la carrera {scopeLabel(0, seasons).replace("Carrera ", "")}
              </Link>
            </p>
          ) : null}
        </div>
      )}

      <MethodNote>
        <p>Una dupla suma un partido cuando los dos empezaron de titulares y jugaron al menos la primera parte; la cifra es la del equipo en ese partido (fase regular, sin resultados administrativos). En la carrera, un jugador que cambió de club no une sus partidos.</p>
        <p>Centrales: solo partidos con 4 atrás; de los defensas titulares se toman los 2 del medio por su posición media en el ancho del campo. Delanteros: solo partidos con exactamente 2 delanteros titulares.</p>
        <p>El intervalo (IC 95 %) sale de remuestrear los partidos. El puesto se asigna por el valor encogido hacia la media de la liga (n / (n + 6)), así que una dupla con menos partidos puede quedar detrás de otra con una cifra cruda peor.</p>
        <p>«Sin ellos» es la misma cifra del equipo en los partidos del alcance en que la dupla no empezó junta. Se distingue cuando el intervalo de la diferencia no cruza el cero. «Muestra justa» marca menos de 1,5 veces el mínimo de partidos.</p>
        <p>Los tríos de mediocampistas no se publican: el trío exacto casi no existe en los datos, porque la fuente marca como mediocampistas a extremos y mediapuntas.</p>
      </MethodNote>
    </div>
  );
}
