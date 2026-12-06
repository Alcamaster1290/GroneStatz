import { colorOutline, DEFAULT_DUEL_COLORS, type DuelColors } from "@/lib/matchView";
import { minuteLabel, PLOT_LEFT_PCT, PLOT_WIDTH_PCT, playerLabel, STRETCH_TIE, type StretchSegment, type StretchSideView, stretchSides, type StretchTone, TONE_TEXT, toneMark } from "@/lib/matchStretches";
import type { MatchStretches as MatchStretchesData } from "@/lib/matchStretchesTypes";

/** Clases completas (Tailwind solo genera las que aparecen literales). */
const FILL: Record<StretchTone, string> = {
  mas: "bg-win/15 border-win",
  menos: "bg-loss/15 border-loss",
  igual: "bg-draw/15 border-draw",
  sin_dato: "bg-transparent border-line-strong",
};
const MARK: Record<StretchTone, string> = { mas: "text-win", menos: "text-loss", igual: "text-muted", sin_dato: "text-muted" };

function minutes(value: number): string {
  return Number.isInteger(value) ? String(value) : value.toFixed(1).replace(".", ",");
}

function segmentTitle(segment: StretchSegment): string {
  return [`${minuteLabel(segment.start)}–${minuteLabel(segment.end)}`, `${segment.text} (${TONE_TEXT[segment.tone]})`, segment.reason].filter(Boolean).join(" · ");
}

/** La banda de un equipo: un segmento por tramo, en el mismo eje de minutos que el impulso (margen y ancho útiles del viewBox `-30 … 740`). */
function Band({ view, xMax, teamName, color }: { view: StretchSideView; xMax: number; teamName: string; color: string }) {
  return (
    <div className="grid grid-cols-1 items-center gap-y-0.5 py-1 sm:grid-cols-[11rem_1fr]">
      {/* sin hueco entre columnas, como en StintsTimeline: la columna de la banda mide lo mismo que el gráfico de impulso */}
      <div className="min-w-0 sm:pr-3">
        <span className="flex items-center gap-1.5 text-sm font-semibold leading-tight">
          <span aria-hidden className="inline-block h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: color, boxShadow: `0 0 0 1px ${colorOutline(color)}` }} />
          <span className="break-words">{teamName}</span>
        </span>
        <span className="num block text-xs text-muted">{view.anyValid ? `${minutes(view.validMinutes)} min comparables` : "Sin tramos comparables en este equipo"}</span>
      </div>
      <div className="min-w-0">
        <div aria-hidden className="relative h-6" style={{ marginLeft: `${PLOT_LEFT_PCT}%`, width: `${PLOT_WIDTH_PCT}%` }}>
          <div className="absolute inset-x-0 top-1/2 h-px -translate-y-1/2 bg-line" />
          {view.segments.map((segment) => (
            <div
              key={segment.stretch}
              title={segmentTitle(segment)}
              className={`absolute inset-y-0 flex items-center justify-center overflow-hidden whitespace-nowrap rounded-sm border text-[11px] leading-none ${FILL[segment.tone]} ${segment.valid ? "" : "border-dashed opacity-45"}`}
              style={{ left: `${segment.left}%`, width: `${segment.width}%` }}
            >
              {segment.label === "valor" ? (
                <span className="num px-0.5">
                  {segment.tone === "sin_dato" ? null : <span className={`hidden sm:inline ${MARK[segment.tone]}`}>{toneMark(segment.tone)} </span>}
                  {segment.text}
                </span>
              ) : segment.label === "marca" && segment.tone !== "sin_dato" ? (
                <span className={MARK[segment.tone]}>{toneMark(segment.tone)}</span>
              ) : null}
            </div>
          ))}
          {[45, 90].map((minute) => (
            <div key={minute} className="pointer-events-none absolute -inset-y-0.5 w-0 border-l border-dashed" style={{ left: `${(minute / xMax) * 100}%`, borderColor: "var(--pitch-line)" }} />
          ))}
        </div>
      </div>
    </div>
  );
}

