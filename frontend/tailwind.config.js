/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        /* ── Brand (Champagne — verified marks & accents) ── */
        brand: {
          50:  "#f8f5f0",
          100: "#f0ebe1",
          200: "#e0d6c4",
          300: "#cbbb9f",
          400: "#ac9673",
          500: "#907a56",
          600: "#7d6544", /* champagne */
          700: "#6a573c",
          800: "#55462f",
          900: "#44382a",
          950: "#2a2118",
        },

        /* ── Surface (ivory light ↔ warm ink dark) ── */
        surface: {
          0:   "#ffffff", /* surface — sheets & panels */
          50:  "#f3efe8", /* ivory — page background */
          100: "#ede8df",
          200: "#d9d4ca", /* hairline — borders */
          300: "#c5bfb2",
          400: "#a8a296",
          500: "#6a665f", /* muted — secondary text */
          600: "#56534d",
          700: "#403e39",
          800: "#26241f",
          900: "#161616", /* text — primary */
          950: "#0d0d0c",
        },

        /* ── Accent (Champagne — same family as brand) ── */
        accent: {
          50:  "#f8f5f0",
          100: "#f0ebe1",
          200: "#e0d6c4",
          300: "#cbbb9f",
          400: "#ac9673",
          500: "#907a56",
          600: "#7d6544",
          700: "#6a573c",
          800: "#55462f",
          900: "#44382a",
          950: "#2a2118",
        },

        /* ── Error states (Rosewood — errors & problems) ── */
        red: {
          50:  "#f8f1f1",
          100: "#f0dede",
          200: "#e1c6c6",
          300: "#cca1a1",
          400: "#b47b7b",
          500: "#8e4a4a", /* rosewood */
          600: "#7c4141",
          700: "#6b3838",
          800: "#5a3030",
          900: "#4a2828",
          950: "#2e1818",
        },

        /* ── Slate remapped to warm neutrals (cool blue-gray clashes
             with the ivory palette; lightness steps preserved) ── */
        slate: {
          50:  "#f7f5f1",
          100: "#eeebe5",
          200: "#e1ddd4",
          300: "#cbc6bb",
          400: "#a39d92",
          500: "#6f6a62", /* muted-family secondary text */
          600: "#57534b",
          700: "#3f3c36",
          800: "#292723",
          900: "#1a1815",
          950: "#0d0c0b",
        },
      },

      fontFamily: {
        display: ["'Bricolage Grotesque'", "Inter Tight", "system-ui", "sans-serif"],
        sans: ["'Inter Tight'", "Inter", "system-ui", "-apple-system", "BlinkMacSystemFont", "sans-serif"],
        mono: ["'JetBrains Mono'", "Fira Code", "Cascadia Code", "monospace"],
      },

      fontSize: {
        "2xs":        ["0.625rem",  { lineHeight: "0.875rem" }],
        "display-2xl":["4.5rem",   { lineHeight: "1.05", letterSpacing: "-0.04em",  fontWeight: "800" }],
        "display-xl": ["3.75rem",  { lineHeight: "1.08", letterSpacing: "-0.035em", fontWeight: "700" }],
        "display-lg": ["3rem",     { lineHeight: "1.1",  letterSpacing: "-0.03em",  fontWeight: "700" }],
        "display-md": ["2.25rem",  { lineHeight: "1.15", letterSpacing: "-0.025em", fontWeight: "600" }],
        "display-sm": ["1.875rem", { lineHeight: "1.2",  letterSpacing: "-0.02em",  fontWeight: "600" }],
        "display-xs": ["1.5rem",   { lineHeight: "1.25", letterSpacing: "-0.015em", fontWeight: "600" }],
      },

      borderRadius: {
        "2.5xl": "1.125rem",
        "3xl":   "1.5rem",
        "4xl":   "2rem",
        "5xl":   "2.5rem",
      },

      boxShadow: {
        /* Elevation system */
        "xs":   "0 1px 2px rgba(0,0,0,0.04)",
        "sm":   "0 1px 3px rgba(0,0,0,0.06), 0 1px 2px rgba(0,0,0,0.04)",
        "md":   "0 4px 8px -2px rgba(0,0,0,0.06), 0 2px 4px -2px rgba(0,0,0,0.04)",
        "lg":   "0 12px 24px -4px rgba(0,0,0,0.06), 0 4px 8px -4px rgba(0,0,0,0.04)",
        "xl":   "0 24px 48px -8px rgba(0,0,0,0.08), 0 8px 16px -6px rgba(0,0,0,0.04)",
        "2xl":  "0 40px 80px -12px rgba(0,0,0,0.1)",

        /* Card shadows */
        "card":          "0 1px 3px rgba(0,0,0,0.04), 0 1px 2px rgba(0,0,0,0.02)",
        "card-md":       "0 4px 12px rgba(0,0,0,0.06), 0 2px 4px rgba(0,0,0,0.04)",
        "card-hover":    "0 10px 30px rgba(0,0,0,0.08), 0 4px 8px rgba(0,0,0,0.04)",
        "card-dark":     "0 1px 3px rgba(0,0,0,0.2), inset 0 1px 0 rgba(255,255,255,0.05)",
        "card-dark-md":  "0 4px 12px rgba(0,0,0,0.3), inset 0 1px 0 rgba(255,255,255,0.05)",

        /* Brand glows */
        "glow-brand":   "0 0 20px rgba(125,101,68,0.3), 0 0 40px rgba(125,101,68,0.1)",
        "glow-brand-sm":"0 0 12px rgba(125,101,68,0.25)",
        "glow-success": "0 0 16px rgba(16,185,129,0.25)",
        "glow-danger":  "0 0 16px rgba(239,68,68,0.25)",

        /* Inner */
        "inner-sm":     "inset 0 1px 2px rgba(0,0,0,0.06)",
        "inner-glow":   "inset 0 1px 0 rgba(255,255,255,0.08)",
      },

      backgroundImage: {
        /* Gradient presets */
        "gradient-brand":    "linear-gradient(135deg, #907a56 0%, #7d6544 100%)",
        "gradient-brand-v":  "linear-gradient(180deg, #907a56 0%, #7d6544 100%)",
        "gradient-accent":   "linear-gradient(135deg, #7d6544 0%, #6a573c 100%)",
        "gradient-warm":     "linear-gradient(135deg, #f59e0b 0%, #d97706 100%)",
        "gradient-danger":   "linear-gradient(135deg, #ef4444 0%, #dc2626 100%)",
        "gradient-success":  "linear-gradient(135deg, #10b981 0%, #059669 100%)",
        "gradient-violet":   "linear-gradient(135deg, #8b5cf6 0%, #7c3aed 100%)",
        "gradient-rose":     "linear-gradient(135deg, #f43f5e 0%, #e11d48 100%)",
        "gradient-sky":      "linear-gradient(135deg, #0ea5e9 0%, #0284c7 100%)",

        /* Dark surfaces */
        "surface-dark":   "linear-gradient(180deg, #1f1c17 0%, #141210 100%)",
        "sidebar-dark":   "linear-gradient(180deg, #1c1915 0%, #121110 100%)",

        /* Noise / grid overlays */
        "grid-light": "linear-gradient(rgba(148,163,184,0.07) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,0.07) 1px, transparent 1px)",
        "grid-dark":  "linear-gradient(rgba(148,163,184,0.04) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,0.04) 1px, transparent 1px)",
        "grid-white": "linear-gradient(rgba(255,255,255,0.04) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.04) 1px, transparent 1px)",
      },

      animation: {
        /* Entry */
        "fade-in":        "fade-in 0.35s ease-out both",
        "fade-in-up":     "fade-in-up 0.4s ease-out both",
        "fade-in-down":   "fade-in-down 0.35s ease-out both",
        "slide-in-left":  "slide-in-left 0.3s ease-out both",
        "slide-in-right": "slide-in-right 0.3s ease-out both",
        "scale-in":       "scale-in 0.2s ease-out both",
        "slide-up":       "slide-up 0.4s ease-out both",

        /* Continuous */
        "spin-slow":      "spin 3s linear infinite",
        "pulse-slow":     "pulse 3s ease-in-out infinite",
        "float":          "float 6s ease-in-out infinite",
        "shimmer":        "shimmer 2s linear infinite",
        "glow-pulse":     "glow-pulse 2s ease-in-out infinite",
        "border-spin":    "border-spin 4s linear infinite",

        /* Indicators */
        "ping-slow":      "ping 2s cubic-bezier(0,0,0.2,1) infinite",
      },

      keyframes: {
        "fade-in":        { from: { opacity: "0" }, to: { opacity: "1" } },
        "fade-in-up":     { from: { opacity: "0", transform: "translateY(12px)" }, to: { opacity: "1", transform: "translateY(0)" } },
        "fade-in-down":   { from: { opacity: "0", transform: "translateY(-12px)" }, to: { opacity: "1", transform: "translateY(0)" } },
        "slide-in-left":  { from: { opacity: "0", transform: "translateX(-16px)" }, to: { opacity: "1", transform: "translateX(0)" } },
        "slide-in-right": { from: { opacity: "0", transform: "translateX(16px)" }, to: { opacity: "1", transform: "translateX(0)" } },
        "scale-in":       { from: { opacity: "0", transform: "scale(0.94)" }, to: { opacity: "1", transform: "scale(1)" } },
        "slide-up":       { from: { opacity: "0", transform: "translateY(20px)" }, to: { opacity: "1", transform: "translateY(0)" } },
        "float":          { "0%,100%": { transform: "translateY(0)" }, "50%": { transform: "translateY(-10px)" } },
        "shimmer":        { from: { backgroundPosition: "-200% 0" }, to: { backgroundPosition: "200% 0" } },
        "glow-pulse":     { "0%,100%": { opacity: "0.6" }, "50%": { opacity: "1" } },
        "border-spin":    { from: { "--border-angle": "0deg" }, to: { "--border-angle": "360deg" } },
      },

      transitionTimingFunction: {
        /* AcademiaAI motion system: lens-focus settle + instrument pop */
        "cine":      "cubic-bezier(0.2, 0.8, 0.2, 1)",
        "punch":     "cubic-bezier(0.34, 1.4, 0.64, 1)",
        "out-expo":  "cubic-bezier(0.19, 1, 0.22, 1)",
        "in-expo":   "cubic-bezier(0.95, 0.05, 0.795, 0.035)",
        "out-back":  "cubic-bezier(0.34, 1.56, 0.64, 1)",
        "spring":    "cubic-bezier(0.175, 0.885, 0.32, 1.275)",
        "expo":      "cubic-bezier(0.2, 0.8, 0.2, 1)",
      },

      spacing: {
        "18": "4.5rem",
        "22": "5.5rem",
        "26": "6.5rem",
        "30": "7.5rem",
      },

      backdropBlur: {
        "xs": "2px",
        "4xl": "64px",
      },

      maxWidth: {
        "8xl": "88rem",
        "9xl": "96rem",
      },
    },
  },
  plugins: [],
};
