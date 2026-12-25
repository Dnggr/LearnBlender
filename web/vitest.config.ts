import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

// The same alias as in tsconfig.json, so a test can render the components.
export default defineConfig({
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
});
