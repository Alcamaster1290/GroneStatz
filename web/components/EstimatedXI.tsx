import { PitchGround, PitchLines } from "@/components/PitchLines";
import { DEFAULT_DUEL_COLORS, type DuelColors, inkOn } from "@/lib/matchView";
import { FULL_PITCH, averagePositionToPitch } from "@/lib/pitch";
import { DORSAL_FONT, LABEL_FONT, XI_DOT, XI_VIEW, labelPlace, placeLabels, shortSurname, spreadDots, type XiPlayer } from "@/lib/xi";

const { width: WIDTH, height: HEIGHT } = FULL_PITCH;
/** Un círculo de radio 10 mide 62,8: diez trazos de 4 y diez huecos de 2,28 cierran el contorno sin cortes raros. */
const DASH = "4 2.28";

/** Un club en el dibujo; `xi` es `null` cuando no se pudo estimar (`estimatedXi`). */
export interface XiSide {
  name: string;
  xi: XiPlayer[] | null;
}

/** El muestrario de un club: un círculo del color del club con el mismo contorno discontinuo que los puntos de la cancha. */
function Swatch({ color }: { color: string }) {
  return <span aria-hidden className="inline-block h-3 w-3 shrink-0 rounded-full border-[1.5px] border-dashed border-ink" style={{ background: color }} />;
}

/**
 * La cancha de un club con sus once titulares. Los dos clubes se dibujan con la misma orientación (el ataque hacia la derecha, la del local de `averagePositionToPitch`):
 * como cada uno tiene su cancha ya no comparten espacio ni hay un rival que tape puntos. Los lugares 5 a 10 de la tabla caen juntos en el centro, así que `spreadDots`
 * separa los que se taparían y `placeLabels` escribe cada apellido donde cabe (debajo, encima, a un lado o en una esquina) o lo omite.
 */
function ClubPitch({ name, color, xi }: { name: string; color: string; xi: XiPlayer[] }) {
  const dots = spreadDots(
    xi.map((player) => ({ player, id: player.key, text: shortSurname(player.name), ...averagePositionToPitch("home", player.x, player.y, WIDTH, HEIGHT) })),
    FULL_PITCH,
  );
  const labels = placeLabels(dots, FULL_PITCH);
  return (
    <div className="min-w-0">
      <h3 className="mb-1.5 flex items-center gap-1.5 text-sm font-semibold">
        <Swatch color={color} /> {name}
      </h3>
      <svg
        viewBox={`${XI_VIEW.x} ${XI_VIEW.y} ${XI_VIEW.width} ${XI_VIEW.height}`}
        role="img"
        aria-label={`Alineación estimada de ${name}: posiciones aproximadas de sus once titulares, no registradas ni indicativas de una formación; son las mismas en todos los partidos y solo cambia quién ocupa cada lugar. Los titulares están en texto debajo de los dibujos.`}
        className="h-auto w-full"
      >
        <PitchGround />
        <PitchLines />
        {dots.map(({ player, id, cx, cy }) => (
          <g key={id}>
            <title>{`${player.name}${player.shirt !== null ? `, dorsal ${player.shirt}` : ""} (posición estimada)`}</title>
            <circle cx={cx} cy={cy} r={XI_DOT} fill={color} stroke="var(--ink)" strokeWidth={1.7} strokeDasharray={DASH} />
            {player.shirt !== null ? (
              <text x={cx} y={cy + DORSAL_FONT * 0.34} textAnchor="middle" fontSize={DORSAL_FONT} fontWeight={700} fill={inkOn(color)}>
                {player.shirt}
              </text>
            ) : null}
          </g>
        ))}
        {dots.map((dot) => {
          const spot = labels[dot.id];
          if (!spot || !dot.text) return null;
          const { x, y, anchor } = labelPlace(dot, spot);
          return (
            <text key={`label-${dot.id}`} x={x} y={y} textAnchor={anchor} fontSize={LABEL_FONT} fontWeight={600} fill="var(--ink)" stroke="var(--pitch)" strokeWidth={3} paintOrder="stroke">
              {dot.text}
            </text>
          );
        })}
      </svg>
    </div>
  );
}

