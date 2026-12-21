"use client";

import { useEffect, useRef } from "react";
import "./globals.css";

/**
 * Último recurso: se usa solo cuando falla el propio layout (por ejemplo, la API de datos caída al pedir la versión del release), así que reemplaza al layout entero y lleva su `<html>` y
 * su `<body>`. No depende de ningún componente que llame a la API ni de la tipografía del layout (su variable CSS no existe aquí: se usa la del sistema). «Reintentar» recarga la página
 * completa; los enlaces son normales (`<a>`), sin el router. No muestra `error.message` (puede traer rutas internas). En desarrollo Next no usa este archivo: lo muestra su propia pantalla de error.
 */
export default function GlobalError({ error }: { error: Error & { digest?: string }; reset: () => void }) {
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    heading.current?.focus();
  }, []);

  return (
    <html lang="es">
      <head>
        <title>No pudimos cargar la página · GroneStats</title>
      </head>
      <body className="min-h-screen bg-bg text-ink antialiased" style={{ fontFamily: "ui-sans-serif, system-ui, 'Segoe UI', sans-serif" }}>
        <main className="mx-auto w-full max-w-7xl px-4 py-16 text-center">
          <h1 ref={heading} tabIndex={-1} className="text-2xl font-semibold focus:outline-none">
            No pudimos cargar la página
          </h1>
          <p className="mt-2 text-muted">El sitio no pudo preparar los datos. Suele ser pasajero: espera unos segundos y vuelve a intentarlo.</p>
          <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
            <button type="button" className="btn btn-primary" onClick={() => window.location.reload()}>
              Reintentar
            </button>
            <a href="/" className="btn btn-secondary">
              Ir a Liga 1
            </a>
          </div>
          {error.digest ? <p className="num mt-6 text-xs text-muted">Código del error: {error.digest}</p> : null}
        </main>
      </body>
    </html>
  );
}
