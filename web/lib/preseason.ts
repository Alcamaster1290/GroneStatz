import { getOptional } from "./competitions";
import { number } from "./format";

/** La simulación de pretemporada del primer torneo de una temporada que aún no empieza (`GET /v1/pretemporada`): una fila por club, de mejor a peor puesto esperado. */
export interface PreseasonClub {
  club_id: string;
  team_id: number | null;
  name: string;
  crest: string | null;
  color: string | null;
  /** De qué liga sale su fuerza: la Liga 1 del año anterior, la Liga 2 (ascendido) o ninguna. */
  source: "liga-1" | "liga-2" | "sin-historia";
  /** Su plaza está en disputa y aun así se simula (jugó la liga el año anterior). */
  in_dispute: boolean;
  points_mean: number;
  points_low: number;
  points_high: number;
  position_mean: number;
  p_first: number;
  p_top_half: number;
  p_bottom_half: number;
  /** Probabilidad de cada puesto, del 1.º al último. */
  positions: number[];
}

export interface BacktestMetrics {
  mae_puntos: number | null;
  spearman: number | null;
  brier_primero: number | null;
  rps_puestos: number | null;
}

export interface PreseasonData {
  liga: string;
  season: number;
  tournament: string;
  n_clubs: number;
  n_sim: number;
  format: string;
  backtest: { temporadas: number[]; metodos: Record<string, BacktestMetrics> } | null;
  /** Los parámetros ajustados; `promoted_gamma` es cuánto pesa la campaña en la Liga 2 de los que suben (0 = nada). */
  params: { promoted_gamma: number; promoted_offset: number; sigma: number } | null;
  /** Cuánto cambia la tabla si las plazas en disputa se resuelven al revés (`null` si no hay disputas o el release no lo trae). */
  dispute_sensitivity: { out: string[]; in: string[]; max_points: number; max_position: number } | null;
  /** Clubes con la plaza en disputa que NO se simulan. */
  disputed_out: { club_id: string; name: string }[];
  clubs: PreseasonClub[];
}

/** Complementaria, como los movimientos: sin simulación en el release (404), con un error o con la API apagada, `null` y la página sigue sin la sección. */
export function getPreseason(liga: string, season: number): Promise<PreseasonData | null> {
  return getOptional<PreseasonData>(`/v1/pretemporada?liga=${encodeURIComponent(liga)}&season=${season}`);
}

export function ordinal(position: number): string {
  return `${position}.º`;
}

/** Los puestos entre los que termina el club en el 80 % central de las simulaciones: el primero cuya probabilidad acumulada pasa del 10 % y el primero que llega al 90 %. */
export function positionRange(positions: number[], low = 0.1, high = 0.9): [number, number] {
  let total = 0;
  let from = positions.length;
  let to = positions.length;
  for (let i = 0; i < positions.length; i += 1) {
    total += positions[i];
    if (from === positions.length && total > low + 1e-9) from = i + 1;
    if (total >= high - 1e-9) {
      to = i + 1;
      break;
    }
  }
  return [Math.min(from, to), to];
}

/** Rango de puestos como texto: «2.º a 8.º», o un solo puesto si coinciden. */
export function rangeText([from, to]: [number, number]): string {
  return from === to ? ordinal(from) : `${ordinal(from)} a ${ordinal(to)}`;
}

/** La probabilidad mayor de toda la tabla: todas las barras de puesto usan la misma escala para que se puedan comparar entre clubes. */
export function barScale(clubs: PreseasonClub[]): number {
  return Math.max(0, ...clubs.flatMap((club) => club.positions));
}

/** Probabilidad en porcentaje entero, sin redondear a un 0 o un 100 que no son: lo que queda por debajo del 1 % es «<1 %» y lo que no llega al 100 %, «>99 %». */
export function share(p: number): string {
  if (p <= 0) return "0 %";
  if (p >= 1) return "100 %";
  if (p < 0.01) return "<1 %";
  if (p > 0.99) return ">99 %";
  return `${Math.round(p * 100)} %`;
}

/** Miles separados por un espacio que no se parte: 40000 → «40 000» (no depende del idioma del servidor). */
export function thousands(n: number): string {
  return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
}

/** Nombres en una lista legible: «A», «A y B», «A, B y C». */
export function joinNames(names: string[]): string {
  if (names.length <= 1) return names[0] ?? "";
  return `${names.slice(0, -1).join(", ")} y ${names[names.length - 1]}`;
}

