import Link from "next/link";
import Breadcrumb from "@/components/Breadcrumb";
import Crest from "@/components/Crest";
import StatCard from "@/components/StatCard";
import ClubLink from "@/components/competitions/ClubLink";
import PlayerAvatar from "@/components/competitions/PlayerAvatar";
import type { CompPlayerMatch, CompPlayerView, Liga } from "@/lib/competitionTypes";
import { matchMinutesText, playerHref, playersHref, ratingWithN, scaleSentence } from "@/lib/competitionPlayers";
import { clubHref, LIGA_LABEL, matchHref, minutesLabel, NO_DATA, ratingLabel, scrub } from "@/lib/competitions";
import { formatDate } from "@/lib/format";

/** Los mismos fondos suaves que `ClubMatches`: el texto de color llega a 4,5:1 en los dos temas. */
const CHIP = { G: "bg-win/10 text-win", E: "bg-draw/15 text-muted", P: "bg-loss/5 text-loss" } as const;
const WORD = { G: "Ganó", E: "Empató", P: "Perdió" } as const;
const TH = "px-2 py-2 font-medium";
const NUM = "num px-2 py-1.5 text-right";

function minuteText(minute: number | null): string {
  return minute === null || minute === undefined ? "min. sin dato" : `min. ${minute}`;
}

/** Goles y tarjetas del jugador en un partido, en texto: «Gol (min. 34) · Amarilla (min. 60)». El autogol se dice como tal. */
export function eventsText(match: Pick<CompPlayerMatch, "goals" | "cards">): string {
  const goals = match.goals.map((goal) => `${goal.own_goal ? "Autogol" : "Gol"} (${minuteText(goal.minute)})`);
  const cards = match.cards.map((card) => `${card.kind === "roja" ? "Roja" : "Amarilla"} (${minuteText(card.minute)})`);
  return [...goals, ...cards].join(" · ");
}

