import Crest from "@/components/Crest";
import ScoreInputs from "@/components/ScoreInputs";
import { pct, shortDate } from "@/lib/format";
import { pendingStatusLabel } from "@/lib/movements";
import { goalsOf, groupByRound, pickOf, PICKS, PICK_LABEL, realText, type Outcome } from "@/lib/simulator";
import type { SimFixture } from "@/lib/types";

/** Una opción del selector: un radio (que funciona sin JavaScript en un formulario GET) con aspecto de botón. */
function Option({ name, value, checked, label, title }: { name: string; value: string; checked: boolean; label: string; title: string }) {
  return (
    <label title={title} className="cursor-pointer">
      <input type="radio" name={name} value={value} defaultChecked={checked} className="peer sr-only" />
      <span
        aria-hidden="true"
        className="block min-w-[2.25rem] rounded-md border border-line bg-surface px-2 py-1 text-center text-xs font-semibold text-muted transition-colors hover:text-ink peer-checked:border-accent peer-checked:bg-accent peer-checked:text-white peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent"
      >
        {label}
      </span>
      <span className="sr-only">{title}</span>
    </label>
  );
}

function Fixture({ fixture, real }: { fixture: SimFixture; real: boolean }) {
  const pick: Outcome | null = pickOf(fixture);
  const name = `m${fixture.match_id}`;
  const homeName = fixture.home?.name ?? "Local";
  const awayName = fixture.away?.name ?? "Visita";
  const hasReal = fixture.real !== null;
  const baseLabel = real && hasReal ? "Real" : "Elo";
  const baseTitle = real && hasReal ? `Resultado real (${realText(fixture)})` : "Simular con el Elo";
  const status = pendingStatusLabel(fixture.calendar_status, fixture.status); // de oficio, anulado o aplazado
  return (
    <li className={`rounded-lg border px-3 py-2 ${pick || goalsOf(fixture) ? "border-accent bg-accent/5" : "border-line bg-surface"}`}>
      <fieldset>
        <legend className="sr-only">
          Resultado de {homeName} contra {awayName}
        </legend>
        <div className="grid grid-cols-2 items-center gap-x-2 gap-y-2 text-sm sm:grid-cols-[1fr_auto_1fr]">
          <span className="flex min-w-0 items-center justify-end gap-1.5 text-right">
            <span className="break-words">{homeName}</span>
            <Crest team={fixture.home} size={18} />
          </span>
          <span className="order-last col-span-2 flex flex-wrap items-center justify-center gap-x-3 gap-y-1 sm:order-none sm:col-span-1" role="presentation">
            <span className="flex gap-1">
              <Option name={name} value="" checked={pick === null && goalsOf(fixture) === null} label={baseLabel} title={baseTitle} />
              {PICKS.map((choice) => (
                <Option key={choice} name={name} value={choice} checked={pick === choice} label={PICK_LABEL[choice].short} title={PICK_LABEL[choice].long} />
              ))}
            </span>
            <ScoreInputs name={name} home={homeName} away={awayName} goals={goalsOf(fixture)} />
          </span>
          <span className="flex min-w-0 items-center gap-1.5">
            <Crest team={fixture.away} size={18} />
            <span className="break-words">{awayName}</span>
          </span>
        </div>
        <p className="num mt-1 text-center text-xs text-muted">
          Elo: 1 {pct(fixture.p_home, 0)} · X {pct(fixture.p_draw, 0)} · 2 {pct(fixture.p_away, 0)}
          {fixture.date ? ` · ${shortDate(fixture.date)}` : ""}
          {status ? ` · ${status}` : ""}
          {hasReal ? ` · real ${realText(fixture)}` : ""}
        </p>
      </fieldset>
    </li>
  );
}

/** Los partidos que faltan, por fecha, cada uno con su selector: base (Elo o resultado real), gana el local (1), empate (X) o gana la visita (2). */
export default function ScenarioMatches({ fixtures, real }: { fixtures: SimFixture[]; real: boolean }) {
  return (
    <div className="space-y-5">
      {groupByRound(fixtures).map((group) => (
        <section key={group.round ?? "sin-fecha"} aria-label={group.round === null ? "Partidos sin fecha asignada" : `Fecha ${group.round}`}>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">{group.round === null ? "Sin fecha asignada" : `Fecha ${group.round}`}</h3>
          <ul className="grid grid-cols-1 gap-2 xl:grid-cols-2">
            {group.fixtures.map((fixture) => (
              // la clave incluye la opción: si la URL cambia desde fuera (borrar el escenario), el radio se vuelve a montar con su valor
              <Fixture key={`${fixture.match_id}-${pickOf(fixture) ?? "base"}`} fixture={fixture} real={real} />
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
