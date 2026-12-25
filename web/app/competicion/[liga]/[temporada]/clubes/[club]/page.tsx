import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import Breadcrumb from "@/components/Breadcrumb";
import ClubTrajectory from "@/components/ClubTrajectory";
import Crest from "@/components/Crest";
import MethodNote from "@/components/MethodNote";
import StatCard from "@/components/StatCard";
import ClubMatches from "@/components/competitions/ClubMatches";
import CoachStints from "@/components/competitions/CoachStints";
import FeaturedPlayers from "@/components/competitions/FeaturedPlayers";
import SquadTable from "@/components/competitions/SquadTable";
import { getJson } from "@/lib/api";
import type { CompClubView, CompSeasonView } from "@/lib/competitionTypes";
import { clubTitle, competitionHref, getOptional, isLiga, LIGA_LABEL, matchesHref, NO_DATA } from "@/lib/competitions";
import { signedNumber } from "@/lib/format";
import { playerHref } from "@/lib/competitionPlayers";
import { getClubTrajectory, getMovements } from "@/lib/movementsApi";

type Props = { params: { liga: string; temporada: string; club: string } };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const season = Number(params.temporada);
  const generic = { title: `Club · ${isLiga(params.liga) ? LIGA_LABEL[params.liga] : "Liga"} ${params.temporada}` };
  if (!isLiga(params.liga) || !Number.isInteger(season)) return generic; // la página responde 404; la metadata no debe fallar antes
  const view = await getOptional<CompClubView>(`/v1/competiciones/${params.liga}/${season}/clubes/${encodeURIComponent(decodeURIComponent(params.club))}`); // la misma petición que la página: Next la comparte
  return view ? { title: clubTitle(view.club.name, params.liga, season) } : generic;
}

export default async function CompetitionClubPage({ params }: Props) {
  const season = Number(params.temporada);
  if (!isLiga(params.liga) || !Number.isInteger(season)) notFound();
  const liga = params.liga;
  const key = decodeURIComponent(params.club);
  const [view, seasonView, movements, trajectory] = await Promise.all([
    getJson<CompClubView>(`/v1/competiciones/${liga}/${season}/clubes/${encodeURIComponent(key)}`),
    getJson<CompSeasonView>(`/v1/competiciones/${liga}/${season}`),
    getMovements(liga, season), // sin movimientos o con la API caída, la ficha sigue igual
    getClubTrajectory(key), // la API acepta la clave del club; si falla o no la conoce, la ficha sigue sin la trayectoria
  ]);
  const phaseNames = Object.fromEntries(seasonView.phases.map((phase) => [phase.phase, phase.name]));
  const label = LIGA_LABEL[liga];
  const { club, record } = view;

  return (
    <div>
      <Breadcrumb items={[{ label, href: competitionHref(liga, season) }, { label: String(season), href: competitionHref(liga, season) }, { label: club.name }]} />
      <header className="mb-5 flex items-center gap-3">
        <Crest team={{ name: club.name, color: club.color ?? "var(--draw)", crest: club.crest ?? null }} size={44} />
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">{club.name}</h1>
          <p className="text-sm text-muted">
            {label} · <span className="num">{season}</span> ·{" "}
            <Link href={matchesHref(liga, season, { club: club.key })} className="underline hover:text-ink">
              todos sus partidos
            </Link>
          </p>
        </div>
      </header>

      <ClubTrajectory data={trajectory} />

      <section aria-label="Resumen" className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <StatCard label="Partidos jugados" value={String(record.pj)} />
        <StatCard label="Ganó · empató · perdió" value={`${record.g} · ${record.e} · ${record.p}`} />
        <StatCard label="Goles" value={`${record.gf} – ${record.gc}`} hint={`diferencia ${signedNumber(record.gf - record.gc, 0)}`} />
        <StatCard label="Puntos" value={String(record.pts)} hint="suma de sus partidos, sin ajustes" />
      </section>

      <section aria-label="Posición por grupo" className="mb-8">
        <h2 className="mb-2 text-lg font-semibold">Posición por grupo</h2>
        <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2 xl:grid-cols-3">
          {view.groups.map((group) => (
            <li key={`${group.phase}-${group.group}`} className="rounded-lg border border-line bg-surface px-4 py-3 text-sm">
              <p className="text-xs uppercase tracking-wide text-muted">{group.phase_name}</p>
              <p className="font-medium">
                <Link href={competitionHref(liga, season, group.phase)} className="hover:underline">
                  {group.name}
                </Link>
              </p>
              {group.kind === "tabla" && group.pos !== null ? (
                <p className="mt-1">
                  <span className="num text-xl font-semibold">{group.pos}.º</span>{" "}
                  <span className="num text-muted">
                    · {group.pts} pts · {group.pj} PJ · DG {signedNumber(group.dg, 0)}
                  </span>
                  {group.adj_note ? <span className="mt-1 block text-xs text-muted">◆ {group.adj_note}</span> : null}
                </p>
              ) : (
                <p className="mt-1 text-muted">{group.kind === "serie" ? "Serie de eliminación" : NO_DATA}</p>
              )}
            </li>
          ))}
        </ul>
      </section>

      <section aria-label="Partido a partido" className="mb-8">
        <h2 className="mb-2 text-lg font-semibold">Partido a partido</h2>
        <ClubMatches liga={liga} season={season} matches={view.matches} phaseNames={phaseNames} movements={movements} />
      </section>

      <FeaturedPlayers featured={view.featured ?? []} profileHref={(key) => playerHref(liga, season, view.club.key, key)} />

      <section aria-label="Plantel" className="mb-8">
        <h2 className="mb-2 text-lg font-semibold">Plantel</h2>
        {view.squad.length === 0 ? <p className="rounded-lg border border-dashed border-line p-4 text-sm text-muted">{NO_DATA}: ningún partido de este club tiene alineaciones.</p> : <SquadTable squad={view.squad} profileHref={(key) => playerHref(liga, season, view.club.key, key)} />}
      </section>

      <section aria-label="Técnicos" className="mb-4">
        <h2 className="mb-2 text-lg font-semibold">Técnicos</h2>
        <CoachStints coaches={view.coaches} unknown={view.coach_unknown_matches} />
      </section>

      <MethodNote>
        <p>El plantel incluye solo a quien jugó. Los goles no cuentan los autogoles. Pts/PJ son los puntos que sumó el club por partido con ese jugador en cancha (solo partidos con resultado).</p>
        <p>Minutos jugados: un titular juega hasta su salida o hasta el 90; un suplente, desde su entrada. No incluyen el tiempo añadido.</p>
        <p>Jugadores destacados: puntuación de 0 a 1, mitad por goles (frente al máximo goleador del plantel) y mitad por puntos por partido (sobre 3). No usa la nota ni asistencias, que la hoja del partido no trae.</p>
      </MethodNote>
    </div>
  );
}
