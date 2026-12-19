import { formatDate, slug } from "./format"; // relativo: los tests de lib/ no dependen del alias `@/`

/** `suspendido`: la plaza del club en esa liga y edición está en disputa (licencia negada y apelada, una orden judicial que la federación no acata). */
export type MovementType = "ascenso" | "descenso" | "descenso_administrativo" | "reposicion" | "retiro" | "expulsion" | "descalificacion" | "licencia_revocada" | "ingreso" | "suspendido";
/** `pending`: sin marcador y sin que la fuente diga aplazado (aún sin jugar o sin dato); no muestra ningún texto, como `played`. `postponed` es solo lo que la fuente marca. */
export type CalendarStatusValue = "played" | "awarded" | "annulled" | "postponed" | "pending";

export type MovementItem = {
  club_id: string; name: string | null; club_key: string | null; team_id: number | null; liga: string; season: number; tipo: MovementType; momento: string;
  fecha: string | null; desde_liga: string; hacia_liga: string; motivo: string; partidos_afectados: string | null;
  /** Ruta del escudo de la API (`/assets/teams/<id>.<ext>`) y color del club (solo los de Liga 1); `null` si no hay archivo o color. Una respuesta antigua no los trae. */
  crest?: string | null; color?: string | null;
};

/** Una llegada desde la Copa Perú (`desde_liga` «copa-peru») la agrupa la API en `llegaron_por_ascenso`. */
export const GROUP_KEYS = ["ascendieron", "descendieron", "llegaron_por_ascenso", "llegaron_por_descenso", "salieron_en_torneo", "repuestos", "suspendidos"] as const;
export type GroupKey = (typeof GROUP_KEYS)[number];
export type MovementsData = { liga: string; season: number; count: number; groups: Record<GroupKey, MovementItem[]> };

export const GROUP_LABELS: Record<GroupKey, string> = {
  ascendieron: "Ascendieron",
  descendieron: "Descendieron",
  llegaron_por_ascenso: "Llegaron por ascenso",
  llegaron_por_descenso: "Llegaron por descenso",
  salieron_en_torneo: "Salieron antes o durante el torneo",
  repuestos: "Repuestos o admitidos",
  suspendidos: "Suspendidos: su plaza está en disputa",
};

export const TYPE_LABELS: Record<MovementType, string> = {
  ascenso: "Ascenso", descenso: "Descenso", descenso_administrativo: "Descenso administrativo", reposicion: "Reposición", ingreso: "Ingreso",
  retiro: "Retiro", expulsion: "Expulsión", descalificacion: "Descalificación", licencia_revocada: "Licencia revocada", suspendido: "Suspendido: plaza en disputa",
};

const BADGES: Record<MovementType, { symbol: string; label: string }> = {
  ascenso: { symbol: "▲", label: "Ascendió" }, descenso: { symbol: "▼", label: "Descendió" }, descenso_administrativo: { symbol: "▼", label: "Descenso administrativo" },
  reposicion: { symbol: "↺", label: "Repuesto" }, ingreso: { symbol: "↺", label: "Ingresó" },
  retiro: { symbol: "✖", label: "Se retiró" }, expulsion: { symbol: "✖", label: "Fue expulsado" }, descalificacion: { symbol: "✖", label: "Fue descalificado" }, licencia_revocada: { symbol: "✖", label: "Perdió la licencia" },
  suspendido: { symbol: "⏸", label: "Suspendido: plaza en disputa" },
};
/** Un tipo que la API sirve antes de que la web lo conozca: símbolo neutro y el tipo tal cual, nunca `undefined`. */
const UNKNOWN_SYMBOL = "•";
const PRIORITY: MovementType[] = ["retiro", "expulsion", "descalificacion", "licencia_revocada", "suspendido", "descenso_administrativo", "descenso", "ascenso", "reposicion", "ingreso"];
/** El puesto de un tipo en `PRIORITY`; uno desconocido va detrás de todos los conocidos. */
const rank = (tipo: MovementType): number => (PRIORITY.includes(tipo) ? PRIORITY.indexOf(tipo) : PRIORITY.length);
/** Las salidas del torneo: un club repuesto a mitad de torneo ya no está fuera, así que no cuentan para su insignia. */
const EXITS: MovementType[] = ["retiro", "expulsion", "descalificacion", "licencia_revocada"];

