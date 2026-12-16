import { badgeFor, type MovementType } from "@/lib/movements";

/** Insignia de un movimiento con su texto accesible; el símbolo no es lo único que lo dice. */
export default function MovementBadge({ tipo }: { tipo: MovementType }) {
  const { symbol, label } = badgeFor(tipo);
  return (
    <span role="img" aria-label={label} title={label} className="inline-flex shrink-0 items-center rounded border border-line-strong px-1 text-[0.7rem] leading-4 text-muted">
      {symbol}
    </span>
  );
}
