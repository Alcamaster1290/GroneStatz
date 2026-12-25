import type { OverrideView } from "@/lib/resultOverride";

/**
 * El marcador de un partido cuyo resultado cambió una resolución oficial: el oficial en grande, con su rótulo arriba, y debajo el de cancha tachado con «en cancha, anulado».
 * `scoreClassName` es el tamaño del marcador de la página que lo usa; así el oficial ocupa el lugar y el tamaño del marcador de siempre.
 * Lectores de pantalla: el rótulo visible dice «Resultado oficial»; el marcador se oculta y se lee con palabras («0 a 3»); y el tachado, que se ve pero no se anuncia, se oculta y se
 * sustituye por una frase que dice que el de cancha quedó anulado (como `PensMark`). Así cada dato se lee una sola vez.
 * El de cancha va en `<s>` («ya no vale»), no en `<del>`: no es un texto que se haya borrado del documento, es un resultado que dejó de valer.
 */
export default function OfficialScore({ view, scoreClassName }: { view: OverrideView; scoreClassName: string }) {
  return (
    <div className="text-center">
      <p className="text-xs font-semibold text-muted">{view.label}</p>
      <p className={`num font-semibold ${scoreClassName}`}>
        <span aria-hidden="true">{view.official}</span>
        <span className="sr-only">{view.spokenOfficial}</span>
      </p>
      <p className="num mt-1 text-sm text-muted" aria-hidden="true">
        <s className="text-base">{view.field}</s> {view.caption}
      </p>
      <p className="sr-only">{view.spokenField}</p>
    </div>
  );
}
