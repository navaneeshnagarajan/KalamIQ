import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        surface: {
          0: "#0a0a0f",
          1: "#12121a",
          2: "#1a1a25",
          3: "#222230",
        },
        accent: {
          green: "#00c853",
          red: "#ff1744",
          blue: "#2979ff",
          yellow: "#ffd600",
          orange: "#ff9100",
        },
        text: {
          primary: "#e8e8ed",
          secondary: "#9e9ea8",
          muted: "#5a5a66",
        },
      },
      fontFamily: {
        mono: ['"JetBrains Mono"', '"Fira Code"', "monospace"],
        sans: ['"Inter"', "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
} satisfies Config;
