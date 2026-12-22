import { create } from "zustand";

interface ThemeState {
  theme: "dark" | "light";
  isDark: boolean;
  toggleTheme: () => void;
}

function getInitialTheme(): "dark" | "light" {
  const stored = localStorage.getItem("theme");
  if (stored === "dark" || stored === "light") return stored;
  return "dark"; // Ink and Proof default: dark study
}

function applyTheme(theme: "dark" | "light") {
  localStorage.setItem("theme", theme);
  document.documentElement.classList.remove("light", "dark");
  document.documentElement.classList.add(theme);
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute("content", theme === "dark" ? "#0B0F0E" : "#F4F1EA");
}

export const useThemeStore = create<ThemeState>((set) => ({
  theme: getInitialTheme(),
  isDark: getInitialTheme() === "dark",

  toggleTheme: () =>
    set((state) => {
      const newTheme = state.theme === "dark" ? "light" : "dark";
      applyTheme(newTheme);
      return { theme: newTheme, isDark: newTheme === "dark" };
    }),
}));

