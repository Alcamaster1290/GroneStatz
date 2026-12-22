import vm from "vm";
import { THEME_INIT_SCRIPT, THEME_KEY, otherTheme, readStoredTheme, resolveTheme, storeTheme } from "./theme";

describe("qué tema se ve", () => {
  it("la elección guardada manda sobre el sistema y lo que no es un tema se ignora", () => {
    expect(resolveTheme("light", true)).toBe("light");
    expect(resolveTheme("dark", false)).toBe("dark");
    expect(resolveTheme(null, true)).toBe("dark");
    expect(resolveTheme(null, false)).toBe("light");
    expect(resolveTheme("sepia", true)).toBe("dark");
  });

  it("el botón alterna entre los dos", () => {
    expect(otherTheme("dark")).toBe("light");
    expect(otherTheme("light")).toBe("dark");
  });
});

describe("lo guardado en el navegador (puede fallar: modo privado, datos bloqueados)", () => {
  const blocked = {
    getItem: () => {
      throw new Error("bloqueado");
    },
    setItem: () => {
      throw new Error("bloqueado");
    },
  };

  it("lee solo un tema válido", () => {
    expect(readStoredTheme({ getItem: () => "dark" })).toBe("dark");
    expect(readStoredTheme({ getItem: () => "light" })).toBe("light");
    expect(readStoredTheme({ getItem: () => "oscuro" })).toBeNull();
    expect(readStoredTheme({ getItem: () => null })).toBeNull();
  });

  it("guarda con su clave y dice si pudo", () => {
    const saved: Record<string, string> = {};
    expect(storeTheme({ setItem: (key, value) => void (saved[key] = value) }, "dark")).toBe(true);
    expect(saved).toEqual({ [THEME_KEY]: "dark" });
  });

  it("no lanza si el navegador no deja leer ni escribir, ni si no hay almacenamiento", () => {
    expect(readStoredTheme(blocked)).toBeNull();
    expect(storeTheme(blocked, "dark")).toBe(false);
    expect(readStoredTheme(null)).toBeNull();
    expect(storeTheme(null, "light")).toBe(false);
  });
});

describe("el script que fija el tema antes de pintar", () => {
  function run(options: { stored?: string | null; prefersDark?: boolean; storageThrows?: boolean; mediaThrows?: boolean }): string | undefined {
    const attributes: Record<string, string> = {};
    vm.runInNewContext(THEME_INIT_SCRIPT, {
      localStorage: {
        getItem: (key: string) => {
          if (options.storageThrows) throw new Error("bloqueado");
          return key === THEME_KEY ? (options.stored ?? null) : null;
        },
      },
      matchMedia: () => {
        if (options.mediaThrows) throw new Error("sin matchMedia");
        return { matches: Boolean(options.prefersDark) };
      },
      document: { documentElement: { setAttribute: (name: string, value: string) => void (attributes[name] = value) } },
    });
    return attributes["data-theme"];
  }

  it("usa la elección guardada aunque el sistema pida lo contrario", () => {
    expect(run({ stored: "light", prefersDark: true })).toBe("light");
    expect(run({ stored: "dark", prefersDark: false })).toBe("dark");
  });

  it("sin elección usa el tema del sistema, y siempre deja fijado uno de los dos", () => {
    expect(run({ prefersDark: true })).toBe("dark");
    expect(run({ prefersDark: false })).toBe("light");
    expect(run({ stored: "sepia", prefersDark: true })).toBe("dark");
  });

  it("si el almacenamiento falla sigue el sistema, y si tampoco hay matchMedia no fija nada y no rompe la página", () => {
    expect(run({ storageThrows: true, prefersDark: true })).toBe("dark");
    expect(run({ storageThrows: true, mediaThrows: true })).toBeUndefined();
  });
});
