"use client";

import Link from "next/link";
import { useState } from "react";
import MethodNote from "@/components/MethodNote";
import PlayerPhoto from "@/components/PlayerPhoto";
import { number, pct, slug } from "@/lib/format";
import { NETWORK_BOX, NET_PITCH, SYNERGY_CAUTION, VERDICT_COLOR, VERDICT_LABEL, type Scope, clipName, connectionLabel, edgeStyle, edgeWidth, netPoint, networkLayout, networkMates, pointsPair, synergyText, zoneText, zoneVerdict } from "@/lib/teammates";
import type { PlayerTeammates, Teammate } from "@/lib/types";

const { width: W, height: H } = NET_PITCH;
const NETWORK_MATES = 12; // compañeros en el diagrama de red: los de más minutos juntos
const BANDS = 7;
const DRAWN = 12; // compañeros con línea en la cancha: los que más minutos juntos tienen
const FIRST = 10; // filas que se ven antes de pedir la lista completa

const fmt = (value: number | null, digits = 2, signed = false): string => (value === null ? "—" : `${signed && value > 0 ? "+" : value < 0 ? "−" : ""}${number(Math.abs(value), digits)}`);

/** Barra de dos lados «juntos» y «uno solo» para una métrica; el cero queda en el centro cuando hay negativos. */
function Versus({ label, together, alone, nTogether, nAlone, digits = 2, signed = false, hint }: { label: string; together: number | null; alone: number | null; nTogether: number; nAlone: number; digits?: number; signed?: boolean; hint?: string }) {
  return (
    <tr className="border-t border-line">
      <th scope="row" className="py-1.5 pr-3 text-left text-xs font-normal">
        {label}
        {hint ? <span className="block text-[11px] text-muted">{hint}</span> : null}
      </th>
      <td className="num py-1.5 pr-3 text-right text-sm font-semibold">
        {fmt(together, digits, signed)}
        <span className="block text-[11px] font-normal text-muted">{nTogether} partidos</span>
      </td>
      <td className="num py-1.5 text-right text-sm font-semibold">
        {fmt(alone, digits, signed)}
        <span className="block text-[11px] font-normal text-muted">{nAlone} partidos</span>
      </td>
    </tr>
  );
}

function Detail({ mate, playerName, season }: { mate: Teammate; playerName: string; season: number | null }) {
  const zone = zoneVerdict(mate);
  return (
    <div className="mt-1 rounded-md border border-line bg-surface p-3 text-sm">
      <p className="flex flex-wrap items-center gap-2">
        <span className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: VERDICT_COLOR[mate.verdict] }} aria-hidden />
        <span className="font-semibold">{VERDICT_LABEL[mate.verdict]}</span>
        <span className="text-muted">· {synergyText(mate)}</span>
      </p>
      <table className="mt-2 w-full max-w-md border-collapse">
        <caption className="sr-only">
          Resultados del equipo con {playerName} y {mate.name} juntos y cuando solo jugó uno de los dos
        </caption>
        <thead>
          <tr className="text-[11px] uppercase tracking-wide text-muted">
            <th scope="col" className="pb-1 text-left font-normal">
              Por partido del equipo
            </th>
            <th scope="col" className="pb-1 text-right font-normal">
              Juntos
            </th>
            <th scope="col" className="pb-1 text-right font-normal">
              Uno solo
            </th>
          </tr>
        </thead>
        <tbody>
          <Versus label="Puntos" together={mate.pts_with} alone={mate.pts_one} nTogether={mate.n_with} nAlone={mate.n_one} />
          <Versus label="Puntos sobre lo esperado" hint="frente a lo que el Elo esperaba de ese partido" together={mate.pae_with} alone={mate.pae_one} nTogether={mate.n_with} nAlone={mate.n_one} signed />
          <Versus label="Diferencia de gol" together={mate.gd_with} alone={mate.gd_one} nTogether={mate.n_with} nAlone={mate.n_one} signed />
          <Versus label="xG a favor menos en contra" together={mate.xgd_with} alone={mate.xgd_one} nTogether={mate.n_with} nAlone={mate.n_one} signed />
        </tbody>
      </table>
      <p className="num mt-2 text-xs text-muted">
        Coincidieron {number(mate.minutes_together)} minutos (estimados){mate.share_of_player !== null ? `, el ${pct(mate.share_of_player, 0)} de los de ${playerName}` : ""}; fueron titulares juntos en {mate.starts_together} partidos.
      </p>
      <p className="mt-1 text-xs text-muted">
        <span className="font-medium text-ink">{zone ?? "Zona"}</span>
        {zone ? " · " : ": "}
        {zoneText(mate)}
      </p>
      <p className="mt-2 text-xs text-muted">{SYNERGY_CAUTION}</p>
      <p className="mt-2 text-xs">
        <Link href={`/jugadores/${slug(mate.player_id, mate.name)}${season ? `?season=${season}` : ""}`} className="underline hover:text-ink">
          Ver el perfil de {mate.name}
        </Link>
      </p>
    </div>
  );
}

