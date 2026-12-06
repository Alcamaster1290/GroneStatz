import type { Metadata } from "next";
import Link from "next/link";
import LinesRanking from "@/components/LinesRanking";
import LinesSummary from "@/components/LinesSummary";
import MethodNote from "@/components/MethodNote";
import Pills from "@/components/Pills";
import { getJson } from "@/lib/api";
import {
  comboRows,
  coverageSummary,
  DEFAULT_MINIMUM,
  emptyText,
  LINE_KEYS,
  LINE_LABEL,
  LINE_TITLE,
  linesParams,
  METRIC_LABEL,
  MIN_CHOICES,
  parseLinesView,
  type RawSearch,
  scopeLabel,
  shortListNote,
} from "@/lib/lines";
import type { LinesData } from "@/lib/linesTypes";
import { href } from "@/lib/query";
import type { SeasonInfo } from "@/lib/types";

export const metadata: Metadata = { title: "Mejores líneas" };

const BASE = "/lineas";
const LIMIT = 20;
/** Pastillas de al menos 44 px de alto sin tocar el componente compartido. */
const TALL_PILLS = "[&_a]:inline-flex [&_a]:min-h-[44px] [&_a]:items-center";

/** «Asociación, no causa: …» con el rótulo inicial en negrita y el resto en texto normal. */
function Note({ text }: { text: string }) {
  const cut = text.indexOf(":");
  if (cut <= 0 || cut > 40) return <p role="note">{text}</p>;
  return (
    <p role="note">
      <strong className="font-semibold">{text.slice(0, cut + 1)}</strong>
      {text.slice(cut + 1)}
    </p>
  );
}

