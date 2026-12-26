import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import path from "path";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  server: {
    port: 3000,
    proxy: {
      // Pinned to 127.0.0.1 rather than "localhost": Django's runserver binds
      // IPv4 only, while "localhost" resolves to ::1 first on Windows. That
      // mismatch surfaces as an intermittent ECONNREFUSED proxy error.
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
        // Fail fast with a readable message instead of a bare AggregateError.
        configure: (proxy) => {
          proxy.on("error", (err, _req, res) => {
            const msg =
              "[proxy] Backend unreachable at http://127.0.0.1:8000 — " +
              "start it with: python manage.py runserver\n";
            // `res` is a ServerResponse for http, a Socket for ws upgrades.
            if (res && typeof (res as any).write === "function" && !(res as any).headersSent) {
              (res as any).writeHead(502, { "Content-Type": "application/json" });
              (res as any).end(JSON.stringify({ detail: msg, error: "backend_unreachable" }));
            } else {
              console.error(msg + String(err));
            }
          });
        },
      },
      "/ws": {
        target: "ws://127.0.0.1:8000",
        ws: true,
      },
    },
  },
  build: {
    target: "es2020",
    minify: "terser",
    terserOptions: {
      compress: {
        drop_console: true,
        drop_debugger: true,
      },
    },
    rollupOptions: {
      output: {
        manualChunks: {
          'vendor-react': ['react', 'react-dom', 'react-router-dom'],
          'vendor-ui': ['framer-motion', 'lucide-react'],
          // recharts is not imported anywhere in src — no manual chunk needed.
          'vendor-state': ['zustand', '@tanstack/react-query', 'axios'],
          'vendor-forms': ['react-hook-form', 'zod', 'react-dropzone'],
          'vendor-utils': ['clsx', 'tailwind-merge', 'diff'],
          'vendor-gsap': ['gsap'],
          // three.js ecosystem intentionally NOT manually chunked: with a manual
          // chunk, shared modules (react-dom/client, vite preload helper) get
          // pulled in and the entry ends up modulepreloading ~886 kB. Only
          // HeroScene imports three, so Rollup's natural splitting keeps it in
          // that async chunk instead (loaded after first paint).
        },
        chunkFileNames: 'assets/[name]-[hash].js',
        entryFileNames: 'assets/[name]-[hash].js',
        assetFileNames: 'assets/[name]-[hash][extname]',
      },
    },
    reportCompressedSize: true,
    sourcemap: false,
  },
  optimizeDeps: {
    include: ["react", "react-dom", "react-router-dom"],
  },
});
