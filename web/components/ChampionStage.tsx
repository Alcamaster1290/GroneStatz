import Link from "next/link";
import type { CSSProperties } from "react";
import { asset } from "@/lib/api";
import type { LeaderRow, PodiumLeaders } from "@/lib/leaders";
import { LIGA_NAME, PROMOTES_TO, type Place, type Podium, type PodiumLiga, type PodiumPlace } from "@/lib/podium";

const MEDAL: Record<Place, "gold" | "silver" | "bronze"> = { 1: "gold", 2: "silver", 3: "bronze" };
const ORDINAL: Record<Place, string> = { 1: "1.º", 2: "2.º", 3: "3.º" };
/** Alto del escalón (px), orden visual (2.º, 1.º, 3.º; el DOM va 1, 2, 3) y espera de su animación (ms). */
const STEP: Record<Place, { height: number; order: string; delay: number }> = {
  1: { height: 120, order: "order-2", delay: 200 },
  2: { height: 88, order: "order-1", delay: 100 },
  3: { height: 64, order: "order-3", delay: 0 },
};

/** La copa en coordenadas del viewBox (200 × 240). */
const BOWL = "M38 36 H162 V62 C162 106 136 133 100 135 C64 133 38 106 38 62 Z";
const STAR = "M0 -7 L1.8 -1.8 L7 0 L1.8 1.8 L0 7 L-1.8 1.8 L-7 0 L-1.8 -1.8 Z";
const SPARKS = [
  { x: 28, y: 26, s: 1, delay: 1350 },
  { x: 174, y: 18, s: 0.8, delay: 1450 },
  { x: 12, y: 78, s: 0.7, delay: 1600 },
  { x: 190, y: 86, s: 1, delay: 1520 },
  { x: 60, y: 6, s: 0.6, delay: 1700 },
  { x: 142, y: 2, s: 0.75, delay: 1400 },
];
const CONFETTI = [
  { x: 20, delay: 1400, spin: 260, fall: 140, color: "var(--medal-gold)" },
  { x: 38, delay: 1550, spin: -200, fall: 155, color: "var(--accent)" },
  { x: 56, delay: 1450, spin: 320, fall: 130, color: "var(--medal-bronze)" },
  { x: 74, delay: 1650, spin: -280, fall: 150, color: "var(--medal-silver)" },
  { x: 92, delay: 1500, spin: 220, fall: 120, color: "var(--medal-gold)" },
  { x: 110, delay: 1700, spin: -240, fall: 145, color: "var(--accent)" },
  { x: 128, delay: 1420, spin: 300, fall: 135, color: "var(--medal-bronze)" },
  { x: 146, delay: 1600, spin: -260, fall: 150, color: "var(--medal-gold)" },
  { x: 164, delay: 1480, spin: 240, fall: 125, color: "var(--medal-silver)" },
  { x: 182, delay: 1850, spin: -300, fall: 140, color: "var(--accent)" },
];

