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
        canvas: "rgb(var(--rgb-bg-canvas) / <alpha-value>)",
        surface: "rgb(var(--rgb-bg-surface) / <alpha-value>)",
        mutedSurface: "rgb(var(--rgb-bg-muted) / <alpha-value>)",
        borderSubtle: "rgb(var(--rgb-border-subtle) / <alpha-value>)",
        ink: "rgb(var(--rgb-text-primary) / <alpha-value>)",
        inkMuted: "rgb(var(--rgb-text-muted) / <alpha-value>)",
        terracotta: {
          DEFAULT: "rgb(var(--rgb-accent-terracotta) / <alpha-value>)",
          hover: "rgb(var(--rgb-accent-terracotta-hover) / <alpha-value>)",
        },
        indigoDeep: "rgb(var(--rgb-accent-indigo) / <alpha-value>)",
        indigo: "rgb(var(--rgb-accent-indigo) / <alpha-value>)",
        marigold: "rgb(var(--rgb-accent-gold) / <alpha-value>)",
        gold: "rgb(var(--rgb-accent-gold) / <alpha-value>)",
        verified: "rgb(var(--rgb-status-verified) / <alpha-value>)",
        estimate: "rgb(var(--rgb-status-estimate) / <alpha-value>)",
        danger: "rgb(var(--rgb-status-danger) / <alpha-value>)",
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
