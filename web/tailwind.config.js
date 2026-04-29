/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: ["class"],
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        // ─── Brand ──────────────────────────────────────────────────────────
        brand: {
          50:  "#f0fdf4",
          100: "#dcfce7",
          200: "#bbf7d0",
          300: "#86efac",
          400: "#4ade80",
          500: "#22c55e",   // Primary green
          600: "#16a34a",
          700: "#15803d",   // Deep brand
          800: "#166534",
          900: "#14532d",
          950: "#052e16",
        },
        // ─── Accent (Harvest Gold) ───────────────────────────────────────────
        accent: {
          50:  "#fffbeb",
          100: "#fef3c7",
          200: "#fde68a",
          300: "#fcd34d",
          400: "#fbbf24",
          500: "#f59e0b",   // Primary gold
          600: "#d97706",
          700: "#b45309",
          800: "#92400e",
          900: "#78350f",
        },
        // ─── Neutral ────────────────────────────────────────────────────────
        neutral: {
          0:   "#ffffff",
          50:  "#fafafa",
          100: "#f5f5f5",
          200: "#e5e5e5",
          300: "#d4d4d4",
          400: "#a3a3a3",
          500: "#737373",
          600: "#525252",
          700: "#404040",
          800: "#262626",
          900: "#171717",
          950: "#0a0a0a",
        },
        // ─── Semantic ───────────────────────────────────────────────────────
        success: { DEFAULT: "#22c55e", light: "#dcfce7", dark: "#15803d" },
        warning: { DEFAULT: "#f59e0b", light: "#fef3c7", dark: "#b45309" },
        error:   { DEFAULT: "#ef4444", light: "#fee2e2", dark: "#b91c1c" },
        info:    { DEFAULT: "#3b82f6", light: "#dbeafe", dark: "#1d4ed8" },
      },

      fontFamily: {
        display: ["'Clash Display'", "sans-serif"],
        body:    ["'DM Sans'", "sans-serif"],
        mono:    ["'JetBrains Mono'", "monospace"],
      },

      fontSize: {
        "2xs": ["0.625rem", { lineHeight: "0.875rem" }],
      },

      borderRadius: {
        "4xl": "2rem",
        "5xl": "2.5rem",
      },

      spacing: {
        18: "4.5rem",
        22: "5.5rem",
        30: "7.5rem",
      },

      boxShadow: {
        card:   "0 1px 3px 0 rgb(0 0 0 / 0.08), 0 1px 2px -1px rgb(0 0 0 / 0.08)",
        "card-hover": "0 10px 25px -3px rgb(0 0 0 / 0.12), 0 4px 6px -4px rgb(0 0 0 / 0.08)",
        modal:  "0 25px 60px -12px rgb(0 0 0 / 0.35)",
        glow:   "0 0 20px 4px rgb(34 197 94 / 0.25)",
      },

      animation: {
        "fade-in":      "fade-in 0.3s ease-out",
        "slide-up":     "slide-up 0.4s cubic-bezier(0.16, 1, 0.3, 1)",
        "slide-down":   "slide-down 0.4s cubic-bezier(0.16, 1, 0.3, 1)",
        "scale-in":     "scale-in 0.2s ease-out",
        "shimmer":      "shimmer 1.5s infinite",
        "pulse-brand":  "pulse-brand 2s cubic-bezier(0.4, 0, 0.6, 1) infinite",
      },

      keyframes: {
        "fade-in": {
          from: { opacity: 0 },
          to:   { opacity: 1 },
        },
        "slide-up": {
          from: { opacity: 0, transform: "translateY(16px)" },
          to:   { opacity: 1, transform: "translateY(0)" },
        },
        "slide-down": {
          from: { opacity: 0, transform: "translateY(-16px)" },
          to:   { opacity: 1, transform: "translateY(0)" },
        },
        "scale-in": {
          from: { opacity: 0, transform: "scale(0.95)" },
          to:   { opacity: 1, transform: "scale(1)" },
        },
        shimmer: {
          "0%":   { backgroundPosition: "-200% 0" },
          "100%": { backgroundPosition: "200% 0" },
        },
        "pulse-brand": {
          "0%, 100%": { opacity: 1 },
          "50%":      { opacity: 0.5 },
        },
      },

      backgroundImage: {
        "gradient-brand": "linear-gradient(135deg, #16a34a 0%, #15803d 100%)",
        "gradient-accent": "linear-gradient(135deg, #f59e0b 0%, #d97706 100%)",
        "gradient-hero": "linear-gradient(135deg, #052e16 0%, #166534 50%, #15803d 100%)",
        "shimmer-base": "linear-gradient(90deg, transparent 25%, rgb(255 255 255 / 0.15) 50%, transparent 75%)",
      },
    },
  },
  plugins: [],
};
