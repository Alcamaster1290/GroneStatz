import { notFound } from "next/navigation";
import DraftNotice from "@/components/competitions/DraftNotice";
import type { CompetitionsIndex, CompStatus } from "@/lib/competitionTypes";
import { getOptional, isLiga, scrub } from "@/lib/competitions";

/** Marco de Liga 2 y Liga 3: valida la liga, avisa si el release es un borrador (con los avisos de /estado). */
export default async function CompetitionLayout({ children, params }: { children: React.ReactNode; params: { liga: string } }) {
  if (!isLiga(params.liga)) notFound();
  const index = await getOptional<CompetitionsIndex>("/v1/competiciones");
  if (!index) notFound(); // sin bundle de competiciones no hay pantalla
  const status = index.draft ? await getOptional<CompStatus>("/v1/competiciones/estado") : null;
  return (
    <>
      {index.draft ? <DraftNotice warnings={(status?.warnings ?? []).map(scrub)} /> : null}
      {children}
    </>
  );
}
