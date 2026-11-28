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
      base: "#FAFAF5",
      card: "#EAF1E9",
      pine: "#344E41",
      forest: "#58856B",
      sage: "#A3BFA8",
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

