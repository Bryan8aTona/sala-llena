import react from "@vitejs/plugin-react";
import { loadEnv } from "vite";
import { defineConfig } from "vitest/config";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "");
  return {
    plugins: [react()],
    server: {
      // En desarrollo, la API de Django vive en otro puerto; en producción comparten origen (ADR 0001).
      proxy: { "/api": env.API_URL ?? "http://localhost:8000" },
      ...(env.VITE_POLLING === "true" && { watch: { usePolling: true } }),
    },
    test: {
      environment: "jsdom",
      setupFiles: ["./src/pruebas/setup.ts"],
    },
  };
});
