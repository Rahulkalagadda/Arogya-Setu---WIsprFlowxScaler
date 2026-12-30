import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react-swc";
import path from "path";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    css: false,
    include: ["src/**/*.test.{ts,tsx}"],
    coverage: {
      provider: "v8",
      reporter: ["text", "json-summary", "lcov"],
      include: [
        "src/lib/utils.ts",
        "src/data/firstAidData.ts",
        "src/utils/audioPlaybackManager.ts",
        "src/services/bloodService.ts",
        "src/pages/Landing.tsx",
        "src/pages/Login.tsx",
      ],
    },
  },
});
