import { LABEL_CHAR_WIDTH, LABEL_MAX_CHARS, NET_PITCH, clipName, companionParams, connectionLabel, edgeStyle, edgeWidth, netPoint, networkLayout, networkMates, parseCompanions, peersHref, pointsPair, synergyText, toggledVs, zoneText, zoneVerdict } from "./teammates";

describe("netPoint", () => {
  it("el arco rival queda arriba y la derecha del que ataca, a la derecha del dibujo", () => {
    expect(netPoint({ x: 100, y: 0 })).toEqual({ cx: NET_PITCH.width, cy: 0 }); // delantero por la derecha: arriba a la derecha
    expect(netPoint({ x: 0, y: 100 })).toEqual({ cx: 0, cy: NET_PITCH.height }); // defensa por la izquierda: abajo a la izquierda
    expect(netPoint({ x: 50, y: 50 })).toEqual({ cx: NET_PITCH.width / 2, cy: NET_PITCH.height / 2 });
  });
  it("una posición fuera de la cancha se recorta al borde", () => {
    expect(netPoint({ x: 140, y: -5 })).toEqual({ cx: NET_PITCH.width, cy: 0 });
  });
});

describe("edgeWidth", () => {
  it("va de 1 a 5 según los minutos juntos frente al que más tiene", () => {
    expect(edgeWidth(0, 1000)).toBe(1);
    expect(edgeWidth(1000, 1000)).toBe(5);
    expect(edgeWidth(250, 1000)).toBeCloseTo(3, 5);
    expect(edgeWidth(5, 0)).toBe(1);
  });
});

describe("synergyText", () => {
  const base = { n_with: 20, n_one: 8 };
  it("dice el signo, la unidad y el intervalo", () => {
    expect(synergyText({ ...base, synergy: 0.41, synergy_low: -0.3, synergy_high: 1.12 })).toBe("+0,41 puntos por partido sobre lo esperado (de −0,30 a +1,12)");
    expect(synergyText({ ...base, synergy: -0.34, synergy_low: -0.57, synergy_high: -0.1 })).toContain("−0,34 puntos");
  });
  it("sin sinergia explica por qué", () => {
    expect(synergyText({ n_with: 31, n_one: 0, synergy: null, synergy_low: null, synergy_high: null })).toContain("Casi nunca jugó uno sin el otro");
    expect(synergyText({ n_with: 31, n_one: 1, synergy: null, synergy_low: null, synergy_high: null })).toContain("Pocos partidos");
  });
});

describe("pointsPair y zoneText", () => {
  it("juntos y uno solo, con un guion si falta", () => {
    expect(pointsPair({ pts_with: 2.03, pts_one: 3 })).toBe("2,03 / 3,00");
    expect(pointsPair({ pts_with: 2, pts_one: null })).toBe("2,00 / —");
  });
  it("la distancia y el solapamiento, lo que haya", () => {
    expect(zoneText({ distance_m: 33.2, heat_overlap: 0.25 })).toBe("33 m entre sí · 25 % de solapamiento");
    expect(zoneText({ distance_m: null, heat_overlap: 0.5 })).toBe("50 % de solapamiento");
    expect(zoneText({ distance_m: null, heat_overlap: null })).toBe("sin posición media");
  });
  it("cerca y solapados comparten zona; lejos o distintos se reparten el campo", () => {
    expect(zoneVerdict({ distance_m: 16, heat_overlap: 0.72 })).toBe("Ocupan la misma zona");
    expect(zoneVerdict({ distance_m: 61, heat_overlap: 0.01 })).toBe("Se reparten el campo");
    expect(zoneVerdict({ distance_m: 29, heat_overlap: 0.52 })).toBe("Zonas cercanas");
    expect(zoneVerdict({ distance_m: null, heat_overlap: 0.5 })).toBeNull();
  });
});

describe("parseCompanions", () => {
  it("sin parámetros: toda la carrera, los parecidos sugeridos, nada buscado", () => {
    expect(parseCompanions({})).toEqual({ scope: "carrera", vs: null, search: "", list: [] });
  });
  it("lee alcance, elección, búsqueda y lista corta", () => {
    expect(parseCompanions({ alcance: "temporada", vs: "5,7,5", buscar: "  casti ", lista: "9,x,12" })).toEqual({ scope: "temporada", vs: [5, 7], search: "casti", list: [9, 12] });
  });
  it("una elección vacía es comparar con nadie; no pasa de cinco; lo inválido se ignora", () => {
    expect(parseCompanions({ vs: "" }).vs).toEqual([]);
    expect(parseCompanions({ vs: "1,2,3,4,5,6,7" }).vs).toEqual([1, 2, 3, 4, 5]);
    expect(parseCompanions({ alcance: "siempre", vs: "a,-3,0,2.5" })).toMatchObject({ scope: "carrera", vs: [] });
  });
});

