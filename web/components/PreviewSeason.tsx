import Breadcrumb from "@/components/Breadcrumb";
import MovementsBlock from "@/components/MovementsBlock";
import Pills, { type PillItem } from "@/components/Pills";
import PreseasonBlock from "@/components/PreseasonBlock";
import QuickLinks from "@/components/QuickLinks";
import { competitionHref, LIGA_LABEL } from "@/lib/competitions";
import { getMovements } from "@/lib/movementsApi";
import { getPreseason } from "@/lib/preseason";
import { PREVIEW_AS_OF, STATUS_LABEL, previousSeason, type PreviewSeason as PreviewData, type RuleStatus } from "@/lib/previewSeason";

const LABEL = { "liga-1": "Liga 1", ...LIGA_LABEL } as const;

// El estado se lee por el texto; el borde solo acompaña: lo oficial con el color de enlace, lo anunciado neutro y lo que falta con línea discontinua.
const STATUS_CLASS: Record<RuleStatus, string> = {
  confirmado: "border-accent/50 text-accent",
  anunciado: "border-line-strong text-muted",
  sin_dato: "border-dashed border-line-strong text-muted",
};

function StatusChip({ status }: { status: RuleStatus }) {
  return <span className={`inline-block whitespace-nowrap rounded-full border px-2 py-0.5 text-xs font-medium ${STATUS_CLASS[status]}`}>{STATUS_LABEL[status]}</span>;
}

/** Una temporada que todavía no empieza (hoy, 2027): sin tabla ni partidos, pero con quién llega y quién sale y con las reglas nuevas frente a las de la temporada anterior, cada dato con su estado
 * (confirmado, anunciado o sin publicar). Sirve a las tres ligas. `tabs` son las pestañas de año de la liga (la página las arma con sus enlaces; esta, la de 2027, va activa). */
export default async function PreviewSeason({ preview, tabs = [] }: { preview: PreviewData; tabs?: PillItem[] }) {
  const { liga, season } = preview;
  const label = LABEL[liga];
  // sin movimientos, sin simulación (un release que no la trae, o una liga que aún no la tiene) o con la API caída, la página sigue igual
  const [movements, preseason] = await Promise.all([getMovements(liga, season), getPreseason(liga, season)]);
  const previous = previousSeason();
  const previousHref = liga === "liga-1" ? `/liga/${previous}/Acumulada` : competitionHref(liga, previous);

  return (
    <div>
      <Breadcrumb items={[{ label, href: previousHref }, { label: String(season) }]} />
      <header className="mb-5">
        <h1 className="flex flex-wrap items-center gap-x-3 gap-y-1 text-2xl font-semibold tracking-tight">
          {label} · {season}
          <span className="rounded-full border border-dashed border-line-strong px-2 py-0.5 text-xs font-medium uppercase tracking-wide text-muted">Por empezar</span>
        </h1>
        <p className="mt-1 max-w-3xl text-sm text-muted">{preview.intro}</p>
        <p className="mt-1 text-xs text-muted">Información al {PREVIEW_AS_OF}: lo anunciado puede cambiar hasta que se publique el reglamento.</p>
        <QuickLinks label="Más sobre la liga" className="mt-3" items={[{ label: `Temporada ${previous}`, href: previousHref, icon: "tabla" }]} />
      </header>

      {tabs.length > 1 ? (
        <div className="mb-5">
          <Pills label="Temporada" items={tabs} />
        </div>
      ) : null}

      <MovementsBlock data={movements} season={season} linkClubs={false} />

      <PreseasonBlock data={preseason} />

      <section aria-labelledby="reglas" className="mb-6">
        <h2 id="reglas" className="mb-2 text-base font-semibold">
          Reglas {season} frente a las de {previous}
        </h2>
        <div className="overflow-x-auto rounded-lg border border-line bg-surface">
          <table className="w-full min-w-[40rem] border-collapse text-left text-sm">
            <caption className="sr-only">
              Reglas de {label} en {previous} y en {season}, con su estado
            </caption>
            <thead>
              <tr className="text-xs uppercase tracking-wide text-muted">
                <th scope="col" className="px-3 py-2 font-semibold">Regla</th>
                <th scope="col" className="px-3 py-2 font-semibold">{previous}</th>
                <th scope="col" className="px-3 py-2 font-semibold">{season}</th>
                <th scope="col" className="px-3 py-2 font-semibold">Estado</th>
              </tr>
            </thead>
            <tbody>
              {preview.rules.map((rule) => (
                <tr key={rule.label} className="border-t border-line align-top">
                  <th scope="row" className="w-44 px-3 py-2.5 font-medium">{rule.label}</th>
                  <td className="px-3 py-2.5 text-muted">{rule.before}</td>
                  <td className={`px-3 py-2.5 ${rule.status === "sin_dato" ? "text-muted" : "font-medium"}`}>
                    {rule.after}
                    {rule.note ? <span className="mt-1 block text-xs font-normal leading-4 text-muted">{rule.note}</span> : null}
                  </td>
                  <td className="px-3 py-2.5">
                    <StatusChip status={rule.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-2 text-xs text-muted">
          <span className="font-medium">{STATUS_LABEL.confirmado}</span>: lo dice un documento oficial. <span className="font-medium">{STATUS_LABEL.anunciado}</span>: lo dice la prensa o un directivo y no hay norma.{" "}
          <span className="font-medium">{STATUS_LABEL.sin_dato}</span>: todavía no hay documento.
        </p>
      </section>

      <div className="grid gap-6 md:grid-cols-2">
        <section aria-labelledby="pendiente" className="rounded-lg border border-dashed border-line-strong p-4">
          <h2 id="pendiente" className="text-base font-semibold">Todavía sin publicar</h2>
          <ul className="mt-2 list-disc space-y-1.5 pl-5 text-sm text-muted">
            {preview.pending.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </section>

        {preview.notes.length > 0 ? (
          <section aria-labelledby="filiales" className="rounded-lg border border-line bg-surface p-4">
            <h2 id="filiales" className="text-base font-semibold">Equipos filiales</h2>
            {preview.notes.map((note) => (
              <p key={note} className="mt-2 text-sm text-muted">
                {note}
              </p>
            ))}
          </section>
        ) : null}
      </div>

      <section aria-labelledby="fuentes" className="mt-6">
        <h2 id="fuentes" className="text-sm font-semibold text-muted">Fuentes</h2>
        <ul className="mt-1 space-y-1 text-sm">
          {preview.sources.map((source) => (
            <li key={source.href}>
              <a href={source.href} target="_blank" rel="noopener noreferrer" className="text-muted underline hover:text-ink">
                {source.label}
              </a>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
