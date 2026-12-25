import { asset } from "@/lib/api";
import type { CompClub } from "@/lib/competitionTypes";
import { avatarColors, initials } from "@/lib/competitionPlayers";

/** Avatar del jugador: con foto (la API manda la ruta `/assets/players/<id>.<ext>` solo si la conoce con confianza y el archivo existe), un círculo con la imagen; sin ella, el dorsal si se conoce y, si no,
 * las iniciales, sobre el color del club con la tinta de más contraste (`avatarColors`). Es decorativo: el nombre va al lado, así que la imagen lleva `alt` vacío, y el dorsal, cuando se conoce, se dice en texto oculto
 * (también con foto, que no lo muestra). La foto se recorta hacia arriba (`object-top`) para que se vea la cara, y mientras carga queda el fondo neutro. */
export default function PlayerAvatar({ name, shirt, club, size = 28, photo }: { name: string; shirt: number | null; club: Pick<CompClub, "color"> | null; size?: number; photo?: string | null }) {
  const src = asset(photo);
  const hasShirt = shirt !== null && shirt !== undefined;
  const colors = avatarColors(club?.color);
  const label = hasShirt ? String(shirt) : initials(name);
  return (
    <>
      {src ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={src} alt="" width={size} height={size} loading="lazy" className="shrink-0 rounded-full bg-wash object-cover object-top" style={{ width: size, height: size }} />
      ) : (
        <span
          aria-hidden
          className={`num inline-flex shrink-0 items-center justify-center rounded-full font-semibold ${colors ? "" : "border border-line-strong bg-wash text-ink"}`}
          style={{ width: size, height: size, fontSize: Math.max(10, Math.round(size * (label.length > 1 ? 0.36 : 0.44))), ...(colors ?? {}) }}
        >
          {label}
        </span>
      )}
      {hasShirt ? <span className="sr-only">dorsal {shirt}</span> : null}
    </>
  );
}
