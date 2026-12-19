/** Lo que ya se sabe de una temporada que todavía no empieza (2027), liga por liga: reglas de extranjeros y de juveniles frente a las de 2026, quién llega y quién sale, y lo que aún no se publicó.
 * Investigado el 2026-12-18 y revisado el 2026-12-19. Las reglas de extranjeros y de juveniles, y la suspensión por Fecha FIFA, son las del plan 2027-2030 de la FPF (oficial); las licencias, las del Reglamento de Licencias de la Liga (oficial);
 * los clubes salen de la prensa; el formato, las fechas y los criterios de ascenso y descenso de 2027 NO están publicados y se dicen así, sin inventarlos. Cada fila lleva su estado para que nada anunciado pase por confirmado. */

export type PreviewLiga = "liga-1" | "liga-2" | "liga-3";
/** `confirmado`: lo dice un documento oficial; `anunciado`: lo dice la prensa o un directivo y no hay norma; `sin_dato`: aún no se publicó. */
export type RuleStatus = "confirmado" | "anunciado" | "sin_dato";

export interface PreviewRule {
  label: string;
  /** Lo que rige en 2026. */
  before: string;
  /** Lo que regirá en 2027. */
  after: string;
  status: RuleStatus;
  note?: string;
}

export interface PreviewSource {
  label: string;
  href: string;
}

export interface PreviewSeason {
  liga: PreviewLiga;
  season: number;
  intro: string;
  rules: PreviewRule[];
  pending: string[];
  notes: string[];
  sources: PreviewSource[];
}

/** La temporada de la que hay vista previa. */
export const PREVIEW_SEASON = 2027;
/** Fecha de la investigación, tal como se muestra. */
export const PREVIEW_AS_OF = "19 de diciembre de 2026";

export const STATUS_LABEL: Record<RuleStatus, string> = {
  confirmado: "Confirmado",
  anunciado: "Anunciado",
  sin_dato: "Aún sin publicar",
};

const PLAN: PreviewSource = {
  label: "FPF: nota sobre el plan de fortalecimiento 2027-2030",
  href: "https://fpf.org.pe/fpf-presenta-plan-2027-2030-para-fortalecer-las-competiciones-y-desarrollar-el-talento-peruano/",
};
/** La nota de prensa de la FPF solo resume la Liga 1; las cifras de extranjeros y de juveniles de las tres ligas están en el documento del plan. */
const PLAN_PDF: PreviewSource = {
  label: "FPF: plan de fortalecimiento de competiciones y desarrollo del talento 2027-2030 (PDF)",
  href: "https://fpf.org.pe/wp-content/uploads/2026/10/Plan-de-Fortalecimiento-de-Competiciones-y-Desarrollo-del-Talento-2027-2030-1.pdf",
};

const PLAN_PAGE: PreviewSource = { label: "FPF: plan de competiciones y talento", href: "https://fpf.org.pe/plan-de-competiciones-y-talento/" };
/** Reglamento de la Liga (no de la FPF): cubre la Primera y la Segunda División; la Liga 3 no figura en él. */
const LICENCIAS: PreviewSource = { label: "Reglamento de Licencias de clubes 2027 (PDF)", href: "https://liga1.pe/wp-content/uploads/2026/11/Nuevo-Reglamento-de-Licencias-2027.pdf" };

