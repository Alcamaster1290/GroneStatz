import type { CompClub } from "@/lib/competitionTypes";
import { avatarColors, initials } from "@/lib/competitionPlayers";

/** Avatar sin foto (Liga 2 y 3 no tienen fotos): el dorsal si se conoce y, si no, las iniciales, sobre el color del club con la tinta de más contraste (`avatarColors`). Es decorativo:
 * el nombre va al lado y el dorsal, cuando lo muestra, se dice en texto oculto. */
export default function PlayerAvatar({ name, shirt, club, size = 28 }: { name: string; shirt: number | null; club: Pick<CompClub, "color"> | null; size?: number }) {
  const colors = avatarColors(club?.color);
  const label = shirt !== null && shirt !== undefined ? String(shirt) : initials(name);
  return (
    <>
      <span
        aria-hidden
        className={`num inline-flex shrink-0 items-center justify-center rounded-full font-semibold ${colors ? "" : "border border-line-strong bg-wash text-ink"}`}
        style={{ width: size, height: size, fontSize: Math.max(10, Math.round(size * (label.length > 1 ? 0.36 : 0.44))), ...(colors ?? {}) }}
      >
        {label}
      </span>
      {shirt !== null && shirt !== undefined ? <span className="sr-only">dorsal {shirt}</span> : null}
    </>
  );
}
