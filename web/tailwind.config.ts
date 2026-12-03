import type { Config } from "tailwindcss";

/** Un token de color con canal alfa: sin esto `bg-accent/10`, `bg-win/10`… no generan CSS porque `var(--x)` no se puede tintar. */
const tint = (name: string) => `color-mix(in srgb, var(--${name}) calc(<alpha-value> * 100%), transparent)`;

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "var(--bg)",
        surface: "var(--surface)",
        line: "var(--line)",
        ink: "var(--ink)",
        muted: "var(--muted)",
        wash: "var(--wash)",
        "line-strong": "var(--line-strong)",
        primary: "var(--primary)",
        "primary-ink": "var(--primary-ink)",
        accent: tint("accent"),
        win: tint("win"),
        draw: tint("draw"),
        loss: tint("loss"),
      },
      fontFamily: {
        sans: ["var(--font-sans)", "ui-sans-serif", "system-ui", "Segoe UI", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "Consolas", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
