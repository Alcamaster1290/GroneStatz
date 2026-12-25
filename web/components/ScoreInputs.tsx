import { MAX_GOALS } from "@/lib/simulator";

/** Los goles de un partido, para fijar un marcador exacto en vez de 1, X o 2. Dos campos de un formulario GET (`<nombre>h` y `<nombre>a`): con los dos llenos, el marcador manda sobre los botones. */
export default function ScoreInputs({ name, home, away, goals }: { name: string; home: string; away: string; goals: { home: number; away: number } | null }) {
  const field = "field num w-12 px-1 py-0.5 text-center text-xs";
  return (
    <span className="flex items-center justify-center gap-1 text-xs text-muted">
      <input type="number" inputMode="numeric" min={0} max={MAX_GOALS} name={`${name}h`} defaultValue={goals?.home} placeholder="–" aria-label={`Goles de ${home}`} className={field} />
      <span aria-hidden>a</span>
      <input type="number" inputMode="numeric" min={0} max={MAX_GOALS} name={`${name}a`} defaultValue={goals?.away} placeholder="–" aria-label={`Goles de ${away}`} className={field} />
    </span>
  );
}
