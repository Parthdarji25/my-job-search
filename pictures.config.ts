import { defineConfig, devices } from "@playwright/test";

import tests from "./playwright.config";

// Run "node scripts/task.mjs pictures". It uses the same servers and demo data as the browser tests.
export default defineConfig({
  ...tests,
  testMatch: "pictures.ts",
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  projects: [{ name: "pictures", use: { ...devices["Desktop Chrome"], channel: "chrome", viewport: { width: 1024, height: 760 }, deviceScaleFactor: 2 } }],
});