/** Lo que significa cada símbolo de las insignias, para la leyenda visible bajo las tablas (no solo en el `title`). */
export const LEGEND: { symbol: string; text: string }[] = [
  { symbol: "▲", text: "ascendió" },
  { symbol: "▼", text: "descendió" },
  { symbol: "✖", text: "salió del torneo" },
  { symbol: "↺", text: "repuesto o admitido" },
  { symbol: "⏸", text: "suspendido: plaza en disputa" },
];

export function badgeFor(tipo: MovementType): { symbol: string; label: string } {
  return Object.prototype.hasOwnProperty.call(BADGES, tipo) ? BADGES[tipo] : { symbol: UNKNOWN_SYMBOL, label: String(tipo) };
}

/** El nombre de un tipo para un texto; uno desconocido sale tal cual. */
export function typeLabel(tipo: MovementType): string {
  return Object.prototype.hasOwnProperty.call(TYPE_LABELS, tipo) ? TYPE_LABELS[tipo] : String(tipo);
}

/** Si el símbolo de un movimiento es una subida (▲), una bajada o una salida del torneo (▼, ✖) o ninguna de las dos (↺: un club repuesto no sube ni baja; ⏸: un suspendido; • un tipo desconocido).
 * El color solo acompaña: la forma y el texto accesible siguen diciendo lo mismo. Las clases van en los componentes porque Tailwind no escanea `lib/`. */
export type MovementTone = "up" | "down" | "neutral";
export function toneForSymbol(symbol: string): MovementTone {
  return symbol === "▲" ? "up" : symbol === "▼" || symbol === "✖" ? "down" : "neutral";
}

/** Los grupos que traen movimientos, en el orden en que se muestran. Un grupo que falta en la respuesta o que viene vacío no cuenta (la respuesta puede venir incompleta). */
export function presentGroups(data: MovementsData | null): { key: GroupKey; rows: MovementItem[] }[] {
  if (data === null || !data.groups) return [];
  return GROUP_KEYS.flatMap((key) => {
    const rows = data.groups[key];
    return rows && rows.length > 0 ? [{ key, rows }] : [];
  });
}

export function flattenMovements(data: MovementsData | null): MovementItem[] {
  return presentGroups(data).flatMap((group) => group.rows);
}

/**
 * La insignia de cada club (por la llave que dé `keyOf`) en la tabla de la edición de la página: gana el movimiento más grave.
 * Una salida (retiro, expulsión, descalificación, licencia revocada) solo cuenta si ocurrió EN esta edición: la respuesta de una liga trae también las de la edición anterior
 * de los clubes que llegan (Binacional, expulsado de Liga 1 2025, juega Liga 2 2026), y no es lo que les pasó aquí. Un club repuesto a mitad de torneo en esta edición tampoco lleva su salida.
 */
function bestBadges(data: MovementsData | null, keyOf: (entry: MovementItem) => string | null): Record<string, MovementType> {
  const entries = flattenMovements(data);
  const here = (entry: MovementItem) => data !== null && entry.liga === data.liga && entry.season === data.season;
  const replaced = new Set<string>();
  for (const entry of entries) {
    const key = keyOf(entry);
    if (key !== null && here(entry) && entry.tipo === "reposicion" && entry.momento === "a_mitad_de_torneo") replaced.add(key);
  }
  const best: Record<string, MovementType> = {};
  for (const entry of entries) {
    const key = keyOf(entry);
    if (key === null || (EXITS.includes(entry.tipo) && (!here(entry) || replaced.has(key)))) continue;
    const current = best[key];
    if (current === undefined || rank(entry.tipo) < rank(current)) best[key] = entry.tipo;
  }
  return best;
}

/** Una insignia por club para las tablas de Liga 1 (por `club_id`, que es el `team_id`). */
export function badgesByClub(data: MovementsData | null): Record<string, MovementType> {
  return bestBadges(data, (entry) => entry.club_id);
}

/** Una insignia por club para las tablas de Liga 2 y 3 (por `club_key`); un club sin clave ese año no tiene fila donde pintarla. */
export function badgesByClubKey(data: MovementsData | null): Record<string, MovementType> {
  return bestBadges(data, (entry) => entry.club_key);
}

