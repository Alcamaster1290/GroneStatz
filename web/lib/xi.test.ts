import type { CompPlayerLine } from "./competitionTypes";
import { DORSAL_FONT, estimatedXi, LABEL_FONT, labelBox, labelPlace, MAX_SHIFT, MIN_APART, placeLabels, shortSurname, spreadDots, surname, XI_DOT, XI_VIEW, xiForMatch, type LabelDot } from "./xi";

/** Un jugador de la ficha: por defecto titular, con la posición estimada que la API le da según su lugar en la lista. */
const line = (seq: number, over: Partial<CompPlayerLine> = {}): CompPlayerLine => ({
  player_key: `jugador ${seq}`, player: `Nombre Apellido${seq}`, shirt: seq + 1, starter: true, played: true, minute_in: null, minute_out: null, minutes: 90, rating: null, goals: 0, own_goals: 0, yellow: 0, red: 0,
  seq, est_x: 10 + seq * 8, est_y: 50, ...over,
});
/** Once titulares con su orden de ficha (0 a 10), más los suplentes que se pidan. */
const eleven = (bench = 0): CompPlayerLine[] => [
  ...Array.from({ length: 11 }, (_, index) => line(index)),
  ...Array.from({ length: bench }, (_, index) => line(11 + index, { starter: false, est_x: null, est_y: null })),
];

