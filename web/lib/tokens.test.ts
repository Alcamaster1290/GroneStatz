import { readFileSync } from "fs";
import { join } from "path";
import { contrast } from "./format";

const css = readFileSync(join(__dirname, "..", "app", "globals.css"), "utf8");

/** Los colores `#rrggbb` de un bloque de tokens. */
function tokens(block: string): Record<string, string> {
  const result: Record<string, string> = {};
  for (const match of block.matchAll(/--([a-z0-9-]+):\s*(#[0-9a-fA-F]{6})\s*;/g)) result[match[1]] = match[2];
  return result;
}
const darkStart = css.indexOf("prefers-color-scheme: dark");
const darkBlock = css.slice(darkStart, darkStart + css.slice(darkStart).indexOf("}"));
const light = tokens(css.slice(0, darkStart));
const dark = tokens(darkBlock);
const night = { ...light, ...dark };

describe("colores de «Goles − xG»", () => {
  it.each(["win", "loss", "warn"])("el token --%s existe en claro y en oscuro", (name) => {
    expect(light[name]).toBeDefined();
    expect(dark[name]).toBeDefined();
  });
  it.each(["win", "loss", "warn"])("--%s tiene al menos 3:1 sobre la tarjeta y el fondo, en ambos temas", (name) => {
    for (const background of ["surface", "bg", "wash"]) {
      expect(contrast(light[name], light[background])).toBeGreaterThanOrEqual(3);
      expect(contrast(night[name], night[background])).toBeGreaterThanOrEqual(3);
    }
  });
});

describe("colores del podio", () => {
  const MEDALS = ["medal-gold", "medal-silver", "medal-bronze"];
  it.each(MEDALS)("--%s (contorno y rótulo) tiene al menos 4,5:1 sobre la tarjeta, el fondo y el lavado, en ambos temas", (name) => {
    expect(light[name]).toBeDefined();
    expect(dark[name]).toBeDefined();
    for (const background of ["surface", "bg", "wash"]) {
      expect(contrast(light[name], light[background])).toBeGreaterThanOrEqual(4.5);
      expect(contrast(night[name], night[background])).toBeGreaterThanOrEqual(4.5);
    }
  });
  it.each(["medal-gold-fill", "medal-gold-hi", "medal-gold-deep", "medal-silver-fill", "medal-bronze-fill"])("el relleno decorativo --%s existe en claro y en oscuro", (name) => {
    expect(light[name]).toBeDefined();
    expect(dark[name]).toBeDefined();
  });
  /** `color-mix(in srgb, medalla 14%, tarjeta)`: el fondo de cada escalón del podio. */
  const mix = (medal: string, base: string): string =>
    "#" + [1, 3, 5].map((i) => Math.round(parseInt(medal.slice(i, i + 2), 16) * 0.14 + parseInt(base.slice(i, i + 2), 16) * 0.86).toString(16).padStart(2, "0")).join("");
  it.each(MEDALS)("el número y los puntos de un escalón (%s) se leen sobre su fondo teñido, en ambos temas", (name) => {
    for (const [theme, tokensOfTheme] of [["claro", light], ["oscuro", night]] as const) {
      const step = mix(tokensOfTheme[name], tokensOfTheme.surface);
      expect([theme, contrast(tokensOfTheme.ink, step) >= 4.5]).toEqual([theme, true]);
      expect([theme, contrast(tokensOfTheme.muted, step) >= 4.5]).toEqual([theme, true]);
    }
  });
});

describe("animaciones del podio", () => {
  const withoutComments = css.replace(/\/\*[\s\S]*?\*\//g, "");
  /** Cada clase `.podium-*` con su declaración `animation`. */
  const animated = [...withoutComments.matchAll(/(\.podium-[a-z]+)\s*\{([^}]*)\}/g)].flatMap((match) => {
    const declaration = /(?:^|[;\s])animation:\s*([^;]+);/.exec(match[2]);
    return declaration && declaration[1].trim() !== "none !important" ? [{ selector: match[1], value: declaration[1].trim() }] : [];
  });
  /** Parte por las comas de primer nivel (las de `cubic-bezier(...)` no cuentan). */
  const topLevel = (value: string): string[] => {
    const parts: string[] = [];
    let depth = 0;
    let current = "";
    for (const char of value) {
      if (char === "(") depth += 1;
      if (char === ")") depth -= 1;
      if (char === "," && depth === 0) {
        parts.push(current.trim());
        current = "";
      } else current += char;
    }
    return [...parts, current.trim()];
  };
  const milliseconds = (text: string): number => (text.endsWith("ms") ? parseFloat(text) : parseFloat(text) * 1000);
  /** Cuándo termina una animación: espera + duración × repeticiones (la primera hora es la duración y la segunda la espera, como en la forma abreviada). */
  const endsAt = (item: string): number => {
    const times = item.replace(/\([^)]*\)/g, "").split(/\s+/).filter((token) => /^\d+(\.\d+)?m?s$/.test(token));
    const count = item.replace(/\([^)]*\)/g, "").split(/\s+/).find((token) => /^\d+$/.test(token));
    return milliseconds(times[1] ?? "0ms") + milliseconds(times[0]) * (count ? Number(count) : 1);
  };

  it("hay animaciones del podio y ninguna es un bucle infinito", () => {
    expect(animated.length).toBeGreaterThanOrEqual(7);
    expect(withoutComments.slice(withoutComments.indexOf(".podium-step"))).not.toMatch(/infinite/);
  });
  it("todas terminan antes de 9 s, contando la espera y las repeticiones", () => {
    const ends = animated.flatMap(({ selector, value }) => topLevel(value).map((item) => ({ selector, item, end: endsAt(item) })));
    expect(ends.length).toBeGreaterThanOrEqual(8); // la corona lleva dos (caída y pulso)
    for (const { selector, item, end } of ends) expect([selector, item, end > 0 && end < 9000]).toEqual([selector, item, true]);
  });
  it("los fotogramas solo mueven `transform` y `opacity` (nada que cambie la maquetación)", () => {
    const keyframes = [...withoutComments.matchAll(/@keyframes (podium-[a-z]+)\s*\{((?:[^{}]*\{[^}]*\})*)\s*\}/g)];
    expect(keyframes.length).toBeGreaterThanOrEqual(7);
    for (const [, name, body] of keyframes) {
      const properties = [...body.matchAll(/([a-z-]+)\s*:/g)].map((match) => match[1]);
      expect([name, properties.every((property) => property === "transform" || property === "opacity")]).toEqual([name, true]);
    }
  });
  it("cada animación que se usa tiene sus fotogramas", () => {
    const defined = new Set([...withoutComments.matchAll(/@keyframes (podium-[a-z]+)/g)].map((match) => match[1]));
    for (const { value } of animated) for (const item of topLevel(value)) expect(defined.has(item.split(/\s+/)[0])).toBe(true);
  });
  it("con «reducir movimiento» cada clase animada se apaga del todo y el podio queda quieto", () => {
    const reduced = [...withoutComments.matchAll(/@media \(prefers-reduced-motion: reduce\)\s*\{([\s\S]*?)\n\}/g)].map((match) => match[1]).join("\n");
    expect(reduced).toMatch(/animation:\s*none\s*!important/);
    for (const { selector } of animated) expect([selector, reduced.includes(selector)]).toEqual([selector, true]);
  });
});

