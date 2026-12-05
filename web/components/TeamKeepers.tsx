import Link from "next/link";
import MethodNote from "@/components/MethodNote";
import { number } from "@/lib/format";
import { displayName, excludedText, isShortSample, penaltyText, savePctText, SHORT_MATCHES, SHORT_SHOTS, sortKeepers } from "@/lib/keepers";
import type { TeamKeepers as TeamKeepersData } from "@/lib/types";

/** Los arqueros del equipo en la temporada y su % de paradas, con y sin penales. El enlace al perfil lo arma la página (`hrefFor`); sin él, el nombre va sin enlace. */
export default function TeamKeepers({
  data,
  season,
  hrefFor,
}: {
  data: TeamKeepersData;
  season: number;
  hrefFor?: (playerId: number, name: string | null) => string;
}) {
  const keepers = sortKeepers(data.goalkeepers);
  const title = `Arqueros de ${season}`;
  return (
    <div className="min-w-0">
      <h3 className="mb-1 text-sm font-semibold">{title}</h3>
      {keepers.length === 0 ? (
        <p className="rounded-lg border border-line bg-surface px-3 py-4 text-sm text-muted">Sin arqueros con partidos atribuibles esta temporada.</p>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-line bg-surface">
          <table className="w-full min-w-[600px] border-collapse text-sm">
            <caption className="sr-only">{`Arqueros de ${data.team.name} en ${season}: partidos completos, tiros al arco recibidos, paradas, % de paradas con y sin penales, y penales recibidos, parados y convertidos`}</caption>
            <thead>
              <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-muted">
                <th scope="col" className="px-3 py-2">Arquero</th>
                <th scope="col" className="px-2 py-2 text-right">PJ</th>
                <th scope="col" className="px-2 py-2 text-right">Tiros al arco</th>
                <th scope="col" className="px-2 py-2 text-right">Paradas</th>
                <th scope="col" className="px-2 py-2 text-right">% paradas</th>
                <th scope="col" className="px-2 py-2 text-right">% sin penales</th>
                <th scope="col" className="px-3 py-2 text-right">
                  Penales
                  <span className="block font-normal normal-case tracking-normal">rec · par · conv</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {keepers.map((keeper) => {
                const name = displayName(keeper);
                const extra = excludedText(keeper);
                const short = isShortSample(keeper);
                return (
                  <tr key={keeper.player_id} className="border-b border-line last:border-0">
                    <th scope="row" className="px-3 py-2 text-left font-medium">
                      {hrefFor ? (
                        <Link href={hrefFor(keeper.player_id, keeper.name)} className="hover:underline">
                          {name}
                        </Link>
                      ) : (
                        name
                      )}
                      {short ? <span className="block text-xs font-normal text-muted">muestra corta</span> : null}
                    </th>
                    <td className="num whitespace-nowrap px-2 py-2 text-right">
                      {keeper.full_matches}
                      {extra ? <span className="block text-xs text-muted">{extra}</span> : null}
                    </td>
                    <td className="num px-2 py-2 text-right">{number(keeper.shots_on_target_against)}</td>
                    <td className="num px-2 py-2 text-right">{number(keeper.saves)}</td>
                    <td className={`num whitespace-nowrap px-2 py-2 text-right font-semibold ${short ? "text-muted" : ""}`}>{savePctText(keeper.save_pct)}</td>
                    <td className={`num whitespace-nowrap px-2 py-2 text-right ${short ? "text-muted" : ""}`}>{savePctText(keeper.np_save_pct)}</td>
                    <td className="num whitespace-nowrap px-3 py-2 text-right">{penaltyText(keeper)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <MethodNote>
        <p>
          Solo cuentan los partidos en que el equipo usó un único arquero durante 90 minutos o más: el release no dice qué arquero estaba en cancha en cada tiro, así que un
          partido con cambio de arquero no se puede repartir. Esos partidos aparecen como «sin atribuir» y no entran en ninguna cifra.
        </p>
        <p>Tiro al arco recibido = tiro parado o gol. Los autogoles no son tiros y no cuentan. «Sin penales» quita los penales de los tiros y de los goles.</p>
        <p>{`«Muestra corta»: menos de ${SHORT_MATCHES} partidos completos o menos de ${SHORT_SHOTS} tiros al arco; con tan pocos datos un solo tiro mueve mucho el %.`}</p>
        <p>Es una asociación, no una causa: el % de paradas también depende de la defensa y de la calidad de los tiros que le llegan.</p>
      </MethodNote>
    </div>
  );
}