function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .map((word) => word[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();
}

/** Escudo que llena su caja (cuadrada), centrado y sin deformar; sin archivo, el monograma en el color del club.
 * `eager`: el podio va en la cabecera y con `lazy` el escudo podría «caer» vacío durante la animación. */
function CrestImage({ club, size }: { club: PodiumPlace; size: number }) {
  const src = asset(club.crest);
  if (src) {
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={src} alt="" width={size} height={size} loading="eager" className="block h-full w-full object-contain" />;
  }
  return (
    <span aria-hidden="true" className="flex h-full w-full items-center justify-center rounded-full font-semibold text-white" style={{ background: club.color ?? "var(--draw)", fontSize: Math.max(10, size * 0.36) }}>
      {initials(club.clubName)}
    </span>
  );
}

function ClubName({ club, className }: { club: PodiumPlace; className: string }) {
  return club.href ? (
    <Link href={club.href} className={`${className} break-words hover:underline`}>
      {club.clubName}
    </Link>
  ) : (
    <span className={`${className} break-words`}>{club.clubName}</span>
  );
}

function Promoted({ club, liga }: { club: PodiumPlace; liga: PodiumLiga }) {
  const to = PROMOTES_TO[liga];
  if (!club.promoted || !to || club.label === "Ascendido") return null; // «Ascendido» ya lo dice
  return (
    <p className="mt-0.5 text-xs font-medium text-win">
      <span aria-hidden="true">▲ </span>Asciende a la {to}
    </p>
  );
}

/** El trofeo en SVG (decorativo: el nombre del campeón está en el texto). Los ids llevan `uid` para que dos podios en una página no compartan degradados. */
function Trophy({ uid, season }: { uid: string; season: number }) {
  const metal = `url(#${uid}-metal)`;
  return (
    <svg viewBox="0 0 200 240" width="200" height="240" className="absolute inset-0 h-full w-full overflow-visible" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id={`${uid}-metal`} x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="var(--medal-gold-deep)" />
          <stop offset="0.24" stopColor="var(--medal-gold-fill)" />
          <stop offset="0.42" stopColor="var(--medal-gold-hi)" />
          <stop offset="0.62" stopColor="var(--medal-gold-fill)" />
          <stop offset="1" stopColor="var(--medal-gold-deep)" />
        </linearGradient>
        <radialGradient id={`${uid}-halo`}>
          <stop offset="0" stopColor="var(--medal-gold-fill)" stopOpacity="0.9" />
          <stop offset="1" stopColor="var(--medal-gold-fill)" stopOpacity="0" />
        </radialGradient>
        <linearGradient id={`${uid}-sheen`} x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#ffffff" stopOpacity="0" />
          <stop offset="0.5" stopColor="#ffffff" stopOpacity="0.75" />
          <stop offset="1" stopColor="#ffffff" stopOpacity="0" />
        </linearGradient>
        <clipPath id={`${uid}-bowl`}>
          <path d={BOWL} />
        </clipPath>
      </defs>

      <circle className="podium-halo" cx="100" cy="82" r="80" fill={`url(#${uid}-halo)`} />

      {/* asas: contorno oscuro y relleno, detrás de la copa */}
      <g fill="none" strokeLinecap="round">
        <path d="M44 50 C14 50 12 98 50 108" stroke="var(--medal-gold)" strokeWidth="11" />
        <path d="M44 50 C14 50 12 98 50 108" stroke="var(--medal-gold-fill)" strokeWidth="6" />
        <path d="M156 50 C186 50 188 98 150 108" stroke="var(--medal-gold)" strokeWidth="11" />
        <path d="M156 50 C186 50 188 98 150 108" stroke="var(--medal-gold-fill)" strokeWidth="6" />
      </g>

      <path d={BOWL} fill={metal} stroke="var(--medal-gold)" strokeWidth="2" strokeLinejoin="round" />
      <g clipPath={`url(#${uid}-bowl)`}>
        <path d="M54 46 C52 86 62 112 82 126" fill="none" stroke="#ffffff" strokeOpacity="0.5" strokeWidth="6" strokeLinecap="round" />
        <g transform="skewX(-18)">
          <rect className="podium-sheen" x="-40" y="20" width="34" height="130" fill={`url(#${uid}-sheen)`} />
        </g>
      </g>
      <ellipse cx="100" cy="36" rx="62" ry="7" fill="var(--medal-gold-fill)" stroke="var(--medal-gold)" strokeWidth="2" />
      <ellipse cx="100" cy="36.5" rx="52" ry="3.6" fill="var(--medal-gold-deep)" opacity="0.45" />

      {/* cuello, nudo, pie y base con la placa del año */}
      <path d="M88 135 H112 L107 150 H93 Z" fill={metal} stroke="var(--medal-gold)" strokeWidth="1.5" strokeLinejoin="round" />
      <ellipse cx="100" cy="153" rx="15" ry="5.5" fill={metal} stroke="var(--medal-gold)" strokeWidth="1.5" />
      <path d="M95 158 C95 172 88 182 76 190 H124 C112 182 105 172 105 158 Z" fill={metal} stroke="var(--medal-gold)" strokeWidth="1.5" strokeLinejoin="round" />
      <rect x="64" y="190" width="72" height="11" rx="2" fill={metal} stroke="var(--medal-gold)" strokeWidth="1.5" />
      <rect x="50" y="201" width="100" height="30" rx="3" fill="var(--medal-gold-deep)" stroke="var(--medal-gold)" strokeWidth="1.5" />
      <rect x="70" y="208" width="60" height="16" rx="2" fill="var(--surface)" stroke="var(--medal-gold)" strokeWidth="1" />
      <text x="100" y="220" textAnchor="middle" fontSize="11" fontWeight="600" fill="var(--ink)" className="num">
        {season}
      </text>

      {/* medallón donde se posa el escudo (el <img> va encima, en HTML). Siempre claro, también en el tema oscuro: los escudos se dibujan para fondo claro y uno azul marino se perdería sobre --surface */}
      <circle cx="100" cy="82" r="35" fill="#ffffff" stroke="var(--medal-gold)" strokeWidth="2.5" />
      <circle cx="100" cy="82" r="30.5" fill="none" stroke="var(--medal-gold-fill)" strokeWidth="1" strokeDasharray="2 3" />

      {SPARKS.map((spark, index) => (
        <g key={`s${index}`} transform={`translate(${spark.x} ${spark.y}) scale(${spark.s})`}>
          <path className="podium-spark" d={STAR} fill="var(--medal-gold-fill)" stroke="var(--medal-gold)" strokeWidth="0.8" style={{ animationDelay: `${spark.delay}ms` }} />
        </g>
      ))}
      {CONFETTI.map((piece, index) => (
        <rect
          key={`c${index}`}
          className="podium-confetti"
          x={piece.x}
          y="-6"
          width="3.5"
          height="7"
          rx="1"
          fill={piece.color}
          style={{ animationDelay: `${piece.delay}ms`, "--spin": `${piece.spin}deg`, "--fall": `${piece.fall}px` } as CSSProperties}
        />
      ))}
    </svg>
  );
}

function Column({ place, clubs, liga, pointsNote }: { place: Place; clubs: PodiumPlace[]; liga: PodiumLiga; pointsNote: string | null }) {
  const step = STEP[place];
  const medal = `var(--medal-${MEDAL[place]})`;
  const crest = clubs.length > 1 ? 40 : 52;
  const label = clubs[0]?.label ?? "Sin dato";
  return (
    <li className={`${step.order} row-span-2 grid min-w-0 grid-rows-subgrid px-1.5`}>
      <div className="flex flex-col items-center justify-end">
        {clubs.length > 0 ? (
          <div className="podium-pop mb-2 flex items-end justify-center gap-1.5" style={{ animationDelay: `${step.delay + 420}ms` }}>
            {clubs.map((club) => (
              <span key={club.id} className="block shrink-0" style={{ width: crest, height: crest }}>
                <CrestImage club={club} size={crest} />
              </span>
            ))}
          </div>
        ) : null}
        <div
          className={`podium-step flex w-full flex-col items-center rounded-t-md border border-b-0 pt-2 ${clubs.length ? "" : "border-dashed"}`}
          style={{ height: step.height, animationDelay: `${step.delay}ms`, borderColor: medal, borderTopWidth: 4, background: clubs.length ? `color-mix(in srgb, ${medal} 14%, var(--surface))` : "var(--wash)" }}
        >
          <span className="num text-2xl font-semibold leading-none text-ink">
            {ORDINAL[place]}
            <span className="sr-only"> puesto</span>
          </span>
          {clubs.length === 1 && clubs[0].points !== null ? (
            <span className="num mt-1.5 text-xs text-muted">
              {clubs[0].points} pts{pointsNote ? <span className="sr-only"> {pointsNote}</span> : null}
            </span>
          ) : null}
        </div>
      </div>
      <div className="border-t-2 border-line-strong pt-2 text-center">
        <span className="inline-block rounded-full border px-2 py-0.5 text-[0.7rem] font-semibold uppercase leading-4 tracking-wide" style={{ borderColor: medal, color: medal }}>
          {label}
        </span>
        {clubs.length === 0 ? <p className="mt-1 text-sm text-muted">Sin dato</p> : null}
        {clubs.map((club) => (
          <div key={club.id} className="mt-1">
            <ClubName club={club} className="line-clamp-2 block text-sm font-semibold leading-5" />
            <Promoted club={club} liga={liga} />
          </div>
        ))}
        {clubs[0]?.detail ? (
          <p className="mt-0.5 line-clamp-2 text-xs leading-4 text-muted" title={clubs[0].detail}>
            {clubs[0].detail}
          </p>
        ) : null}
      </div>
    </li>
  );
}

/** Alto de una fila de las tablas de goleadores y asistentes (px): cinco filas = 120 px, que es también el alto mínimo de la nota «no se registran». Con título y marco, las dos tablas y el hueco entre ellas suman 294 px: caben en los 297,6 px que miden el trofeo con su pie y el podio, y la tarjeta no crece. */
const LEADER_ROW = 24;
const LEADER_ROWS = 5;

/** Escudo de 16 px de lado fijo (sin saltos al cargar). Sin imagen, un círculo del lavado de la tarjeta en el mismo hueco: a ese tamaño un monograma no se lee. */
function MiniCrest({ src }: { src: string | null }) {
  const url = asset(src);
  if (url) {
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={url} alt="" width={16} height={16} loading="eager" className="block h-4 w-4 object-contain" />;
  }
  return <span className="block h-4 w-4 rounded-full bg-wash" />;
}

/** El nombre del jugador: enlace a su ficha si la hay (Liga 1), texto si no. Una sola línea; si no cabe, puntos suspensivos y el nombre completo en `title`. */
function LeaderName({ row }: { row: LeaderRow }) {
  // el nombre no se encoge por culpa del club: hasta el 70 % de la celda es suyo y lo que falta lo cede el club, que es lo que se trunca primero
  const className = `shrink-0 truncate text-sm font-medium ${row.clubName ? "max-w-[70%]" : "max-w-full"}`;
  return row.href ? (
    <Link href={row.href} title={row.name} className={`${className} hover:underline`}>
      {row.name}
    </Link>
  ) : (
    <span title={row.name} className={className}>
      {row.name}
    </span>
  );
}

/**
 * Una de las dos tablas de la tercera columna: título visible, `<table>` de cinco filas (puesto, escudo, jugador y club, cifra) o, si no hay filas, una nota en el mismo marco y con el mismo alto.
 * El escudo es decorativo (`aria-hidden` en toda su columna) y el club se lee junto al jugador, separado por una coma que solo oyen los lectores de pantalla.
 */
function LeaderBlock({ uid, title, caption, unit, rows, note, hint }: { uid: string; title: string; caption: string; unit: string; rows: LeaderRow[]; note: string; hint?: string }) {
  return (
    <section aria-labelledby={`${uid}-h`} className="min-w-0 rounded-md border border-line">
      <h3 id={`${uid}-h`} title={hint} className="border-b border-line px-2.5 py-0.5 text-xs uppercase leading-4 tracking-wide text-muted">
        {title}
      </h3>
      {rows.length === 0 ? (
        <p className="flex items-center justify-center px-4 text-center text-sm text-muted" style={{ minHeight: LEADER_ROW * LEADER_ROWS }}>
          {note}
        </p>
      ) : (
        <div style={{ minHeight: LEADER_ROW * LEADER_ROWS }}>
          <table className="w-full table-fixed">
            <caption className="sr-only">{caption}</caption>
            <colgroup>
              <col className="w-7" />
              <col className="w-5" />
              <col />
              <col className="w-10" />
            </colgroup>
            <thead className="sr-only">
              <tr>
                <th scope="col">Puesto</th>
                <th scope="col" aria-hidden="true">
                  Escudo
                </th>
                <th scope="col">Jugador y club</th>
                <th scope="col">{unit}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.rank} className="border-t border-line first:border-t-0" style={{ height: LEADER_ROW }}>
                  <td className="num pl-2.5 text-xs text-muted">{row.rank}</td>
                  <td aria-hidden="true" className="p-0 align-middle">
                    <MiniCrest src={row.clubCrest} />
                  </td>
                  <td className="overflow-hidden px-1.5 align-middle">
                    <div className="flex min-w-0 items-baseline gap-1.5">
                      <LeaderName row={row} />
                      {row.clubName ? (
                        <>
                          <span className="sr-only">, </span>
                          <span title={row.clubName} className="min-w-0 flex-1 truncate text-xs text-muted">
                            {row.clubName}
                          </span>
                        </>
                      ) : null}
                    </div>
                  </td>
                  <td className="num pr-2.5 text-right text-sm font-semibold">{row.value}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

/** La tercera columna: goleadores arriba y asistentes abajo. `assists: null` (Liga 2 y 3) no tiene asistentes: en su lugar van los arqueros con más porterías a cero (`cleanSheets`) o, si el API no los trae,
 * la nota de que esa liga no registra asistencias. */
function LeadersColumn({ uid, league, season, leaders }: { uid: string; league: string; season: number; leaders: PodiumLeaders }) {
  return (
    <div className="grid min-w-0 grid-cols-1 gap-2 md:col-span-2 md:grid-cols-2 xl:col-span-1 xl:grid-cols-1 xl:self-center">
      <LeaderBlock
        uid={`${uid}-goles`}
        title="Goleadores"
        caption={`Máximos goleadores de la ${league} ${season}: puesto, jugador y club, y goles`}
        unit="Goles"
        rows={leaders.scorers}
        note="Sin goles registrados en esta temporada."
      />
      {leaders.assists === null && leaders.cleanSheets ? (
        <LeaderBlock
          uid={`${uid}-porterias`}
          title="Arqueros: porterías a cero"
          caption={`Arqueros con más porterías a cero de la ${league} ${season}: puesto, arquero y club, y porterías a cero. El arquero es el primer titular de la ficha y la portería cuenta si jugó todo el partido y su club no recibió gol`}
          unit="Porterías a cero"
          rows={leaders.cleanSheets}
          note="Sin porterías a cero registradas en esta temporada."
          hint="El arquero es el primer titular de la ficha (la fuente no registra posiciones). Suma una portería a cero si jugó todo el partido y su club no recibió gol."
        />
      ) : (
        <LeaderBlock
          uid={`${uid}-asistencias`}
          title="Asistentes"
          caption={`Máximos asistentes de la ${league} ${season}: puesto, jugador y club, y asistencias`}
          unit="Asistencias"
          rows={leaders.assists ?? []}
          note={leaders.assists === null ? "Las asistencias no se registran en esta liga." : "Sin asistencias registradas en esta temporada."}
        />
      )}
    </div>
  );
}

/** Cabecera de una temporada terminada: el trofeo con el escudo del campeón y, al lado, el podio de tres escalones. Sin campeón no ocupa lugar.
 * Con `leaders`, la tercera columna son las tablas de goleadores y asistentes y los datos de la final pasan a una línea bajo el criterio; sin ellos, siguen en la tercera columna.
 * Solo SVG y CSS (`.podium-*` en globals.css): sin JavaScript de cliente. Con «reducir movimiento» queda el estado final, quieto. */
export default function ChampionStage({ podium, leaders = null }: { podium: Podium; leaders?: PodiumLeaders | null }) {
  const champion = podium.places.find((item) => item.place === 1);
  if (!champion) return null;
  const uid = `podio-${podium.liga}-${podium.season}`;
  const league = LIGA_NAME[podium.liga];
  return (
    <section aria-labelledby={`${uid}-titulo`} className="mb-5 rounded-lg border border-line bg-surface p-4">
      <header className="mb-4">
        <h2 id={`${uid}-titulo`} className="text-base font-semibold">
          Campeón · {league} {podium.season}
        </h2>
        <p className="mt-0.5 text-sm text-muted">{podium.criterion}</p>
        {leaders && podium.facts.length > 0 ? (
          <p className="mt-0.5 text-sm">
            {podium.facts.map((fact, index) => (
              <span key={fact.term}>
                {index > 0 ? <span className="text-muted"> · </span> : null}
                <span className="text-muted">{fact.term}: </span>
                <span className="num">{fact.detail}</span>
              </span>
            ))}
          </p>
        ) : null}
      </header>
      <div className="grid grid-cols-1 items-end gap-6 md:grid-cols-[13rem_minmax(0,34rem)] md:gap-10 xl:grid-cols-[13rem_minmax(0,34rem)_minmax(0,1fr)]">
        <figure className="mx-auto w-52 md:mx-0">
          <div role="img" aria-label={`Trofeo de campeón con el escudo de ${champion.clubName}`} className="relative aspect-[200/240] w-full">
            <Trophy uid={uid} season={podium.season} />
            <div className="podium-crown absolute" style={{ left: "36%", top: "22.5%", width: "28%", height: "23.333%" }}>
              <CrestImage club={champion} size={58} />
            </div>
          </div>
          <figcaption className="mt-2 text-center">
            <span className="block text-xs uppercase tracking-wide text-muted">Campeón</span>
            <ClubName club={champion} className="block text-lg font-semibold leading-6" />
            <Promoted club={champion} liga={podium.liga} />
          </figcaption>
        </figure>

        {/* dos filas compartidas (escalones y rótulos): cada columna las hereda por subgrid, así las bases quedan en la misma línea aunque un rótulo tenga más texto que otro */}
        <ol aria-label={`Podio de la ${league} ${podium.season}`} className="grid grid-cols-3 grid-rows-[1fr_auto]">
          {([1, 2, 3] as const).map((place) => (
            <Column key={place} place={place} clubs={podium.places.filter((item) => item.place === place)} liga={podium.liga} pointsNote={podium.pointsNote} />
          ))}
        </ol>

        {leaders ? (
          <LeadersColumn uid={uid} league={league} season={podium.season} leaders={leaders} />
        ) : podium.facts.length > 0 ? (
          <dl className="space-y-2 self-center text-sm md:col-span-2 xl:col-span-1">
            {podium.facts.map((fact) => (
              <div key={fact.term}>
                <dt className="text-xs uppercase tracking-wide text-muted">{fact.term}</dt>
                <dd className="num">{fact.detail}</dd>
              </div>
            ))}
          </dl>
        ) : null}
      </div>
    </section>
  );
}
