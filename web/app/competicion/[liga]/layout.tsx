import { notFound } from "next/navigation";
import Attribution from "@/components/competitions/Attribution";
import DraftNotice from "@/components/competitions/DraftNotice";
import type { CompetitionsIndex, CompStatus } from "@/lib/competitionTypes";
import { getOptional, isLiga } from "@/lib/competitions";

/** Marco de Liga 2 y Liga 3: valida la liga, avisa si el release es un borrador (con los avisos de /estado) y atribuye los datos a DeChalaca. */
export default async function CompetitionLayout({ children, params }: { children: React.ReactNode; params: { liga: string } }) {
  if (!isLiga(params.liga)) notFound();
  const index = await getOptional<CompetitionsIndex>("/v1/competiciones");
  if (!index) notFound(); // sin bundle de competiciones no hay pantalla
  const status = index.draft ? await getOptional<CompStatus>("/v1/competiciones/estado") : null;
  return (
    <>
      {index.draft ? <DraftNotice warnings={status?.warnings ?? []} /> : null}
      {children}
      <Attribution source={index.fuente} />
    </>
  );
}
