import { renderToStaticMarkup } from "react-dom/server";
import EstimatedXI from "./EstimatedXI";
import type { XiPlayer } from "@/lib/xi";

/** Once titulares de una tabla cualquiera: lo que se mide aquí es el marcado, no dónde caen los puntos. */
const xi = (prefix: string): XiPlayer[] =>
  Array.from({ length: 11 }, (_, seq) => ({ key: `${prefix}${seq}`, seq, shirt: seq + 1, name: `${prefix} Nombre Apellido${seq}`, x: 9 + seq * 7, y: 15 + ((seq * 17) % 70) }));

/** La tabla real de la API: los lugares 5 a 10 caen juntos en el centro (x de 47 a 65, y de 47 a 58). */
const REAL: [number, number][] = [[9.2, 49.6], [43.7, 20.0], [31.7, 40.9], [31.9, 60.6], [44.9, 71.5], [47.2, 48.5], [48.2, 49.0], [56.5, 47.1], [58.9, 51.6], [61.2, 58.2], [64.5, 50.9]];
/** Los apellidos de los once titulares de cada club en un partido real de Liga 2 (el de ADA Jaén contra Carlos A. Mannucci), en el orden de la ficha. */
const SURNAMES = {
  L: ["Villalta", "Grandillo", "Perea", "Ratto", "Ruiz", "Acevedo", "Yllescas", "Marina", "Tecilla", "Maciel", "Franco"],
  V: ["Salazar", "Aparicio", "Murillo", "Acosta", "Murillo", "Muñoz", "Fernández", "Caballero", "Montalva", "Chicoma", "Valladares"],
};
const real = (prefix: "L" | "V"): XiPlayer[] => REAL.map(([x, y], seq) => ({ key: `${prefix}${seq}`, seq, shirt: seq + 1, name: `Nombre ${SURNAMES[prefix][seq]}`, x, y }));

const html = (home: XiPlayer[] | null, away: XiPlayer[] | null) => renderToStaticMarkup(<EstimatedXI home={{ name: "Club Local", xi: home }} away={{ name: "Club Visita", xi: away }} />);
/** Los SVG del marcado, uno por club. */
const svgs = (markup: string): string[] => markup.split("<svg").slice(1).map((svg) => svg.slice(0, svg.indexOf("</svg>")));
/** Los centros de los puntos de un SVG (los círculos de radio 10: el resto de la cancha tiene otros radios). */
const centers = (svg: string): [number, number][] => [...svg.matchAll(/<circle cx="([\d.]+)" cy="([\d.]+)" r="10"/g)].map((match) => [Number(match[1]), Number(match[2])]);

