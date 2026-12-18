import { pensLabel, pensSpoken } from "@/lib/competitions";

/** Marca de la tanda de penales bajo un marcador: «(3–1 pen.)», pequeña y atenuada, en su propia línea para no ensanchar la fila en móvil.
 * Para lectores de pantalla la marca visible se oculta y se lee «penales 3 a 1» una sola vez (el `aria-label` del marcador que la contiene ya la lleva, así que ahí no se repite). */
export default function PensMark({ home, away, className = "text-[11px]" }: { home: number | null | undefined; away: number | null | undefined; className?: string }) {
  const label = pensLabel(home, away);
  if (label === null) return null;
  return (
    <>
      <span aria-hidden="true" className={`num block font-normal leading-tight text-muted ${className}`}>
        ({label})
      </span>
      <span className="sr-only">, {pensSpoken(home, away)}</span>
    </>
  );
}
