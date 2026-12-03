import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  corePlugins: {
    preflight: false,
    boxShadow: false,
    ringColor: false,
    ringOffsetColor: false,
    ringOffsetWidth: false,
    ringWidth: false,
  },
  theme: {
    colors: {
      base: "rgb(var(--color-base-rgb) / <alpha-value>)",
      card: "rgb(var(--color-card-rgb) / <alpha-value>)",
      pine: "rgb(var(--color-pine-rgb) / <alpha-value>)",
      forest: "rgb(var(--color-forest-rgb) / <alpha-value>)",
      sage: "rgb(var(--color-sage-rgb) / <alpha-value>)",
    },
    extend: {
      fontFamily: {
        sans: ["IBM Plex Sans Arabic", "Cairo", "Inter", "sans-serif"],
        inter: ["Inter", "sans-serif"],
      },
      letterSpacing: { ledger: "0.13em" },
      maxWidth: { canvas: "88rem" },
    },
  },
  plugins: [],
} satisfies Config;