describe("barra de navegación pendiente", () => {
  const withoutComments = css.replace(/\/\*[\s\S]*?\*\//g, "");
  const rules = (selector: string): string => [...withoutComments.matchAll(/([^{}]+)\{([^{}]*)\}/g)].filter((match) => match[1].trim() === selector).map((match) => match[2]).join("\n");

  it("el acento (el color de la barra) tiene al menos 3:1 sobre el fondo, la tarjeta y el lavado, en ambos temas: es un indicador no textual", () => {
    for (const background of ["bg", "surface", "wash"]) {
      expect([background, contrast(light.accent, light[background]) >= 3]).toEqual([background, true]);
      expect([background, contrast(night.accent, night[background]) >= 3]).toEqual([background, true]);
    }
  });
  it("es fija, de 2 px, por encima del encabezado y no atrapa clics", () => {
    const base = rules(".nav-progress");
    expect(base).toMatch(/position:\s*fixed/);
    expect(base).toMatch(/height:\s*2px/);
    expect(base).toMatch(/pointer-events:\s*none/);
    expect(base).toMatch(/background:\s*var\(--accent\)/);
    expect(Number(/z-index:\s*(\d+)/.exec(base)?.[1])).toBeGreaterThanOrEqual(50);
  });
  it("solo anima `transform` y `opacity`", () => {
    for (const selector of [".nav-progress", '.nav-progress[data-phase="finishing"]']) {
      const transition = /transition:\s*([^;]+);/.exec(rules(selector))?.[1] ?? "";
      const properties = transition.replace(/\([^)]*\)/g, "").split(",").map((part) => part.trim().split(/\s+/)[0]);
      expect([selector, properties.every((property) => property === "transform" || property === "opacity" || property === "none")]).toEqual([selector, true]);
    }
  });
  it("con «reducir movimiento» queda quieta a ancho completo y con opacidad media mientras espera", () => {
    const reduced = [...withoutComments.matchAll(/@media \(prefers-reduced-motion: reduce\)\s*\{([\s\S]*?)\n\}/g)].map((match) => match[1]).join("\n");
    expect(reduced).toMatch(/\.nav-progress\[data-phase="showing"\]\s*\{[^}]*scaleX\(1\)\s*!important[^}]*opacity:\s*0\.5/);
  });
});

