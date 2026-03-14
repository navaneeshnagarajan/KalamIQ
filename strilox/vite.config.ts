import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 3000,
    proxy: {
      "/api": {
        target: "http://10.10.10.1:5000",
        changeOrigin: true,
      },
      "/ws": {
        target: "ws://10.10.10.1:5000",
        ws: true,
      },
    },
  },
  build: {
    target: "esnext",
    sourcemap: true,
  },
});
