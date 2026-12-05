import { pctText } from "./altitude";
import type { CleanSheetBlock } from "./types";

/** Los puestos para los que la valla invicta dice algo del jugador: arqueros, defensas y mediocampistas. Un delantero no la defiende. */
export const CLEAN_SHEET_ROLES = ["G", "D", "M"];

export const showsCleanSheets = (role: string | null | undefined): boolean => role !== null && role !== undefined && CLEAN_SHEET_ROLES.includes(role);

/** «14 de 31» o un guion si no jugó ningún partido de ese tipo. */
export const cleanSheetsText = (block: Pick<CleanSheetBlock, "clean_sheets" | "matches">): string => (block.matches === 0 ? "—" : `${block.clean_sheets} de ${block.matches}`);

export const shareText = (block: Pick<CleanSheetBlock, "share">): string => pctText(block.share);

/** El texto que acompaña a la cifra «sin él» (solo se muestra con al menos un partido): el porcentaje y los partidos de que sale. */
export const withoutHint = (block: Pick<CleanSheetBlock, "matches" | "share">): string => `${shareText(block)} · ${block.matches} ${block.matches === 1 ? "partido" : "partidos"}`;

export const CLEAN_SHEET_CAUTION =
  "La valla invicta es del equipo: pesan el rival, la sede y el resto de la defensa. Que no haya goles con él en la cancha no quiere decir que él los evitó; contrasta con otras temporadas.";
