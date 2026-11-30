import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import Crest from "@/components/Crest";
import Pills from "@/components/Pills";
import { ALTITUDE_CAUTION, effectText, pctText, playedAwayFromHome, recordText } from "@/lib/altitude";
import { getJson } from "@/lib/api";
import { formatDate, meters, number, slug } from "@/lib/format";
import { catalogHref, matchHref, resultLabel } from "@/lib/matches";
import { first, type RawSearch } from "@/lib/players";
import { href } from "@/lib/query";
import type { AltitudeClub, AltitudeReport, SeasonInfo } from "@/lib/types";

export const metadata: Metadata = { title: "Partidos en altura" };

const BASE = "/altura";
const TOURNAMENTS = ["Apertura", "Clausura"];

function ClubDetail({ club, report }: { club: AltitudeClub; report: AltitudeReport }) {
  return (
    <div className="border-t border-line bg-surface px-3 py-3">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[34rem] text-sm">
          <caption className="sr-only">Partidos de {club.name} en este contexto</caption>
          <thead className="text-xs uppercase tracking-wide text-muted">
            <tr>
              <th scope="col" className="py-1 pr-3 text-left">Fecha</th>
              <th scope="col" className="py-1 pr-3 text-left">Rival</th>
              <th scope="col" className="py-1 pr-3 text-left">Resultado</th>
              <th scope="col" className="py-1 text-left">Sede</th>
            </tr>
          </thead>
          <tbody>
            {club.matches.map((match) => {
              const elsewhere = playedAwayFromHome(match, club, report.cuts);
              return (
                <tr key={match.match_id} className="border-t border-line/60 align-top">
                  <td className="whitespace-nowrap py-1.5 pr-3 text-muted">
                    {formatDate(match.date)}
                    <span className="block text-xs">
                      {match.tournament}
                      {match.round_number !== null ? ` · F${match.round_number}` : ""}
                    </span>
                  </td>
                  <td className="py-1.5 pr-3">
                    {match.rival.name}
                    <span className="block text-xs text-muted">{match.home ? "figura de local" : "de visita"}</span>
                  </td>
                  <td className="whitespace-nowrap py-1.5 pr-3">
                    <Link href={matchHref(match.match_id, report.season)} className="num font-semibold underline hover:text-accent">
                      {match.gf} – {match.ga}
                    </Link>
                    <span className="ml-2 text-xs text-muted">{resultLabel(match.result)}</span>
                  </td>
                  <td className="py-1.5 text-xs text-muted">
                    {match.estadio ?? "sin estadio"}
                    {match.ciudad ? `, ${match.ciudad}` : ""} · {meters(match.altitude_m)}
                    {elsewhere ? <span className="block text-ink">Figura de local, pero se jugó fuera de su sede habitual: la fuente no aclara si fue una sede cedida o un local cambiado.</span> : null}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="mt-2 text-sm">
        <Link href={`/equipos/${slug(club.team_id, club.name)}?season=${report.season}`} className="text-muted underline hover:text-ink">
          Ir a {club.name}
        </Link>
      </p>
    </div>
  );
}

function ClubList({ clubs, report, effectTitle, empty }: { clubs: AltitudeClub[]; report: AltitudeReport; effectTitle: string; empty: string }) {
  if (clubs.length === 0) return <p className="rounded-lg border border-dashed border-line p-4 text-sm text-muted">{empty}</p>;
  return (
    <div className="overflow-x-auto">
      <div className="min-w-[36rem] space-y-2">
        <div className="grid grid-cols-[2rem_minmax(8rem,1fr)_3rem_6.5rem_8rem_5rem] items-center gap-x-2 px-3 text-xs uppercase tracking-wide text-muted" aria-hidden>
          <span>#</span>
          <span>Club</span>
          <span className="text-right">PJ</span>
          <span>G-E-D</span>
          <span>% de puntos</span>
          <span className="text-right" title={effectTitle}>
            Efecto
          </span>
        </div>
        {clubs.map((club, index) => (
          <details key={club.team_id} className="group rounded-lg border border-line bg-surface">
            <summary className="grid cursor-pointer list-none grid-cols-[2rem_minmax(8rem,1fr)_3rem_6.5rem_8rem_5rem] items-center gap-x-2 px-3 py-2 hover:bg-line/30 [&::-webkit-details-marker]:hidden">
              <span className="text-sm text-muted">{index + 1}</span>
              <span className="flex items-center gap-2 font-medium">
                <Crest team={club} size={24} />
                <span>
                  {club.name}
                  <span className="block text-xs font-normal text-muted">sede habitual a {meters(club.base_altitude_m)}</span>
                </span>
              </span>
              <span className="num text-right text-sm">{club.played}</span>
              <span className="num whitespace-nowrap text-sm">{recordText(club)}</span>
              <span className="flex items-center gap-2">
                <span className="num w-10 text-sm font-semibold">{pctText(club.pct)}</span>
                <span className="h-1.5 flex-1 rounded-full bg-line" aria-hidden>
                  <span className="block h-full rounded-full bg-accent" style={{ width: `${Math.round((club.pct ?? 0) * 100)}%` }} />
                </span>
              </span>
              <span className="num text-right text-sm" title={club.home_played > 0 ? `${pctText(club.home_pct)} de local en ${club.home_played} partidos` : "sin partidos de local en una sede de su tipo"}>
                {effectText(club.effect)}
              </span>
            </summary>
            <ClubDetail club={club} report={report} />
          </details>
        ))}
      </div>
    </div>
  );
}

export default async function AlturaPage({ searchParams }: { searchParams: RawSearch }) {
  const { seasons } = await getJson<{ seasons: SeasonInfo[] }>("/v1/seasons");
  const asked = Number(first(searchParams.season));
  const season = Number.isInteger(asked) && seasons.some((item) => item.season === asked) ? asked : seasons[0].season;
  const info = seasons.find((item) => item.season === season);
  if (!info) notFound();
  const tournament = TOURNAMENTS.includes(first(searchParams.torneo) ?? "") ? (first(searchParams.torneo) as string) : "Acumulada";
  const report = await getJson<AltitudeReport>(`/v1/seasons/${season}/altitude?tournament=${tournament}`);
  const params = (overrides: Record<string, string | number | undefined>) => ({ season, torneo: tournament === "Acumulada" ? undefined : tournament, ...overrides });
  const thousands = (value: number) => number(value, 0).replace(/\B(?=(\d{3})+(?!\d))/g, ".");

  return (
    <div>
      <header className="mb-5">
        <h1 className="text-2xl font-bold tracking-tight">Partidos en altura · {season}</h1>
        <p className="mt-1 max-w-3xl text-sm text-muted">
          Cómo les va a los clubes de altura cuando juegan en el llano y a los de llano cuando juegan en la altura. Cada partido cuenta según la altitud del estadio donde se jugó: llano es menos de {thousands(report.cuts.llano_max_m)} m y altura,{" "}
          {thousands(report.cuts.altura_min_m)} m o más.
        </p>
        <nav aria-label="Más sobre la altura" className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-sm">
          <Link href={`/liga/${season}/${tournament}?altura=llano`} className="text-muted underline hover:text-ink">
            Tabla de la liga solo con partidos de llano
          </Link>
          <Link href={`/liga/${season}/${tournament}?altura=altura`} className="text-muted underline hover:text-ink">
            Tabla de la liga solo con partidos de altura
          </Link>
          <Link href={catalogHref(params({ altura: "altura" }))} className="text-muted underline hover:text-ink">
            Lista de partidos en altura
          </Link>
        </nav>
      </header>

      <div className="mb-6 flex flex-wrap gap-x-8 gap-y-4" aria-label="Filtros">
        <div>
          <p className="mb-1 text-xs uppercase tracking-wide text-muted">Temporada</p>
          <Pills label="Temporada" items={seasons.map((item) => ({ label: String(item.season), href: href(BASE, { season: item.season, torneo: tournament === "Acumulada" ? undefined : tournament }), active: item.season === season }))} />
        </div>
        <div>
          <p className="mb-1 text-xs uppercase tracking-wide text-muted">Torneo</p>
          <Pills
            label="Torneo"
            items={[["Acumulada", "Toda la temporada"], ...TOURNAMENTS.filter((name) => info.tournaments.includes(name)).map((name) => [name, name])].map(([name, label]) => ({
              label,
              href: href(BASE, { season, torneo: name === "Acumulada" ? undefined : name }),
              active: name === tournament,
            }))}
          />
        </div>
      </div>

      <section aria-labelledby="altos" className="mb-8">
        <h2 id="altos" className="text-lg font-semibold">
          Clubes de altura en el llano
        </h2>
        <p className="mb-3 mt-1 max-w-3xl text-sm text-muted">Clubes con sede habitual de {thousands(report.cuts.altura_min_m)} m o más, contando solo sus partidos en estadios de llano. Pulsa un club para ver sus partidos.</p>
        <ClubList
          clubs={report.high_clubs}
          report={report}
          effectTitle="Puntos porcentuales que saca de menos en el llano que de local: su % de puntos de local menos su % en el llano"
          empty="Ningún club de altura jugó en el llano en este torneo."
        />
      </section>

      <section aria-labelledby="bajos" className="mb-8">
        <h2 id="bajos" className="text-lg font-semibold">
          Clubes de llano en la altura
        </h2>
        <p className="mb-3 mt-1 max-w-3xl text-sm text-muted">Clubes con sede habitual de menos de {thousands(report.cuts.llano_max_m)} m, contando solo sus partidos en estadios de altura.</p>
        <ClubList
          clubs={report.low_clubs}
          report={report}
          effectTitle="Puntos porcentuales que saca de menos en la altura que de local: su % de puntos de local menos su % en la altura"
          empty="Ningún club de llano jugó en la altura en este torneo."
        />
      </section>

      <p className="max-w-3xl text-xs text-muted">
        {ALTITUDE_CAUTION} Un efecto positivo quiere decir que el club saca menos puntos en ese contexto que de local; si un club no tiene partidos de local en una sede de su tipo, no hay efecto. Se consideraron {report.matches_considered} partidos jugados
        {report.unknown_matches > 0 ? `; ${report.unknown_matches} ${report.unknown_matches === 1 ? "no tiene" : "no tienen"} altitud de la sede y no ${report.unknown_matches === 1 ? "entra" : "entran"} en ningún contexto` : ""}. La sede habitual es la mediana de la altitud de los
        partidos de local del club en la temporada.
      </p>
    </div>
  );
}
