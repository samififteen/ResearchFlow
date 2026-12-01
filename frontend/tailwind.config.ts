import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // Paper stock
        paper: {
          DEFAULT: "#F6F1E7",
          raised: "#FBF8F1",
          card: "#FCF9F2",
          deep: "#EDE6D6",
        },
        // Printing ink
        ink: {
          DEFAULT: "#1A1815",
          soft: "#38332C",
          950: "#1A1815",
          900: "#23201C",
        },
        line: {
          DEFAULT: "rgba(26, 24, 21, 0.18)",
          strong: "rgba(26, 24, 21, 0.34)",
        },
        // One signal colour: oxblood, reserved for verification and emphasis
        accent: {
          DEFAULT: "#8C2A1A",
          soft: "#A2391F",
          deep: "#6B1F12",
        },
        aqua: "#1D4E52",
        positive: "#2C5F47",
        caution: "#7A5A16",
        danger: "#96201D",
        muted: "#6B6459",
      },
      fontFamily: {
        sans: ["var(--font-body)", "ui-sans-serif", "system-ui", "sans-serif"],
        serif: ["var(--font-display)", "ui-serif", "Georgia", "serif"],
        mono: ["var(--font-mono)", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      fontSize: {
        "2xs": ["0.6875rem", { lineHeight: "1.05rem" }],
      },
      borderRadius: {
        none: "0",
        sm: "1px",
      },
      boxShadow: {
        panel: "none",
        lift: "none",
        glow: "none",
      },
      keyframes: {
        "fade-up": {
          "0%": { opacity: "0", transform: "translateY(6px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        "rule-in": {
          "0%": { transform: "scaleX(0)" },
          "100%": { transform: "scaleX(1)" },
        },
      },
      animation: {
        "fade-up": "fade-up 0.45s ease-out both",
        "rule-in": "rule-in 0.6s ease-out both",
      },
    },
  },
  plugins: [],
};

export default config;