const DATA: Record<PreviewLiga, PreviewSeason> = {
  "liga-1": {
    liga: "liga-1",
    season: PREVIEW_SEASON,
    intro: "La Liga 1 2027 todavía no tiene reglamento ni bases publicados. Lo que sí es oficial son las reglas de extranjeros y de juveniles y la suspensión por Fecha FIFA, que la FPF presentó en su plan 2027-2030, y el reglamento de licencias de los clubes.",
    rules: [
      {
        label: "Extranjeros inscritos",
        before: "Hasta 7",
        after: "Hasta 6",
        status: "confirmado",
        note: "En el segundo periodo de registro se reemplazan hasta 2; un tercero se autoriza por lesión grave, cirugía, fallecimiento o venta al extranjero.",
      },
      { label: "Extranjeros en cancha a la vez", before: "Hasta 7", after: "Hasta 5", status: "confirmado" },
      {
        label: "Sub-23 en cancha",
        before: "Sin regla en el reglamento 2026",
        after: "1 sub-23 (nacido en 2004 o después)",
        status: "confirmado",
        note: "Un mismo jugador no cuenta a la vez para esta regla y para la bolsa de minutos.",
      },
      {
        label: "Bolsa de minutos con sub-20",
        before: "Sin regla en el reglamento 2026",
        after: "2.200 minutos con sub-20 (2007 o después)",
        status: "confirmado",
        note: "Máximo 1.100 en el Apertura y 1.100 en el Clausura; cuentan hasta 120 minutos por partido y los sub-18 (2009 o después) suman un 25 % más. En 2028 serán 2.500 minutos con sub-20 de 2008 o después.",
      },
      {
        label: "Ventanas FIFA",
        before: "Sin dato de 2026",
        after: "La Liga 1 se suspende hasta 10 días antes de una Fecha FIFA si la FPF lo pide a solicitud del comando técnico de la selección",
        status: "confirmado",
        note: "Una vez que la FPF lo pide, la suspensión es obligatoria. El plan no aclara si los 10 días son el plazo del pedido o el inicio de la suspensión. La Copa de la Liga puede jugarse en esas fechas.",
      },
      {
        label: "Copa de la Liga",
        before: "Sin dato de 2026",
        after: "3 sub-23 (2004 o después) y 1 sub-20 (2007 o después) en cancha; hasta 3 extranjeros a la vez",
        status: "confirmado",
      },
      {
        label: "Licencias",
        before: "Sin dato de 2026",
        after: "Licencia A para jugar la Liga 1; un club que no la obtiene puede apelar al Tribunal de la Liga",
        status: "confirmado",
        note: "Lo dice el Reglamento de Licencias de la Liga. Su resolución es firme y solo cabe acudir al TAS. El reglamento no dice quién ocupa la plaza de un club sin licencia.",
      },
      {
        label: "Clubes",
        before: "18",
        after: "18 previstos",
        status: "anunciado",
        note: "Siguen 16, uno de ellos en suspenso; suben Universidad San Martín y Carlos A. Mannucci, y bajan UTC y FC Cajamarca. El club en suspenso es Sport Boys, que cumple 100 años en 2027: la Comisión de Licencias le negó la Licencia A, el Tribunal confirmó la negativa y el club recurrió al TAS, con plazo hasta el 23 de diciembre para pagar sus deudas. Binacional tiene una orden judicial para jugar la Liga 1, pero tampoco obtuvo la licencia; si se repusiera serían 19 clubes.",
      },
      {
        label: "Formato",
        before: "Apertura, Clausura y playoffs",
        after: "Se prevé repetir el de 2026",
        status: "anunciado",
        note: "Lo dijo un periodista de L1 MAX; no hay bases oficiales. Se mencionaron torneos zonales (dos grupos) por El Niño, pero quien lo dijo lo calificó de rumor.",
      },
    ],
    pending: [
      "Reglamento y bases de la Liga 1 2027.",
      "Fecha de inicio (tentativa: 22 o 23 de enero de 2027, sin aprobar) y de cierre, y la fase final.",
      "Criterio de descenso al terminar 2027: una nota de abril de 2026 dice que la FPF analiza 4 descensos para jugar con 16 clubes en 2028, pero no hay propuesta aprobada.",
      "Sanciones por incumplir las reglas de juveniles y si el sub-23 debe estar desde el inicio del partido.",
      "Cuántos clubes juegan: depende de la licencia de Sport Boys (TAS) y del caso de Binacional (tribunales).",
    ],
    notes: [],
    sources: [PLAN_PDF, PLAN_PAGE, PLAN, LICENCIAS, { label: "Reglamento Liga 1 2026", href: "https://liga1.pe/wp-content/uploads/2026/03/Reglamento-Liga1-Te-Apuesto-2026.pdf" }],
  },
  "liga-2": {
    liga: "liga-2",
    season: PREVIEW_SEASON,
    intro: "La Liga 2 2027 todavía no tiene reglamento ni bases publicados. Los 18 clubes salen de la prensa, y las reglas de extranjeros y de juveniles son las del plan 2027-2030 de la FPF.",
    rules: [
      { label: "Extranjeros inscritos", before: "Hasta 4 (en 2025 eran 5)", after: "Hasta 4", status: "confirmado", note: "En el segundo periodo de registro se reemplazan hasta 2." },
      { label: "Extranjeros en cancha a la vez", before: "Hasta 4", after: "Hasta 3", status: "confirmado" },
      {
        label: "Juveniles en cancha",
        before: "3 sub-23 (2003 o después), uno de ellos nacido en 2005 o después",
        after: "4 sub-23 (2004 o después), al menos 1 sub-21 (2006 o después)",
        status: "confirmado",
        note: "En 2026 incumplirlo costaba perder 3-0 y una multa de 1 UIT; el plan no dice qué sanción habrá en 2027.",
      },
      {
        label: "Licencias",
        before: "Sin dato de 2026",
        after: "Licencia B para jugar la Liga 2; el club que sube por primera vez pide una licencia transitoria, por una sola vez",
        status: "confirmado",
        note: "Lo dice el Reglamento de Licencias de la Liga: quien pide la transitoria debe comprometer su personal clave y su estadio al menos 30 días antes del inicio del campeonato. Un club que baja de la Liga 1 puede pasar de Licencia A a B.",
      },
      {
        label: "Clubes",
        before: "18",
        after: "18 anunciados",
        status: "anunciado",
        note: "Siguen 14. Bajan de la Liga 1 FC Cajamarca y UTC; suben Alianza Lima B (campeón de la Liga 3 2026) y ADA Cajabamba (campeón de la Copa Perú 2026). Salen Universidad San Martín y Carlos A. Mannucci (suben a la Liga 1), Binacional (baja a la Liga 3, en disputa) y FC San Marcos (se retiró del torneo en abril de 2026).",
      },
      {
        label: "Formato",
        before: "2 grupos de 9, fase final con 3 grupos de campeonato y 2 triangulares de descenso, y playoffs",
        after: "Sin publicar",
        status: "sin_dato",
      },
      { label: "Ascensos y descensos", before: "2 suben (el campeón y uno por repechaje) y 2 bajan", after: "Sin publicar", status: "sin_dato" },
    ],
    pending: [
      "Reglamento y bases de la Liga 2 2027: formato, fechas y criterios de ascenso y descenso.",
      "Sanciones por incumplir la regla de juveniles.",
      "Si se exigirá que al menos un juvenil sea de la zona donde el club hace de local: el reglamento 2026 anota que se evaluará para 2027.",
      "Si las reglas de las filiales cambian; se espera que sigan las de 2026.",
    ],
    notes: [
      "Una filial de un club de la Liga 1 puede jugar la Liga 2, pero se entiende que no puede ascender a la Liga 1 mientras su club principal esté allí. El Reglamento de la Liga 2 2026 (arts. 9.2 y 9.3) dice que, si el campeón o el subcampeón participa además en la Liga 1, pierde el derecho a subir y su cupo pasa al tercero de la tabla acumulada. Sport Huancayo B, campeón de la Liga 3 2025, jugó la Liga 2 2026.",
    ],
    sources: [
      PLAN_PDF,
      PLAN_PAGE,
      PLAN,
      LICENCIAS,
      { label: "Reglamento de la Liga 2 2026", href: "https://liga2.pe/wp-content/uploads/2026/07/Abrir-Reglamento-Liga2-Caliente-2026.pdf.pdf" },
    ],
  },
  "liga-3": {
    liga: "liga-3",
    season: PREVIEW_SEASON,
    intro: "La Liga 3 2027 todavía no tiene bases, formato ni fechas publicados. Las reglas de extranjeros y de juveniles son las del plan 2027-2030 de la FPF.",
    rules: [
      {
        label: "Extranjeros",
        before: "Hasta 2, ambos sub-23 (2003 o después); 1 en cancha",
        after: "Hasta 2, ambos sub-23 (2004 o después); 1 en cancha",
        status: "confirmado",
        note: "Se reemplaza 1 jugador en el segundo periodo de registro. Lo único que cambia es el año de nacimiento.",
      },
      {
        label: "Juveniles en cancha",
        before: "5 sub-20 (2006 o después) todo el partido y como máximo 4 mayores (2001 o antes)",
        after: "5 sub-20 (2007 o después), al menos 1 sub-17 (2010 o después)",
        status: "confirmado",
        note: "No hay bolsa de minutos en la Liga 3. El plan no menciona el tope de mayores ni las sanciones. Cada año la edad avanza: en 2028 serán sub-20 de 2008 o después.",
      },
      {
        label: "Clubes",
        before: "37",
        after: "32 plazas, 31 anunciadas",
        status: "anunciado",
        note: "La plaza que falta es del campeón de Tradición Copera 2026, cuyo torneo culminaría el 28 de febrero de 2027, según la prensa. Las listas de la prensa no coinciden del todo.",
      },
      { label: "Formato", before: "4 grupos; los 4 primeros de cada uno pasan a la fase 2, y playoffs", after: "Sin publicar", status: "sin_dato" },
      {
        label: "Descenso a la Copa Perú",
        before: "Bajaron los 2 últimos de cada grupo (8 clubes)",
        after: "Sin publicar",
        status: "sin_dato",
      },
    ],
    pending: [
      "Bases, formato, fechas y sorteo de la Liga 3 2027.",
      "Cuántos cupos de ascenso y descenso habrá y con qué criterio.",
      "Si habrá un tope de filiales o cupos para filiales nuevas.",
      "Sanciones por incumplir las reglas de juveniles.",
      "Si la Liga 3 tendrá licencias de clubes: el Reglamento de Licencias 2027 no la menciona.",
    ],
    notes: [
      "Una filial de un club de la Liga 1 no puede jugar en la misma categoría que su club principal y su techo es la Liga 2. Alianza Lima B, campeón de la Liga 3 2026, sube a la Liga 2 2027, como hizo Sport Huancayo B en 2025. En 2027 se citan seis filiales en la Liga 3: Universitario B, Sporting Cristal B, Melgar B, Cienciano B, Sport Boys B y Universidad César Vallejo B.",
    ],
    sources: [
      PLAN_PDF,
      PLAN_PAGE,
      PLAN,
      { label: "Reglamento de la Copa Perú 2026 (disposición sobre filiales)", href: "https://fpf.org.pe/wp-content/uploads/2026/06/REGLAMENTO-COPA-PERU-2026.pdf" },
    ],
  },
};