/** Un grupo con más clubes que esto se muestra plegado: Liga 3 2025 admitió a 33 y la tabla quedaría pantallas más abajo. */
export const LONG_GROUP_FROM = 9;
export function isLongGroup(count: number): boolean {
  return count >= LONG_GROUP_FROM;
}

/** El motivo de un partido anulado o de oficio, solo si algún movimiento lo cita en `partidos_afectados` (id del partido en Liga 1, `slug` en Liga 2 y 3). */
export function noteForMatch(data: MovementsData | null, ref: string): string | null {
  for (const entry of flattenMovements(data)) {
    if ((entry.partidos_afectados ?? "").split(";").map((part) => part.trim()).includes(ref)) {
      return `${typeLabel(entry.tipo)}${entry.name ? `: ${entry.name}` : ""}${entry.fecha ? ` (${formatDate(entry.fecha)})` : ""}. ${entry.motivo}`;
    }
  }
  return null;
}

/** Ficha del club desde la página de una liga: la de Liga 1 si hay `team_id`, la de la competición si hay `club_key`. */
export function clubHref(entry: MovementItem, pageLiga: string, season: number): string | null {
  if (pageLiga === "liga-1") return entry.team_id === null ? null : `/equipos/${slug(entry.team_id, entry.name ?? "")}?season=${season}`;
  return entry.club_key === null ? null : `/${pageLiga}/${season}/clubes/${encodeURIComponent(entry.club_key)}`;
}

/** Los años de un club por liga y sus movimientos, de `GET /v1/clubs/{club_id}/trayectoria` (`club_id` es el `team_id` o la clave del club). */
export type ClubTrajectory = {
  club_id: string; name: string;
  seasons: { liga: string; season: number; name: string | null; n_matches: number }[];
  movements: { liga: string; season: number; tipo: MovementType; momento: string; fecha: string | null; desde_liga: string; hacia_liga: string; motivo: string; partidos_afectados: string | null }[];
};
export type TrajectoryMove = ClubTrajectory["movements"][number];

/** Una fila de la trayectoria: un año del club en una liga (con los movimientos de ese año colgando de ella) o un movimiento de un año sin fila de temporada.
 * `formerName` es el nombre de ese año si difiere del que lleva hoy el club («entonces Alto Rendimiento»). `absence` dice por qué no hay fila: `no_jugo` (salida antes del torneo: esa edición no la jugó) o `sin_partidos` (no hay partidos suyos en los datos de ese año). */
export type TrajectoryRow =
  | { kind: "season"; liga: string; season: number; name: string | null; n_matches: number; moves: TrajectoryMove[]; formerName: string | null }
  | { kind: "move"; liga: string; season: number; move: TrajectoryMove; absence: "no_jugo" | "sin_partidos" };

const MOMENT_RANK: Record<string, number> = { antes_del_torneo: 0, a_mitad_de_torneo: 1, fin_de_temporada: 2 };
const momentRank = (momento: string): number => MOMENT_RANK[momento] ?? 2;
const SEASON_RANK = 1; // la temporada transcurre «a mitad»: lo de antes del torneo va delante y lo del final detrás
/** Un nombre sin mayúsculas, tildes, espacios ni puntuación: «Corazón  de León.» y «Corazon de Leon» son el mismo. */
const nameKey = (name: string): string => name.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replace(/[^a-z0-9]+/g, "");

/**
 * Las filas de la trayectoria de un club, por año y por momento. Un movimiento cuyo año tiene fila de temporada en esa liga cuelga de ella; el que no
 * (Municipal, descalificado de Liga 3 2026 antes del torneo; Cusco FC, ascendido de Liga 2 2022) es una fila propia, porque si no se perdería.
 */
