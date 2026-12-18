import { DRAFT_NOTICE, scrub } from "@/lib/competitions";

/** Aviso de un release `draft`: los datos no están verificados. Con avisos del constructor, los lista plegados. */
export default function DraftNotice({ warnings }: { warnings: string[] }) {
  return (
    <section aria-label="Aviso de borrador" className="mb-5 rounded-lg border border-[color:var(--warn)] bg-[color:var(--warn)]/10 px-4 py-3 text-sm">
      <p className="font-semibold text-[color:var(--warn)]">{DRAFT_NOTICE}</p>
      <p className="mt-1 text-muted">Este release es un borrador: puede tener huecos sin explicar, filas de estructura sin comprobar y ajustes de tabla por confirmar.</p>
      {warnings.length > 0 ? (
        <details className="mt-2">
          <summary className="cursor-pointer text-muted hover:text-ink">
            Avisos del constructor (<span className="num">{warnings.length}</span>)
          </summary>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-muted">
            {warnings.map((warning, index) => (
              <li key={`${index}-${scrub(warning)}`} className="break-words">
                {scrub(warning)}
              </li>
            ))}
          </ul>
        </details>
      ) : null}
    </section>
  );
}
