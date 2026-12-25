import { defineConfig } from "@playwright/test";

const PORT = 3210;

/** The checks in a real browser: `npm run build`, then `npm run e2e`. */
export default defineConfig({
  testDir: "e2e",
  timeout: 40_000,
  expect: { timeout: 10_000 },
  // Every page draws 3D on the processor here, so more at once only makes each one slower.
  workers: 2,
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  reporter: "list",
  use: {
    baseURL: `http://localhost:${PORT}`,
    viewport: { width: 360, height: 740 },
    launchOptions: { args: ["--use-gl=swiftshader", "--enable-unsafe-swiftshader"] },
  },
  webServer: {
    command: `npm run start -- --port ${PORT}`,
    url: `http://localhost:${PORT}`,
    reuseExistingServer: false,
  },
});
