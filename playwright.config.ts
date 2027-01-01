import { defineConfig, devices } from "@playwright/test";

const channel = process.env.CI ? undefined : "chrome";

// Run "node scripts/task.mjs e2e". It prepares the database and the build first.
export default defineConfig({
  testDir: "e2e",
  fullyParallel: true,
  workers: 2,
  forbidOnly: Boolean(process.env.CI),
  // Patience for a busy laptop. Response times are checked separately.
  timeout: 60_000,
  expect: { timeout: 15_000 },
  reporter: [["list"]],
  use: { baseURL: "http://localhost:3101", trace: "retain-on-failure", timezoneId: "Asia/Kolkata", locale: "en-GB" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], channel, viewport: { width: 1440, height: 900 } } },
    { name: "mobile", use: { ...devices["Pixel 7"], channel, viewport: { width: 375, height: 812 } } },
  ],
  webServer: {
    command: "node scripts/task.mjs e2e-serve",
    url: "http://localhost:3101/api/auth/options",
    reuseExistingServer: !process.env.CI,
    timeout: 60_000,
  },
});
