import { FULL_PITCH, OPTA, penaltyArc } from "@/lib/pitch";

const { width: WIDTH, height: HEIGHT } = FULL_PITCH;
const STRIPES = 14; // franjas del corte del césped (una de cada dos más oscura)

/** El césped de la cancha completa horizontal, con las franjas del corte; va debajo de lo que se dibuja encima (celdas del heatmap, jugadores). */
export function PitchGround() {
  const stripe = WIDTH / STRIPES;
  return (
    <g>
      <rect x={0} y={0} width={WIDTH} height={HEIGHT} fill="var(--pitch)" />
      {Array.from({ length: STRIPES }, (_, index) =>
        index % 2 === 1 ? <rect key={index} x={index * stripe} y={0} width={stripe} height={HEIGHT} fill="var(--pitch-stripe)" /> : null,
      )}
    </g>
  );
}

/** Las líneas de la cancha completa horizontal (unidades Opta de 100 × 100 sobre 525 × 340); van encima de lo dibujado en el césped. */
export function PitchLines() {
  const kx = WIDTH / 100;
  const ky = HEIGHT / 100;
  const line = "var(--pitch-line)";
  const centerRadius = (9.15 * WIDTH) / 105;
  const corner = (WIDTH / 105) * 1; // el arco de esquina mide 1 m
  const side = (flip: boolean) => {
    const edge = flip ? WIDTH : 0;
    const dir = flip ? -1 : 1;
    return (
      <g key={flip ? "right" : "left"}>
        <rect x={flip ? WIDTH - OPTA.box.depth * kx : 0} y={OPTA.box.y0 * ky} width={OPTA.box.depth * kx} height={(OPTA.box.y1 - OPTA.box.y0) * ky} fill="none" stroke={line} strokeWidth={1.5} />
        <rect x={flip ? WIDTH - OPTA.six.depth * kx : 0} y={OPTA.six.y0 * ky} width={OPTA.six.depth * kx} height={(OPTA.six.y1 - OPTA.six.y0) * ky} fill="none" stroke={line} strokeWidth={1.5} />
        <path d={penaltyArc(flip ? "right" : "left", WIDTH, HEIGHT)} fill="none" stroke={line} strokeWidth={1.5} />
        <line x1={edge - dir * 3} x2={edge - dir * 3} y1={OPTA.goal.y0 * ky} y2={OPTA.goal.y1 * ky} stroke="var(--ink)" strokeWidth={4} strokeLinecap="round" />
        <circle cx={edge + dir * OPTA.spot * kx} cy={HEIGHT / 2} r={2} fill={line} />
        <path d={`M ${edge} ${corner} A ${corner} ${corner} 0 0 ${flip ? 1 : 0} ${edge + dir * corner} 0`} fill="none" stroke={line} strokeWidth={1.2} />
        <path d={`M ${edge} ${HEIGHT - corner} A ${corner} ${corner} 0 0 ${flip ? 0 : 1} ${edge + dir * corner} ${HEIGHT}`} fill="none" stroke={line} strokeWidth={1.2} />
      </g>
    );
  };
  return (
    <g>
      <rect x={0} y={0} width={WIDTH} height={HEIGHT} fill="none" stroke={line} strokeWidth={1.5} />
      <line x1={WIDTH / 2} x2={WIDTH / 2} y1={0} y2={HEIGHT} stroke={line} strokeWidth={1.5} />
      <circle cx={WIDTH / 2} cy={HEIGHT / 2} r={centerRadius} fill="none" stroke={line} strokeWidth={1.5} />
      <circle cx={WIDTH / 2} cy={HEIGHT / 2} r={2} fill={line} />
      {side(false)}
      {side(true)}
    </g>
  );
}
