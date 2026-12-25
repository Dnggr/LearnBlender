import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

// The same alias as in tsconfig.json, so a test can render the components.
export default defineConfig({
  // The browser tests in e2e/ belong to Playwright.
  test: { include: ["src/**/*.test.{ts,tsx}"] },
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
});
