import Link from "next/link";
import Crest from "@/components/Crest";
import type { CompClub, Liga } from "@/lib/competitionTypes";
import { clubHref, NO_DATA } from "@/lib/competitions";

/** Club con su círculo de color (el que sirve la API) y enlace a su pantalla de la temporada. Sin club (dato ausente), «Sin dato en origen». */
export default function ClubLink({ liga, season, club, size = 22, className = "" }: { liga: Liga; season: number; club: CompClub | null; size?: number; className?: string }) {
  if (!club) return <span className="text-muted">{NO_DATA}</span>;
  return (
    <Link href={clubHref(liga, season, club.key)} className={`inline-flex min-w-0 items-center gap-2 font-medium hover:underline ${className}`}>
      <Crest team={{ name: club.name, color: club.color ?? "var(--draw)", crest: club.crest ?? null }} size={size} />
      <span className="min-w-0 break-words">{club.name}</span>
    </Link>
  );
}
