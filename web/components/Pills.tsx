import Link from "next/link";

export interface PillItem {
  label: string;
  href: string;
  active: boolean;
}

/** `segmented`: elegir un parámetro (temporada, torneo, condición, liga); una pista suave con la pieza activa elevada.
 * `tabs`: cambiar de vista (fase, qué comparar); subrayado, como el menú principal. */
export type PillsVariant = "segmented" | "tabs";

/** Solo para `segmented`: `strong` pinta la pieza activa con el grafito de la acción principal (el selector de liga, que es el contexto de toda la página). */
export type PillsEmphasis = "soft" | "strong";

// El anillo de foco queda dentro de la pieza: la pista y la barra de pestañas recortan lo que sobresale.
const BASE = "transition-colors duration-150 motion-reduce:transition-none focus-visible:outline-offset-[-2px]";

const SEGMENT = {
  base: `inline-flex min-h-9 items-center rounded-md px-3 text-sm leading-5 [@media(pointer:coarse)]:min-h-11 ${BASE}`,
  idle: "text-muted hover:bg-line hover:text-ink",
  soft: "bg-surface font-medium text-ink shadow-sm ring-1 ring-line-strong",
  strong: "bg-primary font-medium text-primary-ink shadow-sm",
} as const;

// La barra de pestañas se desplaza en horizontal si no cabe (sin barra visible): apilar las fases en varias filas rompe la lectura de «una vista entre varias».
const TAB = {
  base: `relative inline-flex min-h-11 items-center whitespace-nowrap px-3 text-sm after:absolute after:inset-x-3 after:bottom-0 after:h-0.5 after:rounded-full ${BASE}`,
  idle: "text-muted hover:text-ink hover:after:bg-line-strong",
  active: "font-semibold text-ink after:bg-accent",
} as const;

/**
 * Selector de enlaces (temporada, torneo, fecha, fase): se renderiza en el servidor, sin JavaScript.
 *
 * Regla de scroll de la app. Un enlace que CAMBIA LA VISTA de la misma página (pestaña, pastilla, filtro, orden, paginación, agregar o quitar en una comparación) conserva
 * la posición (`scroll={false}`). Un enlace que LLEVA A OTRA ENTIDAD o página (ficha de un equipo, jugador o partido, menú, migas) empieza arriba, que es lo que hace `Link`
 * por defecto. Todas las pastillas y pestañas son controles de la vista: `keepScroll` es `true` por omisión. `keepScroll={false}` es solo para un selector que cambia de
 * entidad (hoy, el selector de liga del encabezado). `lib/scrollKeep.test.ts` vigila la regla.
 */
export default function Pills({
  items,
  label,
  keepScroll = true,
  variant = "segmented",
  emphasis = "soft",
}: {
  items: PillItem[];
  label: string;
  keepScroll?: boolean;
  variant?: PillsVariant;
  emphasis?: PillsEmphasis;
}) {
  const scroll = keepScroll ? false : undefined;
  if (variant === "tabs") {
    return (
      <nav aria-label={label} className="overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
        <div className="flex min-w-max gap-1 shadow-[inset_0_-1px_0_var(--line)]">
          {items.map((item) => (
            <Link key={item.href} href={item.href} scroll={scroll} aria-current={item.active ? "page" : undefined} className={`${TAB.base} ${item.active ? TAB.active : TAB.idle}`}>
              {item.label}
            </Link>
          ))}
        </div>
      </nav>
    );
  }
  return (
    <nav aria-label={label} className="inline-flex max-w-full flex-wrap gap-0.5 rounded-lg border border-line bg-wash p-0.5">
      {items.map((item) => (
        <Link key={item.href} href={item.href} scroll={scroll} aria-current={item.active ? "page" : undefined} className={`${SEGMENT.base} ${item.active ? SEGMENT[emphasis] : SEGMENT.idle}`}>
          {item.label}
        </Link>
      ))}
    </nav>
  );
}