/**
 * Los once titulares de cada club, cada uno en su cancha completa, con posiciones APROXIMADAS deducidas del orden de la ficha (`lib/xi.ts`). Es una estimación y se dice en cuatro sitios:
 * el aviso de arriba, el contorno discontinuo de cada punto (no solo el color), la leyenda y el texto emergente de cada punto. No dibuja formación ni líneas entre jugadores, y no se anima.
 * Dos canchas lado a lado desde 1024 px (apiladas por debajo); un club sin estimación no se dibuja y se dice cuál falta.
 * El apellido va junto al punto si cabe (si no se omite; el nombre completo sale al pasar el cursor); la lista de texto de abajo trae a los once, en el orden de la ficha.
 */
export default function EstimatedXI({ home, away, colors = DEFAULT_DUEL_COLORS }: { home: XiSide; away: XiSide; colors?: DuelColors }) {
  const sides = [
    { key: "home" as const, name: home.name, xi: home.xi, color: colors.home },
    { key: "away" as const, name: away.name, xi: away.xi, color: colors.away },
  ];
  const available = sides.flatMap((side) => (side.xi ? [{ ...side, xi: side.xi }] : []));
  const missing = sides.filter((side) => side.xi === null);
  if (available.length === 0) return null; // sin estimación de ningún club no hay nada que mostrar (la página tampoco pinta la sección)

  return (
    <figure className="m-0">
      <p className="mb-3 max-w-3xl text-sm text-muted">
        <span className="font-semibold text-ink">Estimación.</span> Posiciones aproximadas de los titulares, deducidas del orden en que aparecen en la ficha del partido (de arquero a delanteros). No son datos registrados ni indican una formación: las once posiciones son las mismas en todos los partidos y solo cambia quién ocupa cada lugar de la lista. En pruebas con Liga 1, un jugador quedó en promedio a unos 10 m de su posición media real; la mitad, a menos de 10 m.
      </p>
      <p className="mb-3 text-xs text-muted">Contorno discontinuo: posición estimada</p>

      <div className={available.length > 1 ? "grid max-w-[760px] grid-cols-1 gap-6 xl:max-w-none xl:grid-cols-2" : "max-w-[612px]"}>
        {available.map((side) => (
          <ClubPitch key={side.key} name={side.name} color={side.color} xi={side.xi} />
        ))}
      </div>

      <figcaption className="mt-3 max-w-3xl text-xs text-muted">
        Cada club se dibuja atacando hacia la derecha. Si dos puntos se taparían se separan un par de metros como mucho, y un apellido se omite cuando no cabe sin pisar otro punto u otro apellido.
        {missing.length > 0 ? ` No se pudo estimar la alineación de ${missing[0].name}.` : ""}
      </figcaption>

      <details className="mt-3 text-sm">
        <summary className="w-fit cursor-pointer text-muted underline hover:text-ink">Los titulares en texto, en el orden de la ficha</summary>
        <div className="mt-2 grid grid-cols-1 gap-4 sm:grid-cols-2">
          {available.map((side) => (
            <div key={side.key}>
              <h3 className="mb-1 flex items-center gap-1.5 text-xs font-semibold">
                <Swatch color={side.color} /> {side.name}
              </h3>
              <ol>
                {side.xi.map((player) => (
                  <li key={player.key} className="py-0.5">
                    <span className="num inline-block w-7 pr-1.5 text-right text-muted">
                      <span className="sr-only">Dorsal </span>
                      {player.shirt ?? "–"}
                    </span>
                    {player.name}
                  </li>
                ))}
              </ol>
            </div>
          ))}
        </div>
      </details>
    </figure>
  );
}