/** Red: el jugador al centro y sus compañeros con más minutos juntos alrededor; la línea es más gruesa cuanto más minutos y su color y trazo dicen si la sinergia es clara. */
function NetworkDiagram({ playerName, mates, shown, open, setOpen, setHover }: { playerName: string; mates: Teammate[]; shown: number | null; open: number | null; setOpen: (id: number | null) => void; setHover: (id: number | null) => void }) {
  const { width, height } = NETWORK_BOX;
  const nodes = networkLayout(mates.length);
  const maxMinutes = Math.max(...mates.map((mate) => mate.minutes_together), 1);
  const cx = width / 2;
  const cy = height / 2;
  const toggle = (id: number) => setOpen(open === id ? null : id);
  return (
    <svg viewBox={`0 0 ${width} ${height}`} role="group" aria-label={`Red de ${playerName} con sus ${mates.length} compañeros con más minutos juntos`} className="h-auto w-full" onPointerLeave={() => setHover(null)}>
      <ellipse cx={cx} cy={cy} rx={NETWORK_BOX.rx} ry={NETWORK_BOX.ry} fill="none" stroke="var(--line)" strokeWidth={1} strokeDasharray="2 4" />
      {mates.map((mate, index) => {
        const style = edgeStyle(mate.verdict);
        const on = shown === mate.player_id;
        return (
          <line
            key={`edge-${mate.player_id}`}
            x1={cx}
            y1={cy}
            x2={nodes[index].x}
            y2={nodes[index].y}
            stroke={style.color}
            strokeWidth={edgeWidth(mate.minutes_together, maxMinutes)}
            strokeDasharray={style.dash}
            strokeLinecap={style.dash ? "butt" : "round"}
            opacity={shown === null ? style.opacity : on ? 1 : 0.2}
            pointerEvents="none"
          />
        );
      })}
      {mates.map((mate, index) => {
        const node = nodes[index];
        const style = edgeStyle(mate.verdict);
        const on = shown === mate.player_id;
        return (
          <g
            key={mate.player_id}
            tabIndex={0}
            role="button"
            aria-label={connectionLabel(mate)}
            aria-expanded={open === mate.player_id}
            className="cursor-pointer outline-none focus-visible:[&>circle:first-child]:stroke-[var(--ink)]"
            style={{ opacity: shown !== null && !on ? 0.45 : 1 }}
            onPointerEnter={() => setHover(mate.player_id)}
            onFocus={() => setHover(mate.player_id)}
            onBlur={() => setHover(null)}
            onClick={() => toggle(mate.player_id)}
            onKeyDown={(event) => {
              if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                toggle(mate.player_id);
              }
            }}
          >
            <title>{connectionLabel(mate)}</title>
            <circle cx={node.x} cy={node.y} r={on ? 11 : 9.5} fill="var(--surface)" stroke={style.color} strokeWidth={on ? 3 : 2.4} strokeDasharray={style.dash} />
            {style.glyph ? (
              <text x={node.x} y={node.y + 4} textAnchor="middle" fontSize={12} fontWeight={700} fill={style.color} pointerEvents="none">
                {style.glyph}
              </text>
            ) : null}
            <circle cx={node.x} cy={node.y} r={17} fill="transparent" />
            <text x={node.lx} y={node.ly} textAnchor={node.anchor} fontSize={10} fontWeight={on ? 700 : 500} fill="var(--ink)" stroke="var(--surface)" strokeWidth={3} paintOrder="stroke" pointerEvents="none">
              {clipName(mate.short_name ?? mate.name)}
            </text>
          </g>
        );
      })}
      <g pointerEvents="none">
        <circle cx={cx} cy={cy} r={15} fill="var(--accent)" stroke="var(--ink)" strokeWidth={2.4} />
        <text x={cx} y={cy + 29} textAnchor="middle" fontSize={10} fontWeight={700} fill="var(--ink)" stroke="var(--surface)" strokeWidth={3} paintOrder="stroke">
          {clipName(playerName.split(" ").slice(-1)[0])}
        </text>
      </g>
    </svg>
  );
}

