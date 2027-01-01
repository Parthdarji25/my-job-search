// Screenshots of a local screen:
//   node scripts/shots.mjs <out folder> <path without the first slash>[+key][>text to click][=name] ... [flags]
// {app} in a path is an application with interview rounds.
// Flags: --empty, --signed-out, --sizes=375,1440, --state=loading|error|waking|offline
// Also fails on sideways scrolling, console errors and controls that are too small to touch.
import { mkdirSync } from "node:fs";
import { chromium } from "@playwright/test";

const flags = process.argv.slice(2).filter((a) => a.startsWith("--"));
const [out, ...targets] = process.argv.slice(2).filter((a) => !a.startsWith("--"));
const sizes = (flags.find((f) => f.startsWith("--sizes="))?.slice(8) ?? "375,768,1440").split(",").map(Number);
const state = flags.find((f) => f.startsWith("--state="))?.slice(8);
const email = flags.includes("--empty") ? "empty@example.com" : "demo@example.com";
const base = "http://localhost:3101";
mkdirSync(out, { recursive: true });

const browser = await chromium.launch({ channel: "chrome" });
const signIn = await browser.newContext();
const answer = await signIn.request.post(`${base}/api/auth/test`, { data: { email, name: "Demo User" }, headers: { Origin: base } });
if (!answer.ok()) throw new Error(`Sign-in failed: ${answer.status()} ${await answer.text()}`);
const storageState = flags.includes("--signed-out") ? undefined : await signIn.storageState();
const rounds = await (await signIn.request.get(`${base}/api/applications?stage=interview&sort=rounds`)).json();
const app = rounds.items?.[0]?.id ?? "";
const problems = [];

/** Makes every data request hang or fail, to see how a screen says so. */
async function breakApi(route) {
  if (state === "loading") return new Promise(() => undefined);
  if (state === "offline") return route.abort("internetdisconnected");
  if (state === "error" && route.request().url().includes("/auth/")) return route.continue();
  return route.fulfill({ status: state === "waking" ? 503 : 500, json: {} });
}

for (const scheme of ["light", "dark"]) {
  for (const width of sizes) {
    const context = await browser.newContext({
      storageState,
      colorScheme: scheme,
      viewport: { width, height: width < 768 ? 812 : 900 },
      hasTouch: width < 1024,
    });
    const page = await context.newPage();
    page.on("console", (m) => m.type() === "error" && !state && problems.push(`${page.url()} ${m.text()}`));
    page.on("pageerror", (e) => problems.push(`${page.url()} ${e.message}`));
    if (state) await page.route("**/api/**", breakApi);
    for (const target of targets) {
      // path=name, or path+key=name to press a key once the page is ready, such as board+n=add
      const [address, name = address.replace(/\W+/g, "-").replace(/^-|-$/g, "") || "home"] = (target.match(/^(.*?)(?:=([\w-]+))?$/) ?? []).slice(1);
      const [, path, key, text] = address.match(/^([^+>]*)(?:\+([^>]+))?(?:>(.+))?$/);
      await page.goto(`${base}/${path.replace("{app}", app)}`);
      // Retries take a few seconds before an error shows.
      if (state) await page.waitForTimeout(state === "loading" ? 800 : state === "waking" ? 3000 : 6000);
      else await page.waitForLoadState("networkidle");
      if (text) {
        await page.getByText(text).locator("visible=true").first().click();
        await page.waitForLoadState("networkidle");
        await page.waitForTimeout(300);
      }
      if (key) {
        await page.keyboard.press(key);
        await page.waitForTimeout(300);
      }
      await page.screenshot({ path: `${out}/${name}-${width}-${scheme}.png` });
      const found = await page.evaluate((touch) => {
        const list = [];
        const root = document.documentElement;
        if (root.scrollWidth > root.clientWidth) list.push(`scrolls sideways by ${root.scrollWidth - root.clientWidth}px`);
        if (touch) {
          for (const el of document.querySelectorAll("a, button, input:not(.sr-only), select, textarea, summary")) {
            // A link can cover its whole card, and a checkbox can sit in a taller label.
            const covers = getComputedStyle(el, "::after").position === "absolute" || el.closest("label")?.getBoundingClientRect().height >= 43.5;
            if (covers) continue;
            const box = el.getBoundingClientRect();
            if (box.width && box.height > 1 && box.height < 43.5 && !el.closest(".sr-only") && getComputedStyle(el).display !== "inline")
              list.push(`small target ${Math.round(box.height)}px: ${(el.ariaLabel || el.textContent || el.tagName).slice(0, 40)}`);
          }
        }
        return list;
      }, width < 768);
      problems.push(...found.map((f) => `${name} ${width} ${scheme}: ${f}`));
    }
    await context.close();
  }
}
await browser.close();
console.log(problems.length ? [...new Set(problems)].join("\n") : "No problems found");
process.exit(problems.length ? 1 : 0);
