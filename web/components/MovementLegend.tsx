import { TONE_CLASS } from "@/components/MovementBadge";
import { LEGEND, toneForSymbol } from "@/lib/movements";

/** Qué significa cada símbolo de las insignias de movimiento, a la vista bajo la tabla (no solo en el `title` de cada una), con el mismo color que la insignia. Los símbolos van ocultos al lector de pantalla: el texto ya dice lo mismo. */
export default function MovementLegend({ className = "" }: { className?: string }) {
  return (
    <p className={`text-xs text-muted ${className}`.trim()}>
      {LEGEND.map((entry, index) => (
        <span key={entry.symbol}>
          {index > 0 ? " · " : ""}
          <span aria-hidden="true" className={`font-semibold ${TONE_CLASS[toneForSymbol(entry.symbol)]}`}>
            {entry.symbol}
          </span>{" "}
          {entry.text}
        </span>
      ))}
    </p>
  );
}
