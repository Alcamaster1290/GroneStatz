/** Un marcador, local primero. */
export interface ScorePair {
  home: number;
  away: number;
}

/** Un partido cuyo resultado cambió una resolución oficial: el marcador que se jugó en cancha (anulado) y el oficial (el que cuenta). `result_override` de la API. */
export interface ResultOverride {
  field: ScorePair;
  official: ScorePair;
}

export interface OverrideView {
  label: string;
  official: string;
  field: string;
  caption: string;
  /** Lo que lee un lector de pantalla del marcador oficial, sin el rótulo (que ya está visible justo arriba): «0 a 3». */
  spokenOfficial: string;
  /** Lo que lee del de cancha: el tachado se ve pero no se anuncia, así que se dice con palabras que quedó anulado. */
  spokenField: string;
}

/** El rótulo sobre el marcador oficial. */
export const OFFICIAL_LABEL = "Resultado oficial";
/** Lo que dice el marcador tachado, a su lado. */
export const FIELD_CAPTION = "en cancha, anulado";

function isScore(value: unknown): value is ScorePair {
  if (typeof value !== "object" || value === null) return false;
  const { home, away } = value as Record<string, unknown>;
  return [home, away].every((goals) => typeof goals === "number" && Number.isInteger(goals) && goals >= 0);
}

const dash = (pair: ScorePair) => `${pair.home} – ${pair.away}`;
const spoken = (pair: ScorePair) => `${pair.home} a ${pair.away}`;

/**
 * Cómo se muestra el resultado oficial de un partido con el de cancha tachado. `null` si no hay `result_override` (la página queda como estaba, también con una API anterior) o si viene
 * malformado o con los dos marcadores iguales: no se pinta un tachado a medias ni uno que no tacha nada.
 */
export function overrideView(override: ResultOverride | null | undefined): OverrideView | null {
  if (!override || !isScore(override.field) || !isScore(override.official)) return null;
  const { field, official } = override;
  if (field.home === official.home && field.away === official.away) return null;
  return {
    label: OFFICIAL_LABEL,
    official: dash(official),
    field: dash(field),
    caption: FIELD_CAPTION,
    spokenOfficial: spoken(official),
    spokenField: `Resultado en cancha ${spoken(field)}, anulado`,
  };
}

/** El aviso del cuadro del marcador cuando el partido tiene resultado oficial distinto del de cancha. Con hoja, aclara que los goles, tarjetas y alineaciones son los del partido jugado. */
export function overrideNotice(hasSheet: boolean): string {
  const base = "El resultado se cambió por una resolución del torneo: el marcador en cancha quedó anulado.";
  return hasSheet ? `${base} Los goles, las tarjetas y las alineaciones son los del partido que se jugó.` : base;
}

/**
 * El aviso que lleva la página de competiciones, o `null`. Sin resultado oficial no hay aviso; un walkover ya tiene el suyo («Partido adjudicado de oficio…»), que no se repite.
 * Solo el partido jugado y cambiado en mesa necesita explicar por qué el marcador de cancha está tachado.
 */
export function overrideNoticeFor(view: OverrideView | null, walkover: boolean, hasSheet: boolean): string | null {
  return view && !walkover ? overrideNotice(hasSheet) : null;
}
