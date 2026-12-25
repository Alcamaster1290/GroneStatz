"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { type ClubCell, INDEX_ANCHOR, jumpsInPage, PLAYER_TABLES_ANCHOR, type PlayerTablesView, type RowView, type TableView, UNAVAILABLE_ANCHOR, visibleRows } from "@/lib/playerTables";

const TITLE_ID = `${PLAYER_TABLES_ANCHOR}-titulo`;
const NOTE_ID = `${PLAYER_TABLES_ANCHOR}-nota`;

function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .map((word) => word[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();
}

/** Escudo del club con la dirección que ya armó el servidor (`club.crest` es la URL completa: este componente no la calcula, porque `Crest` la saca de una variable que el navegador no ve). Sin archivo, un círculo con sus iniciales. */
function ClubCrest({ club, size }: { club: ClubCell; size: number }) {
  const box = { width: size, height: size };
  if (club.crest) {
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={club.crest} alt="" loading="lazy" className="shrink-0 object-contain" style={box} />;
  }
  return (
    <span aria-hidden className="inline-flex shrink-0 items-center justify-center rounded-full font-semibold text-white" style={{ ...box, background: club.color ?? "var(--draw)", fontSize: Math.max(9, size * 0.36) }}>
      {initials(club.name)}
    </span>
  );
}

/** El club con su escudo; con enlace si hay a dónde llevar (la ficha del equipo). */
function Club({ club, size, strong = false }: { club: ClubCell; size: number; strong?: boolean }) {
  const inner = (
    <>
      <ClubCrest club={club} size={size} />
      <span className="min-w-0 break-words">{club.name}</span>
    </>
  );
  const layout = `inline-flex min-w-0 items-start gap-1.5${strong ? " font-medium" : ""}`;
  return club.href ? (
    <Link href={club.href} className={`${layout} hover:underline`}>
      {inner}
    </Link>
  ) : (
    <span className={layout}>{inner}</span>
  );
}

/** La celda que nombra la fila: el jugador (con su posición y, debajo, su club y edad) o, en una tabla de clubes, el club. Es la cabecera de la fila (`scope="row"`). */
function NameCell({ row }: { row: RowView }) {
  const { player } = row;
  return (
    <th scope="row" className="min-w-0 px-2 py-1.5 text-left font-normal">
      {player ? (
        <>
          <div className="flex flex-wrap items-center gap-x-1.5 leading-tight">
            {player.href ? (
              <Link href={player.href} className={`break-words hover:underline ${row.top ? "font-semibold" : "font-medium"}`}>
                {player.name}
              </Link>
            ) : (
              <span className={`break-words ${row.top ? "font-semibold" : "font-medium"}`}>{player.name}</span>
            )}
            {player.role ? (
              <span title={player.role.label} className="rounded bg-wash px-1 text-[10px] font-medium leading-4 text-muted">
                <span aria-hidden>{player.role.short}</span>
                <span className="sr-only">{player.role.label}</span>
              </span>
            ) : null}
          </div>
          <div className="mt-0.5 flex items-start gap-x-1.5 text-xs text-muted">
            <Club club={row.club} size={14} />
            {player.age ? <span className="num shrink-0 whitespace-nowrap">{`· ${player.age}`}</span> : null}
          </div>
        </>
      ) : (
        <Club club={row.club} size={20} strong />
      )}
    </th>
  );
}

function Row({ row }: { row: RowView }) {
  return (
    <tr className="border-t border-line first:border-0">
      <td title={row.tie ?? undefined} className="num w-8 py-1.5 pl-3 pr-1 text-right text-xs text-muted">
        {row.rank}
        {row.tie ? <span className="sr-only">{` (${row.tie})`}</span> : null}
      </td>
      <NameCell row={row} />
      <td className="num bg-wash px-2 py-1.5 text-right font-semibold text-ink">{row.value}</td>
      {row.extras.map((text, index) => (
        <td key={index} className={`num px-1.5 py-1.5 text-right ${index === row.extras.length - 1 ? "pr-3" : ""}`}>
          {text}
        </td>
      ))}
    </tr>
  );
}

/**
 * Una tabla: el título como `<caption>` (con el mínimo y el sentido del orden debajo), cabeceras con `scope`, 10 filas y «Ver más» hasta lo que trae la respuesta, y su nota al pie.
 * Cerrada, solo pinta las 10 primeras (las demás viajan en los datos, no en el HTML): abrir es un estado de React. El botón lleva `aria-expanded` y `aria-controls` hacia la tabla y su nombre accesible
 * dice de cuál (varias tablas repiten «Ver 15 más»); no navega ni usa el router, así que no toca el scroll de la página y el foco se queda en el botón. Al cerrar una tabla larga el botón sube;
 * si queda fuera de la ventana se acerca lo justo (`block: "nearest"`), sin animar.
 */
function Table({ table, initiallyOpen }: { table: TableView; initiallyOpen: boolean }) {
  const [open, setOpen] = useState(initiallyOpen);
  const button = useRef<HTMLButtonElement>(null);
  const closing = useRef(false);
  useEffect(() => {
    if (!closing.current) return;
    closing.current = false;
    button.current?.scrollIntoView({ block: "nearest" });
  }, [open]);

  const rows = visibleRows(table.rows, open);
  const columns = 3 + table.extraHeaders.length;
  const noteId = `${table.anchor}-nota`;
  return (
    <div className="min-w-0 overflow-hidden rounded-lg border border-line bg-surface">
      <div className="overflow-x-auto">
        <table id={table.anchor} aria-describedby={table.note ? noteId : undefined} className="w-full border-collapse text-sm">
          <caption className="border-b border-line px-3 py-2 text-left">
            <span className="block font-semibold">{table.title}</span>
            {table.caption ? <span className="block text-xs font-normal text-muted">{table.caption}</span> : null}
          </caption>
          <thead>
            <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
              <th scope="col" className="w-8 py-2 pl-3 pr-1 text-right font-medium">
                <span aria-hidden>#</span>
                <span className="sr-only">Puesto</span>
              </th>
              <th scope="col" className="px-2 py-2 text-left font-medium">
                {table.kind === "club" ? "Club" : "Jugador"}
              </th>
              <th scope="col" className="bg-wash px-2 py-2 text-right font-medium text-ink">
                {table.valueHeader}
              </th>
              {table.extraHeaders.map((label, index) => (
                <th key={index} scope="col" className={`px-1.5 py-2 text-right font-medium ${index === table.extraHeaders.length - 1 ? "pr-3" : ""}`}>
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.length > 0 ? (
              rows.map((row) => <Row key={row.key} row={row} />)
            ) : (
              <tr>
                <td colSpan={columns} className="px-3 py-4 text-sm text-muted">
                  {table.empty}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      {table.hidden > 0 ? (
        <div className="border-t border-line px-3 py-1.5">
          <button
            ref={button}
            type="button"
            aria-expanded={open}
            aria-controls={table.anchor}
            onClick={() => {
              closing.current = open;
              setOpen(!open);
            }}
            className="btn btn-secondary"
          >
            {open ? table.less : table.more}
            <span className="sr-only">{` filas de ${table.title}`}</span>
          </button>
        </div>
      ) : null}
      {table.note ? (
        <p id={noteId} className="border-t border-line px-3 py-2 text-xs text-muted">
          {table.note}
        </p>
      ) : null}
    </div>
  );
}

/**
 * Enlace del índice (o de vuelta al índice). Sin JavaScript es un ancla normal (`#id`). Con un clic principal sin modificadores desplaza la página hasta `target` y pasa el foco a `focus` (el encabezado de la
 * sección, con `tabIndex={-1}`): con el ancla sola el foco se quedaba en el enlace o en `body` y quien navega con teclado o lector de pantalla seguía en el índice. No toca la URL ni el historial (sin entradas
 * `#…` que «atrás» tenga que recorrer) ni el router. `scrollIntoView` respeta el `scroll-mt` de la sección; sin animación, así que «reducir movimiento» no cambia nada.
 */
function Jump({ target, focus, className, children }: { target: string; focus?: string; className?: string; children: React.ReactNode }) {
  return (
    <a
      href={`#${target}`}
      className={className}
      onClick={(event) => {
        if (!jumpsInPage(event)) return;
        const section = document.getElementById(target);
        if (!section) return; // sin la sección, el ancla nativa hace lo que pueda
        event.preventDefault();
        section.scrollIntoView({ block: "start" });
        (document.getElementById(focus ?? target) ?? section).focus({ preventScroll: true });
      }}
    >
      {children}
    </a>
  );
}

/**
 * La sección «Jugadores» ya armada (`playerTablesView`, en el servidor): índice de secciones, por cada sección sus tablas en cuadrícula de dos columnas (una en pantallas angostas), lo «No disponible» con
 * su motivo y, al final, una sola nota metodológica. Es de cliente para que «Ver más» abra filas sin pedir nada a la red, pero recibe SOLO datos (`view`): lo que el servidor pinta como elementos viaja dos veces
 * en la respuesta (HTML y datos de la página), mientras que los datos de un componente de cliente viajan una vez y su HTML solo lleva las 10 primeras filas de cada tabla.
 * `initiallyOpen` abre todas las tablas de entrada (pruebas y vistas previas).
 */
export default function PlayerTablesBody({ view, subtitle, initiallyOpen = false }: { view: PlayerTablesView; subtitle?: string; initiallyOpen?: boolean }) {
  const withIndex = view.index.length > 1;
  return (
    <section id={PLAYER_TABLES_ANCHOR} aria-labelledby={TITLE_ID} className="mt-10 scroll-mt-4">
      <header className="mb-3">
        <h2 id={TITLE_ID} className="text-lg font-semibold">
          Jugadores
        </h2>
        {subtitle ? <p className="mt-0.5 text-sm text-muted">{subtitle}</p> : null}
      </header>

      {withIndex ? (
        <nav id={INDEX_ANCHOR} aria-label="Secciones de jugadores" tabIndex={-1} className="mb-2 scroll-mt-4 focus:outline-none">
          <ul className="flex flex-wrap gap-1.5">
            {view.index.map((entry) => (
              <li key={entry.anchor}>
                <Jump target={entry.anchor} focus={`${entry.anchor}-titulo`} className="inline-flex min-h-9 items-center rounded-md border border-line bg-surface px-3 text-sm hover:bg-wash">
                  {entry.title}
                </Jump>
              </li>
            ))}
          </ul>
        </nav>
      ) : null}

      {view.sections.map((section) => (
        <section key={section.anchor} id={section.anchor} aria-labelledby={`${section.anchor}-titulo`} className="mt-6 scroll-mt-4">
          <div className="mb-2 flex items-baseline justify-between gap-3">
            <h3 id={`${section.anchor}-titulo`} tabIndex={-1} className="text-base font-semibold focus:outline-none">
              {section.title}
            </h3>
            {withIndex ? (
              <Jump target={INDEX_ANCHOR} className="shrink-0 text-xs text-muted underline hover:text-ink">
                Ir al índice
              </Jump>
            ) : null}
          </div>
          <div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-2">
            {section.tables.map((table) => (
              <Table key={table.anchor} table={table} initiallyOpen={initiallyOpen} />
            ))}
          </div>
        </section>
      ))}

      {view.unavailable.length > 0 ? (
        <section id={UNAVAILABLE_ANCHOR} aria-labelledby={`${UNAVAILABLE_ANCHOR}-titulo`} className="mt-8 scroll-mt-4">
          <h3 id={`${UNAVAILABLE_ANCHOR}-titulo`} tabIndex={-1} className="mb-2 text-base font-semibold focus:outline-none">
            No disponible
          </h3>
          <dl className="divide-y divide-line rounded-lg border border-line bg-surface">
            {view.unavailable.map((item) => (
              <div key={item.id} className="px-3 py-2">
                <dt className="text-sm font-medium">{item.title}</dt>
                {item.reason ? <dd className="text-sm text-muted">{item.reason}</dd> : null}
              </div>
            ))}
          </dl>
        </section>
      ) : null}

      {view.notes.length > 0 ? (
        <section aria-labelledby={NOTE_ID} className="mt-8 border-t border-line pt-4 text-sm text-muted">
          <h3 id={NOTE_ID} className="mb-1 text-sm font-semibold text-ink">
            Nota metodológica de jugadores
          </h3>
          <div className="max-w-prose space-y-1.5 leading-relaxed">
            {view.notes.map((note, index) => (
              <p key={index}>{note}</p>
            ))}
          </div>
        </section>
      ) : null}
    </section>
  );
}
