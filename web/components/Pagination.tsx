import Link from "next/link";

/**
 * «← Anterior · Página N de M · Siguiente →» de las listas largas (partidos, jugadores). Cambiar de página es cambiar la vista de la misma página, no ir a otra: el enlace conserva
 * la posición (`scroll={false}`) en vez de devolver al inicio. Si la página nueva es más corta, el navegador ajusta solo el desplazamiento.
 */
export default function Pagination({ page, pages, hrefFor }: { page: number; pages: number; hrefFor: (page: number) => string }) {
  if (pages <= 1) return null;
  return (
    <nav aria-label="Páginas" className="mt-3 flex items-center justify-between text-sm">
      {page > 1 ? (
        <Link href={hrefFor(page - 1)} scroll={false} className="btn btn-secondary">
          ← Anterior
        </Link>
      ) : (
        <span />
      )}
      <span className="text-muted">
        Página <span className="num">{page}</span> de <span className="num">{pages}</span>
      </span>
      {page < pages ? (
        <Link href={hrefFor(page + 1)} scroll={false} className="btn btn-secondary">
          Siguiente →
        </Link>
      ) : (
        <span />
      )}
    </nav>
  );
}
