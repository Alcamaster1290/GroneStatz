import Pills from "@/components/Pills";
import { href } from "@/lib/query";

/** Clubes o jugadores: las dos comparaciones. Conserva la temporada elegida. */
export default function CompareTabs({ active, season }: { active: "clubes" | "jugadores"; season: number }) {
  return (
    <Pills
      variant="tabs"
      label="Qué comparar"
      items={[
        { label: "Clubes", href: href("/comparador/clubes", { season }), active: active === "clubes" },
        { label: "Jugadores", href: href("/comparador/jugadores", { season }), active: active === "jugadores" },
      ]}
    />
  );
}
