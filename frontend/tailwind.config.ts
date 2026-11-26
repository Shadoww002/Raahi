import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./lib/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        canvas: "var(--bg-canvas)",
        surface: "var(--bg-surface)",
        mutedSurface: "var(--bg-muted)",
        borderSubtle: "var(--border-subtle)",
        ink: "var(--text-primary)",
        inkMuted: "var(--text-muted)",
        terracotta: {
          DEFAULT: "var(--accent-terracotta)",
          hover: "var(--accent-terracotta-hover)",
        },
        indigoDeep: "var(--accent-indigo)",
        indigo: "var(--accent-indigo)",
        marigold: "var(--accent-gold)",
        gold: "var(--accent-gold)",
        verified: "var(--status-verified)",
        estimate: "var(--status-estimate)",
        danger: "var(--status-danger)",
      },
      fontFamily: {
        display: ["var(--font-display)", "Georgia", "serif"],
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
      },
      boxShadow: {
        card: "0 4px 20px -4px rgba(27, 36, 64, 0.08), 0 1px 3px rgba(27, 36, 64, 0.05)",
      },
    },
  },
  plugins: [],
};

export default config;
