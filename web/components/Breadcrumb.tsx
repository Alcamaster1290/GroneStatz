import Link from "next/link";

export interface Crumb {
  label: string;
  href?: string; // el último, que es la pantalla actual, va sin enlace
}

/** Ruta hasta la pantalla actual: cada tramo lleva a la pantalla de donde se viene (la liga, la lista de jugadores, el equipo…). */
export default function Breadcrumb({ items }: { items: Crumb[] }) {
  return (
    <nav aria-label="Ruta" className="mb-3 text-sm text-muted">
      <ol className="flex flex-wrap items-center gap-x-1.5 gap-y-1">
        {items.map((item, index) => (
          <li key={`${item.label}-${index}`} className="flex items-center gap-1.5">
            {index > 0 ? <span aria-hidden>›</span> : null}
            {item.href ? (
              <Link href={item.href} className="hover:text-ink hover:underline">
                {item.label}
              </Link>
            ) : (
              <span aria-current="page" className="text-ink">
                {item.label}
              </span>
            )}
          </li>
        ))}
      </ol>
    </nav>
  );
}