describe("enlaces", () => {
  it("conservan la temporada y solo llevan lo que se aparta del valor por defecto", () => {
    expect(peersHref("/jugadores/1-x", 2026, { scope: "carrera", vs: null, search: "", list: [] })).toBe("/jugadores/1-x?season=2026#parecidos");
    expect(peersHref("/jugadores/1-x", 2026, { scope: "temporada", vs: [5, 7], search: "ca", list: [9] })).toBe("/jugadores/1-x?season=2026&alcance=temporada&vs=5%2C7&buscar=ca&lista=9#parecidos");
  });
  it("una elección vacía se conserva (comparar con nadie)", () => {
    expect(companionParams({}, { scope: "carrera", vs: [], search: "", list: [] }).vs).toBe("-");
    expect(parseCompanions({ vs: "-" }).vs).toEqual([]);
  });
  it("agregar o quitar uno parte de los sugeridos y no pasa de cinco", () => {
    expect(toggledVs(null, [1, 2, 3], 2)).toEqual([1, 3]);
    expect(toggledVs(null, [1, 2, 3], 9)).toEqual([1, 2, 3, 9]);
    expect(toggledVs([4], [1, 2, 3], 4)).toEqual([]);
    expect(toggledVs([1, 2, 3, 4, 5], [], 6)).toEqual([1, 2, 3, 4, 5]);
  });
});

describe("networkLayout", () => {
  const box = { width: 340, height: 300, rx: 88, ry: 108 };
  it("sin compañeros no hay nodos; con uno va arriba del centro", () => {
    expect(networkLayout(0, box)).toEqual([]);
    const [only] = networkLayout(1, box);
    expect(only.x).toBeCloseTo(170, 6);
    expect(only.y).toBeCloseTo(150 - 108, 6);
  });
  it("reparte los nodos en una elipse alrededor del centro, empezando arriba y en sentido horario", () => {
    const nodes = networkLayout(4, box);
    expect(nodes[0].x).toBeCloseTo(170, 6); // arriba
    expect(nodes[1].x).toBeCloseTo(170 + 88, 6); // derecha
    expect(nodes[1].y).toBeCloseTo(150, 6);
    expect(nodes[2].y).toBeCloseTo(150 + 108, 6); // abajo
    expect(nodes[3].x).toBeCloseTo(170 - 88, 6); // izquierda
  });
  it("todo nodo y su rótulo caben en el recuadro, con 12 compañeros y nombres largos", () => {
    for (const count of [1, 2, 3, 5, 8, 12]) {
      for (const node of networkLayout(count, box)) {
        const span = LABEL_MAX_CHARS * LABEL_CHAR_WIDTH;
        const left = node.anchor === "end" ? node.lx - span : node.anchor === "middle" ? node.lx - span / 2 : node.lx;
        const right = node.anchor === "start" ? node.lx + span : node.anchor === "middle" ? node.lx + span / 2 : node.lx;
        expect(left).toBeGreaterThanOrEqual(0);
        expect(right).toBeLessThanOrEqual(box.width);
        expect(node.ly).toBeGreaterThanOrEqual(8);
        expect(node.ly).toBeLessThanOrEqual(box.height);
      }
    }
  });
  it("el rótulo queda hacia afuera: a la derecha en el lado derecho, a la izquierda en el izquierdo, centrado arriba y abajo", () => {
    const nodes = networkLayout(4, box);
    expect(nodes.map((node) => node.anchor)).toEqual(["middle", "start", "middle", "end"]);
    expect(nodes[0].ly).toBeLessThan(nodes[0].y); // arriba: el rótulo sobre el nodo
    expect(nodes[2].ly).toBeGreaterThan(nodes[2].y); // abajo: bajo el nodo
  });
});

describe("clipName", () => {
  it("deja los nombres cortos y recorta los largos con puntos suspensivos", () => {
    expect(clipName("Castillo", 12)).toBe("Castillo");
    expect(clipName("123456789012", 12)).toBe("123456789012"); // justo en el límite: se queda
    for (const length of [13, 15, 17]) expect(clipName("a".repeat(length), 12)).toBe(`${"a".repeat(11)}…`); // un nombre apenas más largo ya se recorta
    expect(clipName("Alexander Succar Arias", 12)).toBe("Alexander S…");
    expect(clipName("Alexander Succar Arias", 12)).toHaveLength(12);
  });
});

describe("conexiones: trazo y texto accesible", () => {
  it("solo las parejas claras llevan color de veredicto; el resto va gris y a trazos", () => {
    expect(edgeStyle("better")).toEqual({ color: "var(--win)", dash: undefined, opacity: 1, glyph: "+" });
    expect(edgeStyle("worse")).toEqual({ color: "var(--loss)", dash: undefined, opacity: 1, glyph: "−" });
    expect(edgeStyle("unclear")).toMatchObject({ color: "var(--draw)", dash: "4 3", glyph: "" });
    expect(edgeStyle("none")).toMatchObject({ dash: "4 3", glyph: "" });
  });
  it("el texto accesible dice el veredicto, los minutos y los partidos juntos, sin depender del color", () => {
    expect(connectionLabel({ name: "Alex Valera", verdict: "better", minutes_together: 1234.4, n_with: 21 })).toBe("Alex Valera: Mejor juntos, 1234 minutos juntos, 21 partidos");
    expect(connectionLabel({ name: "Ana", verdict: "unclear", minutes_together: 90, n_with: 1 })).toBe("Ana: Sin diferencia clara, 90 minutos juntos, 1 partido");
  });
  it("los compañeros del diagrama son los de más minutos juntos, hasta el máximo", () => {
    const mates = Array.from({ length: 20 }, (_, index) => ({ player_id: index + 1, minutes_together: 100 + index }));
    const picked = networkMates(mates, 12);
    expect(picked).toHaveLength(12);
    expect(picked[0].player_id).toBe(20);
    expect(picked[picked.length - 1].player_id).toBe(9);
  });
});
