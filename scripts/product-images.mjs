// Takes the pictures of the public start page from the running test app, with its fictional demo data:
//   node scripts/task.mjs e2e-serve        (in one terminal)
//   node scripts/product-images.mjs        (in another)
import { mkdirSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "@playwright/test";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const fromNext = createRequire(createRequire(resolve(root, "apps/web/package.json")).resolve("next"));
const sharp = fromNext("sharp");
const out = resolve(root, "apps/web/public/product");
const base = "http://localhost:3101";
mkdirSync(out, { recursive: true });

const browser = await chromium.launch({ channel: "chrome" });
const signIn = await browser.newContext();
await signIn.request.post(`${base}/api/auth/test`, { data: { email: "demo@example.com", name: "Demo User" }, headers: { Origin: base } });
const storageState = await signIn.storageState();
const rounds = await (await signIn.request.get(`${base}/api/applications?stage=interview&sort=questions`)).json();
const proposals = await (await signIn.request.get(`${base}/api/proposals?status=pending`)).json();
const tailored = proposals.items.find((p) => p.suggestion.kind === "tailored_resume").run_id;
const pages = { board: "board", matches: "matches", tailored: `suggestions/${tailored}`, interview: `applications/${rounds.items[0].id}?tab=questions`, home: "home" };

for (const colorScheme of ["light", "dark"]) {
  for (const [size, viewport] of Object.entries({ wide: { width: 1440, height: 900 }, phone: { width: 375, height: 812 } })) {
    const context = await browser.newContext({ storageState, colorScheme, viewport, hasTouch: size === "phone", timezoneId: "Asia/Kolkata", locale: "en-GB" });
    const page = await context.newPage();
    for (const [name, path] of Object.entries(pages)) {
      await page.goto(`${base}/${path}`);
      await page.waitForLoadState("networkidle");
      const picture = await page.screenshot({ animations: "disabled" });
      await sharp(picture).webp({ quality: 82, effort: 6 }).toFile(resolve(out, `${name}-${size}-${colorScheme}.webp`));
    }
    await context.close();
  }
}
await browser.close();
