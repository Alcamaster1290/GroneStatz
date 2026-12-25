"use client";

import { useEffect, useState } from "react";
import { browserStorage, otherTheme, readStoredTheme, resolveTheme, storeTheme, type Theme } from "@/lib/theme";

const ICON = { width: 18, height: 18, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.75, strokeLinecap: "round", strokeLinejoin: "round", "aria-hidden": true } as const;

/** Botón para cambiar entre tema claro y oscuro. El tema que se ve lo fija `THEME_INIT_SCRIPT` antes de pintar; aquí solo se lee, se alterna y se recuerda. El servidor no sabe el tema, así que
 *  el estado (`aria-pressed`, el rótulo) aparece al montar y los dos iconos van siempre: la hoja de estilos muestra el que corresponde (`.theme-icon-*`), sin saltos. */
export default function ThemeToggle() {
  const [theme, setTheme] = useState<Theme | null>(null);

  useEffect(() => {
    const query = window.matchMedia("(prefers-color-scheme: dark)");
    const applied = document.documentElement.getAttribute("data-theme");
    setTheme(applied === "light" || applied === "dark" ? applied : resolveTheme(readStoredTheme(browserStorage()), query.matches));
    // Mientras la persona no haya elegido, el tema sigue al del sistema también si este cambia con la página abierta.
    const follow = () => {
      if (readStoredTheme(browserStorage())) return;
      const next = resolveTheme(null, query.matches);
      document.documentElement.setAttribute("data-theme", next);
      setTheme(next);
    };
    query.addEventListener("change", follow);
    return () => query.removeEventListener("change", follow);
  }, []);

  function toggle() {
    const current = theme ?? resolveTheme(readStoredTheme(browserStorage()), window.matchMedia("(prefers-color-scheme: dark)").matches);
    const next = otherTheme(current);
    document.documentElement.setAttribute("data-theme", next);
    storeTheme(browserStorage(), next);
    setTheme(next);
  }

  return (
    <button
      type="button"
      onClick={toggle}
      aria-pressed={theme === null ? undefined : theme === "dark"}
      title={theme === "dark" ? "Cambiar a tema claro" : theme === "light" ? "Cambiar a tema oscuro" : "Cambiar de tema"}
      className="theme-toggle"
    >
      <span className="sr-only">Tema oscuro</span>
      <svg {...ICON} className="theme-icon-moon">
        <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z" />
      </svg>
      <svg {...ICON} className="theme-icon-sun">
        <circle cx="12" cy="12" r="4" />
        <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" />
      </svg>
    </button>
  );
}
