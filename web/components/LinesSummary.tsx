import { summaryTexts, summaryVerdict, type Verdict } from "@/lib/lines";
import type { LineKey, LineSummary } from "@/lib/linesTypes";

const VERDICT_CLASS: Record<Verdict["key"], string> = {
  senal: "border-win/40 bg-win/10 text-win",
  borde: "border-[color:var(--warn)] text-[color:var(--warn)]",
  "sin-senal": "border-line-strong text-muted",
  pocas: "border-[color:var(--warn)] text-[color:var(--warn)]",
};

/** Bloque «En conjunto»: el resultado agregado de la línea (todas las combinaciones que llegan al mínimo, no solo las listadas), con un veredicto en texto y su advertencia. Sin resumen, nada. */
export default function LinesSummary({ summary, line, minimum, extra }: { summary: LineSummary | null; line: LineKey; minimum: number; extra?: string | null }) {
  const texts = summaryTexts(summary, line, minimum);
  const verdict = summaryVerdict(summary);
  if (!texts || !verdict) return null;
  return (
    <section aria-labelledby="lineas-en-conjunto" className="mb-5 space-y-2 rounded-lg border border-line-strong bg-surface p-4 text-sm">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
        <h2 id="lineas-en-conjunto" className="text-base font-semibold">
          En conjunto
        </h2>
        <p className={`rounded-md border px-2 py-0.5 text-xs font-semibold ${VERDICT_CLASS[verdict.key]}`}>
          <span className="sr-only">Veredicto: </span>
          {verdict.text}
        </p>
      </div>
      {texts.favorable ? <p className="num">{texts.favorable}</p> : null}
      {texts.trend ? <p className="num">{texts.trend}</p> : null}
      {texts.minutes ? <p className="num text-muted">{texts.minutes}</p> : null}
      {extra ? <p className="text-muted">{extra}</p> : null}
      <p role="note" className="border-t border-line pt-2 text-xs leading-relaxed text-muted">
        Es una asociación, no una causa: las combinaciones que juegan mucho son las titulares habituales y se comparan con partidos en que faltó alguna; las combinaciones comparten jugadores y no son
        independientes. El contraste por minutos parte siempre del inicio del partido, así que una parte de su señal es el tramo del partido y no la combinación.
      </p>
    </section>
  );
}
