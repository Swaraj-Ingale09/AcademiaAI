/**
 * ESLint configuration for the AcademiaAI frontend.
 *
 * The repo shipped a `lint` script but never a config file, so `npm run lint`
 * always failed with "ESLint couldn't find a configuration file". This file
 * fixes that.
 *
 * The script runs with `--max-warnings 0`, so every rule below is set to
 * "error" — a warning would fail the build just the same.
 */
module.exports = {
  root: true,
  env: {
    browser: true,
    es2022: true,
    node: true,
  },
  parser: "@typescript-eslint/parser",
  parserOptions: {
    ecmaVersion: "latest",
    sourceType: "module",
    ecmaFeatures: { jsx: true },
  },
  plugins: ["@typescript-eslint", "react", "react-hooks", "react-refresh"],
  extends: [
    "eslint:recommended",
    "plugin:@typescript-eslint/recommended",
    "plugin:react/recommended",
    "plugin:react-hooks/recommended",
  ],
  settings: {
    react: { version: "detect" },
  },
  rules: {
    // JSX runtime is automatic (Vite + @vitejs/plugin-react).
    "react/react-in-jsx-scope": "off",
    "react/prop-types": "off",

    // Unused vars: allow the conventional leading-underscore escape hatch.
    "@typescript-eslint/no-unused-vars": [
      "error",
      {
        argsIgnorePattern: "^_",
        varsIgnorePattern: "^_",
        caughtErrorsIgnorePattern: "^_",
      },
    ],

    // Deliberately not enabled — the codebase predates them and they would
    // drown real signal in noise:
    "@typescript-eslint/no-explicit-any": "off",
    "react-refresh/only-export-components": "off",
  },
  ignorePatterns: [
    "dist",
    "node_modules",
    "coverage",
    "*.cjs",
    "*.config.ts",
    "vite.config.ts",
    "vitest.config.ts",
  ],
  overrides: [
    {
      // react-three-fiber declares its own intrinsic elements (<mesh>,
      // <meshStandardMaterial>, ...) with props like `args`, `attach`,
      // `roughness`, `emissive`. `react/no-unknown-property` only knows the
      // DOM prop list, so it flags every valid R3F prop as an error.
      files: ["src/scenes/**/*.{ts,tsx}"],
      rules: {
        "react/no-unknown-property": "off",
      },
    },
  ],
};