/** Ficha de un jugador-club en una temporada de Liga 2 o 3: encabezado, cifras, partido a partido, otras temporadas, el mismo nombre en otros clubes y las notas. */
export default function CompPlayerProfile({ liga, season, data, latest }: { liga: Liga; season: number; data: CompPlayerView; latest: number }) {
  const label = LIGA_LABEL[liga];
  const { player, club, summary } = data;
  const others = data.seasons.length > 1;

  return (
    <div>
      <Breadcrumb
        items={[
          { label, href: `/${liga}/${latest}` },
          { label: String(season), href: `/${liga}/${season}` },
          { label: "Jugadores", href: playersHref(liga, season) },
          { label: player.name },
        ]}
      />
      <header className="mb-5 flex items-center gap-3">
        <PlayerAvatar name={player.name} shirt={null} club={club} size={48} photo={data.photo} />
        <div className="min-w-0">
          <h1 className="break-words text-2xl font-semibold tracking-tight">{player.name}</h1>
          <p className="flex flex-wrap items-center gap-x-1.5 text-sm text-muted">
            <ClubLink liga={liga} season={season} club={club} size={18} className="text-ink" />
            <span aria-hidden>·</span>
            <span>
              {label} <span className="num">{season}</span>
            </span>
            {data.shirt !== null && data.shirt !== undefined ? (
              <>
                <span aria-hidden>·</span>
                <span>
                  Dorsal <span className="num">{data.shirt}</span>
                </span>
              </>
            ) : null}
          </p>
        </div>
      </header>

      <section aria-label="Resumen de la temporada" className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-4 xl:grid-cols-7">
        <StatCard label="Partidos jugados" value={String(summary.matches)} />
        <StatCard label="Titular" value={String(summary.starts)} hint={summary.matches > summary.starts ? `${summary.matches - summary.starts} de suplente` : undefined} />
        <StatCard label="Minutos" value={minutesLabel(summary.minutes)} hint="estimados" />
        <StatCard label="Goles" value={String(summary.goals)} hint={summary.own_goals > 0 ? `más ${summary.own_goals} en contra (autogol)` : "sin autogoles"} />
        <StatCard label="Amarillas" value={String(summary.yellow)} />
        <StatCard label="Rojas" value={String(summary.red)} />
        <StatCard
          label="Nota media"
          value={summary.rating_avg === null ? "—" : ratingLabel(summary.rating_avg)}
          hint={summary.rating_avg === null ? "ningún partido la trae" : `en ${summary.rating_n} ${summary.rating_n === 1 ? "partido" : "partidos"}`}
        />
      </section>

      <section aria-labelledby="partido-a-partido" className="mb-8">
        <h2 id="partido-a-partido" className="mb-2 text-lg font-semibold">
          Partido a partido
        </h2>
        {data.matches.length === 0 ? (
          <p className="rounded-lg border border-dashed border-line p-4 text-sm text-muted">{NO_DATA}: no hay partidos suyos con hoja en esta temporada.</p>
        ) : (
          <div className="overflow-x-auto rounded-lg border border-line bg-surface">
            <table className="w-full border-collapse text-sm">
              <caption className="sr-only">
                Partidos de {player.name} con {club.name} en {label} {season}
              </caption>
              <thead>
                <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
                  <th scope="col" className={`${TH} text-left`}>
                    Fecha
                  </th>
                  <th scope="col" className={`${TH} text-left`}>
                    Rival
                  </th>
                  <th scope="col" className={`${TH} text-left`}>
                    Resultado
                  </th>
                  <th scope="col" className={`${TH} text-left`}>
                    Rol
                  </th>
                  <th scope="col" className={`${TH} text-left`}>
                    Minutos
                  </th>
                  <th scope="col" className={`${TH} text-right`}>
                    Nota
                  </th>
                  <th scope="col" className={`${TH} text-left`}>
                    Goles y tarjetas
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.matches.map((match) => (
                  <tr key={match.slug} className="border-b border-line last:border-0">
                    <td className="num whitespace-nowrap px-2 py-1.5 text-muted">{formatDate(match.date)}</td>
                    <th scope="row" className="px-2 py-1.5 text-left font-normal">
                      <Link href={matchHref(liga, season, match.slug)} className="inline-flex min-w-0 items-center gap-2 font-medium hover:underline">
                        <Crest team={match.rival ? { name: match.rival.name, color: match.rival.color ?? "var(--draw)", crest: match.rival.crest ?? null } : null} size={18} />
                        <span className="min-w-0 break-words">{match.rival?.name ?? NO_DATA}</span>
                      </Link>{" "}
                      <span className="text-xs text-muted">({match.condition === "local" ? "local" : "visita"})</span>
                    </th>
                    <td className="whitespace-nowrap px-2 py-1.5">
                      <span
                        title={match.result ? WORD[match.result] : "Sin resultado"}
                        aria-label={match.result ? WORD[match.result] : "Sin resultado"}
                        className={`mr-1.5 inline-block w-6 rounded text-center text-xs font-semibold ${match.result ? CHIP[match.result] : "text-muted"}`}
                      >
                        {match.result ?? "—"}
                      </span>
                      <span className="num">{match.gf === null || match.gc === null ? NO_DATA : `${match.gf} – ${match.gc}`}</span>
                      {match.walkover ? <span className="ml-1 text-xs text-muted">(walkover)</span> : null}
                    </td>
                    <td className="px-2 py-1.5">{match.starter ? "Titular" : "Suplente"}</td>
                    <td className="num px-2 py-1.5">{matchMinutesText(match)}</td>
                    <td className={NUM}>{match.rating === null ? <span className="text-muted">—</span> : ratingLabel(match.rating)}</td>
                    <td className="px-2 py-1.5">{eventsText(match) || <span className="text-muted">—</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {others ? (
        <section aria-labelledby="otras-temporadas" className="mb-8">
          <h2 id="otras-temporadas" className="mb-2 text-lg font-semibold">
            Otras temporadas
          </h2>
          <p className="mb-2 text-sm text-muted">
            Con {club.name} en {label}.
          </p>
          <div className="overflow-x-auto rounded-lg border border-line bg-surface">
            <table className="w-full border-collapse text-sm">
              <caption className="sr-only">
                Temporadas de {player.name} con {club.name} en {label}
              </caption>
              <thead>
                <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
                  <th scope="col" className={`${TH} text-left`}>
                    Temporada
                  </th>
                  <th scope="col" className={`${TH} text-right`} title="Partidos jugados">
                    PJ
                  </th>
                  <th scope="col" className={`${TH} text-right`} title="Partidos como titular">
                    Tit.
                  </th>
                  <th scope="col" className={`${TH} text-right`} title="Minutos jugados (estimados)">
                    Min.
                  </th>
                  <th scope="col" className={`${TH} text-right`} title="Goles, sin autogoles">
                    Goles
                  </th>
                  <th scope="col" className={`${TH} text-right`} title="Tarjetas amarillas">
                    TA
                  </th>
                  <th scope="col" className={`${TH} text-right`} title="Tarjetas rojas">
                    TR
                  </th>
                  <th scope="col" className={`${TH} text-right`} title="Nota media y en cuántos partidos">
                    Nota
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.seasons.map((item) => (
                  <tr key={item.season} className={`border-b border-line last:border-0 ${item.current ? "bg-wash" : ""}`}>
                    <th scope="row" className="num px-2 py-1.5 text-left font-medium">
                      {item.current ? (
                        <span aria-current="page">
                          {item.season} <span className="text-xs font-normal text-muted">(esta)</span>
                        </span>
                      ) : (
                        <Link href={playerHref(liga, item.season, club.key, player.key)} className="underline hover:text-ink">
                          {item.season}
                        </Link>
                      )}
                    </th>
                    <td className={NUM}>{item.matches}</td>
                    <td className={NUM}>{item.starts}</td>
                    <td className={NUM}>{minutesLabel(item.minutes)}</td>
                    <td className={NUM}>{item.goals}</td>
                    <td className={NUM}>{item.yellow}</td>
                    <td className={NUM}>{item.red}</td>
                    <td className={NUM}>{ratingWithN(item.rating_avg, item.rating_n)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}

      {data.same_name.length > 0 ? (
        <section aria-labelledby="mismo-nombre" className="mb-8">
          <h2 id="mismo-nombre" className="mb-1 text-lg font-semibold">
            Mismo nombre en otros clubes
          </h2>
          <p className="mb-2 text-sm text-muted">Sin documento de identidad no se puede saber si es la misma persona: pueden ser homónimos. Cada pareja jugador-club se cuenta aparte.</p>
          <ul className="divide-y divide-line rounded-lg border border-line bg-surface">
            {data.same_name.map((item) => (
              <li key={`${item.club.key}-${item.season}`} className="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2 text-sm">
                <Link href={playerHref(liga, item.season, item.club.key, player.key)} className="inline-flex min-w-0 items-center gap-2 font-medium hover:underline">
                  <Crest team={{ name: item.club.name, color: item.club.color ?? "var(--draw)", crest: item.club.crest ?? null }} size={18} />
                  <span className="min-w-0 break-words">
                    {item.club.name} · <span className="num">{item.season}</span>
                  </span>
                </Link>
                <span className="num text-xs text-muted">
                  {item.matches} {item.matches === 1 ? "partido" : "partidos"} · {minutesLabel(item.minutes)} min.
                </span>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <nav aria-label="Volver" className="mb-6 flex flex-wrap gap-x-4 gap-y-2 text-sm">
        <Link href={playersHref(liga, season)} className="underline hover:text-ink">
          ← Jugadores de {label} {season}
        </Link>
        <Link href={clubHref(liga, season, club.key)} className="underline hover:text-ink">
          Ver {club.name}
        </Link>
      </nav>

      <div className="space-y-1 text-xs text-muted">
        <p>{scaleSentence(data.nota_escala)} La media se calcula solo con los partidos que la traen. Un guion es que no hay nota, no un cero.</p>
        {data.notes
          .filter((note) => !(data.same_name.length > 0 && /homónimos/i.test(note))) // la sección «Mismo nombre en otros clubes» ya lo dice junto a la lista
          .map((note) => (
            <p key={note}>{scrub(note)}</p>
          ))}
      </div>
    </div>
  );
}
