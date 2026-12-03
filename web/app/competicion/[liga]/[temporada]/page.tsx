import { notFound } from "next/navigation";

/** Provisional (T16): la temporada con sus tablas llega en T17. */
export default function SeasonPage({ params }: { params: { liga: string; temporada: string } }) {
  if (!Number.isInteger(Number(params.temporada))) notFound();
  return <h1 className="text-2xl font-semibold tracking-tight">{params.liga} {params.temporada}</h1>;
}
