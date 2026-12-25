import { ADMIN_SPOKEN, adminMarkTitle } from "@/lib/adminResult";
import type { ResultOverride } from "@/lib/resultOverride";

/**
 * El «*» junto al marcador jugado de un partido cuyo resultado cambió en mesa; el pie `AdminFootnote` lo explica. Sin cambio válido no pinta nada, así que se puede poner en toda fila.
 * El tooltip lleva el marcador oficial. Para lectores de pantalla el asterisco visible se oculta y se lee «resultado cambiado administrativamente» una sola vez (el `title` va en el
 * asterisco oculto, no en el contenedor, para que no se anuncie además). Dentro de un enlace con `aria-label`, la frase va en la etiqueta (`labelWithAdmin`): ese `sr-only` no se lee.
 */
export default function AdminMark({ override, side = "home" }: { override: ResultOverride | null | undefined; side?: "home" | "away" }) {
  const title = adminMarkTitle(override, side); // en la fila de un club, `side` es la condición del club para dar el oficial en el orden que se ve
  if (title === null) return null;
  return (
    <>
      <span aria-hidden="true" title={title}>
        *
      </span>
      <span className="sr-only">, {ADMIN_SPOKEN}</span>
    </>
  );
}
