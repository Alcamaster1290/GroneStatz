/** Nota de método plegada: las reglas de cálculo y los límites de los datos quedan a un clic, sin ocupar la pantalla. Se renderiza en el servidor, sin JavaScript. */
export default function MethodNote({ children, title = "Cómo se calcula" }: { children: React.ReactNode; title?: string }) {
  return (
    <details className="mt-3 text-muted">
      <summary className="inline-block cursor-pointer select-none text-xs font-medium hover:text-ink">{title}</summary>
      <div className="mt-2 max-w-prose space-y-1.5 text-xs leading-relaxed">{children}</div>
    </details>
  );
}
