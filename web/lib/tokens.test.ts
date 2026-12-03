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
