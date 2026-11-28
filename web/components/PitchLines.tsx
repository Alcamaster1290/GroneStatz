import { FULL_PITCH, OPTA } from "@/lib/pitch";

const { width: WIDTH, height: HEIGHT } = FULL_PITCH;

/** El césped de la cancha completa horizontal; va debajo de lo que se dibuja encima (celdas del heatmap, jugadores). */
export function PitchGround() {
  return <rect x={0} y={0} width={WIDTH} height={HEIGHT} fill="var(--pitch)" />;
}

/** Las líneas de la cancha completa horizontal (unidades Opta de 100 × 100 sobre 525 × 340); van encima de lo dibujado en el césped. */
export function PitchLines() {
  const kx = WIDTH / 100;
  const ky = HEIGHT / 100;
  const line = "var(--pitch-line)";
  const centerRadius = (9.15 * WIDTH) / 105;
  const side = (flip: boolean) => {
    const edge = flip ? WIDTH : 0;
    const dir = flip ? -1 : 1;
    return (
      <g key={flip ? "right" : "left"}>
        <rect x={flip ? WIDTH - OPTA.box.depth * kx : 0} y={OPTA.box.y0 * ky} width={OPTA.box.depth * kx} height={(OPTA.box.y1 - OPTA.box.y0) * ky} fill="none" stroke={line} strokeWidth={1.5} />
        <rect x={flip ? WIDTH - OPTA.six.depth * kx : 0} y={OPTA.six.y0 * ky} width={OPTA.six.depth * kx} height={(OPTA.six.y1 - OPTA.six.y0) * ky} fill="none" stroke={line} strokeWidth={1.5} />
        <line x1={edge - dir * 3} x2={edge - dir * 3} y1={OPTA.goal.y0 * ky} y2={OPTA.goal.y1 * ky} stroke="var(--ink)" strokeWidth={4} strokeLinecap="round" />
        <circle cx={edge + dir * OPTA.spot * kx} cy={HEIGHT / 2} r={2} fill={line} />
      </g>
    );
  };
  return (
    <g>
      <rect x={0} y={0} width={WIDTH} height={HEIGHT} fill="none" stroke={line} strokeWidth={1.5} />
      <line x1={WIDTH / 2} x2={WIDTH / 2} y1={0} y2={HEIGHT} stroke={line} strokeWidth={1.5} />
      <circle cx={WIDTH / 2} cy={HEIGHT / 2} r={centerRadius} fill="none" stroke={line} strokeWidth={1.5} />
      {side(false)}
      {side(true)}
    </g>
  );
}