describe("alineación estimada sobre la cancha", () => {
  /** Los `--cmp-*` viven en un bloque posterior al de los demás tokens: se leen aparte, con el mismo método. */
  const cmpStart = css.indexOf("--cmp-1:");
  const cmpDarkStart = css.indexOf("prefers-color-scheme: dark", cmpStart);
  const cmpLight = { ...light, ...tokens(css.slice(cmpStart, cmpDarkStart)) };
  const cmpNight = { ...night, ...tokens(css.slice(cmpDarkStart, cmpDarkStart + css.slice(cmpDarkStart).indexOf("}"))) };
  const CMP = ["cmp-1", "cmp-2", "cmp-3", "cmp-4"];

  it("el contorno discontinuo y el apellido (tinta) se ven sobre el césped: al menos 4,5:1 en ambos temas, con cualquier relleno de club debajo", () => {
    expect(light.pitch).toBeDefined();
    expect(night.pitch).toBeDefined();
    expect(contrast(light.ink, light.pitch)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(night.ink, night.pitch)).toBeGreaterThanOrEqual(4.5);
  });
  it.each(CMP)("el color de respaldo --%s (club sin color propio o confundible) tiene al menos 3:1 sobre el césped, en ambos temas", (name) => {
    expect(cmpLight[name]).toBeDefined();
    expect(cmpNight[name]).toBeDefined();
    expect(contrast(cmpLight[name], cmpLight.pitch)).toBeGreaterThanOrEqual(3);
    expect(contrast(cmpNight[name], cmpNight.pitch)).toBeGreaterThanOrEqual(3);
  });
});

describe("tema elegido con el botón", () => {
  /** El bloque `:root[data-theme="dark"]` que sigue a cada bloque de oscuro del sistema: tiene que llevar los mismos valores (si no, el botón y el sistema se verían distintos). */
  function attributeBlock(from: number): Record<string, string> {
    const start = css.indexOf(':root[data-theme="dark"]', from);
    expect(start).toBeGreaterThan(from);
    return tokens(css.slice(start, start + css.slice(start).indexOf("}")));
  }

  it("el oscuro del botón lleva los mismos tokens que el oscuro del sistema", () => {
    expect(Object.keys(dark).length).toBeGreaterThan(20);
    expect(attributeBlock(darkStart)).toEqual(dark);
  });

  it("lo mismo en los colores de comparación", () => {
    const cmpDarkStart = css.indexOf("prefers-color-scheme: dark", css.indexOf("--cmp-1:"));
    const system = tokens(css.slice(cmpDarkStart, cmpDarkStart + css.slice(cmpDarkStart).indexOf("}")));
    expect(Object.keys(system)).toHaveLength(8);
    expect(attributeBlock(cmpDarkStart)).toEqual(system);
  });

  it("el oscuro del sistema solo vale mientras no haya un tema fijado (respaldo sin JavaScript)", () => {
    expect(css.slice(darkStart, darkStart + 80)).toContain(":root:not([data-theme])");
  });

  it("cada tema declara su color-scheme (barras de desplazamiento y controles nativos)", () => {
    expect(css.slice(0, darkStart)).toMatch(/color-scheme:\s*light/);
    const start = css.indexOf(':root[data-theme="dark"]');
    expect(css.slice(start, start + 120)).toMatch(/color-scheme:\s*dark/);
  });
});
