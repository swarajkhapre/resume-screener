import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const file = (path: string) => fileURLToPath(new URL(path, import.meta.url));

// "pages" builds the version for GitHub Pages, where the Python backend runs inside the browser.
export default defineConfig(({ mode }) => ({
  plugins: [react()],
  resolve: { alias: { "#backend": file(mode === "pages" ? "./src/backend-browser.ts" : "./src/backend-server.ts") } },
  build: { assetsInlineLimit: 0 }, // the security policy allows no data: fonts
  worker: { format: "es" as const },
  server: { proxy: { "/api": "http://127.0.0.1:8010" } },
}));