describe("EstimatedXI", () => {
  it("rotula la estimación, dibuja los once de cada club y trae la lista de texto con el orden de la ficha", () => {
    const markup = html(xi("L"), xi("V"));
    expect(markup).toContain("Estimación.");
    expect(markup).toContain("Posiciones aproximadas de los titulares, deducidas del orden en que aparecen en la ficha del partido");
    expect(markup).toContain("No son datos registrados ni indican una formación"); // el humo de la web (scripts/smoke_web.py) busca esta frase exacta
    expect(markup).toContain("las once posiciones son las mismas en todos los partidos y solo cambia quién ocupa cada lugar de la lista");
    expect(markup).toContain("En pruebas con Liga 1, un jugador quedó en promedio a unos 10 m de su posición media real; la mitad, a menos de 10 m.");
    expect(markup).not.toMatch(/6 a 8|error típico/); // eran errores por eje, no la distancia al sitio verdadero: la cifra engañaba
    expect(markup).toContain("Contorno discontinuo: posición estimada");
    expect(markup.match(/stroke-dasharray="4 2.28"/g)).toHaveLength(22); // cada punto, con el trazo discontinuo que lo distingue de un dato registrado
    expect(markup.match(/<li /g)).toHaveLength(22); // la lista equivalente: once por club
    const order = [...markup.matchAll(/L Nombre Apellido(\d+)/g)].map((match) => Number(match[1]));
    expect(order.slice(0, 11)).toEqual([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
    expect(markup).toContain("<details");
  });

  it("una cancha por club, cada una con el nombre del club como título y su propio nombre accesible", () => {
    const markup = html(xi("L"), xi("V"));
    const [first, second] = svgs(markup);
    expect(svgs(markup)).toHaveLength(2);
    expect(markup).toMatch(/<h3[^>]*><span[^>]*><\/span> Club Local<\/h3>/);
    expect(markup).toMatch(/<h3[^>]*><span[^>]*><\/span> Club Visita<\/h3>/);
    expect(first).toMatch(/role="img"[^>]*aria-label="Alineación estimada de Club Local: posiciones aproximadas de sus once titulares, no registradas ni indicativas de una formación; son las mismas en todos los partidos y solo cambia quién ocupa cada lugar\./);
    expect(second).toMatch(/role="img"[^>]*aria-label="Alineación estimada de Club Visita: posiciones aproximadas de sus once titulares, no registradas ni indicativas de una formación; son las mismas en todos los partidos y solo cambia quién ocupa cada lugar\./);
    expect(first.match(/stroke-dasharray/g)).toHaveLength(11);
    expect(second.match(/stroke-dasharray/g)).toHaveLength(11);
    expect(first).not.toContain("V Nombre");
    expect(second).not.toContain("L Nombre");
  });

  it("dos columnas desde 1024 px (lg) y una sola por debajo", () => {
    expect(html(xi("L"), xi("V"))).toContain("grid max-w-[760px] grid-cols-1 gap-6 xl:max-w-none xl:grid-cols-2");
  });

  it("sin formación ni líneas entre jugadores: ninguna cifra de formación, ni «≈», ni envolvente, ni polilíneas, ni animación", () => {
    const markup = html(xi("L"), xi("V"));
    expect(markup).not.toMatch(/\d-\d-\d/);
    expect(markup).not.toContain("≈");
    expect(markup).not.toMatch(/<polygon|<polyline/);
    expect(markup).not.toMatch(/transition|animat/i);
    expect(markup).not.toMatch(/forma del equipo/i);
  });

  it("no nombra la fuente de los datos en nada visible ni en el HTML", () => {
    expect(html(xi("L"), xi("V"))).not.toMatch(/dechalaca|sofascore/i);
  });

  it("ya no hay selector de equipo, ni leyenda de colores por club, ni rótulo «ataca …»", () => {
    const markup = html(xi("L"), xi("V"));
    expect(markup).not.toContain("Equipos a mostrar");
    expect(markup).not.toContain("aria-pressed");
    expect(markup).not.toContain("<button");
    expect(markup).not.toMatch(/ataca Club|← ataca/);
    expect(markup).toContain("Cada club se dibuja atacando hacia la derecha.");
  });

  it("los dos clubes comparten orientación (ataque hacia la derecha): con la misma tabla caen en los mismos lugares y el arquero queda a la izquierda en las dos", () => {
    const [first, second] = svgs(html(real("L"), real("V"))).map(centers);
    expect(first).toEqual(second);
    for (const dots of [first, second]) {
      expect(dots[0][0]).toBeLessThan(dots[1][0]);
      expect(dots[0][0]).toBeLessThan(525 / 4); // el arquero (x = 9) pegado a su arco, a la izquierda
    }
  });

  it("con la tabla real, los puntos de cada cancha no se tapan entre sí: sus centros quedan al menos a un diámetro", () => {
    for (const svg of svgs(html(real("L"), real("V")))) {
      const dots = centers(svg);
      expect(dots).toHaveLength(11);
      for (const [i, first] of dots.entries()) for (const second of dots.slice(i + 1)) expect(Math.hypot(first[0] - second[0], first[1] - second[1])).toBeGreaterThanOrEqual(20);
    }
  });

  it("a 600 px de ancho (una cancha por club a 1280 px) el apellido mide al menos 10,5 px y el dorsal al menos 10 px, según el marcado", () => {
    const [svg] = svgs(html(real("L"), null));
    const viewWidth = Number(/viewBox="[-\d.]+ [-\d.]+ ([\d.]+) [\d.]+"/.exec(svg)![1]);
    const pixels = (weight: number) => [...svg.matchAll(new RegExp(`font-size="([\\d.]+)" font-weight="${weight}"`, "g"))].map((match) => (Number(match[1]) * 600) / viewWidth);
    const labels = pixels(600);
    const dorsals = pixels(700);
    expect(labels.length).toBeGreaterThan(0);
    expect(dorsals).toHaveLength(11);
    for (const px of labels) expect(px).toBeGreaterThanOrEqual(10.5);
    for (const px of dorsals) expect(px).toBeGreaterThanOrEqual(10);
  });

  it("con la tabla real y apellidos reales caben los once del local y al menos diez del visitante (junto al punto: debajo, encima, al lado o en una esquina)", () => {
    // cada apellido es un texto de peso 600; los dorsales (700) y la lista no cuentan. En el visitante el «Fernández» del lugar 6 (el más apretado) no cabe y se omite.
    const [home, away] = svgs(html(real("L"), real("V"))).map((svg) => (svg.match(/font-weight="600"/g) ?? []).length);
    expect(home).toBe(11);
    expect(away).toBeGreaterThanOrEqual(10);
  });

  it("cada punto lleva su nombre completo y dorsal como texto emergente, rotulado como estimado", () => {
    const markup = html(xi("L"), null);
    expect(markup.match(/<title>/g)).toHaveLength(11);
    expect(markup).toContain("<title>L Nombre Apellido3, dorsal 4 (posición estimada)</title>");
  });

  it("si un club no tiene estimación se dibuja solo el otro y se dice cuál falta", () => {
    const markup = html(xi("L"), null);
    expect(svgs(markup)).toHaveLength(1);
    expect(markup.match(/stroke-dasharray="4 2.28"/g)).toHaveLength(11);
    expect(markup.match(/<li /g)).toHaveLength(11);
    expect(markup).not.toContain("xl:grid-cols-2");
    expect(markup).toContain("No se pudo estimar la alineación de Club Visita.");
    expect(markup).toContain('aria-label="Alineación estimada de Club Local:');
    expect(markup).not.toContain("Club Visita</h3>");
  });

  it("sin estimación de ningún club no pinta nada (ni aviso vacío)", () => {
    expect(html(null, null)).toBe("");
  });

  it("usa los colores que recibe para los puntos y los títulos", () => {
    const markup = renderToStaticMarkup(<EstimatedXI home={{ name: "A", xi: xi("L") }} away={{ name: "B", xi: xi("V") }} colors={{ home: "#cc0000", away: "#e6e879" }} />);
    expect(markup.match(/fill="#cc0000"/g)).toHaveLength(11);
    expect(markup.match(/fill="#e6e879"/g)).toHaveLength(11);
  });

  it("un dorsal ausente deja el punto sin número y la lista con un guion", () => {
    const withoutShirt = xi("L").map((player, index) => (index === 3 ? { ...player, shirt: null } : player));
    const markup = html(withoutShirt, null);
    expect(markup).toContain("–</span>L Nombre Apellido3");
    expect(markup.match(/font-weight="700"/g)).toHaveLength(10);
  });
});
