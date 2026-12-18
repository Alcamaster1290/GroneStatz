import { badgeFor, toneForSymbol, type MovementTone, type MovementType } from "@/lib/movements";

/** El color del símbolo: verde si sube, rojo si baja o sale del torneo, apagado si no es ninguna de las dos. Las clases son literales porque Tailwind no ve `lib/`. */
export const TONE_CLASS: Record<MovementTone, string> = { up: "text-win", down: "text-loss", neutral: "text-muted" };

/** Insignia de un movimiento con su texto accesible; el símbolo no es lo único que lo dice (el color tampoco). */
export default function MovementBadge({ tipo }: { tipo: MovementType }) {
  const { symbol, label } = badgeFor(tipo);
  return (
    <span role="img" aria-label={label} title={label} className={`inline-flex shrink-0 items-center rounded border border-line-strong px-1 text-[0.7rem] font-semibold leading-4 ${TONE_CLASS[toneForSymbol(symbol)]}`}>
      {symbol}
    </span>
  );
}