export function trajectoryRows(data: ClubTrajectory | null): TrajectoryRow[] {
  if (data === null) return [];
  const seasonKey = (liga: string, season: number) => `${liga}|${season}`;
  const played = new Set(data.seasons.map((row) => seasonKey(row.liga, row.season)));
  const entries: { row: TrajectoryRow; rank: number }[] = [
    ...data.seasons.map((row) => ({
      row: {
        kind: "season" as const, liga: row.liga, season: row.season, name: row.name, n_matches: row.n_matches,
        formerName: row.name && nameKey(row.name) !== "" && nameKey(row.name) !== nameKey(data.name) ? row.name.trim() : null,
        moves: data.movements.filter((move) => seasonKey(move.liga, move.season) === seasonKey(row.liga, row.season)).sort((a, b) => momentRank(a.momento) - momentRank(b.momento)),
      },
      rank: SEASON_RANK,
    })),
    ...data.movements
      .filter((move) => !played.has(seasonKey(move.liga, move.season)))
      .map((move) => ({ row: { kind: "move" as const, liga: move.liga, season: move.season, move, absence: move.momento === "antes_del_torneo" ? ("no_jugo" as const) : ("sin_partidos" as const) }, rank: momentRank(move.momento) })),
  ];
  const order = new Map(entries.map((entry, index) => [entry, index]));
  return entries
    .sort((a, b) => a.row.season - b.row.season || a.rank - b.rank || Number(a.row.kind === "move") - Number(b.row.kind === "move") || a.row.liga.localeCompare(b.row.liga) || (order.get(a) ?? 0) - (order.get(b) ?? 0))
    .map((entry) => entry.row);
}

/** El detalle de un año de la trayectoria: el nombre de entonces, si era otro, y los partidos del calendario. */
export function seasonDetails(row: Extract<TrajectoryRow, { kind: "season" }>): string {
  return [row.formerName ? `entonces ${row.formerName}` : null, calendarMatchesLabel(row.n_matches)].filter(Boolean).join(" · ");
}

/** Los partidos de una temporada de la trayectoria son los del calendario: cuentan los anulados y los de oficio (Binacional 2025: 23 en el calendario, 18 en su tabla). */
export function calendarMatchesLabel(count: number): string {
  return `${count} ${count === 1 ? "partido" : "partidos"} en el calendario`;
}

/**
 * Aviso de la hoja de un partido anulado o aplazado, con el motivo del movimiento que lo explica si lo hay. Lo jugado y lo `pending` no llevan aviso.
 * Lo de oficio solo lo lleva si la página pasa su propio texto en `awardedText` (la hoja de competición ya tiene el suyo y no lo pasa).
 */
export function calendarNotice(status: CalendarStatusValue | undefined, note: string | null, awardedText?: string): string | null {
  const head = status === "annulled" ? "Partido anulado." : status === "postponed" ? "Partido aplazado." : status === "awarded" ? awardedText : undefined;
  return head ? (note ? `${head} ${note}` : head) : null;
}

/** `true` si el partido no se jugó con normalidad: de oficio, anulado o aplazado (`played` y `pending` no muestran nada). */
export function isUnusual(status: CalendarStatusValue | undefined): boolean {
  return status === "awarded" || status === "annulled" || status === "postponed";
}

/**
 * Etiqueta breve (en minúscula) del estado de un partido en una lista de pendientes, como el simulador o el calendario de la carrera por el título.
 * «aplazado» sale solo con `postponed`, que es lo que la fuente marca; sin `calendar_status` (API anterior) vale lo que ya decía `rawStatus`.
 */
export function pendingStatusLabel(status: CalendarStatusValue | undefined, rawStatus?: string | null): string | null {
  if (status === "awarded") return "de oficio";
  if (status === "annulled") return "anulado";
  if (status === "postponed") return "aplazado";
  return status === undefined && rawStatus === "postponed" ? "aplazado" : null;
}

/** Qué dice la celda de resultado de un partido sin marcador: «Aplazado» solo con `postponed`; «Cancelado» si la fuente lo dice; si no, «Sin marcador». */
export function noResultLabel(status: CalendarStatusValue | undefined, rawStatus: string | null | undefined): string {
  if (status === "postponed" || (status === undefined && rawStatus === "postponed")) return "Aplazado";
  return rawStatus === "canceled" ? "Cancelado" : "Sin marcador";
}

/**
 * En la fila de un partido de un equipo, ¿se muestra el estado junto al resultado? Sí si tiene marcador (un resultado de oficio) o está anulado, o si un movimiento explica el motivo.
 * Un aplazado sin marcador ni motivo no: la celda ya dice «Aplazado», «Cancelado» o «Sin marcador».
 */
export function showsStatusBesideResult(status: CalendarStatusValue | undefined, hasResult: boolean, hasNote: boolean): boolean {
  return isUnusual(status) && (hasResult || status === "annulled" || hasNote);
}
