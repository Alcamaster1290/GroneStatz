"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useTransition } from "react";

/**
 * Frontera de error de toda la app: se pinta DENTRO del layout (el encabezado y el menú siguen ahí) cuando falla la página. Lo habitual es que la API de datos no responda un
 * momento. No muestra `error.message`: en el servidor puede traer rutas internas de la API. El foco va al título para que quien usa lector de pantalla o teclado sepa que la
 * página cambió (por eso no lleva `role="alert"`: se leería dos veces). «Reintentar» pide de nuevo los datos al servidor (`router.refresh()`; sin eso `reset()` solo vuelve a pintar el
 * mismo error) dentro de una transición, para poder deshabilitar el botón mientras tanto.
 * Si falla el propio layout (la API caída al pedir la versión de los datos) no llega hasta aquí: lo recoge `global-error.tsx`.
 */
export default function ErrorBoundary({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    heading.current?.focus();
  }, []);

  return (
    <div className="py-16 text-center">
      <h1 ref={heading} tabIndex={-1} className="text-2xl font-semibold focus:outline-none">
        No pudimos cargar esta página
      </h1>
      <p className="mt-2 text-muted">Algo falló al preparar los datos. Suele ser pasajero: espera unos segundos y vuelve a intentarlo.</p>
      <p className="mt-1 text-muted">Si sigue pasando, revisa el estado de los datos o vuelve a la liga.</p>
      <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
        <button type="button" className="btn btn-primary" disabled={pending} onClick={() => startTransition(() => { router.refresh(); reset(); })}>
          {pending ? "Reintentando…" : "Reintentar"}
        </button>
        {/* Enlaces de documento completo (`<a>`, no `Link`): la frontera de error solo se reinicia al cambiar la ruta, y `/` redirige a la liga por defecto; si esa es la página que falló, un `Link`
            volvería a la misma ruta y el error seguiría ahí. Cargar el documento de nuevo siempre lo limpia. */}
        <a href="/" className="btn btn-secondary">
          Ir a Liga 1
        </a>
        <a href="/estado" className="btn btn-secondary">
          Estado de los datos
        </a>
      </div>
      {error.digest ? <p className="num mt-6 text-xs text-muted">Código del error: {error.digest}</p> : null}
    </div>
  );
}
