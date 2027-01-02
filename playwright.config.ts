import { defineConfig, devices } from "@playwright/test";

const channel = process.env.CI ? undefined : "chrome";

// Run "node scripts/task.mjs e2e". It prepares the database and the build first.
export default defineConfig({
  testDir: "e2e",
  fullyParallel: true,
  // One worker on a laptop: two browsers, two servers and a database do not fit in 8 GB.
  workers: process.env.CI ? 2 : 1,
  forbidOnly: Boolean(process.env.CI),
  // Patience for a busy laptop. Response times are checked separately.
  timeout: 60_000,
  expect: { timeout: 15_000 },
  // On GitHub, failures are also written as notes on the run, which anyone can read.
  reporter: process.env.CI ? [["list"], ["github"]] : [["list"]],
  // A missing control fails after 20 seconds instead of using up the whole test.
  // A trace costs a third of the time. Run a test that failed on your computer again with "--trace on".
  use: { baseURL: "http://localhost:3101", actionTimeout: 20_000, trace: process.env.CI ? "retain-on-failure" : "off", timezoneId: "Asia/Kolkata", locale: "en-GB" },
  projects: [
    { name: "desktop", testIgnore: "states.spec.ts", use: { ...devices["Desktop Chrome"], channel, viewport: { width: 1440, height: 900 } } },
    { name: "tablet", grep: /@core/, use: { ...devices["Desktop Chrome"], channel, viewport: { width: 768, height: 1024 }, hasTouch: true } },
    { name: "mobile", use: { ...devices["Pixel 7"], channel, viewport: { width: 375, height: 812 } } },
  ],
  webServer: {
    command: "node scripts/task.mjs e2e-serve",
    url: "http://localhost:3101/api/auth/options",
    // A server left over from an older build would answer with the wrong files.
    reuseExistingServer: false,
    timeout: 60_000,
  },
});