/**
 * Con quién juega: una cancha con las posiciones medias del jugador y de sus compañeros (la línea es más gruesa cuanto más minutos juntos y su color dice si al equipo le fue mejor,
 * peor o igual cuando coincidieron, solo si el intervalo no cruza el cero) y la lista completa; al pulsar un compañero se ve el detalle. Se puede ver toda la carrera o la temporada.
 * La sinergia es una asociación de resultados estimada (la fuente no trae pases) y se presenta así.
 */
export default function Teammates({ playerName, season, seasonData, career, initialScope }: { playerName: string; season: number; seasonData: PlayerTeammates | null; career: PlayerTeammates | null; initialScope: Scope }) {
  const hasSeason = !!seasonData && seasonData.teammates.length > 0;
  const hasCareer = !!career && career.teammates.length > 0;
  const [scope, setScope] = useState<Scope>(initialScope === "temporada" ? (hasSeason ? "temporada" : "carrera") : hasCareer ? "carrera" : "temporada");
  const [open, setOpen] = useState<number | null>(null);
  const [view, setView] = useState<"red" | "cancha">("red");
  const [hover, setHover] = useState<number | null>(null);
  const [all, setAll] = useState(false);
  const data = scope === "temporada" ? (hasSeason ? seasonData! : career!) : hasCareer ? career! : seasonData!;
  const careerScope = data.season === null;
  const mates = data.teammates;
  const listed = all ? mates : mates.slice(0, FIRST);
  const drawn = mates.filter((mate) => mate.pos !== null && mate.eligible).slice(0, DRAWN);
  const maxMinutes = Math.max(...drawn.map((mate) => mate.minutes_together), 1);
  const stripe = H / BANDS;
  const own = data.own ? netPoint(data.own) : null;
  const shown = hover ?? open;

  return (
    <div className="flex flex-wrap items-start gap-x-8 gap-y-5">
      <div className={`w-full ${view === "red" ? "max-w-[340px]" : "max-w-[250px]"}`}>
        <div role="group" aria-label="Cómo ver las conexiones" className="mb-2 flex flex-wrap gap-1 text-xs">
          {(
            [
              ["red", "Red"],
              ["cancha", "En la cancha"],
            ] as const
          ).map(([value, label]) => (
            <button
              key={value}
              type="button"
              aria-pressed={view === value}
              onClick={() => setView(value)}
              className={`rounded-md border px-2.5 py-0.5 transition-colors duration-150 ${view === value ? "border-primary bg-primary font-medium text-primary-ink" : "border-line-strong bg-surface text-muted hover:bg-wash hover:text-ink"}`}
            >
              {label}
            </button>
          ))}
        </div>
        {view === "red" ? (
          <NetworkDiagram playerName={playerName} mates={networkMates(mates, NETWORK_MATES)} shown={shown} open={open} setOpen={setOpen} setHover={setHover} />
        ) : (
        <svg viewBox={`-4 -4 ${W + 8} ${H + 8}`} role="img" aria-label={`Posiciones medias de ${playerName} y de sus compañeros con más minutos juntos`} className="h-auto w-full" onPointerLeave={() => setHover(null)}>
          <rect x={0} y={0} width={W} height={H} fill="var(--pitch)" />
          {Array.from({ length: BANDS }, (_, index) => (index % 2 === 1 ? <rect key={index} x={0} y={index * stripe} width={W} height={stripe} fill="var(--pitch-stripe)" /> : null))}
          <g fill="none" stroke="var(--pitch-line)" strokeWidth={1.2}>
            <rect x={0} y={0} width={W} height={H} />
            <line x1={0} x2={W} y1={H / 2} y2={H / 2} />
            <circle cx={W / 2} cy={H / 2} r={18.3} />
            <rect x={27.7} y={0} width={80.6} height={33} />
            <rect x={49.7} y={0} width={36.6} height={11} />
            <rect x={27.7} y={H - 33} width={80.6} height={33} />
            <rect x={49.7} y={H - 11} width={36.6} height={11} />
          </g>
          {own
            ? drawn.map((mate) => {
                const point = netPoint(mate.pos!);
                const on = shown === mate.player_id;
                return (
                  <line
                    key={`edge-${mate.player_id}`}
                    x1={own.cx}
                    y1={own.cy}
                    x2={point.cx}
                    y2={point.cy}
                    stroke={VERDICT_COLOR[mate.verdict]}
                    strokeWidth={edgeWidth(mate.minutes_together, maxMinutes)}
                    strokeDasharray={edgeStyle(mate.verdict).dash}
                    strokeLinecap="round"
                    opacity={shown === null ? 0.7 : on ? 1 : 0.18}
                    pointerEvents="none"
                  />
                );
              })
            : null}
          {drawn.map((mate) => {
            const point = netPoint(mate.pos!);
            const on = shown === mate.player_id;
            return (
              <g
                key={mate.player_id}
                tabIndex={0}
                role="button"
                aria-label={`${mate.name}: ${VERDICT_LABEL[mate.verdict]}, ${number(mate.minutes_together)} minutos juntos`}
                aria-expanded={open === mate.player_id}
                className="cursor-pointer outline-none"
                style={{ opacity: shown !== null && !on ? 0.4 : 1 }}
                onPointerEnter={() => setHover(mate.player_id)}
                onFocus={() => setHover(mate.player_id)}
                onBlur={() => setHover(null)}
                onClick={() => setOpen(open === mate.player_id ? null : mate.player_id)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    setOpen(open === mate.player_id ? null : mate.player_id);
                  }
                }}
              >
                <circle cx={point.cx} cy={point.cy} r={on ? 7.5 : 6} fill="var(--surface)" stroke={VERDICT_COLOR[mate.verdict]} strokeWidth={on ? 3 : 2.2} strokeDasharray={edgeStyle(mate.verdict).dash} />
                {on ? (
                  <text x={point.cx} y={point.cy - 10} textAnchor="middle" fontSize={8.5} fontWeight={700} fill="var(--ink)" stroke="var(--pitch)" strokeWidth={3} paintOrder="stroke" pointerEvents="none">
                    {mate.short_name ?? mate.name}
                  </text>
                ) : null}
              </g>
            );
          })}
          {own ? (
            <g pointerEvents="none">
              <circle cx={own.cx} cy={own.cy} r={9} fill="var(--accent)" stroke="var(--ink)" strokeWidth={2.4} />
              <text x={own.cx} y={own.cy + 20} textAnchor="middle" fontSize={8.5} fontWeight={700} fill="var(--ink)" stroke="var(--pitch)" strokeWidth={3} paintOrder="stroke">
                {playerName.split(" ").slice(-1)[0]}
              </text>
            </g>
          ) : null}
        </svg>
        )}
        {view === "cancha" ? (
          <p className="mt-1 text-center text-[11px] text-muted" aria-hidden>
            ↑ ataque
          </p>
        ) : null}
        <ul className="mt-2 space-y-1 text-[11px] text-muted" aria-label="Qué significan los colores">
          {(["better", "worse", "unclear"] as const).map((verdict) => (
            <li key={verdict} className="flex items-center gap-1.5">
              <svg width="20" height="4" aria-hidden className="shrink-0">
                <line x1="0" x2="20" y1="2" y2="2" stroke={VERDICT_COLOR[verdict]} strokeWidth={3} strokeLinecap="round" strokeDasharray={edgeStyle(verdict).dash} />
              </svg>
              {verdict === "better" ? "Al equipo le fue mejor con los dos (intervalo del 90 % sin cruzar el cero)" : verdict === "worse" ? "Le fue peor con los dos" : "Sin diferencia clara (gris, a trazos)"}
            </li>
          ))}
          <li>Línea más gruesa: más minutos juntos. {view === "cancha" ? "Solo con 5 o más partidos juntos." : `Se dibujan los ${NETWORK_MATES} con más minutos juntos.`}</li>
        </ul>
      </div>

      <div className="min-w-0 flex-1 basis-80">
        {hasSeason && hasCareer ? (
          <div role="group" aria-label="Periodo" className="mb-3 flex flex-wrap gap-1 text-xs">
            {(
              [
                ["carrera", "Toda su carrera"],
                ["temporada", `Temporada ${season}`],
              ] as const
            ).map(([value, label]) => (
              <button
                key={value}
                type="button"
                aria-pressed={scope === value}
                onClick={() => {
                  setScope(value);
                  setOpen(null);
                  setHover(null);
                  setAll(false);
                }}
                className={`rounded-md border px-2.5 py-0.5 transition-colors duration-150 ${scope === value ? "border-primary bg-primary font-medium text-primary-ink" : "border-line-strong bg-surface text-muted hover:bg-wash hover:text-ink"}`}
              >
                {label}
              </button>
            ))}
          </div>
        ) : null}
        <p className="text-sm">
          <span className="num font-semibold">{data.total}</span> compañeros {careerScope ? "en toda su carrera" : `en ${data.season}`}
          {data.total > mates.length ? `; se muestran los ${mates.length} con más minutos juntos` : ""}.
        </p>
        <MethodNote title="Qué es la sinergia">
          <p>Compara cómo le fue al equipo con los dos en la cancha frente a cuando solo estaba uno, sobre lo que el Elo esperaba de cada partido. Una pareja solo se marca «mejor» o «peor» si el intervalo del 90 % no cruza el cero.</p>
          <p>En una temporada hay pocos partidos y la mayoría de las parejas sale sin diferencia clara: es lo esperable, no un fallo. Y aun las marcadas pueden ser azar.</p>
          <p>{SYNERGY_CAUTION}</p>
        </MethodNote>
        <ul className="mt-2 flex flex-col gap-1" aria-label="Compañeros">
          {listed.map((mate) => {
            const expanded = open === mate.player_id;
            const on = shown === mate.player_id;
            return (
              <li key={mate.player_id} className={mate.eligible ? "" : "opacity-60"}>
                <button
                  type="button"
                  aria-expanded={expanded}
                  onClick={() => setOpen(expanded ? null : mate.player_id)}
                  onPointerEnter={() => setHover(mate.player_id)}
                  onPointerLeave={() => setHover(null)}
                  onFocus={() => setHover(mate.player_id)}
                  onBlur={() => setHover(null)}
                  className={`relative grid w-full cursor-pointer grid-cols-[auto_1fr_auto] items-center gap-3 overflow-hidden rounded-md border px-2 py-1.5 text-left text-xs ${on ? "border-accent" : expanded ? "border-ink" : "border-line"}`}
                >
                  <PlayerPhoto name={mate.name} photo={mate.photo} color={mate.team?.color} size={28} />
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-medium">{mate.name}</span>
                    <span className="num block text-muted">
                      {number(mate.minutes_together)} min juntos · {mate.n_with} {mate.n_with === 1 ? "partido" : "partidos"}
                      {mate.eligible ? "" : " · pocos partidos"}
                    </span>
                  </span>
                  <span className="flex items-center gap-2">
                    <span className="num hidden text-right sm:block" title="Puntos por partido del equipo: juntos / uno solo">
                      <span className="block">{pointsPair(mate)}</span>
                      <span className="block text-[10px] uppercase tracking-wide text-muted">pts juntos / solo</span>
                    </span>
                    <span className="flex w-28 items-center gap-1.5 text-right" title={VERDICT_LABEL[mate.verdict]}>
                      <span className="inline-block h-2.5 w-2.5 shrink-0 rounded-sm" style={{ background: VERDICT_COLOR[mate.verdict] }} aria-hidden />
                      <span className="flex-1 text-[11px]">{mate.verdict === "better" ? "Mejor juntos" : mate.verdict === "worse" ? "Peor juntos" : mate.verdict === "unclear" ? "Sin diferencia clara" : "Sin comparar"}</span>
                    </span>
                    <span aria-hidden className="text-muted" style={{ transform: expanded ? "rotate(180deg)" : undefined }}>
                      ▾
                    </span>
                  </span>
                </button>
                {expanded ? <Detail mate={mate} playerName={playerName} season={data.season ?? season} /> : null}
              </li>
            );
          })}
        </ul>
        {mates.length > FIRST ? (
          <button type="button" onClick={() => setAll(!all)} aria-expanded={all} className="btn btn-secondary mt-2 px-3 py-0.5 text-xs">
            {all ? "Ver solo los 10 con más minutos" : `Ver los ${mates.length} compañeros`}
          </button>
        ) : null}
      </div>
    </div>
  );
}
