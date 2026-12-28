import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  // Se sirve desde el propio equipo: un solo archivo es suficiente.
  build: { chunkSizeWarningLimit: 700 },
  server: { host: "127.0.0.1", proxy: { "/api": "http://127.0.0.1:8010" } },
});
