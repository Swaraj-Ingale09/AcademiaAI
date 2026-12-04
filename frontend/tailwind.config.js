/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        /* ── Brand (Electric Azure — AcademiaAI primary) ── */
        brand: {
          50:  "#eef4ff",
          100: "#dce8ff",
          200: "#bdd2ff",
          300: "#93b5ff",
          400: "#6691ff",
          500: "#3d7bff",
          600: "#2a63f5",
          700: "#214fe0",
          800: "#1f41b6",
          900: "#1f3a8f",
          950: "#172554",
        },

        /* ── Surface (warm parchment light ↔ midnight ink dark) ── */
        surface: {
          0:   "#ffffff",
          50:  "#f5f0e6",
          100: "#efe9dc",
          200: "#e5dece",
          300: "#d4cbb8",
          400: "#b3a992",
          500: "#8a8170",
          600: "#6b6355",
          700: "#4a453c",
          800: "#151929",
          900: "#101322",
          950: "#0b0e18",
        },

        /* ── Accent (Scholar Gold) ── */
        accent: {
          50:  "#fdf8ec",
          100: "#faefcf",
          200: "#f5e09a",
          300: "#f2cd65",
          400: "#f2b33d",
          500: "#e99a1f",
          600: "#cc7a15",
          700: "#a65b15",
          800: "#864817",
          900: "#6e3c16",
          950: "#401f09",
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
        "glow-brand":   "0 0 20px rgba(61,123,255,0.3), 0 0 40px rgba(61,123,255,0.1)",
        "glow-brand-sm":"0 0 12px rgba(61,123,255,0.25)",
        "glow-success": "0 0 16px rgba(16,185,129,0.25)",
        "glow-danger":  "0 0 16px rgba(239,68,68,0.25)",

        /* Inner */
        "inner-sm":     "inset 0 1px 2px rgba(0,0,0,0.06)",
        "inner-glow":   "inset 0 1px 0 rgba(255,255,255,0.08)",
      },

      backgroundImage: {
        /* Gradient presets */
        "gradient-brand":    "linear-gradient(135deg, #6366f1 0%, #4f46e5 100%)",
        "gradient-brand-v":  "linear-gradient(180deg, #6366f1 0%, #4f46e5 100%)",
        "gradient-accent":   "linear-gradient(135deg, #14b8a6 0%, #0d9488 100%)",
        "gradient-warm":     "linear-gradient(135deg, #f59e0b 0%, #d97706 100%)",
        "gradient-danger":   "linear-gradient(135deg, #ef4444 0%, #dc2626 100%)",
        "gradient-success":  "linear-gradient(135deg, #10b981 0%, #059669 100%)",
        "gradient-violet":   "linear-gradient(135deg, #8b5cf6 0%, #7c3aed 100%)",
        "gradient-rose":     "linear-gradient(135deg, #f43f5e 0%, #e11d48 100%)",
        "gradient-sky":      "linear-gradient(135deg, #0ea5e9 0%, #0284c7 100%)",

        /* Dark surfaces */
        "surface-dark":   "linear-gradient(180deg, #0e1018 0%, #080a17 100%)",
        "sidebar-dark":   "linear-gradient(180deg, #0c0e1a 0%, #080a17 100%)",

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
