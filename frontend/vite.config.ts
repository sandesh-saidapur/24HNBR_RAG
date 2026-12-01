import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The FastAPI service runs on 8000; the browser talks to it through this proxy.
// GitHub Pages serves the project at /24HNBR_RAG/, so the static build sets VITE_BASE_PATH.
export default defineConfig({
  plugins: [react()],
  base: process.env.VITE_BASE_PATH ?? "/",
  server: {
    port: 5173,
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
