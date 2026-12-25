/** Un campo de formulario tal como lo da `FormData`: nombre y valor (texto, o un archivo que aquí no cuenta). */
export type FormEntry = readonly [string, unknown];

/**
 * La URL que arma un formulario GET: `ruta?campo=valor&…`. Los campos vacíos se omiten (la URL queda como las de los enlaces de la app, sin `q=&equipo=`), los repetidos se conservan
 * en su orden (casillas con el mismo nombre) y los archivos no cuentan. Nombres y valores se codifican igual que en `href` de `lib/query`.
 */
export function formHref(path: string, entries: Iterable<FormEntry>): string {
  const query: string[] = [];
  for (const [name, value] of entries) {
    if (typeof value !== "string" || value === "") continue;
    query.push(`${encodeURIComponent(name)}=${encodeURIComponent(value)}`);
  }
  return query.length > 0 ? `${path}?${query.join("&")}` : path;
}

/**
 * Adonde llevaría un formulario GET si es un control de la vista que ya se está mirando (filtros, buscador, comparar…): la misma página, en el mismo origen. Ahí conviene navegar sin
 * mover el scroll. Si envía a otra página u otro origen es navegación (empieza arriba, como un enlace a otra ficha) y devuelve `null`.
 * Como el navegador en un GET, la consulta que traiga la acción se descarta: manda la de los campos. `actionUrl` puede ser relativa o vacía (se resuelve contra `pageUrl`).
 */
export function sameViewHref(actionUrl: string, pageUrl: string, entries: Iterable<FormEntry>): string | null {
  try {
    const page = new URL(pageUrl);
    const action = new URL(actionUrl, page);
    if (action.origin !== page.origin || action.pathname !== page.pathname) return null;
    return formHref(action.pathname, entries);
  } catch {
    return null;
  }
}
