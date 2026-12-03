import path from "node:path"
import tailwindcss from "@tailwindcss/vite"
import { tanstackRouter } from "@tanstack/router-plugin/vite"
import react from "@vitejs/plugin-react-swc"
import { defineConfig } from "vite"

// https://vitejs.dev/config/
export default defineConfig({
  build: {
    outDir: "../backend/searchjob/frontend",
    emptyOutDir: true,
  },
  resolve: {
    alias: {
      "@": path.resolve(import.meta.dirname, "./src"),
    },
  },
  // pagine trasformate all'avvio, non alla prima visita: gli E2E partono con un Vite nuovo e 8 processi
  // che aprono pagine diverse insieme facevano scadere le attese brevi (S3)
  server: {
    warmup: { clientFiles: ["./src/main.tsx", "./src/routes/**/*.tsx"] },
  },
  plugins: [
    tanstackRouter({
      target: "react",
      autoCodeSplitting: true,
    }),
    react(),
    tailwindcss(),
  ],
})
