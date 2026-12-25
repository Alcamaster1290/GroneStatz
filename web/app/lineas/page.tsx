import { permanentRedirect } from "next/navigation";
import type { RawSearch } from "@/lib/lines";
import { href } from "@/lib/query";

/** La antigua pestaña «Líneas» vive ahora en «Estadísticas de Torneo»: redirección permanente que conserva la línea (`linea` o su alias `line`), el alcance y el mínimo. */
export default function LineasPage({ searchParams }: { searchParams: RawSearch }) {
  const pick = (name: string) => {
    const value = searchParams[name];
    return (Array.isArray(value) ? value[0] : value) || undefined;
  };
  permanentRedirect(href("/estadisticas", { linea: pick("linea"), line: pick("line"), season: pick("season"), min: pick("min") }));
}
