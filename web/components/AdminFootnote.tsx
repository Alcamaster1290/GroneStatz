import { ADMIN_FOOTNOTE, hasAdminResult } from "@/lib/adminResult";
import type { ResultOverride } from "@/lib/resultOverride";

/** El pie de una lista de partidos con el «*» de `AdminMark`: una sola vez, bajo la lista, y solo si alguna fila tiene un resultado cambiado en mesa. Sin ninguna, no pinta nada. */
export default function AdminFootnote({ rows }: { rows: readonly { result_override?: ResultOverride | null }[] }) {
  if (!hasAdminResult(rows)) return null;
  return <p className="mt-2 text-xs text-muted">{ADMIN_FOOTNOTE}</p>;
}
