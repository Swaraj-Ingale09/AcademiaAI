/**
 * AcademiaAI Tailwind theme — every value comes from DESIGN.md (alpha).
 * Colours resolve through CSS vars in src/design/tokens.css so both
 * themes are one class swap. No legacy scales survive here.
 * @type {import('tailwindcss').Config}
 */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}", "!./src/_legacy/**"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        canvas: "var(--canvas)",
        surface: "var(--surface)",
        raised: "var(--surface-raised)",
        hairline: "var(--hairline)",
        ink: "var(--text)",
        muted: "var(--muted)",
        paper: {
          DEFAULT: "var(--paper)",
          ink: "var(--paper-text)",
        },
        proof: {
          DEFAULT: "var(--proof)",
          pressed: "var(--proof-pressed)",
          on: "var(--on-proof)",
        },
        action: {
          DEFAULT: "var(--btn-primary-bg)",
          fg: "var(--btn-primary-fg)",
          pressed: "var(--btn-primary-pressed)",
        },
        flag: "var(--flag)",
        ok: "var(--ok)",
      },
      fontFamily: {
        display: ['"Instrument Serif"', "Georgia", "serif"],
        sans: ['Geist', "system-ui", "-apple-system", "sans-serif"],
        mono: ['"Geist Mono"', "ui-monospace", "monospace"],
      },
      fontSize: {
        "display-xl": ["96px", { lineHeight: "0.98", letterSpacing: "-2px", fontWeight: "400" }],
        "display-lg": ["64px", { lineHeight: "1.02", letterSpacing: "-1px", fontWeight: "400" }],
        "display-md": ["40px", { lineHeight: "1.1", letterSpacing: "-0.5px", fontWeight: "400" }],
        title: ["20px", { lineHeight: "1.3", fontWeight: "600" }],
        body: ["16px", { lineHeight: "1.6" }],
        "body-sm": ["14px", { lineHeight: "1.5" }],
        label: ["13px", { lineHeight: "1.3", fontWeight: "500", letterSpacing: "0.2px" }],
        sheet: ["19px", { lineHeight: "1.7" }],
        mono: ["13px", { lineHeight: "1.5" }],
        // Tailwind defaults kept for transitional page markup (removed per phase)
        xs: ["0.75rem", { lineHeight: "1rem" }],
        sm: ["0.875rem", { lineHeight: "1.25rem" }],
        base: ["1rem", { lineHeight: "1.5rem" }],
        lg: ["1.125rem", { lineHeight: "1.75rem" }],
        xl: ["1.25rem", { lineHeight: "1.75rem" }],
        "2xl": ["1.5rem", { lineHeight: "2rem" }],
        "3xl": ["1.875rem", { lineHeight: "2.25rem" }],
      },
      borderRadius: {
        none: "0px",
        DEFAULT: "4px",
        sm: "4px",
        md: "8px",
        lg: "14px",
        pill: "9999px",
        full: "9999px",
      },
      spacing: {
        xxs: "4px",
        xs: "8px",
        sm: "12px",
        md: "16px",
        lg: "24px",
        xl: "40px",
        xxl: "72px",
        section: "128px",
      },
      padding: {
        // DESIGN.md button padding: 12px 22px
        action: "12px 22px",
      },
      maxWidth: {
        container: "1200px",
        measure: "68ch",
      },
      boxShadow: {
        sheet: "0 24px 60px -24px rgba(16, 20, 18, 0.30), 0 4px 12px -6px rgba(16, 20, 18, 0.12)",
        "sheet-dark": "0 24px 60px -24px rgba(0, 0, 0, 0.55), 0 4px 12px -6px rgba(0, 0, 0, 0.30)",
        panel: "0 1px 2px rgba(16, 20, 18, 0.06)",
      },
      transitionDuration: {
        quick: "150ms",
        base: "260ms",
        scene: "700ms",
      },
      transitionTimingFunction: {
        DEFAULT: "cubic-bezier(.16, 1, .3, 1)",
        ease: "cubic-bezier(.16, 1, .3, 1)",
      },
      keyframes: {
        scan: {
          "0%": { top: "0%" },
          "100%": { top: "100%" },
        },
      },
      animation: {
        scan: "scan 1.6s cubic-bezier(.16, 1, .3, 1) infinite alternate",
      },
    },
  },
  plugins: [],
};
