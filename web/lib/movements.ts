import { formatDate, slug } from "./format"; // relativo: los tests de lib/ no dependen del alias `@/`

export type MovementType = "ascenso" | "descenso" | "descenso_administrativo" | "reposicion" | "retiro" | "expulsion" | "descalificacion" | "licencia_revocada" | "ingreso";
export type CalendarStatusValue = "played" | "awarded" | "annulled" | "postponed";

export type MovementItem = {
  club_id: string; name: string | null; club_key: string | null; team_id: number | null; liga: string; season: number; tipo: MovementType; momento: string;
  fecha: string | null; desde_liga: string; hacia_liga: string; motivo: string; partidos_afectados: string | null;
};

export const GROUP_KEYS = ["ascendieron", "descendieron", "llegaron_por_ascenso", "llegaron_por_descenso", "salieron_en_torneo", "repuestos"] as const;
export type GroupKey = (typeof GROUP_KEYS)[number];
export type MovementsData = { liga: string; season: number; count: number; groups: Record<GroupKey, MovementItem[]> };

export const GROUP_LABELS: Record<GroupKey, string> = {
  ascendieron: "Ascendieron al terminar la temporada",
  descendieron: "Descendieron al terminar la temporada",
  llegaron_por_ascenso: "Llegaron por ascenso",
  llegaron_por_descenso: "Llegaron por descenso",
  salieron_en_torneo: "Salieron durante el torneo",
  repuestos: "Repuestos o admitidos",
};

export const TYPE_LABELS: Record<MovementType, string> = {
  ascenso: "Ascenso", descenso: "Descenso", descenso_administrativo: "Descenso administrativo", reposicion: "Reposición", ingreso: "Ingreso",
  retiro: "Retiro", expulsion: "Expulsión", descalificacion: "Descalificación", licencia_revocada: "Licencia revocada",
};

const BADGES: Record<MovementType, { symbol: string; label: string }> = {
  ascenso: { symbol: "▲", label: "Ascendió" }, descenso: { symbol: "▼", label: "Descendió" }, descenso_administrativo: { symbol: "▼", label: "Descenso administrativo" },
  reposicion: { symbol: "↺", label: "Repuesto" }, ingreso: { symbol: "↺", label: "Ingresó" },
  retiro: { symbol: "✖", label: "Se retiró" }, expulsion: { symbol: "✖", label: "Fue expulsado" }, descalificacion: { symbol: "✖", label: "Fue descalificado" }, licencia_revocada: { symbol: "✖", label: "Perdió la licencia" },
};
const PRIORITY: MovementType[] = ["retiro", "expulsion", "descalificacion", "licencia_revocada", "descenso_administrativo", "descenso", "ascenso", "reposicion", "ingreso"];

export function badgeFor(tipo: MovementType): { symbol: string; label: string } {
  return BADGES[tipo];
}

export function flattenMovements(data: MovementsData | null): MovementItem[] {
  return data === null ? [] : GROUP_KEYS.flatMap((key) => data.groups[key]);
}

/** Una insignia por club para las tablas: gana el movimiento más grave. */
export function badgesByClub(data: MovementsData | null): Record<string, MovementType> {
  const best: Record<string, MovementType> = {};
  for (const entry of flattenMovements(data)) {
    const current = best[entry.club_id];
    if (current === undefined || PRIORITY.indexOf(entry.tipo) < PRIORITY.indexOf(current)) best[entry.club_id] = entry.tipo;
  }
  return best;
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
      return `${TYPE_LABELS[entry.tipo]}${entry.name ? `: ${entry.name}` : ""}${entry.fecha ? ` (${formatDate(entry.fecha)})` : ""}. ${entry.motivo}`;
    }
  }
  return null;
}

/** Ficha del club desde la página de una liga: la de Liga 1 si hay `team_id`, la de la competición si hay `club_key`. */
export function clubHref(entry: MovementItem, pageLiga: string, season: number): string | null {
  if (pageLiga === "liga-1") return entry.team_id === null ? null : `/equipos/${slug(entry.team_id, entry.name ?? "")}?season=${season}`;
  return entry.club_key === null ? null : `/${pageLiga}/${season}/clubes/${encodeURIComponent(entry.club_key)}`;
}

/** Los años de un club por liga y sus movimientos, de `GET /v1/clubs/{club_id}/trayectoria`. */
export type ClubTrajectory = {
  club_id: string; name: string;
  seasons: { liga: string; season: number; name: string | null; n_matches: number }[];
  movements: { liga: string; season: number; tipo: MovementType; fecha: string | null; desde_liga: string; hacia_liga: string; motivo: string }[];
};

/**
 * Aviso de la hoja de un partido anulado o aplazado, con el motivo del movimiento que lo explica si lo hay. Lo jugado no lleva aviso.
 * Lo de oficio solo lo lleva si la página pasa su propio texto en `awardedText` (la hoja de competición ya tiene el suyo y no lo pasa).
 */
export function calendarNotice(status: CalendarStatusValue | undefined, note: string | null, awardedText?: string): string | null {
  const head = status === "annulled" ? "Partido anulado." : status === "postponed" ? "Partido aplazado." : status === "awarded" ? awardedText : undefined;
  return head ? (note ? `${head} ${note}` : head) : null;
}

/** `true` si el partido no se jugó con normalidad: de oficio, anulado o aplazado. */
export function isUnusual(status: CalendarStatusValue | undefined): boolean {
  return status !== undefined && status !== "played";
}

/**
 * Etiqueta breve (en minúscula) del estado de un partido en una lista de pendientes, como el simulador o el calendario de la carrera por el título.
 * `calendar_status` llama «aplazado» a todo partido sin marcador, también al que todavía no se juega: por eso «aplazado» solo sale si la fuente de la fila lo dijo (`rawStatus`).
 */
export function pendingStatusLabel(status: CalendarStatusValue | undefined, rawStatus: string | null | undefined): string | null {
  if (status === "awarded") return "de oficio";
  if (status === "annulled") return "anulado";
  return rawStatus === "postponed" ? "aplazado" : null;
}

/**
 * En la fila de un partido de un equipo, ¿se muestra el estado junto al resultado? Sí si tiene marcador (un resultado de oficio) o está anulado, o si un movimiento explica el motivo.
 * Un aplazado sin marcador ni motivo no: la celda ya dice «Aplazado», «Cancelado» o «Sin marcador».
 */
export function showsStatusBesideResult(status: CalendarStatusValue | undefined, hasResult: boolean, hasNote: boolean): boolean {
  return isUnusual(status) && (hasResult || status === "annulled" || hasNote);
}
