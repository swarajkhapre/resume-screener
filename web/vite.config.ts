import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  build: { assetsInlineLimit: 0 }, // the security policy allows no data: fonts
  server: { proxy: { "/api": "http://127.0.0.1:8010" } },
});
