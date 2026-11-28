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
      base: "#0B132B",
      card: "#1C2541",
      slate: "#3A506B",
      teal: "#5BC0BE",
    },
    extend: {
      fontFamily: {
        sans: ["Cairo", "Inter", "sans-serif"],
        inter: ["Inter", "sans-serif"],
      },
      letterSpacing: { ledger: "0.13em" },
      maxWidth: { canvas: "88rem" },
    },
  },
  plugins: [],
} satisfies Config;

