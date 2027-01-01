// Opens built pages in Chrome: no sideways scroll, every diagram drawn, no page errors. Optional: folder for screenshots.
import { createReadStream, existsSync, mkdirSync, readFileSync, readdirSync, statSync } from "node:fs";
import { createServer } from "node:http";
import { dirname, extname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "@playwright/test";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const dist = join(root, "dist");
const shots = process.argv[2];
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".json": "application/json" };
const server = createServer((request, response) => {
  let file = join(dist, decodeURIComponent(new URL(request.url, "http://x").pathname));
  if (existsSync(file) && statSync(file).isDirectory()) file = join(file, "index.html");
  if (!file.startsWith(dist) || !existsSync(file)) return response.writeHead(404).end();
  response.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" });
  createReadStream(file).pipe(response);
});
await new Promise((ready) => server.listen(0, "127.0.0.1", ready));
const base = `http://127.0.0.1:${server.address().port}`;
const pages = readdirSync(dist, { recursive: true })
  .map(String).filter((f) => f.endsWith("index.html"))
  .map((f) => "/" + f.replaceAll("\\", "/").replace(/index\.html$/, ""));
const withDiagram = (path) => readFileSync(join(dist, path, "index.html"), "utf8").includes("data-diagram");
if (shots) mkdirSync(shots, { recursive: true });

const browser = await chromium.launch(process.env.CI ? {} : { channel: "chrome" });
const problems = [];
const jobs = pages.flatMap((path) => [[path, 320, "light"], [path, 375, "dark"], [path, 1440, "light"]]);
async function worker() {
  const context = await browser.newContext();
  const page = await context.newPage();
  let current = "";
  page.on("pageerror", (error) => problems.push(`${current}: ${error.message}`));
  for (let job = jobs.shift(); job; job = jobs.shift()) {
    const [path, width, theme] = job;
    current = `${path} ${width}`;
    await page.setViewportSize({ width, height: 900 });
    await page.emulateMedia({ colorScheme: theme });
    await page.goto(base + path, { waitUntil: "load" });
    const diagrams = withDiagram(path);
    if (diagrams) {
      await page.waitForFunction(() => [...document.querySelectorAll("[data-diagram]")].every((d) => d.dataset.drawn), null, { timeout: 15000 })
        .catch(() => problems.push(`${path} ${width}: a diagram was not drawn`));
    }
    const small = await page.evaluate(() =>
      [...document.querySelectorAll("[data-diagram] svg")].filter((s) => s.getBoundingClientRect().width < s.viewBox.baseVal.width * 0.74).length,
    );
    if (small) problems.push(`${path} ${width}: diagram text is too small`);
    const cut = await page.evaluate(() => [...document.querySelectorAll("[data-diagram]")].map((d) => d.scrollWidth - d.clientWidth).filter((extra) => extra > 1));
    if (cut.length && width !== 320) problems.push(`${path} ${width}: a diagram is cut off at the side by ${cut}px`);
    const extra = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    if (extra > 0) problems.push(`${path} ${width}: scrolls sideways by ${extra}px`);
    if (shots && diagrams && width !== 320) {
      const name = `${path.replaceAll("/", "_")}${width}.png`;
      await page.locator("figure.diagram").first().screenshot({ path: join(shots, name) });
      if (path.includes("oauth")) await page.screenshot({ path: join(shots, `page_${name}`) });
    }
  }
  await context.close();
}
await Promise.all([worker(), worker(), worker()]);
await browser.close();
server.close();
console.log(`${pages.length} pages at 3 sizes, ${problems.length} problems`);
if (problems.length) {
  console.error(problems.join("\n"));
  process.exit(1);
}