describe("estimatedXi", () => {
  it("devuelve los once titulares con dorsal, nombre y posición, en el orden de la ficha", () => {
    const xi = estimatedXi(eleven());
    expect(xi).toHaveLength(11);
    expect(xi![0]).toEqual({ key: "jugador 0", seq: 0, shirt: 1, name: "Nombre Apellido0", x: 10, y: 50 });
    expect(xi!.map((player) => player.seq)).toEqual([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
  });

  it("ordena por el lugar en la ficha aunque la lista llegue en otro orden", () => {
    const shuffled = [...eleven()].reverse();
    expect(estimatedXi(shuffled)!.map((player) => player.seq)).toEqual([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
  });

  it("los suplentes no cuentan, aunque vengan en la lista (y aunque trajeran estimación)", () => {
    expect(estimatedXi(eleven(7))).toHaveLength(11);
    const withBenchEstimate = [...eleven(), line(11, { starter: false, est_x: 50, est_y: 50 })];
    expect(estimatedXi(withBenchEstimate)).toHaveLength(11);
  });

  it("sin once titulares exactos no hay estimación: diez, doce o ninguno", () => {
    expect(estimatedXi(eleven().slice(0, 10))).toBeNull();
    expect(estimatedXi([...eleven(), line(11)])).toBeNull();
    expect(estimatedXi([])).toBeNull();
  });

  it("sin lista (club sin alineación, API anterior) devuelve null", () => {
    expect(estimatedXi(undefined)).toBeNull();
    expect(estimatedXi(null)).toBeNull();
  });

  it("un titular sin estimación invalida todo el club: null, undefined, NaN, infinito o fuera de 0 a 100", () => {
    const withBad = (over: Partial<CompPlayerLine>) => eleven().map((player, index) => (index === 4 ? { ...player, ...over } : player));
    for (const over of [
      { est_x: null }, { est_y: null }, { est_x: undefined }, { est_y: undefined },
      { est_x: Number.NaN }, { est_y: Number.POSITIVE_INFINITY }, { est_x: -0.1 }, { est_x: 100.1 }, { est_y: -5 }, { est_y: 101 },
    ] as Partial<CompPlayerLine>[]) {
      expect([over, estimatedXi(withBad(over))]).toEqual([over, null]);
    }
  });

  it("los extremos 0 y 100 valen (arquero pegado a la línea, extremo en la banda)", () => {
    const edge = eleven().map((player, index) => (index === 0 ? { ...player, est_x: 0, est_y: 100 } : index === 1 ? { ...player, est_x: 100, est_y: 0 } : player));
    expect(estimatedXi(edge)!.slice(0, 2).map((player) => [player.x, player.y])).toEqual([[0, 100], [100, 0]]);
  });

  it("sin orden válido en la ficha no hay estimación: seq ausente, negativo, no entero o repetido", () => {
    const withBad = (over: Partial<CompPlayerLine>) => eleven().map((player, index) => (index === 4 ? { ...player, ...over } : player));
    for (const over of [{ seq: null }, { seq: undefined }, { seq: -1 }, { seq: 1.5 }, { seq: 3 }] as Partial<CompPlayerLine>[]) {
      expect([over, estimatedXi(withBad(over))]).toEqual([over, null]);
    }
  });

  it("el orden puede tener huecos (suplentes intercalados en la ficha): lo que importa es que no se repita", () => {
    const sparse = eleven().map((player) => ({ ...player, seq: player.seq! * 2 }));
    expect(estimatedXi(sparse)!.map((player) => player.seq)).toEqual([0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20]);
  });

  it("un dorsal ausente queda en null y un nombre en blanco no rompe el dibujo", () => {
    const xi = estimatedXi(eleven().map((player, index) => (index === 2 ? { ...player, shirt: null, player: "  " } : player)));
    expect(xi![2]).toMatchObject({ shirt: null, name: "Sin nombre" });
  });

  it("no modifica la lista que recibe", () => {
    const original = [...eleven()].reverse();
    const copy = original.map((player) => ({ ...player }));
    estimatedXi(original);
    expect(original).toEqual(copy);
  });
});

describe("apellido para la etiqueta", () => {
  it("es la última palabra del nombre; un nombre de una palabra queda igual", () => {
    expect(surname("Emile Franco")).toBe("Franco");
    expect(surname("Juan Carlos Pérez Gómez")).toBe("Gómez");
    expect(surname("Neymar")).toBe("Neymar");
    expect(surname("   ")).toBe("");
  });

  it("recorta los largos con una elipsis para que la etiqueta quepa", () => {
    expect(shortSurname("Luis Hernández")).toBe("Hernández");
    expect(shortSurname("Cristian Altamirano-Villanueva")).toBe("Altamirano…");
    expect(shortSurname("Cristian Altamirano-Villanueva").length).toBeLessThanOrEqual(11);
    expect(shortSurname("   ")).toBe("");
  });
});

describe("placeLabels (qué etiquetas caben)", () => {
  const BOUNDS = { width: 525, height: 340 };
  const dot = (id: string, cx: number, cy: number, text = "Apellido"): LabelDot => ({ id, cx, cy, text });

  it("un jugador suelto lleva el apellido debajo del punto", () => {
    expect(placeLabels([dot("a", 200, 100)], BOUNDS)).toEqual({ a: "below" });
  });

  it("si debajo choca con otro punto, la etiqueta pasa arriba", () => {
    // `b` está justo bajo `a`, donde iría su apellido
    const placed = placeLabels([dot("a", 200, 100), dot("b", 200, 100 + XI_DOT + 10)], BOUNDS);
    expect(placed.a).toBe("above");
  });

  it("si no cabe ni abajo ni arriba, el apellido pasa a un lado del punto: a la derecha y, si ahí hay otro punto, a la izquierda", () => {
    const around = [dot("b", 200, 100 + XI_DOT + 10), dot("c", 200, 100 - XI_DOT - 10)];
    expect(placeLabels([dot("a", 200, 100), ...around], BOUNDS).a).toBe("right");
    expect(placeLabels([dot("a", 200, 100), ...around, dot("d", 240, 100)], BOUNDS).a).toBe("left");
  });

  it("si arriba, abajo y los lados están ocupados, el apellido va en una esquina del punto", () => {
    // `b` y `c` ocupan abajo y arriba a la izquierda, `d` la derecha y `e` la izquierda; solo la esquina de abajo a la derecha queda libre
    const dots = [dot("a", 200, 100), dot("b", 180, 118), dot("c", 180, 82), dot("d", 240, 96), dot("e", 160, 100)];
    expect(placeLabels(dots, BOUNDS).a).toBe("belowRight");
  });

  it("si no cabe en ningún lado, se oculta (el apellido sigue en la lista de texto y en el texto emergente)", () => {
    const boxed = [dot("b", 200, 100 + XI_DOT + 10), dot("c", 200, 100 - XI_DOT - 10), dot("d", 240, 100), dot("e", 160, 100)];
    expect(placeLabels([dot("a", 200, 100), ...boxed], BOUNDS).a).toBeNull();
  });

  it("junto al borde inferior de la cancha la etiqueta se sube; junto al superior se baja", () => {
    expect(placeLabels([dot("a", 200, 335)], BOUNDS).a).toBe("above");
    expect(placeLabels([dot("a", 200, 5)], BOUNDS).a).toBe("below");
  });

  it("una etiqueta que se saldría de la cancha por el lado no se corta: pegado a la línea de fondo va al lado de dentro, o se oculta si ahí hay otro punto", () => {
    expect(placeLabels([dot("gk", 2, 170, "Hernández")], BOUNDS).gk).toBe("right");
    expect(placeLabels([dot("gk", 2, 170, "Hernández"), dot("b", 40, 170)], BOUNDS).gk).toBeNull();
    expect(placeLabels([dot("gk", 47, 170, "Hernández")], BOUNDS).gk).toBe("below"); // el arquero de siempre (x = 9) cabe debajo
  });

  it("dos etiquetas que se pisarían: la segunda se mueve o se oculta, nunca se superponen", () => {
    const a = dot("a", 200, 100, "Hernández");
    const b = dot("b", 215, 100, "Hernández"); // mismo renglón, apenas separados
    const placed = placeLabels([a, b], BOUNDS);
    expect(placed.a).toBe("below");
    expect(placed.b).not.toBe("below");
  });

  /** Lo que `placeLabels` garantiza con cualquier racimo: cada etiqueta visible cae dentro de la cancha, a un radio de todo punto (el suyo incluido) y sin tocar a otra. */
  const expectNoClashes = (dots: LabelDot[]) => {
    const placed = placeLabels(dots, BOUNDS);
    const boxes = dots.filter((item) => placed[item.id] !== null).map((item) => ({ item, box: labelBox(item, placed[item.id]!) }));
    expect(boxes.length).toBeGreaterThan(0);
    for (const [i, first] of boxes.entries()) {
      for (const second of boxes.slice(i + 1)) {
        const apart = first.box.x1 <= second.box.x0 || second.box.x1 <= first.box.x0 || first.box.y1 <= second.box.y0 || second.box.y1 <= first.box.y0;
        expect([first.item.id, second.item.id, apart]).toEqual([first.item.id, second.item.id, true]);
      }
      expect([first.item.id, first.box.x0 >= 0 && first.box.x1 <= BOUNDS.width && first.box.y0 >= 0 && first.box.y1 <= BOUNDS.height]).toEqual([first.item.id, true]);
      for (const other of dots) {
        const nearestX = Math.min(Math.max(other.cx, first.box.x0), first.box.x1);
        const nearestY = Math.min(Math.max(other.cy, first.box.y0), first.box.y1);
        expect([first.item.id, other.id, Math.hypot(other.cx - nearestX, other.cy - nearestY) >= XI_DOT]).toEqual([first.item.id, other.id, true]);
      }
    }
    return placed;
  };

  it("peor caso de un club: la tabla real con apellidos largos, los seis del centro juntos; ninguna etiqueta visible pisa a otra ni a un punto", () => {
    const table: [number, number][] = [[9.2, 49.6], [43.7, 20.0], [31.7, 40.9], [31.9, 60.6], [44.9, 71.5], [47.2, 48.5], [48.2, 49.0], [56.5, 47.1], [58.9, 51.6], [61.2, 58.2], [64.5, 50.9]];
    const names = ["Hernández", "Rodríguez", "Altamirano…", "Castillo", "Villanueva", "Quispe", "Gonzáles", "Ramírez", "De la Cruz", "Pérez", "Valladares"];
    expectNoClashes(table.map(([x, y], index) => ({ id: `p${index}`, cx: (x / 100) * BOUNDS.width, cy: ((100 - y) / 100) * BOUNDS.height, text: names[index] })));
  });

  it("peor caso de un racimo: once puntos en fila, a un diámetro uno de otro y con apellidos largos; tampoco se pisa nada (aunque algún apellido no quepa)", () => {
    const dots = Array.from({ length: 11 }, (_, index): LabelDot => ({ id: `p${index}`, cx: 150 + index * (2 * XI_DOT + 2), cy: 170, text: "Hernández" }));
    const placed = expectNoClashes(dots);
    expect(Object.values(placed).filter((spot) => spot === null).length).toBeGreaterThan(0); // en una fila así no caben los once: se omiten, no se pisan
  });

  it("es determinista y no depende del objeto de entrada", () => {
    const dots = [dot("a", 200, 100), dot("b", 215, 100)];
    expect(placeLabels(dots, BOUNDS)).toEqual(placeLabels(dots.map((item) => ({ ...item })), BOUNDS));
  });

  it("el cuadro de la etiqueta crece con el texto y se centra en el punto", () => {
    const short = labelBox(dot("a", 100, 100, "Paz"), "below");
    const long = labelBox(dot("a", 100, 100, "Hernández"), "below");
    expect(long.x1 - long.x0).toBeGreaterThan(short.x1 - short.x0);
    expect((long.x0 + long.x1) / 2).toBeCloseTo(100);
    expect(short.y0).toBeGreaterThan(100 + XI_DOT); // debajo del punto
    expect(labelBox(dot("a", 100, 100, "Paz"), "above").y1).toBeLessThan(100 - XI_DOT); // arriba
  });

  it("a los lados la etiqueta queda fuera del círculo y centrada en vertical con el punto", () => {
    const right = labelBox(dot("a", 100, 100, "Hernández"), "right");
    const left = labelBox(dot("a", 100, 100, "Hernández"), "left");
    expect(right.x0).toBeGreaterThan(100 + XI_DOT);
    expect(left.x1).toBeLessThan(100 - XI_DOT);
    expect(right.x1 - right.x0).toBeCloseTo(left.x1 - left.x0);
    expect((right.y0 + right.y1) / 2).toBeCloseTo(100, 0);
  });

  it("el texto se ancla donde la caja lo supone: centrado debajo y arriba, al inicio a la derecha, al final a la izquierda, y dentro de su caja", () => {
    const point = dot("a", 100, 100, "Hernández");
    expect(labelPlace(point, "below")).toMatchObject({ x: 100, anchor: "middle" });
    expect(labelPlace(point, "above")).toMatchObject({ x: 100, anchor: "middle" });
    const right = labelPlace(point, "right");
    const left = labelPlace(point, "left");
    expect(right.anchor).toBe("start");
    expect(left.anchor).toBe("end");
    expect(right.x).toBeGreaterThanOrEqual(labelBox(point, "right").x0);
    expect(labelPlace(point, "belowRight").anchor).toBe("start");
    expect(labelPlace(point, "aboveLeft").anchor).toBe("end");
    expect(left.x).toBeLessThanOrEqual(labelBox(point, "left").x1);
    for (const spot of ["below", "above", "right", "left", "belowRight", "belowLeft", "aboveRight", "aboveLeft"] as const) {
      const { y } = labelPlace(point, spot);
      const box = labelBox(point, spot);
      expect(y).toBeGreaterThan(box.y0);
      expect(y).toBeLessThan(box.y1); // la línea base queda dentro de la caja
    }
  });
});

describe("spreadDots (puntos que se taparían)", () => {
  const BOUNDS = { width: 525, height: 340 };
  const pt = (id: string, cx: number, cy: number) => ({ id, cx, cy });
  const apart = (a: { cx: number; cy: number }, b: { cx: number; cy: number }) => Math.hypot(a.cx - b.cx, a.cy - b.cy);

  it("los puntos que no se tocan quedan exactamente donde la estimación los puso", () => {
    const dots = [pt("a", 50, 50), pt("b", 50 + MIN_APART, 50), pt("c", 300, 200)];
    expect(spreadDots(dots, BOUNDS)).toEqual(dots);
  });

  it("dos puntos en el mismo lugar se separan a lo ancho de la cancha (eje y), cada uno la mitad, sin pasar del máximo", () => {
    const [a, b] = spreadDots([pt("a", 262, 170), pt("b", 262, 170)], BOUNDS);
    expect(a.cx).toBe(262);
    expect(b.cx).toBe(262);
    expect(apart(a, b)).toBeGreaterThanOrEqual(MIN_APART - 1e-9);
    expect(Math.abs(a.cy - 170)).toBeLessThanOrEqual(MAX_SHIFT + 1e-9);
    expect(Math.abs(b.cy - 170)).toBeLessThanOrEqual(MAX_SHIFT + 1e-9);
    expect(a.cy).toBeLessThan(b.cy); // el primero de la lista queda arriba: siempre igual
  });

  it("dos puntos que se solapan a medias se alejan lo justo, sobre la línea que los une", () => {
    const [a, b] = spreadDots([pt("a", 100, 100), pt("b", 108, 100)], BOUNDS);
    expect(apart(a, b)).toBeCloseTo(MIN_APART, 5);
    expect(a.cy).toBe(100);
    expect(a.cx).toBeCloseTo(100 - (MIN_APART - 8) / 2, 5);
    expect(b.cx).toBeCloseTo(108 + (MIN_APART - 8) / 2, 5);
  });

  it("jamás mueve un punto más que el máximo, ni siquiera con tres en el mismo lugar, y no se sale de la cancha", () => {
    const dots = [pt("a", 0, 0), pt("b", 0, 0), pt("c", 0, 0), pt("d", 525, 340), pt("e", 525, 340)];
    const moved = spreadDots(dots, BOUNDS);
    moved.forEach((dot, index) => {
      expect(apart(dot, dots[index])).toBeLessThanOrEqual(MAX_SHIFT + 1e-9);
      expect(dot.cx).toBeGreaterThanOrEqual(0);
      expect(dot.cy).toBeGreaterThanOrEqual(0);
      expect(dot.cx).toBeLessThanOrEqual(BOUNDS.width);
      expect(dot.cy).toBeLessThanOrEqual(BOUNDS.height);
    });
  });

  it("conserva ids y orden, no modifica la entrada y repite el mismo resultado", () => {
    const dots = [pt("a", 262, 170), pt("b", 262, 170), pt("c", 270, 175)];
    const copy = dots.map((dot) => ({ ...dot }));
    const first = spreadDots(dots, BOUNDS);
    expect(dots).toEqual(copy);
    expect(first.map((dot) => dot.id)).toEqual(["a", "b", "c"]);
    expect(spreadDots(copy, BOUNDS)).toEqual(first);
  });
});

describe("tamaño del dibujo (una cancha por club)", () => {
  it("a 600 px de ancho el apellido mide al menos 10,5 px y el dorsal al menos 10 px", () => {
    const scale = 600 / XI_VIEW.width; // el SVG escala todo por el ancho que ocupa sobre su viewBox
    expect(LABEL_FONT * scale).toBeGreaterThanOrEqual(10.5);
    expect(DORSAL_FONT * scale).toBeGreaterThanOrEqual(10);
  });

  it("el viewBox deja un margen mayor que el radio del punto: uno en la banda o en la línea de fondo no se corta", () => {
    expect(-XI_VIEW.x).toBeGreaterThan(XI_DOT);
    expect(-XI_VIEW.y).toBeGreaterThan(XI_DOT);
    expect(XI_VIEW.x + XI_VIEW.width).toBeGreaterThan(525 + XI_DOT);
    expect(XI_VIEW.y + XI_VIEW.height).toBeGreaterThan(340 + XI_DOT);
  });

  it("con la tabla real de 11 titulares, repartida por la API, ningún punto de un club tapa a otro y caben los once apellidos", () => {
    // los lugares 5 a 10 caen juntos en el centro: x de 47 a 65 e y de 47 a 58
    const table: [number, number][] = [[9.2, 49.6], [43.7, 20.0], [31.7, 40.9], [31.9, 60.6], [44.9, 71.5], [47.2, 48.5], [48.2, 49.0], [56.5, 47.1], [58.9, 51.6], [61.2, 58.2], [64.5, 50.9]];
    const names = ["Villalta", "Rodríguez", "Perea", "Ratto", "Ruiz", "Fernández", "Yllescas", "Maciel", "Franco", "Grandillo", "Cuadros"];
    const dots = table.map(([x, y], index) => ({ id: `p${index}`, cx: (x / 100) * 525, cy: ((100 - y) / 100) * 340, text: names[index] }));
    expect(dots.some((first, i) => dots.slice(i + 1).some((second) => Math.hypot(first.cx - second.cx, first.cy - second.cy) < XI_DOT))).toBe(true); // de partida, los lugares 5 y 6 casi coinciden
    const spread = spreadDots(dots, { width: 525, height: 340 });
    spread.forEach((moved, i) => expect(Math.hypot(moved.cx - dots[i].cx, moved.cy - dots[i].cy)).toBeLessThanOrEqual(MAX_SHIFT + 1e-9));
    spread.forEach((first, i) => spread.slice(i + 1).forEach((second) => expect(Math.hypot(first.cx - second.cx, first.cy - second.cy)).toBeGreaterThanOrEqual(2 * XI_DOT)));
    expect(Object.values(placeLabels(spread, { width: 525, height: 340 })).filter((spot) => spot === null)).toHaveLength(0);
  });
});

describe("xiForMatch (¿se muestra la sección?)", () => {
  const match = (home: CompPlayerLine[], away: CompPlayerLine[], has_sheet = true) => ({ has_sheet, lineups: { home, away } });
  /** Una ficha de una API anterior: sin los campos nuevos. */
  const old = (): CompPlayerLine[] => eleven().map(({ seq, est_x, est_y, ...rest }) => rest);

  it("con ficha y los dos clubes estimables devuelve los dos once, ordenados por la ficha", () => {
    const xi = xiForMatch(match(eleven(), eleven()));
    expect(xi).not.toBeNull();
    expect(xi!.home).toHaveLength(11);
    expect(xi!.away).toHaveLength(11);
    expect(xi!.home![0]).toMatchObject({ seq: 0, x: 10, y: 50 });
  });

  it("con ficha y un solo club estimable devuelve ese y deja el otro en null (se dibuja solo el que hay)", () => {
    expect(xiForMatch(match(eleven(), eleven().slice(0, 10)))).toMatchObject({ away: null });
    expect(xiForMatch(match(eleven(), eleven().slice(0, 10)))!.home).toHaveLength(11);
    const awayOnly = xiForMatch(match([], eleven()));
    expect(awayOnly!.home).toBeNull();
    expect(awayOnly!.away).toHaveLength(11);
  });

  it("con ficha pero ningún club estimable no hay sección: ni diez titulares, ni listas vacías, ni una API anterior sin los campos nuevos", () => {
    expect(xiForMatch(match(eleven().slice(0, 10), eleven().slice(0, 9)))).toBeNull();
    expect(xiForMatch(match([], []))).toBeNull();
    expect(xiForMatch(match(old(), old()))).toBeNull();
  });

  it("sin ficha no hay sección, aunque las listas traigan estimaciones", () => {
    expect(xiForMatch(match(eleven(), eleven(), false))).toBeNull();
  });
});
