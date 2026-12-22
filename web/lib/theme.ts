/** Tema de la interfaz: el del sistema, salvo que la persona elija el otro con el botón (la elección se guarda en el navegador y vale en las dos direcciones). */
export type Theme = "light" | "dark";

export const THEME_KEY = "gronestats-tema";

export function otherTheme(theme: Theme): Theme {
  return theme === "dark" ? "light" : "dark";
}

/** El tema que se ve: la elección guardada si es válida y, si no, el del sistema. */
export function resolveTheme(stored: string | null, prefersDark: boolean): Theme {
  return stored === "light" || stored === "dark" ? stored : prefersDark ? "dark" : "light";
}

/** El almacenamiento del navegador, o `null` si ni siquiera se puede pedir (modo privado, datos bloqueados: `window.localStorage` lanza). */
export function browserStorage(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

/** Lo guardado, o `null` si no hay nada, no es un tema o el navegador no deja leer. */
export function readStoredTheme(storage: Pick<Storage, "getItem"> | null | undefined): Theme | null {
  try {
    const value = storage?.getItem(THEME_KEY);
    return value === "light" || value === "dark" ? value : null;
  } catch {
    return null;
  }
}

/** Guarda la elección; `false` si no se pudo (la página sigue funcionando: solo no se recuerda en la próxima visita). */
export function storeTheme(storage: Pick<Storage, "setItem"> | null | undefined, theme: Theme): boolean {
  try {
    if (!storage) return false;
    storage.setItem(THEME_KEY, theme);
    return true;
  } catch {
    return false;
  }
}

/** Corre en el `<head>`, antes de pintar, para que no haya un destello del tema equivocado: deja fijado `data-theme` con la elección guardada o, sin ella, con el tema del sistema.
 *  Si ni el almacenamiento ni `matchMedia` responden no fija nada y manda el respaldo de la hoja de estilos (`prefers-color-scheme`). Va como texto porque se inserta tal cual. */
export const THEME_INIT_SCRIPT =
  `(function(){var t=null;try{t=localStorage.getItem("${THEME_KEY}")}catch(e){}` +
  `if(t!=="light"&&t!=="dark"){try{t=matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"}catch(e){t=null}}` +
  `if(t)document.documentElement.setAttribute("data-theme",t)})();`;