export function isPreviewLiga(value: string | undefined | null): value is PreviewLiga {
  return value === "liga-1" || value === "liga-2" || value === "liga-3";
}

/** La vista previa de una liga en una temporada, o `null` si esa temporada no es la que está por empezar o si la API ya tiene datos de ella (`withData`: las temporadas que la API lista):
 * en ese momento la página real la reemplaza sola, sin tocar el código. */
export function previewFor(liga: string | undefined | null, season: number, withData: readonly number[] = []): PreviewSeason | null {
  return season === PREVIEW_SEASON && isPreviewLiga(liga) && !withData.includes(season) ? DATA[liga] : null;
}

/** La temporada con la que abre una liga: la que está por empezar mientras tenga vista previa (la API aún no la lista); si no, la última con datos. `null` si no hay ninguna. */
export function defaultSeason(liga: string | undefined | null, withData: readonly number[]): number | null {
  if (previewFor(liga, PREVIEW_SEASON, withData)) return PREVIEW_SEASON;
  return withData.length > 0 ? Math.max(...withData) : null;
}

export interface SeasonTab {
  season: number;
  /** Es la vista previa (la API aún no lista esa temporada), no una temporada con datos. */
  preview: boolean;
}

/** Las pestañas de año de una liga, de mayor a menor y sin repetir: las temporadas que lista la API y, mientras haya vista previa, 2027 como una más. Cuando la API ya la lista, es una temporada real. */
export function seasonTabs(liga: string | undefined | null, withData: readonly number[]): SeasonTab[] {
  const seasons = Array.from(new Set(withData));
  const preview = previewFor(liga, PREVIEW_SEASON, withData) !== null;
  if (preview) seasons.push(PREVIEW_SEASON);
  return seasons.sort((a, b) => b - a).map((season) => ({ season, preview: preview && season === PREVIEW_SEASON }));
}

/** El año de la última temporada que ya tiene datos, para el enlace «ver la temporada anterior» de la vista previa. */
export function previousSeason(): number {
  return PREVIEW_SEASON - 1;
}
