import { readFileSync, readdirSync, statSync } from "fs";
import { join, relative } from "path";

/**
 * Guardia de la regla de scroll: un control que cambia la vista de la misma página (orden, paginación, filtros, quitar o agregar a una comparación, cambiar de temporada) no manda
 * al inicio de la página. Lee el código fuente, así que NO prueba el navegador (eso se mide en el navegador); vigila que nadie quite `scroll={false}` de un control conocido.
 *
 * Qué no puede ver: un enlace de control nuevo con un nombre de función nuevo. Para ese caso está la lista de archivos «solo de controles» (todos sus `Link` lo son) y los patrones de
 * `CONTROL_HREF`, que son los nombres que ya usa el código (`sortHref`, `peersHref`…). Un enlace a otra entidad (ficha, partido, menú) NO debe llevar `scroll={false}`: por eso los
 * patrones son estrechos y la guardia solo exige, nunca prohíbe.
 */

const WEB = join(__dirname, "..");

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return sources(path);
    return name.endsWith(".tsx") ? [path] : [];
  });
}

const FILES = [...sources(join(WEB, "app")), ...sources(join(WEB, "components"))].map((path) => ({ path, name: relative(WEB, path).replace(/\\/g, "/"), text: readFileSync(path, "utf8") }));

interface LinkTag {
  file: string;
  line: number;
  tag: string;
}

/** Las etiquetas de apertura `<Link …>` de un archivo: se cierran en el primer `>` fuera de llaves (dentro de ellas hay flechas `=>` y comparaciones). */
function linkTags(file: string, text: string): LinkTag[] {
  const tags: LinkTag[] = [];
  for (const match of text.matchAll(/<Link\b/g)) {
    let depth = 0;
    let end = match.index! + match[0].length;
    for (; end < text.length; end++) {
      const char = text[end];
      if (char === "{") depth++;
      else if (char === "}") depth--;
      else if (char === ">" && depth === 0) break;
    }
    tags.push({ file, line: text.slice(0, match.index).split("\n").length, tag: text.slice(match.index, end + 1) });
  }
  return tags;
}

const LINKS = FILES.flatMap((file) => linkTags(file.name, file.text));
const where = (link: LinkTag) => `${link.file}:${link.line}`;
const keepsScroll = (link: LinkTag) => /\bscroll=\{(false|scroll)\}/.test(link.tag);

/** Archivos cuyos `Link` son todos controles de la vista (limpiar filtros, paginar, elegir temporada, agregar o quitar de la comparación). */
const CONTROL_ONLY_FILES = [
  "components/Pagination.tsx",
  "components/Pills.tsx",
  "components/ShortlistPeers.tsx",
  "components/TeamHistory.tsx",
  "components/MatchFilters.tsx",
  "components/PlayerFilters.tsx",
  "components/competitions/CompetitionFilters.tsx",
];

/** Formas del `href` de un control en el resto de archivos (empiezan justo tras `href={`, así no tocan los enlaces a una ficha). */
const CONTROL_HREF = [
  /\bhref=\{\(?\s*(sortHref|pageHref|peersHref|without|only|next|removeHref|swap|clear)\b/,
  /\bhref=\{hrefFor\((page|item\.season)\b/,
];

describe("los controles de la vista conservan el scroll", () => {
  it("lee el código fuente (si esto falla, la guardia está vacía)", () => {
    expect(FILES.length).toBeGreaterThan(40);
    expect(LINKS.length).toBeGreaterThan(80);
  });

  it.each(CONTROL_ONLY_FILES)("%s: todos sus Link llevan scroll={false}", (name) => {
    const links = LINKS.filter((link) => link.file === name);
    expect(links.length).toBeGreaterThan(0);
    expect(links.filter((link) => !keepsScroll(link)).map(where)).toEqual([]);
  });

  it("los Link con el href de un control conocido (ordenar, paginar, quitar, agregar, intercambiar, limpiar) llevan scroll={false}", () => {
    const controls = LINKS.filter((link) => CONTROL_HREF.some((pattern) => pattern.test(link.tag)));
    // Hoy son 17; si bajan de 15 es que los patrones ya no reconocen el código y la guardia no vigila nada.
    expect(controls.length).toBeGreaterThanOrEqual(15);
    expect(controls.filter((link) => !keepsScroll(link)).map(where)).toEqual([]);
  });

  it("las pastillas y pestañas conservan el scroll por omisión, y solo el selector de liga del encabezado lo desactiva", () => {
    const pills = FILES.find((file) => file.name === "components/Pills.tsx")!;
    expect(pills.text).toMatch(/\bkeepScroll = true,/);
    const optOut = FILES.filter((file) => file !== pills && /\bkeepScroll=\{false\}/.test(file.text)).map((file) => file.name); // Pills.tsx lo nombra en su comentario
    expect(optOut).toEqual(["components/competitions/LeagueSelector.tsx"]);
  });

  it("cada router.push o router.replace pasa { scroll: false }", () => {
    const calls = FILES.flatMap((file) => [...file.text.matchAll(/\brouter\.(push|replace)\(/g)].map((match) => ({ file: file.name, statement: file.text.slice(match.index, file.text.indexOf(";", match.index)) })));
    expect(calls.length).toBeGreaterThanOrEqual(2); // AutoSubmit y KeepScrollForms
    expect(calls.filter((call) => !call.statement.includes("scroll: false")).map((call) => call.file)).toEqual([]);
  });

  it("el layout monta KeepScrollForms (los formularios GET de la misma página no recargan ni suben)", () => {
    const layout = FILES.find((file) => file.name === "app/layout.tsx")!;
    expect(layout.text).toMatch(/<KeepScrollForms\s*\/>/);
  });
});
