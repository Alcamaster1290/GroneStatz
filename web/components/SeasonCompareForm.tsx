/** Elegir la temporada objetivo y las de referencia. Formulario GET sin JavaScript: el servidor lee `objetivo` y `referencia` (repetido) de la URL y descarta la objetivo si llega marcada como referencia. */
export default function SeasonCompareForm({
  seasons,
  target,
  reference,
  action,
  hidden,
}: {
  seasons: number[];
  target: number[];
  reference: number[];
  action: string;
  /** Parámetros de la página que se reenvían tal cual (temporada, torneo…). */
  hidden?: Record<string, string>;
}) {
  const years = Array.from(new Set(seasons)).sort((a, b) => b - a);
  const current = target[0];
  const chosen = new Set(reference);
  return (
    <form method="get" action={action} className="rounded-lg border border-line bg-surface p-3">
      {Object.entries(hidden ?? {})
        .filter(([name]) => name !== "objetivo" && name !== "referencia")
        .map(([name, value]) => (
          <input key={name} type="hidden" name={name} value={value} />
        ))}
      <div className="flex flex-wrap items-end gap-x-5 gap-y-3">
        <label className="text-sm">
          <span className="mb-1 block text-xs uppercase tracking-wide text-muted">Temporada objetivo</span>
          <select name="objetivo" defaultValue={current !== undefined ? String(current) : undefined} className="field min-h-[44px]">
            {years.map((year) => (
              <option key={year} value={year}>
                {year}
              </option>
            ))}
          </select>
        </label>
        <fieldset className="min-w-0">
          <legend className="mb-1 text-xs uppercase tracking-wide text-muted">Referencia</legend>
          <div className="flex flex-wrap gap-x-1">
            {years.map((year) => {
              const isTarget = year === current;
              return (
                <label key={year} className={`flex min-h-[44px] items-center gap-2 rounded-md px-2 text-sm ${isTarget ? "cursor-not-allowed text-muted" : "cursor-pointer hover:bg-wash"}`}>
                  <input
                    type="checkbox"
                    name="referencia"
                    value={year}
                    defaultChecked={!isTarget && chosen.has(year)}
                    disabled={isTarget}
                    className="h-5 w-5 accent-[var(--accent)]"
                  />
                  <span className="num">{year}</span>
                  {isTarget ? <span className="text-xs">(objetivo)</span> : null}
                </label>
              );
            })}
          </div>
        </fieldset>
        <button type="submit" className="btn btn-primary min-h-[44px]">
          Comparar
        </button>
      </div>
      <p className="mt-2 text-xs text-muted">Si marcas como referencia la misma temporada que la objetivo, no se cuenta.</p>
    </form>
  );
}
