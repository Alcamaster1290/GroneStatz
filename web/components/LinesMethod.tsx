import { number } from "@/lib/format";
import { featureLabel, methodTexts, parseCvDetail, weightRows } from "@/lib/lines";
import type { LineModel, LineWeight } from "@/lib/linesTypes";

/** La única nota metodológica de Estadísticas de Torneo: la nota de la API y, plegado, «Cómo se calcula» con los pesos y la validación tal como los publica la API (nada inventado aquí). */
export default function LinesMethod({ note, weights, model, metric }: { note: string; weights?: LineWeight[]; model?: LineModel | null; metric?: string | null }) {
  const rows = weightRows(weights, metric);
  const texts = methodTexts(model, weights, metric);
  const perSeason = parseCvDetail(model?.cv_detail);
  const current = weights?.find((item) => item.is_current_metric)?.variable ?? metric;
  const previous = current ? featureLabel(current) : "Métrica anterior";
  return (
    <section aria-labelledby="estadisticas-nota" className="mt-8 border-t border-line pt-4 text-sm text-muted">
      <h2 id="estadisticas-nota" className="mb-1 text-sm font-semibold text-ink">
        Nota metodológica
      </h2>
      <p className="max-w-prose leading-relaxed">{note}</p>
      <details className="mt-3">
        <summary className="inline-flex min-h-[44px] cursor-pointer select-none items-center text-sm font-medium text-ink hover:underline">Cómo se calcula</summary>
        <div className="mt-2 max-w-prose space-y-2 text-xs leading-relaxed">
          {texts.map((text) => (
            <p key={text}>{text}</p>
          ))}
          {rows.length > 0 ? (
            <table className="w-full border-collapse">
              <caption className="mb-1 text-left font-medium text-ink">Pesos del puntaje (puntos por partido por cada desviación sobre el promedio)</caption>
              <thead>
                <tr className="border-b border-line text-left">
                  <th scope="col" className="py-1 pr-2 font-medium">Variable</th>
                  <th scope="col" className="py-1 pr-2 font-medium">Sentido</th>
                  <th scope="col" className="py-1 text-right font-medium">Peso</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((item) => (
                  <tr key={item.variable} className={`border-b border-line last:border-0 ${item.active ? "font-semibold text-ink" : ""}`}>
                    <td className="py-1 pr-2">
                      {item.label}
                      {item.previous ? " (métrica anterior)" : ""}
                    </td>
                    <td className="py-1 pr-2">{item.direction}</td>
                    <td className="num py-1 text-right">{item.weight}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : null}
          {perSeason.length > 0 ? (
            <table className="w-full border-collapse">
              <caption className="mb-1 text-left font-medium text-ink">Parecido de orden con los puntos reales, por temporada de prueba (1 = el mismo orden)</caption>
              <thead>
                <tr className="border-b border-line">
                  <th scope="col" className="py-1 pr-2 text-left font-medium">Temporada</th>
                  <th scope="col" className="py-1 pr-2 text-right font-medium">Puntaje</th>
                  <th scope="col" className="py-1 pr-2 text-right font-medium">{previous}</th>
                  <th scope="col" className="py-1 text-right font-medium">Diferencia de xG por 90 min</th>
                </tr>
              </thead>
              <tbody>
                {perSeason.map((item) => (
                  <tr key={item.season} className="border-b border-line last:border-0">
                    <td className="num py-1 pr-2">{item.season}</td>
                    <td className="num py-1 pr-2 text-right">{number(item.model, 2)}</td>
                    <td className="num py-1 pr-2 text-right">{number(item.baseline, 2)}</td>
                    <td className="num py-1 text-right">{number(item.xgd, 2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : null}
        </div>
      </details>
    </section>
  );
}
