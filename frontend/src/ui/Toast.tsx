import { Toaster } from "react-hot-toast";

/**
 * DESIGN.md `Toast` — the one toaster, styled from tokens only:
 * surface panel, ink text, lime success mark, flag error mark.
 */
export default function Toast() {
  return (
    <Toaster
      position="top-right"
      toastOptions={{
        duration: 3500,
        style: {
          background: "var(--surface)",
          color: "var(--text)",
          border: "1px solid var(--hairline)",
          borderRadius: "8px",
          fontFamily: "var(--font-sans)",
          fontSize: "14px",
          boxShadow: "0 8px 24px rgba(16, 20, 18, 0.18)",
        },
        success: {
          iconTheme: { primary: "var(--proof-text)", secondary: "var(--surface)" },
        },
        error: {
          iconTheme: { primary: "var(--flag)", secondary: "var(--surface)" },
        },
      }}
    />
  );
}
