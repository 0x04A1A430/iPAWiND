import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

export default defineConfig({
  base: "/ui/",
  plugins: [vue()],
  build: {
    outDir: "dist",
    emptyOutDir: true,
    assetsInlineLimit: 4096,
  },
});