export default async function LineasPage({ searchParams }: { searchParams: RawSearch }) {
  const { seasons: seasonInfo } = await getJson<{ seasons: SeasonInfo[] }>("/v1/seasons");
  const seasons = seasonInfo.map((item) => item.season);
  const view = parseLinesView(searchParams, seasons);
  const data = await getJson<LinesData>(`/v1/lines?line=${view.line}&season=${view.season}&limit=${LIMIT}${view.min ? `&min_matches=${view.min}` : ""}`);

  const rows = comboRows(data.rows, view.line);
  const scope = scopeLabel(view.season, seasons);
  const lineMinimum = data.minimums?.[view.line] ?? DEFAULT_MINIMUM[view.line];
  const minimum = Math.max(lineMinimum, view.min ?? 0);
  const coverage = coverageSummary(data.coverage, view.line);
  const order = data.lower_is_better ? "menos es mejor" : "más es mejor";
  const mins = (line: keyof typeof DEFAULT_MINIMUM) => data.minimums?.[line] ?? DEFAULT_MINIMUM[line];

  return (
    <div>
      <header className="mb-5">
        <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">{LINE_TITLE[view.line]}</h1>
        <p className="mt-1 text-sm text-muted">
          {scope} · por {METRIC_LABEL[view.line]} del equipo ({order}) · mínimo {minimum} partidos juntos como titulares
        </p>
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
        <div>
          <p className="mb-1 text-xs uppercase tracking-wide text-muted">Mínimo de partidos juntos</p>
          <div className={TALL_PILLS}>
            <Pills
              label="Mínimo de partidos juntos"
              items={[null, ...MIN_CHOICES].map((min) => ({ label: min === null ? `${lineMinimum} o más` : `${min} o más`, href: href(BASE, linesParams({ ...view, min })), active: min === view.min }))}
            />
          </div>
        </div>
      </div>

      <LinesSummary summary={data.summary ?? null} line={view.line} minimum={lineMinimum} extra={shortListNote(rows, view.line)} />

      <section aria-label="Cómo leer esta lista" className="mb-5 space-y-2 rounded-lg border border-line-strong bg-surface p-4 text-sm">
        <Note text={data.note} />
        <p className="text-muted">
          Mínimo: {minimum} partidos juntos como titulares. Con pocos partidos la tendencia se nota, pero su intervalo es ancho: por eso hay una etiqueta «muestra corta» bajo los 15 partidos.
          {coverage ? ` ${coverage}` : ""}
        </p>
      </section>

      {rows.length > 0 ? (
        <LinesRanking rows={rows} season={view.season} />
      ) : (
        <div className="rounded-lg border border-dashed border-line p-6 text-muted">
          <p>{emptyText(minimum, scope, view.line)}</p>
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
        <p>
          Una combinación suma un partido cuando todos sus integrantes empezaron de titulares y jugaron al menos la primera parte; la cifra es la del equipo en ese partido (fase regular, sin
          resultados administrativos). En la carrera, un jugador que cambió de club no une sus partidos.
        </p>
        <p>
          Centrales: solo partidos con 4 atrás; de los defensas titulares se toman los 2 del medio por su posición media en el ancho del campo. Se ordenan por goles recibidos por partido (menos es
          mejor). Mínimo: {mins("centrales")} partidos juntos.
        </p>
        <p>
          Medios, tríos y cuartetos: solo partidos en que el equipo empezó con 3 o 4 titulares que la fuente etiqueta como mediocampistas («M»); con 5 o más, o con menos de 3, el partido queda fuera.
          Ojo: esa etiqueta incluye mediapuntas y carrileros, no solo volantes centrales. Medido en 2022-2026, casi la mitad de los cuartetos son 4-2-3-1 (dos pivotes y mediapuntas) y solo alrededor
          de uno de cada seis es 4-4-2: un «cuarteto» es «los 4 M titulares», no una línea de cuatro volantes. Las duplas y los tríos se forman dentro de ese bloque (un bloque de 4 da 6 duplas y 4 tríos; uno de 3, 3 duplas y 1 trío). Los
          cuartetos son el bloque completo de 4, así que solo cuentan los partidos con exactamente 4 mediocampistas; como el mismo cuarteto se repite poco, su mínimo es más bajo ({mins("cuartetos")}{" "}
          partidos, frente a {mins("medios")} de las duplas y {mins("trios")} de los tríos). Se ordenan por puntos por partido (más es mejor), que junta ataque y defensa.
        </p>
        <p>
          Delanteros: solo partidos con exactamente 2 delanteros titulares. Se ordenan por goles a favor por partido (más es mejor). Mínimo: {mins("delanteros")} partidos juntos.
        </p>
        <p>
          El intervalo (IC 95 %) sale de remuestrear los partidos. El puesto se asigna por el valor encogido hacia la media de la liga, así que una combinación con menos partidos puede quedar
          detrás de otra con una cifra cruda peor. Aun así el puesto es inestable: al remuestrear los partidos, el n.º 1 sigue siéndolo solo entre una cuarta parte y la mitad de las veces; lee el intervalo
          y la tendencia, no solo el puesto. La «tendencia» es la fracción de remuestreos en que la combinación sale mejor que su equipo sin ella, no una probabilidad: por puro azar, 1 de cada 5
          llega al 80 %, así que una fila con tendencia favorable puede ser casualidad; lo que sí dice algo es el resultado «En conjunto».
        </p>
        <p>
          «Sin ellos» es la misma cifra del equipo en los partidos del alcance en que la combinación no empezó junta. Se distingue cuando el intervalo de la diferencia no cruza el cero. La
          tendencia gradúa esa misma diferencia como la probabilidad de que la combinación sea mejor que su equipo sin ella: desde 80 % es favorable y hasta 20 %, desfavorable; por puro azar,
          alrededor de 1 de cada 5 combinaciones pasaría el 80 %. «Muestra corta» marca menos de 15 partidos juntos (medio campeonato); no es un motivo para ignorar la combinación, sino para leer
          su intervalo.
        </p>
        <p>
          En conjunto: cada combinación aislada tiene poca potencia para distinguirse; por eso se cuentan todas las de la línea que llegan al mínimo (no solo las listadas) y se compara la
          proporción que mejora a su equipo con el 50 % que daría el azar (prueba binomial). Como las combinaciones comparten jugadores, no son independientes y ese valor p es optimista.
        </p>
        <p>
          Por minutos: se comparan solo los minutos en que estuvieron juntos en cancha con el resto de minutos del equipo en el alcance, con el xG a favor menos el xG en contra por 90 minutos
          (xGD/90). Si hay pocos minutos exactos, la fila no lo muestra. Como la combinación empieza el partido, sus minutos se concentran en el arranque, así que parte de esa señal es el tramo del
          partido y no la combinación.
        </p>
      </MethodNote>
    </div>
  );
}
