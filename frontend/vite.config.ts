import path from "node:path"
import tailwindcss from "@tailwindcss/vite"
import { tanstackRouter } from "@tanstack/router-plugin/vite"
import react from "@vitejs/plugin-react-swc"
import { defineConfig } from "vite"

// https://vitejs.dev/config/
export default defineConfig(({ mode }) => ({
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes("node_modules")) {
            return
          }
          if (id.includes("@tanstack")) {
            return "tanstack"
          }
          if (id.includes("@radix-ui")) {
            return "radix"
          }
          if (id.includes("lucide-react")) {
            return "icons"
          }
          if (id.includes("axios")) {
            return "network"
          }
          if (id.includes("react-dom") || id.includes("/react/")) {
            return "react-core"
          }
        },
      },
    },
  },
  plugins: [
    tanstackRouter({
      target: "react",
      autoCodeSplitting: mode === "production",
    }),
    react(),
    tailwindcss(),
  ],
  server: {
    host: "0.0.0.0",
    port: 5173,
    proxy: {
      "^/api(?:/|$)": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
        ws: true,
      },
    },
  },
}))