/** Los supuestos que se rotulan en la página, en frases cortas, con los clubes de la respuesta (nada se escribe a mano). */
export function assumptions(data: PreseasonData): string[] {
  const promoted = data.clubs.filter((club) => club.source !== "liga-1").map((club) => club.name);
  const disputedIn = data.clubs.filter((club) => club.in_dispute).map((club) => club.name);
  const disputedOut = data.disputed_out.map((club) => club.name);
  const stay = data.clubs.length - promoted.length;
  const sensitivity = data.dispute_sensitivity;
  const clubs = [`Clubes: los ${data.clubs.length} de la plantilla deportiva, ${stay} que siguen${promoted.length ? ` y ${joinNames(promoted)}, que suben` : ""}.`];
  if (disputedIn.length) clubs.push(`${joinNames(disputedIn)} se ${disputedIn.length > 1 ? "incluyen" : "incluye"} aunque su plaza está en disputa.`);
  if (disputedOut.length) clubs.push(`${joinNames(disputedOut)} no se ${disputedOut.length > 1 ? "incluyen" : "incluye"}: ${disputedOut.length > 1 ? "sus plazas siguen" : "su plaza sigue"} en disputa.`);
  if (sensitivity && (disputedIn.length || disputedOut.length)) {
    clubs.push(
      `Si esas plazas se resolvieran al revés, los puntos esperados de los demás clubes cambiarían como mucho ${number(sensitivity.max_points, 2)} y su puesto esperado ${number(sensitivity.max_position, 2)}.`,
    );
  }
  return [
    clubs.join(" "),
    `Formato: todos contra todos a una vuelta, como el Apertura ${data.season - 1}. No hay calendario: en cada una de las ${thousands(data.n_sim)} simulaciones se sortea quién juega de local en cada partido.`,
    `Fuerza: un rating de los resultados de los años anteriores (lo reciente pesa más), con la ventaja de jugar de local y en altura. ${promotedText(data)}`,
    `Solo la tabla del torneo: no se calcula clasificación a torneos, finales ni descensos, porque las reglas de ${data.season} no se han publicado.`,
  ];
}

/** Cómo entran los que suben, dicho según lo que eligió el ajuste: con peso 0 para su campaña en la Liga 2, que con tan pocos ascendidos no se vio que ayudara; si no, cuánto pesa. */
export function promotedText(data: PreseasonData): string {
  const gamma = data.params?.promoted_gamma;
  if (gamma === undefined || gamma === null) return "Los que suben entran con un descuento que se estima con los ascendidos de años anteriores.";
  const years = data.backtest?.temporadas ?? [];
  const span = years.length > 1 ? ` de ${years[0]}-${years[years.length - 1]}` : "";
  if (gamma === 0) {
    return `Con los pocos ascendidos${span} no se vio que su campaña en la Liga 2 ayudara a predecir: los que suben entran con la fuerza media de los ascendidos anteriores.`;
  }
  return `Los que suben entran con la fuerza media de los ascendidos anteriores, corregida con su campaña en la Liga 2, que pesa ${Math.round(gamma * 100)} % de lo que pesaría en la Liga 1.`;
}

/** Lo que dijo la retroprueba, en una frase honesta (o `null` si el release no la trae). */
export function backtestLine(data: PreseasonData): string | null {
  const model = data.backtest?.metodos.modelo;
  const equal = data.backtest?.metodos.todos_iguales;
  const previous = data.backtest?.metodos.tabla_anterior;
  const years = data.backtest?.temporadas ?? [];
  if (!model || !equal || !previous || model.mae_puntos === null || equal.mae_puntos === null || years.length === 0) return null;
  const span = years.length > 1 ? `los Aperturas ${years[0]} a ${years[years.length - 1]}` : `el Apertura ${years[0]}`;
  return (
    `Puesta a prueba con ${span}, cada uno simulado solo con los años anteriores: se equivocó en ${number(model.mae_puntos, 1)} puntos por club en promedio ` +
    `(${number(equal.mae_puntos, 1)} si se supone a todos iguales) y su orden se pareció al real (correlación de ${number(model.spearman, 2)}), casi lo mismo que repetir la tabla del año anterior ` +
    `(${number(previous.spearman, 2)}). Es una referencia con rangos amplios, no un pronóstico.`
  );
}
