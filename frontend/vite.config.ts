import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          const modulePath = id.replaceAll("\\", "/");
          if (/\/node_modules\/(react|react-dom|scheduler)\//.test(modulePath)) return "react-vendor";
          if (/\/node_modules\/(framer-motion|motion-dom|motion-utils)\//.test(modulePath)) return "motion-vendor";
          if (/\/node_modules\/gsap\//.test(modulePath)) return "gsap-vendor";
          if (/\/node_modules\/lenis\//.test(modulePath)) return "lenis-vendor";
          if (/\/node_modules\/lucide-react\//.test(modulePath)) return "icons-vendor";
        },
      },
    },
  },
});
