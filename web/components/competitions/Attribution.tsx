/** Pie de las pantallas de Liga 2 y Liga 3: nombra a la fuente de los datos y enlaza a su sitio. Su texto es `ATTRIBUTION` de `lib/competitions.ts`. */
export default function Attribution({ source }: { source: { nombre: string; url: string } }) {
  return (
    <p className="mt-8 border-t border-line pt-3 text-xs text-muted">
      Datos de Liga 2 y Liga 3:{" "}
      <a href={source.url} rel="noopener noreferrer" className="underline hover:text-ink">
        {source.nombre}
      </a>{" "}
      (dechalaca.com), usados con su permiso.
    </p>
  );
}
