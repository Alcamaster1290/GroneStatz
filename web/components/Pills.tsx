import Link from "next/link";

export interface PillItem {
  label: string;
  href: string;
  active: boolean;
}

/** Selector de enlaces (temporada, torneo, fecha): se renderiza en el servidor, sin JavaScript. */
export default function Pills({ items, label, keepScroll = false }: { items: PillItem[]; label: string; keepScroll?: boolean }) {
  return (
    <nav aria-label={label} className="flex flex-wrap gap-1.5">
      {items.map((item) => (
        <Link
          key={item.href}
          href={item.href}
          scroll={keepScroll ? false : undefined}
          aria-current={item.active ? "page" : undefined}
          className={`rounded-md border px-3 py-1 text-sm transition-colors duration-150 ${
            item.active ? "border-primary bg-primary font-medium text-primary-ink" : "border-line-strong bg-surface text-muted hover:bg-wash hover:text-ink"
          }`}
        >
          {item.label}
        </Link>
      ))}
    </nav>
  );
}
