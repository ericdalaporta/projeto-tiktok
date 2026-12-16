/// <reference types="vitest/config" />
import path from "node:path";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "vite";

// O build vai para web/painel e é servido pelo FastAPI na mesma origem (sem CORS, sem segundo servidor).
// Em desenvolvimento, `npm run dev` repassa /api e /files ao app local (porta 8765 por padrão).
const API = process.env.CENARA_API ?? "http://127.0.0.1:8765";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  base: "/painel/",
  resolve: { alias: { "@": path.resolve(import.meta.dirname, "src") } },
  server: {
    port: 5173,
    strictPort: true,
    host: "127.0.0.1",
    proxy: { "/api": API, "/files": API },
  },
  build: {
    outDir: path.resolve(import.meta.dirname, "../web/painel"),
    emptyOutDir: true,
    sourcemap: false,
    chunkSizeWarningLimit: 400,
    // bibliotecas em pedaços próprios: mudam pouco e ficam no cache entre versões do app
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [
            { name: "react", test: /node_modules[\\/](react|react-dom|scheduler)[\\/]/ },
            { name: "router", test: /node_modules[\\/]react-router/ },
            { name: "motion", test: /node_modules[\\/](motion|motion-dom|motion-utils|framer-motion)[\\/]/ },
            { name: "radix", test: /node_modules[\\/](@radix-ui|radix-ui|@floating-ui)/ },
            { name: "i18n", test: /node_modules[\\/](i18next|react-i18next)/ },
            { name: "query", test: /node_modules[\\/]@tanstack/ },
            { name: "icons", test: /node_modules[\\/]lucide-react/ },
          ],
        },
      },
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    css: false,
    // os fluxos completos (criação em três etapas) passam de 5 s quando todos os arquivos rodam juntos no Windows;
    // o limite é de tempo, não de comportamento: as asserções continuam as mesmas
    testTimeout: 20_000,
  },
});