function Legend() {
  const swatch = "inline-block h-3 w-5 shrink-0 rounded-sm border align-middle";
  const tie = String(STRETCH_TIE);
  return (
    <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
      <li className="flex items-center gap-1.5">
        <span aria-hidden className={`${swatch} ${FILL.mas}`} />
        <span className="text-win">▲</span> más impulso que en el resto del partido (+{tie} o más)
      </li>
      <li className="flex items-center gap-1.5">
        <span aria-hidden className={`${swatch} ${FILL.menos}`} />
        <span className="text-loss">▼</span> menos (-{tie} o menos)
      </li>
      <li className="flex items-center gap-1.5">
        <span aria-hidden className={`${swatch} ${FILL.igual}`} />= sin diferencia clara (entre -{tie} y +{tie})
      </li>
      <li className="flex items-center gap-1.5">
        <span aria-hidden className={`${swatch} ${FILL.igual} border-dashed opacity-45`} />
        atenuado: tramo descartado (la razón va en la lista)
      </li>
    </ul>
  );
}

function StretchList({ view, teamName }: { view: StretchSideView; teamName: string }) {
  return (
    <div className="mt-4">
      <h4 className="text-sm font-semibold">{teamName}</h4>
      {view.anyValid ? null : <p className="mt-0.5 text-xs text-muted">Sin tramos comparables en este equipo.</p>}
      <ol className="mt-1 divide-y divide-line text-xs">
        {view.segments.map((segment) => (
          <li key={segment.stretch} className={`py-1.5 ${segment.valid ? "" : "text-muted"}`}>
            <p className="flex flex-wrap gap-x-2">
              <span className="num whitespace-nowrap font-semibold text-ink">
                {minuteLabel(segment.start)}–{minuteLabel(segment.end)}
              </span>
              <span className="num whitespace-nowrap text-muted">{minutes(segment.duration)} min</span>
              <span className="whitespace-nowrap">
                <span aria-hidden className={MARK[segment.tone]}>
                  {toneMark(segment.tone)}
                </span>{" "}
                <span className="num">{segment.text}</span>
              </span>
              <span>{TONE_TEXT[segment.tone]}</span>
              {segment.reason ? <span className="italic">({segment.reason})</span> : null}
            </p>
            <p className="mt-0.5 break-words">
              {segment.change}
              {segment.xiSize < 11 ? ` · ${segment.xiSize} en cancha` : ""}
            </p>
            {segment.lineup.length > 0 ? (
              <details className="mt-0.5">
                <summary className="cursor-pointer text-muted">En cancha ({segment.lineup.length})</summary>
                <p className="mt-0.5 break-words">{segment.lineup.map(playerLabel).join(", ")}</p>
              </details>
            ) : null}
          </li>
        ))}
      </ol>
    </div>
  );
}

/**
 * Tramos con el mismo once (de un cambio o una roja al siguiente) y el impulso de cada uno frente al del partido entero, en el eje de minutos del impulso.
 * Es descriptivo: dice cuándo el equipo dominó más o menos, no por qué.
 */
export default function MatchStretches({ data, xMax = 91, colors = DEFAULT_DUEL_COLORS, home, away }: { data: MatchStretchesData; xMax?: number; colors?: DuelColors; home?: string; away?: string }) {
  const sides = stretchSides(data, xMax);
  if (sides.length === 0) return null;
  const nameOf = (view: StretchSideView) => (view.side === "home" ? home : away) ?? view.teamName ?? (view.side === "home" ? "Local" : "Visita");
  return (
    <div className="mt-6 max-w-[936px]">
      <h3 className="text-sm font-semibold">Tramos con el mismo once</h3>
      <p className="mt-0.5 text-xs text-muted">Mismo eje de minutos que el impulso. El número es el impulso medio del equipo en el tramo menos el de todo su partido.</p>
      <p role="note" className="mt-2 rounded-lg border border-line bg-surface px-3 py-2 text-xs">
        <span className="font-semibold">Asociación, no causa:</span> el impulso de un tramo depende del marcador, del rival y del momento del partido; no mide el aporte de un jugador.
      </p>
      <div className="mt-3">
        {sides.map((view) => (
          <Band key={view.side} view={view} xMax={xMax} teamName={nameOf(view)} color={colors[view.side]} />
        ))}
      </div>
      <Legend />
      {sides.map((view) => (
        <StretchList key={view.side} view={view} teamName={nameOf(view)} />
      ))}
    </div>
  );
}
