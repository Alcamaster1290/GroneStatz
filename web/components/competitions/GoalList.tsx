import type { CompCard, CompGoal } from "@/lib/competitionTypes";

const minuteText = (minute: number | null) => (minute === null ? "Sin dato en origen" : `${minute}'`);

/** Goles del partido por orden de aparición; un autogol se rotula y se acredita al club que lo recibe. */
export function GoalList({ goals }: { goals: CompGoal[] }) {
  if (goals.length === 0) return <p className="text-sm text-muted">Sin goles registrados.</p>;
  return (
    <ol className="space-y-1.5 text-sm">
      {goals.map((goal) => (
        <li key={goal.seq} className="flex flex-wrap items-baseline gap-x-2">
          <span className="num w-12 shrink-0 text-right text-muted">{minuteText(goal.minute)}</span>
          <span className="font-medium">{goal.player ?? "Sin dato en origen"}</span>
          <span className="text-muted">
            {goal.own_goal ? "(autogol) " : ""}
            {goal.club?.name}
          </span>
        </li>
      ))}
    </ol>
  );
}

/** Tarjetas: el tipo va escrito, no solo de color. */
export function CardList({ cards }: { cards: CompCard[] }) {
  if (cards.length === 0) return <p className="text-sm text-muted">Sin tarjetas registradas.</p>;
  return (
    <ul className="space-y-1.5 text-sm">
      {cards.map((card) => (
        <li key={card.seq} className="flex flex-wrap items-baseline gap-x-2">
          <span className="num w-12 shrink-0 text-right text-muted">{minuteText(card.minute)}</span>
          <span className={`rounded px-1.5 text-xs font-semibold ${card.kind === "roja" ? "bg-loss/15 text-loss" : "bg-[color:var(--warn)]/15 text-[color:var(--warn)]"}`}>{card.kind === "roja" ? "Roja" : "Amarilla"}</span>
          <span className="font-medium">{card.player ?? "Sin dato en origen"}</span>
          <span className="text-muted">{card.club?.name}</span>
        </li>
      ))}
    </ul>
  );
}
